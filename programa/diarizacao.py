# -*- coding: utf-8 -*-
"""
diarizacao.py - separa QUEM fala/canta em cada trecho (v2, 10/11/2026).

A v1 (dentro do backend) usava MFCC medio de cada trecho entre silencios e um
limiar fixo de distancia (55). Medido: uma unica voz do Piper virava 3 "vozes"
e uma dublagem virava 13. Causas: MFCC sem normalizar (o c0 = volume dominava),
trechos de tamanho muito diferente e limiar fixo.

v2 (sem modelo pesado, sem internet):
  1. acha os trechos com voz (energia) e corta em janelas de ~1,5 s;
  2. cada janela vira um vetor de timbre: MFCC 1..19 (sem o c0/volume) media e
     desvio + deltas + tom fundamental (mediana/desvio) + centroide espectral;
  3. normaliza (z-score) e reduz o efeito de canal (subtrai a media global);
  4. agrupa (aglomerativo, cosseno) testando k = 1..max e so aceita k > 1 se o
     ganho (silhueta) for claro; suaviza os rotulos no tempo;
  5. funde grupos muito pequenos no vizinho mais parecido.
"""
import numpy as np


def _janelas(y, sr, top_db=30, jan=1.5, passo=0.75, minimo=0.4):
    import librosa
    ints = librosa.effects.split(y, top_db=top_db)
    out = []
    J, P, M = int(jan * sr), int(passo * sr), int(minimo * sr)
    for ini, fim in ints:
        if fim - ini < M:
            continue
        if fim - ini <= J:
            out.append((ini, fim))
            continue
        p = ini
        while p + M < fim:
            out.append((p, min(p + J, fim)))
            p += P
    return out


def _vetor(seg, sr):
    import librosa
    mf = librosa.feature.mfcc(y=seg, sr=sr, n_mfcc=20, n_fft=512, hop_length=160)[1:]
    d = librosa.feature.delta(mf, width=3) if mf.shape[1] >= 3 else np.zeros_like(mf)
    try:
        f0 = librosa.yin(seg, fmin=60, fmax=600, sr=sr, frame_length=1024, hop_length=320)
        f0 = f0[(f0 > 60) & (f0 < 600)]
    except Exception:
        f0 = np.array([])
    lf0 = np.log(f0) if f0.size else np.array([np.log(150.0)])
    cen = librosa.feature.spectral_centroid(y=seg, sr=sr, n_fft=512, hop_length=160)
    return np.concatenate([mf.mean(1), mf.std(1), d.std(1),
                           [np.median(lf0) * 4, lf0.std() * 4, np.log(cen.mean() + 1)]])


def _suavizar(lab, raio=1):
    lab = np.asarray(lab).copy()
    n = len(lab)
    for i in range(n):
        viz = lab[max(0, i - raio):min(n, i + raio + 1)]
        vals, cont = np.unique(viz, return_counts=True)
        if cont.max() > (len(viz) // 2):
            lab[i] = vals[cont.argmax()]
    return lab


_ESCALA = None


def _escala():
    """Escala FIXA calibrada em 120 dialogos (dados_aprendizado/diarizacao_escala.npz).
    Normalizar por arquivo (v2.0) inflava a variacao de UMA voz e inventava vozes."""
    global _ESCALA
    if _ESCALA is None:
        import os
        from data_root import data_path
        p = data_path(os.path.dirname(os.path.abspath(__file__)), "dados_aprendizado", "diarizacao_escala.npz")
        try:
            z = np.load(p)
            _ESCALA = {"sd": z["sd"], "thr": float(z["thr"])}
        except Exception:
            _ESCALA = {}
    return _ESCALA


def separar(y, sr, n_vozes=0, max_vozes=5, limiar_silhueta=0.18):
    """Devolve (segmentos[(ini,fim)], rotulos[int], n_grupos, detalhe)."""
    from sklearn.cluster import AgglomerativeClustering
    from sklearn.metrics import silhouette_score
    segs = _janelas(y, sr)
    if len(segs) < 2:
        return segs, np.zeros(len(segs), int), (1 if segs else 0), {"motivo": "poucos trechos"}
    X = np.array([_vetor(y[a:b], sr) for a, b in segs])
    esc = _escala()
    if esc and not n_vozes:
        # caminho calibrado (ward + limiar fixo): 61,7% de acerto do numero de
        # vozes em dialogos novos (v1 antiga: 3,3%), pureza 93,7%
        Z = (X - X.mean(0)) / esc["sd"]
        lab = AgglomerativeClustering(n_clusters=None, distance_threshold=esc["thr"],
                                      linkage="ward").fit_predict(Z)
        X = Z
        det = {"modo": "calibrado", "limiar": esc["thr"]}
        n_vozes = -1  # pula a busca por silhueta abaixo
    else:
        X = (X - X.mean(0)) / (X.std(0) + 1e-6)
    if n_vozes == -1:
        pass
    elif n_vozes and n_vozes >= 2:
        k = min(n_vozes, len(segs))
        lab = AgglomerativeClustering(n_clusters=k, metric="cosine", linkage="average").fit_predict(X)
        det = {"k_pedido": k}
    else:
        melhor, lab, det = (1, np.zeros(len(segs), int), {"silhuetas": {}})
        best_s = limiar_silhueta
        for k in range(2, min(max_vozes, len(segs) - 1) + 1):
            l = AgglomerativeClustering(n_clusters=k, metric="cosine", linkage="average").fit_predict(X)
            if len(set(l)) < 2:
                continue
            s = float(silhouette_score(X, l, metric="cosine"))
            det["silhuetas"][k] = round(s, 3)
            # exige ganho claro para cada voz a mais (evita inventar vozes)
            if s > best_s + (0.03 if melhor > 1 else 0):
                melhor, lab, best_s = k, l, s
    lab = _suavizar(lab)
    # funde grupos com menos de 8% das janelas no vizinho mais parecido
    cent = {g: X[lab == g].mean(0) for g in set(lab)}
    for g in list(cent):
        if (lab == g).mean() < 0.08 and len(cent) > 1:
            outros = [h for h in cent if h != g]
            alvo = min(outros, key=lambda h: 1 - np.dot(cent[g], cent[h]) /
                       (np.linalg.norm(cent[g]) * np.linalg.norm(cent[h]) + 1e-9))
            lab[lab == g] = alvo
            del cent[g]
    # renumera 0..n-1 em ordem de aparicao
    mapa, prox = {}, 0
    for v in lab:
        if v not in mapa:
            mapa[v] = prox
            prox += 1
    lab = np.array([mapa[v] for v in lab])
    return segs, lab, len(mapa), det
