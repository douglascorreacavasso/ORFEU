# -*- coding: utf-8 -*-
"""
midi_orfeu.py - exportar MIDI de uma faixa (01/12/2026; lacuna "exportar MIDI" da doc técnica, seção 11).

Feito por conta, sem modelo de fora:
  - faixa com melodia (voz, baixo, guitarra, piano, outros): o tom de cada instante pelo pYIN (algoritmo de
    processamento de sinal do librosa, não é rede neural), cortado em notas onde o tom muda ou a voz para;
  - faixa de bateria: cada batida (início de som) vira bumbo, caixa ou chimbal pelo "brilho" do som
    (centroide do espectro): grave = bumbo (36), médio = caixa (38), agudo = chimbal (42), no canal 10;
  - o arquivo .mid é escrito à mão (formato padrão SMF tipo 0), com o BPM medido da faixa.
Polifonia (acordes) não é separada: em piano e guitarra sai a nota mais forte de cada instante.
"""
import struct

import numpy as np

PPQ = 480


def _vlq(n):
    b = [n & 0x7F]
    n >>= 7
    while n:
        b.insert(0, (n & 0x7F) | 0x80)
        n >>= 7
    return bytes(b)


def escrever_midi(caminho, notas, bpm, nome="ORFEU"):
    """notas: [(ini_s, fim_s, nota_midi, velocidade, canal)]"""
    tick = lambda s: int(round(s * bpm / 60.0 * PPQ))
    ev = []
    for ini, fim, nota, vel, canal in notas:
        a, b = tick(ini), max(tick(ini) + 1, tick(fim))
        ev.append((a, 1, bytes([0x90 | canal, int(nota), int(vel)])))
        ev.append((b, 0, bytes([0x80 | canal, int(nota), 0])))
    ev.sort(key=lambda x: (x[0], x[1]))
    us = int(round(60e6 / bpm))
    nome_b = nome.encode("utf-8")[:60]
    trilha = bytearray(b"\x00\xff\x03" + bytes([len(nome_b)]) + nome_b)
    trilha += b"\x00\xff\x51\x03" + us.to_bytes(3, "big") + b"\x00\xff\x58\x04\x04\x02\x18\x08"
    ult = 0
    for t, _, msg in ev:
        trilha += _vlq(t - ult) + msg
        ult = t
    trilha += b"\x00\xff\x2f\x00"
    with open(caminho, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, PPQ) + b"MTrk" + struct.pack(">I", len(trilha)) + bytes(trilha))


def notas_melodia(y, sr, fmin=50.0, fmax=1000.0):
    import librosa
    hop = 256
    f0, voz, prob = librosa.pyin(y, fmin=fmin, fmax=fmax, sr=sr, frame_length=2048, hop_length=hop)
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0]
    n = min(len(f0), len(rms))
    midi = np.where(voz[:n] & np.isfinite(f0[:n]), librosa.hz_to_midi(np.nan_to_num(f0[:n], nan=1.0)), np.nan)
    t = librosa.frames_to_time(np.arange(n), sr=sr, hop_length=hop)
    notas, ini, buf = [], None, []

    def fecha(fim_i):
        if ini is not None and buf:
            dur = t[fim_i] - t[ini]
            if dur >= 0.08:
                nota = int(round(np.median(buf)))
                forca = float(np.median(rms[ini:fim_i + 1]))
                notas.append([float(t[ini]), float(t[fim_i]), nota, forca])

    for i in range(n):
        m = midi[i]
        if np.isnan(m):
            fecha(i)
            ini, buf = None, []
            continue
        if ini is None:
            ini, buf = i, [m]
        elif abs(m - np.median(buf[-6:])) >= 0.8:      # mudou de nota
            fecha(i)
            ini, buf = i, [m]
        else:
            buf.append(m)
    fecha(n - 1)
    if notas:
        mx = max(x[3] for x in notas) or 1.0
        notas = [(a, b, c, int(np.clip(30 + 97 * (f / mx) ** 0.6, 1, 127)), 0) for a, b, c, f in notas]
    return notas


def notas_bateria(y, sr):
    import librosa
    hop = 256
    # 01/12: uma batida bem no comeco (tempo 0) nao era achada; com 0,1 s de silencio na frente ela aparece
    pad = int(0.1 * sr)
    on = librosa.onset.onset_detect(y=np.concatenate([np.zeros(pad, dtype=y.dtype), y]), sr=sr, hop_length=hop,
                                    units="samples", backtrack=False, wait=int(0.09 * sr / hop))   # 90 ms entre batidas: a cauda do bumbo nao vira outra batida
    on = [max(0, a - pad) for a in on]
    notas = []
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=1024)
    for a in on:
        fr = min(S.shape[1] - 1, a // hop + 1)
        col = S[:, fr]
        if col.sum() <= 0:
            continue
        cent = float((col * freqs).sum() / col.sum())
        nota = 36 if cent < 900 else (38 if cent < 3500 else 42)
        vel = int(np.clip(40 + 87 * float(np.sqrt(np.mean(y[a:a + 2048] ** 2))) * 6, 1, 127))
        ini = a / sr
        notas.append((ini, ini + 0.1, nota, vel, 9))
    return notas


def exportar(cam_audio, destino, tipo="melodia", nome="ORFEU"):
    import librosa
    y, sr = librosa.load(cam_audio, sr=22050, mono=True)
    try:
        bpm = float(np.atleast_1d(librosa.beat.beat_track(y=y, sr=sr)[0])[0])
    except Exception:
        bpm = 120.0
    if not (40 <= bpm <= 240):
        bpm = 120.0
    if tipo == "bateria":
        notas = notas_bateria(y, sr)
    else:
        fmin = 35.0 if tipo == "baixo" else 65.0
        fmax = 400.0 if tipo == "baixo" else 1000.0
        notas = notas_melodia(y, sr, fmin, fmax)
    escrever_midi(destino, notas, round(bpm, 2), nome)
    return {"notas": len(notas), "bpm": round(bpm, 1), "segundos": round(len(y) / sr, 1)}
