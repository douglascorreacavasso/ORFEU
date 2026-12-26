"""Controles de geração e mixagem estéreo local sem recodificação MP3 obrigatória."""
import math
import os
import subprocess
import tempfile
from pathlib import Path

FORMATOS = {
    "wav": (".wav", ["-c:a", "pcm_s24le"]),
    "wav32": (".wav", ["-c:a", "pcm_f32le"]),
    "flac": (".flac", ["-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"]),
    "mp3": (".mp3", ["-c:a", "libmp3lame", "-q:a", "0"]),
}


def formato(valor):
    if not isinstance(valor, str) or valor not in FORMATOS:
        raise ValueError("Formato inválido: WAV, WAV float, FLAC ou MP3.")
    return valor


def controles(d):
    fmt = formato(d.get("formato", "mp3"))
    seed = d.get("seed")
    if seed is not None and seed != "":
        if isinstance(seed, bool) or not str(seed).isdigit() or len(str(seed)) > 10 or int(seed) > 2147483647:
            raise ValueError("Semente deve ser um inteiro de 0 a 2147483647.")
        seed = int(seed)
    else:
        seed = None
    compasso = d.get("compasso", "")
    if compasso not in ("", "2", "3", "4", "6"):
        raise ValueError("Compasso inválido: 2/4, 3/4, 4/4 ou 6/8.")
    return fmt, seed, compasso


def mixar(ff, faixas, destino, fmt="wav", taxa=48000):
    ext, codec = FORMATOS[formato(fmt)]
    dst = Path(destino)
    if dst.suffix.lower() != ext or not 1 <= len(faixas) <= 64 or taxa not in (44100, 48000):
        raise ValueError("Configuração de mixagem inválida.")
    args, filtros = [], []
    for i, (cam, db, pan) in enumerate(faixas):
        src = Path(cam)
        if not src.is_file() or src.resolve() == dst.resolve() or (dst.exists() and src.samefile(dst)):
            raise ValueError("Fonte inválida ou igual ao destino.")
        if not math.isfinite(db) or not -60 <= db <= 12 or not math.isfinite(pan) or not -1 <= pan <= 1:
            raise ValueError("Ganho ou balanço inválido.")
        args += ["-i", str(src)]
        gl, gr = min(1., 1.-pan), min(1., 1.+pan)
        filtros.append(f"[{i}:a:0]aformat=sample_rates={taxa}:channel_layouts=stereo,volume={db:.8f}dB,pan=stereo|c0={gl:.8f}*c0|c1={gr:.8f}*c1[f{i}]")
    junta = "".join(f"[f{i}]" for i in range(len(faixas)))
    # Limiter sem ganho automático, compensação da latência; não normaliza por quantidade de pistas.
    filtros.append(f"{junta}amix=inputs={len(faixas)}:normalize=0:duration=longest,alimiter=limit=0.891:level=false:latency=true[o]")
    fd, tmp = tempfile.mkstemp(dir=dst.parent, prefix=".mix-", suffix=ext)
    os.close(fd)
    try:
        r = subprocess.run([ff, "-nostdin", "-y", "-v", "error"] + args +
                           ["-filter_complex", ";".join(filtros), "-map", "[o]"] + codec + [tmp],
                           capture_output=True, text=True, errors="replace", timeout=900)
        if r.returncode or os.path.getsize(tmp) < 44:
            raise RuntimeError("Falha na mixagem: " + r.stderr[-400:])
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return dst
