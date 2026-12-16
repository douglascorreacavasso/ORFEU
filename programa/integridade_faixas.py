"""Validação de evidências PCM mono 16 kHz; não mede separação musical."""
import hashlib
import math
import os
import re
import wave
from pathlib import Path

GROUPS = ('vocals', 'drums', 'bass', 'guitar', 'piano', 'other')
HEX = re.compile(r'[0-9a-f]{64}')
SR = 16000


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def publicar_faixa(folder, temp, source_hash, group):
    """Nome por conteúdo; nova separação não sobrescreve a versão anterior."""
    if not HEX.fullmatch(source_hash) or group not in GROUPS:
        raise ValueError('Origem ou grupo inválido.')
    digest = sha256(temp)
    name = f'faixa_{source_hash}_{group}_{digest}.wav'
    path = Path(folder) / name
    if path.is_symlink():
        raise ValueError('Link simbólico inválido.')
    if not path.is_file() or sha256(path) != digest:
        os.replace(temp, path)
    return name, digest


def validar_faixas(folder, source_hash, tracks):
    """Falha fechada: conjunto completo, origem, formato, duração, ganho e hash."""
    if not isinstance(source_hash, str) or not HEX.fullmatch(source_hash):
        raise ValueError('Hash de origem inválido.')
    if not isinstance(tracks, list) or len(tracks) != len(GROUPS):
        raise ValueError('Conjunto de seis faixas incompleto.')
    seen, frames, gains = set(), set(), set()
    for track in tracks:
        if not isinstance(track, dict):
            raise ValueError('Registro de faixa inválido.')
        group, name, digest = (track.get(k) for k in ('grupo', 'arquivo', 'sha256'))
        if group not in GROUPS or group in seen:
            raise ValueError('Grupo inválido ou duplicado.')
        seen.add(group)
        if not isinstance(digest, str) or not HEX.fullmatch(digest):
            raise ValueError('Hash de faixa inválido.')
        prefix = f'faixa_{source_hash}_{group}'
        if name not in (prefix + '.wav', prefix + '_' + digest + '.wav'):
            raise ValueError('Nome de faixa incompatível com a origem.')
        path = Path(folder) / name
        if path.is_symlink() or not path.is_file() or sha256(path) != digest:
            raise ValueError(f'Faixa ausente ou hash divergente: {group}.')
        with wave.open(str(path), 'rb') as audio:
            n = audio.getnframes()
            if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, SR) or not 1 <= n <= 121 * SR:
                raise ValueError('Formato PCM ou duração inválida.')
            if len(audio.readframes(n)) != n * 2:
                raise ValueError('PCM truncado.')
        duration, gain = track.get('duracao_s'), track.get('ganho_comum')
        if not isinstance(duration, (int, float)) or not math.isfinite(duration) or abs(duration - n / SR) > .00051:
            raise ValueError('Duração divergente do manifesto.')
        if not isinstance(gain, (int, float)) or not math.isfinite(gain) or not 0 < gain <= 1:
            raise ValueError('Ganho inválido.')
        frames.add(n)
        gains.add(gain)
    if len(frames) != 1 or len(gains) != 1:
        raise ValueError('Faixas sem duração ou ganho comum.')
    return True
