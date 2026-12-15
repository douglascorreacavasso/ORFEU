"""Pacote de pistas secas alinhadas em amostras, para importação em outras DAWs."""
import hashlib
import json
import math
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

from mix_profissional import FORMATOS

MAX_SEGUNDOS = 1800
MAX_PISTAS = 24
MAX_BYTES = 2 * 1024**3
FORMATOS_STEMS = ("wav32", "wav", "flac")


def executar(ff, src, dst, filtro, codec):
    r = subprocess.run([ff, "-nostdin", "-y", "-v", "error", "-i", str(src),
                        "-map", "0:a:0", "-vn", "-af", filtro] + codec + [str(dst)],
                       capture_output=True, text=True, errors="replace", timeout=900)
    if r.returncode or not dst.is_file():
        raise RuntimeError("Falha ao renderizar pista: " + r.stderr[-400:])


def assinatura(p):
    s = p.stat()
    return s.st_size, s.st_mtime_ns


def pacote(ff, pistas, destino, fmt="wav32", taxa=48000, titulo="Projeto ORFEU"):
    import soundfile as sf
    import numpy as np
    if fmt not in FORMATOS_STEMS or type(taxa) is not int or taxa not in (44100, 48000):
        raise ValueError("Use WAV float, WAV 24 bits ou FLAC 24 bits a 44,1/48 kHz.")
    if not isinstance(pistas, list) or not 1 <= len(pistas) <= MAX_PISTAS:
        raise ValueError("Selecione de 1 a 24 pistas.")
    dst = Path(destino)
    if dst.suffix.lower() != ".zip":
        raise ValueError("O pacote deve ser ZIP.")
    ext, codec = FORMATOS[fmt]
    with tempfile.TemporaryDirectory(dir=dst.parent, prefix=".stems-") as tmp:
        tmp = Path(tmp)
        dados = []
        total = 0
        for i, pista in enumerate(pistas, 1):
            src = Path(pista["path"])
            if not src.is_file() or src.resolve() == dst.resolve() or (dst.exists() and src.samefile(dst)):
                raise ValueError("Origem ausente ou igual ao destino.")
            stamp = assinatura(src)
            nome = str(pista.get("nome") or src.stem)[:120]
            rotulo = re.sub(r"[^a-zA-Z0-9_-]", "_", nome).strip("_")[:60] or "pista"
            dry = tmp / f"{i:02d}_dry.wav"
            executar(ff, src, dry, f"aresample={taxa},atrim=end_sample={taxa*(MAX_SEGUNDOS+1)}", ["-c:a", "pcm_f32le"])
            inf = sf.info(dry)
            if inf.frames < 1 or inf.frames > taxa*MAX_SEGUNDOS or inf.samplerate != taxa or inf.channels not in (1, 2):
                raise ValueError("Pista vazia, longa demais (30 minutos) ou inválida.")
            total += dry.stat().st_size
            if total > MAX_BYTES:
                raise ValueError("Pacote excede limite de 2 GiB de PCM intermediário.")
            peak = 0.0
            with sf.SoundFile(dry) as f:
                for bloco in f.blocks(blocksize=65536, dtype="float32"):
                    if not np.isfinite(bloco).all():
                        raise ValueError("A pista contém amostras não finitas.")
                    peak = max(peak, float(np.max(np.abs(bloco))))
            if fmt != "wav32" and peak >= 1:
                raise ValueError("Pista com pico >= 0 dBFS: use WAV float para não recortar amostras.")
            db, pan = float(pista.get("ganho_db", 0)), float(pista.get("pan", 0))
            if not math.isfinite(db) or not -60 <= db <= 12 or not math.isfinite(pan) or not -1 <= pan <= 1:
                raise ValueError("Parâmetros de mixagem inválidos.")
            dados.append((src, stamp, dry, {"nome": nome, "arquivo": f"{i:02d}_{rotulo}{ext}",
                         "frames_fonte_decodificada": inf.frames, "formato_fonte": src.suffix.lower(),
                         "pico_amostra": peak, "ganho_db": db, "balanco": pan,
                         "mudo": bool(pista.get("mudo", False)), "solo": bool(pista.get("solo", False))}))
        frames = max(d[3]["frames_fonte_decodificada"] for d in dados)
        if frames * len(dados) * 8 > MAX_BYTES:
            raise ValueError("Pacote alinhado excede 2 GiB de PCM float.")
        manifest = {"versao": 1, "titulo": str(titulo)[:120], "formato": fmt, "taxa_hz": taxa,
                    "canais": 2, "inicio_amostra": 0, "frames": frames, "duracao_s": frames/taxa,
                    "tipo": "pistas_secas", "pistas": [],
                    "observacao": "Pistas começam em zero e terminam juntas por preenchimento com silêncio. Não há detecção de atraso nem aplicação dos faders. Fontes comprimidas não recuperam informação perdida."}
        archive = tmp / "pacote.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as z:
            for src, stamp, dry, meta in dados:
                saida = tmp / meta["arquivo"]
                upmix = "pan=stereo|c0=c0|c1=c0," if sf.info(dry).channels == 1 else ""
                executar(ff, dry, saida, f"{upmix}apad=whole_len={frames},atrim=end_sample={frames}", codec)
                inf = sf.info(saida)
                subtipo = "FLOAT" if fmt == "wav32" else "PCM_24"
                if (inf.frames, inf.samplerate, inf.channels, inf.subtype) != (frames, taxa, 2, subtipo):
                    raise RuntimeError("Formato ou alinhamento do arquivo exportado não corresponde ao contrato.")
                if assinatura(src) != stamp:
                    raise RuntimeError("Uma fonte mudou durante a exportação.")
                with saida.open("rb") as f:
                    meta["sha256"] = hashlib.file_digest(f, "sha256").hexdigest()
                meta["silencio_final_amostras"] = frames - meta["frames_fonte_decodificada"]
                manifest["pistas"].append(meta)
                z.write(saida, arcname=meta["arquivo"])
                saida.unlink()
                dry.unlink()
            z.writestr("ORFEU_projeto.json", json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False))
            z.writestr("LEIA-ME.txt", "Importe todas as pistas de áudio na posição 0 da DAW.\\nOs faders e estados estão no JSON; não foram aplicados ao áudio.\\n".replace("\\n", "\n"))
        if any(assinatura(src) != stamp for src, stamp, _, _ in dados):
            raise RuntimeError("Uma fonte mudou durante a exportação.")
        os.replace(archive, dst)
    return manifest


