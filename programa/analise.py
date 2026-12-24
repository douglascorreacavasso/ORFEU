# -*- coding: utf-8 -*-
"""
analise.py - Motor de ANALISE (Tela 5, Engenharia Reversa).
Analisa qualquer audio e devolve BPM, tom, escala, duracao, niveis
(LUFS/pico/RMS) e cromatograma (energia por nota). Tudo local, com librosa+ffmpeg.
"""

import os
import re
import subprocess

import motor_voz as MV  # reusa _ffmpeg e normalizar

NOTAS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# perfis de Krumhansl-Schmuckler (maior e menor)
_MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
_MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


def _corr(a, b):
    import numpy as np
    a = np.array(a) - np.mean(a)
    b = np.array(b) - np.mean(b)
    d = (np.linalg.norm(a) * np.linalg.norm(b)) or 1e-9
    return float(np.dot(a, b) / d)


def _detectar_tom(chroma_media):
    """Testa as 12 rotacoes contra perfil maior e menor; retorna (tom, escala)."""
    melhor = (-2, None, None)
    for i in range(12):
        rot = chroma_media[i:] + chroma_media[:i]
        cmaj, cmin = _corr(rot, _MAJ), _corr(rot, _MIN)
        if cmaj > melhor[0]:
            melhor = (cmaj, NOTAS[i], "Maior")
        if cmin > melhor[0]:
            melhor = (cmin, NOTAS[i], "menor")
    return melhor[1], melhor[2], round((melhor[0] + 1) / 2 * 100)  # confianca 0..100


def _niveis(path):
    """LUFS (ebur128), pico e RMS (volumedetect) via ffmpeg."""
    ff = MV._ffmpeg()
    lufs = pico = rms = None
    r = subprocess.run([ff, "-i", path, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.findall(r"I:\s*(-?\d+\.?\d*)\s*LUFS", r.stderr or "")
    if m:
        lufs = float(m[-1])
    r2 = subprocess.run([ff, "-i", path, "-af", "volumedetect", "-f", "null", "-"],
                        capture_output=True, text=True)
    mp = re.search(r"max_volume:\s*(-?\d+\.?\d*)", r2.stderr or "")
    mr = re.search(r"mean_volume:\s*(-?\d+\.?\d*)", r2.stderr or "")
    if mp:
        pico = float(mp.group(1))
    if mr:
        rms = float(mr.group(1))
    return lufs, pico, rms


def _acordes(chroma, *, janelas=16, offset=0, limite=12, detalhes=False):
    import numpy as np
    templates, nomes = [], []
    for i in range(12):
        maj = [0] * 12
        for iv in (0, 4, 7):
            maj[(i + iv) % 12] = 1
        templates.append(maj)
        nomes.append(NOTAS[i])
        mn = [0] * 12
        for iv in (0, 3, 7):
            mn[(i + iv) % 12] = 1
        templates.append(mn)
        nomes.append(NOTAS[i] + "m")
    T = np.array(templates, dtype="float32")
    if type(janelas) is not int or janelas < 1 or type(offset) is not int or offset < 0 or type(limite) is not int or limite < 1 or limite > 1000 or type(detalhes) is not bool:
        raise ValueError("Janela e paginação inválidas.")
    if chroma.ndim != 2 or chroma.shape[0] != 12 or chroma.shape[1] < 1 or not np.isfinite(chroma).all() or np.any(chroma < 0):
        raise ValueError("Matriz de características inválida.")
    prog = []
    step = max(1, chroma.shape[1] // janelas)
    for c in range(0, chroma.shape[1], step):
        col = np.mean(chroma[:, c:c + step], axis=1)
        if col.sum() < 1e-6:
            continue
        col = col / (np.linalg.norm(col) + 1e-9)
        nome = nomes[int(np.argmax(T @ col))]
        if not prog or prog[-1] != nome:
            prog.append(nome)
    total = len(prog)
    inicio = min(offset, total)
    fim = min(inicio + limite, total)
    itens = prog[inicio:fim]
    if not detalhes:
        return itens
    return {"itens": itens, "total": total, "offset": inicio, "limite": limite,
            "proximo_offset": fim if fim < total else None,
            "omitidos_na_pagina": total - len(itens),
            "janelas_solicitadas": janelas, "janelas_avaliadas": (chroma.shape[1] + step - 1) // step,
            "frames_entrada": chroma.shape[1], "frames_por_janela": step,
            "escopo": "estimativas em janelas, não transcrição musical"}


def analisar(caminho, *, janelas_acordes=16, offset_acordes=0, limite_acordes=12):
    import numpy as np
    import librosa
    wav = MV.normalizar(caminho, os.path.join(os.path.dirname(caminho), "_an.wav"))
    y, sr = librosa.load(wav, sr=22050, mono=True)
    dur = float(librosa.get_duration(y=y, sr=sr))

    oenv = librosa.onset.onset_strength(y=y, sr=sr)
    try:
        tempo = librosa.feature.rhythm.tempo(onset_envelope=oenv, sr=sr)
    except Exception:
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    bpm = int(round(float(np.atleast_1d(tempo)[0])))

    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    chroma_media = [float(x) for x in np.mean(chroma, axis=1)]
    mx = max(chroma_media) or 1.0
    chroma_norm = [round(x / mx, 3) for x in chroma_media]
    tom, escala, conf = _detectar_tom(chroma_media)
    detalhes_acordes = _acordes(chroma, janelas=janelas_acordes, offset=offset_acordes, limite=limite_acordes, detalhes=True)
    acordes = detalhes_acordes.pop("itens")

    lufs, pico, rms = _niveis(wav)

    return {
        "bpm": bpm,
        "tom": tom,
        "escala": escala,
        "compasso": "4/4",  # estimativa padrao
        "duracao": round(dur, 2),
        "duracao_fmt": "{:02d}:{:02d}".format(int(dur // 60), int(dur % 60)),
        "confianca": conf,
        "lufs": lufs,
        "pico_db": pico,
        "rms_db": rms,
        "cromatograma": chroma_norm,
        "acordes": acordes,
        "acordes_detalhes": detalhes_acordes,
        "notas": NOTAS,
    }
