# -*- coding: utf-8 -*-
"""voz_tom.py - tom da voz (Hz) e as duas correcoes do Estudio de Vozes (25/11/2026).

Medido no teste: o clone do XTTS sai 2 a 3 semitons mais GRAVE que a voz original (Tammy 147 -> 126 Hz,
Aaron 99 -> 89 Hz), e a mistura de 2 vozes puxava so para a 1a (o XTTS tira o jeito de falar dos primeiros
~30 s de referencia, que eram todos da 1a voz).
  - referencia_misturada(): corta pedacos de 5 s de cada voz e INTERCALA (A, B, A, B...) num arquivo so;
  - corrigir_tom(): mede o tom do resultado e desloca para o tom-alvo (media das vozes), no maximo 4 semitons.
O deslocamento aplicado vai para o grafo (o Orfeu aprende quanto cada voz costuma cair)."""
import math
import os

import numpy as np


def f0_hz(cam, segundos=20):
    import librosa
    y, sr = librosa.load(cam, sr=16000, mono=True, duration=segundos)
    if len(y) < 1600:
        return 0.0
    f0 = librosa.yin(y, fmin=60, fmax=700, sr=sr, frame_length=1024, hop_length=256)
    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=256)[0]
    n = min(len(f0), len(rms))
    ok = (rms[:n] > rms[:n].max() * 0.15) & (f0[:n] > 60) & (f0[:n] < 700)
    return float(np.median(f0[:n][ok])) if ok.any() else 0.0


def alvo_das_vozes(refs_por_voz):
    """tom-alvo = media (em escala de semitons) do tom de cada voz."""
    tons = []
    for refs in refs_por_voz:
        v = [f0_hz(r) for r in refs[:3]]
        v = [x for x in v if x > 0]
        if v:
            tons.append(float(np.median(v)))
    if not tons:
        return 0.0
    return float(2 ** (np.mean([math.log2(t) for t in tons])))


def referencia_misturada(refs_por_voz, destino, pedaco_s=5.0, total_s=30.0, sr=24000):
    import librosa
    import soundfile as sf
    fontes = []
    for refs in refs_por_voz:
        audio = []
        for r in refs:
            y, _ = librosa.load(r, sr=sr, mono=True)
            audio.append(y)
        fontes.append(np.concatenate(audio) if audio else np.zeros(1, np.float32))
    n = int(pedaco_s * sr)
    saida, i = [], 0
    while sum(len(x) for x in saida) < total_s * sr and i < 40:
        for f in fontes:
            ini = (i * n) % max(1, len(f) - n)
            saida.append(f[ini:ini + n])
        i += 1
    y = np.concatenate(saida)[: int(total_s * sr)]
    y = y / (np.abs(y).max() + 1e-9) * 0.9
    sf.write(destino, y, sr)
    return destino


def corrigir_tom(cam, alvo_hz, aplicar, limite_st=4.0, minimo_st=0.6):
    """aplicar(cam_entrada, cam_saida, semitons) faz o deslocamento. Devolve os semitons aplicados (0 se nao precisou)."""
    if alvo_hz <= 0:
        return 0.0
    atual = f0_hz(cam)
    if atual <= 0:
        return 0.0
    st = 12 * math.log2(alvo_hz / atual)
    st = max(-limite_st, min(limite_st, st))
    if abs(st) < minimo_st:
        return 0.0
    tmp = cam + ".tom" + os.path.splitext(cam)[1]
    aplicar(cam, tmp, round(st, 2))
    os.replace(tmp, cam)
    return round(st, 2)


def deslocar(cam_entrada, cam_saida, semitons):
    """desloca o tom sem mudar a duracao (ffmpeg asetrate + atempo); serve para mp3 e wav."""
    import subprocess
    import soundfile as sf
    import motor_voz as MV
    try:
        sr = int(sf.info(cam_entrada).samplerate)
    except Exception:
        sr = 24000
    f = 2 ** (semitons / 12.0)
    filtro = "asetrate={}*{:.6f},aresample={},atempo={:.6f}".format(sr, f, sr, 1.0 / f)
    args = [MV._ffmpeg(), "-y", "-v", "error", "-i", cam_entrada, "-af", filtro]
    if cam_saida.lower().endswith(".mp3"):
        args += ["-codec:a", "libmp3lame", "-q:a", "2"]
    subprocess.run(args + [cam_saida], check=True)
    return cam_saida