def registrar(app, out_dir, ffmpeg):
    from flask import request, jsonify, send_from_directory
    import uuid
    out = Path(out_dir).resolve()
    @app.post("/api/estudio/pacote")
    def estudio_pacote():
        try:
            d = request.get_json(silent=True)
            if not isinstance(d, dict) or not isinstance(d.get("faixas"), list) or not 1 <= len(d["faixas"]) <= MAX_PISTAS:
                raise ValueError("Selecione as pistas do Estúdio.")
            pistas = []
            for x in d["faixas"]:
                if not isinstance(x, dict) or not isinstance(x.get("url"), str) or not x["url"].startswith("/gerados/"):
                    raise ValueError("Pista inválida.")
                rel = x["url"][len("/gerados/"):]
                if "\\" in rel or any(not p or p.startswith(".") or ":" in p for p in rel.split("/")):
                    raise ValueError("Caminho inválido.")
                p = (out / rel).resolve()
                if not p.is_relative_to(out) or not p.is_file():
                    raise ValueError("Pista ausente ou fora do acervo.")
                pistas.append({**x, "path": p})
            nome = "stems_" + uuid.uuid4().hex + ".zip"
            m = pacote(ffmpeg(), pistas, out/nome, d.get("formato", "wav32"), d.get("taxa_hz", 48000), d.get("titulo", "Projeto ORFEU"))
            return jsonify(url="/api/estudio/pacote/"+nome, **m)
        except (ValueError, TypeError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            return jsonify(erro=str(e)), 422

    @app.get("/api/estudio/pacote/<nome>")
    def estudio_baixar_pacote(nome):
        if not re.fullmatch(r"stems_[0-9a-f]{32}\.zip", nome):
            return jsonify(erro="Pacote inválido."), 404
        return send_from_directory(out, nome, as_attachment=True)
