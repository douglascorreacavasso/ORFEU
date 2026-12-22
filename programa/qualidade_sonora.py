"""Masterizacao mensuravel: normalizacao entre faixas e nivelamento interno."""
import json
import math
import os
import re
import subprocess
import tempfile
import uuid
from pathlib import Path
from masterizacao import exportar, VINIL_HIFI, VINIL_VINTAGE
from qualidade_diagnostico import curva, salvar_historico, historico, identidade

PERFIS = {"original": "anull", "hifi": VINIL_HIFI, "vintage": VINIL_VINTAGE}
MODOS = ("nenhum", "uniformizar", "nivelar", "nivelar_forte")
FORMATOS = ("wav", "flac", "mp3")
EXTENSOES = {".wav", ".flac", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".aiff", ".aif", ".wma"}


def numero(v, minimo, maximo):
    try:
        x = float(v)
    except (ValueError, TypeError):
        raise ValueError("Valor numerico invalido.") from None
    if not math.isfinite(x) or not minimo <= x <= maximo:
        raise ValueError(f"Valor deve estar entre {minimo} e {maximo}.")
    return x


def medir(ff, path):
    r = subprocess.run([ff, "-nostdin", "-hide_banner", "-i", str(path), "-map", "0:a:0", "-vn",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace", timeout=900)
    if r.returncode:
        raise RuntimeError("Nao foi possivel medir o audio: " + r.stderr[-300:])
    matches = re.findall(r'\{\s*"input_i"\s*:.*?\}', r.stderr, re.S)
    if not matches:
        raise RuntimeError("FFmpeg nao retornou as medicoes de loudness.")
    d = json.loads(matches[-1])
    def valor(k):
        v = float(d[k])
        return v if math.isfinite(v) else None
    taxa = re.search(r"Audio:.*?\b(\d+) Hz", r.stderr)
    return {"lufs": valor("input_i"), "true_peak": valor("input_tp"), "lra": valor("input_lra"),
            "taxa_hz": int(taxa.group(1)) if taxa else None}


def processar(ff, src, dst, modo="uniformizar", alvo=-16, teto=-1.5, perfil="original"):
    if modo not in MODOS or not isinstance(perfil, str) or perfil not in PERFIS:
        raise ValueError("Modo ou perfil invalido.")
    alvo, teto = numero(alvo, -30, -8), numero(teto, -6, -1)
    src, dst = Path(src), Path(dst)
    if src.resolve() == dst.resolve() or (dst.exists() and src.samefile(dst)):
        raise ValueError("Preserve a origem; escolha outro destino.")
    if dst.suffix.lower().lstrip(".") not in FORMATOS:
        raise ValueError("Formato invalido.")
    antes = medir(ff, src)
    avisos = []
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        tmp = Path(tmp)
        preparado = src
        filtros = [] if perfil == "original" else [PERFIS[perfil]]
        if modo in ("nivelar", "nivelar_forte") and antes["lufs"] is not None:
            # Controle lento, canais acoplados e ganho limitado; nao tenta preencher silencio.
            filtros.append("dynaudnorm=f=250:g=5:p=0.85:m=12:r=0.15:n=1:t=0.003" if modo == "nivelar_forte" else
                           "dynaudnorm=f=500:g=9:p=0.85:m=4:r=0.15:n=1:t=0.003")
        if filtros:
            preparado = tmp / "preparado.wav"
            exportar(ff, src, preparado, ",".join(filtros))
        base = medir(ff, preparado) if filtros else antes
        ganho = 0.0
        if modo != "nenhum":
            if base["lufs"] is None:
                avisos.append("Loudness nao mensuravel: silencio, sinal muito curto ou abaixo do gate; sem amplificacao.")
            else:
                ganho = min(24.0, alvo - base["lufs"])
        if base["true_peak"] is not None:
            ganho = min(ganho, teto - base["true_peak"] - 0.2)
        candidato = tmp / ("resultado" + dst.suffix)
        for _ in range(3):
            exportar(ff, preparado, candidato, f"volume={ganho:.6f}dB")
            depois = medir(ff, candidato)
            if depois["true_peak"] is None or depois["true_peak"] <= teto + 0.05:
                break
            ganho -= depois["true_peak"] - teto + 0.25
        else:
            raise RuntimeError("Nao foi possivel respeitar o teto de pico verdadeiro.")
        if modo != "nenhum" and depois["lufs"] is not None and abs(depois["lufs"] - alvo) > 1:
            avisos.append("Alvo nao atingido: limite de pico, ganho ou dinamica. Resultado medido, nao forçado.")
        candidato.replace(dst)
    return {"antes": antes, "depois": depois, "ganho_db": round(ganho, 2), "modo": modo,
            "perfil": perfil, "alvo_lufs": alvo, "teto_dbtp": teto, "avisos": avisos}


def registrar(app, resolver, out_dir, ffmpeg, cadastrar):
    from flask import request, jsonify
    out = Path(out_dir).resolve()
    pasta_hist = out / ".qualidade_historico"
    def fonte(url):
        if not isinstance(url, str) or not url.startswith("/gerados/"):
            raise ValueError("Selecione um audio local da biblioteca.")
        rel = url.removeprefix("/gerados/")
        if not rel or "\\" in rel or any(x in ("", ".", "..") or x.startswith(".") for x in rel.split("/")):
            raise ValueError("Caminho de audio invalido.")
        p = resolver(url)
        esperado = (out / rel).resolve()
        if not p or not Path(p).is_file() or Path(p).resolve() != esperado or not esperado.is_relative_to(out):
            raise ValueError("Audio nao encontrado.")
        return p
    @app.get("/api/qualidade/historico")
    def qualidade_historico():
        return jsonify(registros=historico(pasta_hist, fonte))
    @app.post("/api/qualidade/curva")
    def qualidade_curva():
        try:
            d = request.get_json(silent=True) or {}
            a = curva(ffmpeg(), fonte(d.get("url")))
            b = curva(ffmpeg(), fonte(d["resultado"])) if d.get("resultado") else None
            return jsonify(antes=a, depois=b)
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired, AttributeError) as e:
            return jsonify(erro=str(e)), 422
    @app.post("/api/qualidade/analisar")
    def qualidade_analisar():
        try:
            d = request.get_json(silent=True) or {}
            return jsonify(medir(ffmpeg(), fonte(d.get("url"))))
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired, AttributeError) as e:
            return jsonify(erro=str(e)), 422
    @app.post("/api/qualidade/sugerir-experimental")
    def qualidade_sugerir_experimental():
        # Adesão explícita local. Não treina, exporta ou cadastra áudio.
        base=os.environ.get("ORFEU_MASTER_MEMORIA")
        if not base:
            return jsonify(erro="Laboratório de masterização não está habilitado."),404
        try:
            from aprender_master import modelo, sugerir
            raiz=Path(base)
            if not raiz.is_absolute():
                raise ValueError("ORFEU_MASTER_MEMORIA deve ser um caminho absoluto.")
            d=request.get_json(silent=True) or {}
            return jsonify(sugerir(ffmpeg(), fonte(d.get("url")), modelo(raiz)))
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired, AttributeError) as e:
            return jsonify(erro=str(e)),422
    @app.post("/api/qualidade/processar")
    def qualidade_processar():
        try:
            d = request.get_json(silent=True) or {}
            formato = d.get("formato", "wav")
            if formato not in FORMATOS:
                raise ValueError("Formato invalido.")
            src = fonte(d.get("url"))
            nome = "qualidade_" + uuid.uuid4().hex + "." + formato
            rel = "/gerados/" + nome
            assinatura = identidade(src)
            resultado = processar(ffmpeg(), src, out / nome, d.get("modo", "uniformizar"),
                                  d.get("alvo", -16), d.get("teto", -1.5), d.get("perfil", "original"))
            if identidade(src) != assinatura:
                (out / nome).unlink(missing_ok=True)
                raise RuntimeError("A origem mudou durante o processamento; repita a conversao.")
            try:
                registro = salvar_historico(pasta_hist, d["url"], src, rel, out / nome, {"formato": formato, **resultado})
            except (OSError, ValueError):
                (out / nome).unlink(missing_ok=True)
                raise
            cadastrar("Qualidade: " + Path(src).stem, rel, tags=["qualidade", resultado["modo"], resultado["perfil"]], tipo="master")
            return jsonify(**registro)
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired, AttributeError) as e:
            return jsonify(erro=str(e)), 422
    @app.post("/api/qualidade/importar")
    def qualidade_importar():
        f = request.files.get("arquivo")
        ext = Path(f.filename or "").suffix.lower() if f else ""
        if ext not in EXTENSOES:
            return jsonify(erro="Formato de audio nao aceito."), 400
        nome = "fonte_" + uuid.uuid4().hex + ext
        dst = out / nome
        try:
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                p = Path(tmp) / nome
                total = 0
                with p.open("wb") as w:
                    while chunk := f.stream.read(1024 * 1024):
                        total += len(chunk)
                        if total > 500 * 1024 * 1024:
                            raise ValueError("Arquivo excede 500 MiB.")
                        w.write(chunk)
                med = medir(ffmpeg(), p)
                p.replace(dst)
            rel = "/gerados/" + nome
            rotulo = re.sub(r"[<>&\"']", "", Path(f.filename).stem)[:120] or "Audio original"
            cadastrar(rotulo, rel, tags=["importado", "fonte_original"], tipo="musica")
            return jsonify(url=rel, nome=rotulo, **med)
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            return jsonify(erro=str(e)), 422
