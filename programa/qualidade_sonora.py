"""Masterizacao mensuravel: normalizacao entre faixas e nivelamento interno."""
import json
import hashlib
import math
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
# Restrict accepted video containers to their actual demuxers.
VIDEO_DEMUXERS = {
    ".mp4":"mov", ".m4v":"mov", ".mov":"mov", ".webm":"matroska",
    ".mkv":"matroska", ".avi":"avi", ".mpeg":"mpeg", ".mpg":"mpeg",
}
EXTENSOES |= set(VIDEO_DEMUXERS)

class VideoImportError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code

def video_input_options(path):
    demuxer = VIDEO_DEMUXERS.get(Path(path).suffix.lower())
    if not demuxer:
        return []
    return ["-protocol_whitelist", "file,pipe", "-f", demuxer]

def conferir_audio_video(ff, path):
    """Check first audio stream is decodable, not a full measurement receipt."""
    result = subprocess.run(
        [ff, "-nostdin", "-hide_banner", "-loglevel", "error", "-xerror",
         "-threads", "1", *video_input_options(path), "-i", str(path),
         "-map", "0:a:0", "-vn", "-sn", "-dn", "-frames:a", "1",
         "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"],
        capture_output=True, timeout=45,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    err = result.stderr.decode("utf-8", "replace")
    if result.returncode:
        if re.search(r"matches no streams|does not contain any stream", err, re.I):
            raise VideoImportError("video_sem_audio", "O video nao possui uma faixa de audio.")
        raise VideoImportError("video_audio_invalido", "Video corrompido ou faixa de audio nao decodificavel.")
    if not result.stdout:
        raise VideoImportError("video_audio_vazio", "A faixa de audio do video nao possui amostras.")
    return {"audio_stream_index": 0, "audio_probe": "first_frame_decoded", "source_kind": "video"}



def numero(v, minimo, maximo):
    try:
        x = float(v)
    except (ValueError, TypeError):
        raise ValueError("Valor numerico invalido.") from None
    if not math.isfinite(x) or not minimo <= x <= maximo:
        raise ValueError(f"Valor deve estar entre {minimo} e {maximo}.")
    return x


def medir(ff, path):
    r = subprocess.run([ff, "-nostdin", "-hide_banner", "-threads", "1", "-filter_threads", "1", *video_input_options(path), "-i", str(path), "-map", "0:a:0", "-vn",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace", timeout=900, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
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


def registrar(app, resolver, out_dir, ffmpeg, cadastrar, *, data_root=None):
    from flask import request, jsonify
    out = Path(out_dir).resolve()
    pasta_hist = out / ".qualidade_historico"
    if data_root is not None and out != (Path(data_root).resolve() / "gerados").resolve():
        raise ValueError("Raiz da qualidade divergente.")
    def fonte(url):
        if not isinstance(url, str) or not url.startswith("/gerados/"):
            raise ValueError("Selecione um audio local da biblioteca.")
        rel = url.removeprefix("/gerados/")
        if not rel or "\\" in rel or any(x in ("", ".", "..") or x.startswith(".") for x in rel.split("/")):
            raise ValueError("Caminho de audio invalido.")
        if data_root is not None:
            # O mesmo contrato de localização da biblioteca recusa colisões,
            # links, rotas ambíguas e volumes sem marcador válido.
            from mining_storage import generated
            esperado = generated(data_root, rel)
        else:
            esperado = (out / rel).resolve()
            if not esperado.is_relative_to(out):
                raise ValueError("Audio nao encontrado.")
        p = resolver(url)
        if not p or not Path(p).is_file() or Path(p).resolve() != esperado or not esperado.is_file():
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
    @app.post("/api/qualidade/espectro")
    def qualidade_espectro():
        """Read-only aggregate on an explicitly selected local source; bounded 60 s."""
        try:
            import numpy as np
            import soundfile as sf
            from hybrid_spectral import analyze
            d=request.get_json(silent=True) or {};path=Path(fonte(d.get("url")));signature=identidade(path)
            try:
                info=sf.info(str(path))
                if not 8000<=info.samplerate<=192000 or info.channels not in (1,2):raise ValueError("unsupported native channels/rate")
                sr=int(info.samplerate);limit=min(sr*60, 8*1024*1024//info.channels)
                pcm,_=sf.read(str(path),frames=limit,dtype="float32",always_2d=True)
                complete=len(pcm)>=info.frames;scope="canais originais decodificados"
            except (RuntimeError,ValueError,OSError):
                sr=48000;limit=sr*60
                cmd=[ffmpeg(),"-nostdin","-hide_banner","-loglevel","error","-threads","1","-protocol_whitelist","file,pipe","-i",str(path),"-map","0:a:0","-vn","-sn","-dn","-t","60","-ac","1","-ar",str(sr),"-f","f32le","pipe:1"]
                x=subprocess.run(cmd,capture_output=True,timeout=120,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                if x.returncode or not x.stdout:raise ValueError("Decodificação indisponível.")
                pcm=np.frombuffer(x.stdout,dtype="<f4")[:,None];complete=len(pcm)<limit;scope="downmix mono para análise; sem correlação estéreo"
            result=analyze(pcm,sr,points=256,bins=32)
            if identidade(path)!=signature:raise ValueError("Fonte alterada durante a medição.")
            return jsonify(**result,segment_seconds=len(pcm)/sr,complete_source=complete,scope=scope,source_preserved=True)
        except (ValueError,RuntimeError,OSError,subprocess.TimeoutExpired,AttributeError,ImportError) as e:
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
        grupo = request.form.get("grupo_usuario", "").strip()
        import_intent = None
        if "intencao_uso" in request.form:
            try:
                import_intent = json.loads(request.form["intencao_uso"])
                if set(import_intent) != {"analyze","learn","clone","voice_authorized"} or any(type(x) is not bool for x in import_intent.values()):
                    raise ValueError("intent")
                if (import_intent["learn"] or import_intent["clone"]) and not import_intent["analyze"]:
                    raise ValueError("analysis required")
                if import_intent["clone"] and not import_intent["voice_authorized"]:
                    raise ValueError("voice authorization required")
            except (ValueError,TypeError,AttributeError):
                return jsonify(erro="Opções de uso inválidas ou autorização de voz ausente."), 400

        if len(grupo) > 80 or any(ord(c) < 32 or ord(c) == 127 for c in grupo):
            return jsonify(erro="Rotulo de grupo invalido (maximo 80 caracteres)."), 400
        if ext not in EXTENSOES:
            return jsonify(erro="Formato de audio/video nao aceito.", code="formato_nao_aceito"), 400
        nome = "fonte_" + uuid.uuid4().hex + ext
        dst = out / nome
        try:
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                p = Path(tmp) / nome
                total = 0
                source_hash = hashlib.sha256()
                with p.open("wb") as w:
                    while chunk := f.stream.read(1024 * 1024):
                        total += len(chunk)
                        if total > 500 * 1024 * 1024:
                            raise ValueError("Arquivo excede 500 MiB.")
                        w.write(chunk)
                        source_hash.update(chunk)
                source_sha = source_hash.hexdigest()
                if not total:
                    raise ValueError("Arquivo vazio.")
                video_meta = conferir_audio_video(ffmpeg(), p) if ext in VIDEO_DEMUXERS else {}
                queue = app.extensions.get("rms_incremental")
                med = {} if queue is not None else medir(ffmpeg(), p)
                duplicate = bool(queue is not None and any(row.get("sha") == source_sha for row in queue.status()["items"]))
                p.replace(dst)
            rel = "/gerados/" + nome
            rotulo = re.sub(r"[<>&\"']", "", Path(f.filename).stem)[:120] or "Audio original"
            tags = ["importado", "fonte_original"]
            if video_meta:
                tags.append("video_original")
            if grupo:
                tags.append("grupo_usuario:" + grupo)
            provenance = {"group_label": grupo or None, "group_origin": "user" if grupo else None,
                          "source_sha256": source_sha, "bytes": total,
                          "original_filename": Path(f.filename).name[:240],
                          "source_kind": video_meta.get("source_kind", "audio"),
                          "duplicate_source_sha": duplicate,
                          "identity_confirmed": False, **video_meta}
            if import_intent is not None:
                provenance["import_intent"] = {**import_intent,"learning_state":"awaiting_validation" if import_intent["learn"] else "not_requested","clone_state":"awaiting_authorized_speech_validation" if import_intent["clone"] else "not_requested"}
            cadastrar(rotulo, rel, tags=tags, tipo="musica", source_metadata=provenance)
            if queue is not None:
                try:
                    queue.add(rel,rotulo,source_sha)
                    state=queue.status()['mode']
                    if state in ('complete','running'):queue.start()
                except (ValueError,OSError) as e:med['queue_error']=str(e)
            return jsonify(url=rel, nome=rotulo, status="imported", source_sha256=source_sha,
                           source_kind=provenance["source_kind"], group_label=grupo or None,
                           duplicate_source_sha=duplicate,
                           duplicate_audio_source=duplicate, **{k:v for k,v in video_meta.items() if k!="source_kind"}, **med)
        except VideoImportError as e:
            return jsonify(erro=str(e), code=e.code), 422
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            return jsonify(erro=str(e)), 422
