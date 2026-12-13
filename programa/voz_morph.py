# -*- coding: utf-8 -*-
"""
voz_morph.py - Transformacao de VOZ com os 3 controles que definem um timbre.

Uma voz humana e definida por 3 coisas independentes:
  1. TOM (pitch)    - a altura da fundamental. Grave <-> Agudo.
  2. TIMBRE/CORPO   - os FORMANTES (ressonancia do trato vocal). E o que faz
                      uma voz soar "de homem" ou "de mulher" mesmo no mesmo tom.
                      Homem = trato vocal maior = formantes mais baixos.
  3. BRILHO         - energia nos agudos (ar/presenca da voz).

Mexer so no TOM da efeito "esquilo". Mexer no TOM + TIMBRE juntos = muda o
genero percebido de verdade (homem -> mulher e vice-versa).

Tecnica: rubberband (pitch com formante preservado) + truque asetrate para
deslocar o formante isoladamente.
"""

import os
import subprocess

import motor_voz as MV

# presets prontos (tom em semitons, timbre em %, brilho em dB)
PRESETS_VOZ = {
    "Original": {"tom": 0, "timbre": 0, "brilho": 0},
    "Homem -> Mulher": {"tom": 5, "timbre": 22, "brilho": 3},
    "Mulher -> Homem": {"tom": -5, "timbre": -20, "brilho": -2},
    "Crianca": {"tom": 7, "timbre": 35, "brilho": 4},
    "Idoso": {"tom": -2, "timbre": -8, "brilho": -4},
    "Gigante / monstro": {"tom": -8, "timbre": -30, "brilho": -3},
    "Robo agudo": {"tom": 6, "timbre": 10, "brilho": 6},
    "Locutor grave": {"tom": -3, "timbre": -10, "brilho": 2},
}


def cadeia_morph(tom=0, timbre=0, brilho=0, sr=44100):
    """
    tom    : semitons (-12..+12)
    timbre : % de deslocamento do formante (-50..+50). + = voz mais "fina/feminina"
    brilho : dB nos agudos (-12..+12)
    """
    partes = ["aresample={}".format(sr)]

    # --- TIMBRE (formante isolado) ---
    # asetrate muda pitch E formante; depois devolvemos o pitch com rubberband,
    # sobrando apenas o deslocamento de formante.
    if abs(float(timbre)) > 0.5:
        F = 1.0 + float(timbre) / 100.0
        F = max(0.5, min(2.0, F))
        partes.append("asetrate={}*{:.6f}".format(sr, F))
        partes.append("aresample={}".format(sr))
        partes.append("atempo={:.6f}".format(1.0 / F))
        partes.append("rubberband=pitch={:.6f}".format(1.0 / F))

    # --- TOM (pitch com formante preservado) ---
    if abs(float(tom)) > 0.01:
        P = 2 ** (float(tom) / 12.0)
        partes.append("rubberband=pitch={:.6f}:formant=preserved".format(P))

    # --- BRILHO ---
    if abs(float(brilho)) > 0.01:
        partes.append("treble=g={:.2f}".format(float(brilho)))

    partes.append("dynaudnorm=f=200:g=5")  # equaliza o volume final
    return ",".join(partes)


def morph(src, destino, tom=0, timbre=0, brilho=0, log=print):
    """Aplica a transformacao de voz num arquivo."""
    ff = MV._ffmpeg()
    filtro = cadeia_morph(tom, timbre, brilho)
    cmd = [ff, "-y", "-i", src, "-af", filtro]
    if destino.lower().endswith(".mp3"):
        cmd += ["-codec:a", "libmp3lame", "-q:a", "2"]
    cmd += [destino]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log("Erro no morph: " + (r.stderr[-250:] if r.stderr else "?"))
        raise RuntimeError(r.stderr[-250:] if r.stderr else "falha no ffmpeg")
    return destino


def recortar(src, destino, inicio=0.0, fim=None, log=print):
    """Recorta um trecho do audio (para escolher a parte que sera clonada)."""
    ff = MV._ffmpeg()
    cmd = [ff, "-y", "-i", src, "-ss", str(max(0.0, float(inicio)))]
    if fim is not None and float(fim) > float(inicio):
        cmd += ["-to", str(float(fim))]
    cmd += ["-vn", "-ac", "1", "-ar", "22050", destino]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        log("Erro ao recortar: " + (r.stderr[-200:] if r.stderr else "?"))
        raise RuntimeError("falha ao recortar")
    return destino
