# -*- coding: utf-8 -*-
"""
professor_karaoke.py - o KARAOKÊ como PROFESSOR do ouvido do ORFEU (06/12/2026, pedido do doug).

A voz humana original de cada trecho é o professor. Para cada versão (voz clonada, voz de hipnose, outros instrumentos,
traduzida) o ORFEU compara, com conta própria (sem modelo de fora):
  1) PRONÚNCIA palavra por palavra: a mesma palavra (pelo karaokê) cantada na versão e na original; o som de cada uma
     vira uma sequência de quadros (MFCC sem o volume) e as duas são alinhadas por DTW (alinhamento elástico no tempo).
     Distância alta = a versão pronunciou diferente. A palavra fica marcada na galeria.
  2) FALA ROBÓTICA: o que deixa a voz "de robô" medido contra a voz humana do mesmo trecho:
       - tom chapado (pouca variação de altura, em semitons);
       - sílabas iguais demais (pouca variação no espaço entre núcleos de sílaba);
       - volume sem vida (pouca variação de energia entre sílabas).
     Nota de naturalidade = quanto a versão chega perto da variação da voz humana (1,0 = igual à original).
Cada comparação vai para o grafo: as palavras e o que errou viram exemplo para o ouvido aprender fonética.
"""
import re
import unicodedata

import numpy as np

SR = 16000
HOP = 160


def _norm(w):
    t = unicodedata.normalize("NFKD", str(w).lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in t if not unicodedata.combining(c)))


def _mfcc(voz):
    import librosa
    m = librosa.feature.mfcc(y=voz, sr=SR, n_mfcc=13, n_fft=512, win_length=400, hop_length=HOP)
    m = m[1:]                                                       # tira o volume (c0): só a forma do som
    return (m - m.mean(1, keepdims=True)) / (m.std(1, keepdims=True) + 1e-6)


def _dtw(a, b):
    """distância média por passo do melhor alinhamento (a, b: quadros x coef)."""
    n, m = len(a), len(b)
    if not n or not m:
        return None
    C = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(-1))
    D = np.full((n + 1, m + 1), np.inf)
    D[0, 0] = 0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i, j] = C[i - 1, j - 1] + min(D[i - 1, j], D[i, j - 1], D[i - 1, j - 1])
    return float(D[n, m] / (n + m))


def pronuncia(voz_orig, pal_orig, voz_vers, pal_vers, limite=None):
    """Para cada palavra da versão que também está na original (mesma palavra, na ordem): distância de pronúncia.
    Devolve lista [(ini, fim, palavra, distancia, errada)] na ordem da versão + o limite usado."""
    Mo, Mv = _mfcc(voz_orig), _mfcc(voz_vers)
    seg = lambda M, s, e: M[:, int(s * SR / HOP):max(int(s * SR / HOP) + 2, int(e * SR / HOP))].T
    usadas, out = set(), []
    for s, e, w in pal_vers:
        k = _norm(w)
        if len(k) < 2:
            continue
        par = next((i for i, (s2, e2, w2) in enumerate(pal_orig) if i not in usadas and _norm(w2) == k), None)
        if par is None:
            continue
        usadas.add(par)
        d = _dtw(seg(Mv, s, e), seg(Mo, pal_orig[par][0], pal_orig[par][1]))
        if d is not None:
            out.append([s, e, w, round(d, 3)])
    if not out:
        return [], limite
    if limite is None:                                              # limite próprio do trecho: as 15% mais distantes
        limite = float(np.percentile([x[3] for x in out], 85))
    for x in out:
        x.append(bool(x[3] > limite and x[3] > 1.0))
    return out, limite


def variacao(voz):
    """o que a voz humana tem e a robótica não: variação de tom, de ritmo das sílabas e de volume."""
    import librosa
    import pilar4_ouvir as P4
    f0 = librosa.yin(voz, fmin=70, fmax=1000, sr=SR, frame_length=1024, hop_length=HOP)
    rms = librosa.feature.rms(y=voz, frame_length=400, hop_length=HOP)[0]
    n = min(len(f0), len(rms))
    ok = (rms[:n] > 0.1 * np.percentile(rms[:n], 99)) & (f0[:n] > 70) & (f0[:n] < 1000)
    st = 12 * np.log2(f0[:n][ok] / 100.0) if ok.sum() > 10 else np.array([0.0])
    nuc = P4.nucleos(voz)
    iv = np.diff(nuc) if len(nuc) > 2 else np.array([1.0])
    iv = iv[iv < 1.2]                                               # só dentro da frase (sem as pausas longas)
    ener = np.array([rms[min(n - 1, int(t * SR / HOP))] for t in nuc]) if len(nuc) else np.array([1.0])
    q75, q25 = np.percentile(st, [75, 25]) if len(st) > 3 else (0.0, 0.0)
    return {"tom_semitons_dp": round(float((q75 - q25) / 1.35), 2),     # espalhamento robusto: salto de oitava do leitor não infla
            "silabas_cv": round(float(np.std(iv) / (np.mean(iv) + 1e-9)) if len(iv) > 2 else 0.0, 3),
            "volume_cv": round(float(np.std(ener) / (np.mean(ener) + 1e-9)), 3)}


def naturalidade(var_vers, var_orig):
    """1,0 = tanta variação quanto a voz humana original; perto de 0 = chapada (robótica)."""
    partes = []
    for k in ("tom_semitons_dp", "silabas_cv", "volume_cv"):
        o, v = var_orig.get(k) or 0, var_vers.get(k) or 0
        if o > 0:
            partes.append(min(1.0, v / o))
    nota = round(float(np.mean(partes)), 3) if partes else None
    falta = [nome for k, nome in (("tom_semitons_dp", "tom chapado"), ("silabas_cv", "sílabas iguais demais"), ("volume_cv", "volume sem vida"))
             if var_orig.get(k) and (var_vers.get(k) or 0) < 0.6 * var_orig[k]]
    return {"nota": nota, "robotica": bool(nota is not None and nota < 0.6), "o_que_falta": falta}
