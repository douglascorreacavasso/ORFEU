"""Exportacao local de acabamento, sem sobrescrever a fonte."""
import os
import subprocess
import tempfile
from pathlib import Path

VINIL_HIFI = (
    "highpass=f=20,bass=f=120:g=1.5,treble=f=7500:g=-1.0,"
    "acompressor=threshold=-12dB:ratio=1.35:attack=25:release=180,"
    "volume=-2dB,alimiter=limit=0.891:level=false:latency=true"
)
VINIL_VINTAGE = (
    "highpass=f=45,lowpass=f=12000,vibrato=f=3:d=0.02,"
    "acompressor=threshold=-18dB:ratio=2.5,bass=g=2,"
    "alimiter=limit=0.891:level=false:latency=true"
)
CODECS = {
    ".wav": ["-c:a", "pcm_s24le"],
    ".flac": ["-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"],
    ".mp3": ["-c:a", "libmp3lame", "-q:a", "0"],
}


def exportar(ff, src, destino, filtro):
    src, dst = Path(src), Path(destino)
    if not src.is_file():
        raise ValueError("Audio de origem inexistente.")
    if src.resolve() == dst.resolve() or (dst.exists() and os.path.samefile(src, dst)):
        raise ValueError("O acabamento precisa de um arquivo de destino diferente.")
    codec = CODECS.get(dst.suffix.lower())
    if codec is None:
        raise ValueError("Formato invalido: use WAV, FLAC ou MP3.")
    # A extensao do temporario determina o muxer. Mesmo diretorio: publicacao atomica.
    fd, temp = tempfile.mkstemp(prefix=".master-", suffix=dst.suffix, dir=dst.parent)
    os.close(fd)
    try:
        cmd = [ff, "-nostdin", "-y", "-v", "error", "-i", str(src),
               "-map", "0:a:0", "-vn", "-af", filtro] + codec + [temp]
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=900)
        if r.returncode or os.path.getsize(temp) == 0:
            raise RuntimeError("Falha no acabamento: " + (r.stderr or "saida vazia")[-500:])
        os.replace(temp, dst)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return destino
