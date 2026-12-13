# -*- coding: utf-8 -*-
"""
pilar4_ouvir.py - 4º PILAR do ORFEU: ouvir som -> sílaba -> palavra SEM passar por texto (passos 1 a 3 do plano de 01/12/2026,
E:\\ORFEU_TRABALHO\\PILAR4_LEITURA_SOM_SILABA_PALAVRA.md).

Tudo com conta própria (nenhum modelo de fora vira peça):
  1) NÚCLEOS DE SÍLABA: picos de energia da voz separada (300-3000 Hz) que têm tom (vogal cantada);
  2) UNIDADES DE SOM do próprio ORFEU: quadros de 25 ms (MFCC + variação) agrupados em K grupos por k-means escrito aqui
     (como o 1º passo do HuBERT, mas feito pelo grafo do ORFEU); cada grupo vira um nó "som_unidade_k" no grafo, com as
     ligações de qual unidade vem depois de qual;
  3) FRONTEIRAS SEM TREINO (ideia do ZeroSyl): onde o som muda de repente (salto dos números de cada quadro).
RÉGUA (só para medir, nunca peça): o tempo de cada palavra lido pelo faster-whisper, guardado como alvo de modelo externo.
Medidas (só fica o que sobe; cada uma comparada com o ACASO):
  - núcleos: quantas palavras têm núcleo dentro (cobertura) e quantos núcleos caem dentro de palavra (precisão);
  - sílabas por segundo do ORFEU x contadas na letra;
  - unidades: a MESMA palavra cantada de novo (refrão) dá sequência de unidades mais parecida que duas palavras diferentes?
  - fronteiras: quantas começam perto (80 ms) do começo de uma palavra, contra fronteiras sorteadas.
Uso: python pilar4_ouvir.py [quantas=60]   (pelo executor; trava de processo pesado; retoma do cache)
"""
import glob
import json
import os
import re
import sys
import time
import unicodedata

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\TESTES_QUALIDADE")
GAL = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\GALERIA_EXERCICIOS"
SAIDA = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\PILAR4"
CACHE = os.path.join(SAIDA, "cache")
SR = 16000
HOP = 160          # 10 ms
JAN = 400          # 25 ms
K = 64


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------ dados: voz separada + palavras no tempo (régua)
def preparar(item_json):
    it = json.load(open(item_json, encoding="utf-8"))
    pasta = os.path.dirname(item_json)
    c = os.path.join(CACHE, f"{it['n']:03d}.npz")
    if os.path.exists(c):
        z = np.load(c, allow_pickle=True)
        return z["voz"], json.loads(str(z["palavras"])), it
    import librosa
    import analise_musica as AN
    faixas, sr = AN._separar(os.path.join(pasta, it["original"]))
    voz = librosa.resample(faixas["vocals"], orig_sr=sr, target_sr=SR).astype(np.float32)
    pal, _ = AN._palavras(faixas["vocals"], sr, it.get("idioma") or None)
    pal = [p[:3] for p in pal]
    os.makedirs(CACHE, exist_ok=True)
    np.savez_compressed(c, voz=voz, palavras=json.dumps(pal, ensure_ascii=False))
    return voz, pal, it


# ------------------------------------------------------------------ 1) núcleos de sílaba
def nucleos(voz):
    import librosa
    from scipy.signal import butter, sosfiltfilt, find_peaks
    sos = butter(4, [300, 3000], btype="band", fs=SR, output="sos")
    y = sosfiltfilt(sos, voz)
    env = librosa.feature.rms(y=y, frame_length=JAN, hop_length=HOP)[0]
    env = np.convolve(env, np.hanning(7) / np.hanning(7).sum(), mode="same")          # suaviza ~70 ms
    f0 = librosa.yin(voz, fmin=70, fmax=1000, sr=SR, frame_length=1024, hop_length=HOP)
    n = min(len(env), len(f0))
    env, f0 = env[:n], f0[:n]
    tem_tom = (f0 > 70) & (f0 < 1000)
    lim = 0.12 * np.percentile(env, 99)
    picos, _ = find_peaks(env, distance=int(0.10 * SR / HOP), prominence=0.25 * lim, height=lim)
    picos = [p for p in picos if tem_tom[max(0, p - 2):p + 3].mean() > 0.5]
    return np.array(picos) * HOP / SR


def silabas(palavra):
    t = unicodedata.normalize("NFKD", palavra.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return max(1, len(re.findall(r"[aeiouy]+", t)))


def medir_nucleos(nuc, pal):
    if not pal:
        return None
    dentro = lambda t: any(s - 0.05 <= t <= e + 0.05 for s, e, _ in pal)
    cob = np.mean([any(s - 0.05 <= t <= e + 0.05 for t in nuc) for s, e, _ in pal])
    prec = np.mean([dentro(t) for t in nuc]) if len(nuc) else 0.0
    # acaso: os mesmos núcleos espalhados ao acaso no tempo do trecho
    rng = np.random.default_rng(7)
    dur = max(e for _, e, _ in pal) + 1
    acaso = np.mean([np.mean([dentro(t) for t in rng.uniform(0, dur, len(nuc))]) if len(nuc) else 0 for _ in range(20)])
    t_canto = sum(e - s for s, e, _ in pal)
    return {"palavras": len(pal), "nucleos": len(nuc), "cobertura": round(float(cob), 3), "precisao": round(float(prec), 3),
            "precisao_acaso": round(float(acaso), 3), "silabas_letra": sum(silabas(w) for _, _, w in pal),
            "silabas_por_s_orfeu": round(len(nuc) / max(1e-6, t_canto), 2),
            "silabas_por_s_letra": round(sum(silabas(w) for _, _, w in pal) / max(1e-6, t_canto), 2)}


# ------------------------------------------------------------------ 2) unidades de som (k-means próprio)
def quadros(voz):
    import librosa
    m = librosa.feature.mfcc(y=voz, sr=SR, n_mfcc=13, n_fft=512, win_length=JAN, hop_length=HOP)
    d = librosa.feature.delta(m)
    rms = librosa.feature.rms(y=voz, frame_length=JAN, hop_length=HOP)[0]
    n = min(m.shape[1], len(rms))
    f = np.vstack([m[:, :n], d[:, :n]]).T
    ativo = rms[:n] > 0.1 * np.percentile(rms[:n], 99)
    return f, ativo


def kmeans(X, k, iters=25, seed=3):
    rng = np.random.default_rng(seed)
    C = [X[rng.integers(len(X))]]
    for _ in range(1, k):                                         # k-means++
        d = np.min(((X[:, None, :] - np.array(C)[None]) ** 2).sum(-1), axis=1)
        C.append(X[rng.choice(len(X), p=d / d.sum())])
    C = np.array(C)
    for _ in range(iters):
        lab = np.argmin(((X[:, None, :] - C[None]) ** 2).sum(-1), axis=1)
        for j in range(k):
            if (lab == j).any():
                C[j] = X[lab == j].mean(0)
    return C


def rotular(f, C, mu, sd):
    X = (f - mu) / sd
    return np.argmin(((X[:, None, :] - C[None]) ** 2).sum(-1), axis=1)


def seq_palavra(lab, ativo, s, e):
    a, b = int(s * SR / HOP), int(e * SR / HOP)
    q = [int(x) for x, at in zip(lab[a:b], ativo[a:b]) if at]
    out = []
    for x in q:                                                   # junta repetidas (como o HuBERT faz)
        if not out or out[-1] != x:
            out.append(x)
    return out


def parecido(a, b):
    if not a or not b:
        return 0.0
    n, m = len(a), len(b)
    D = np.zeros((n + 1, m + 1))
    D[:, 0] = np.arange(n + 1)
    D[0, :] = np.arange(m + 1)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i, j] = min(D[i - 1, j] + 1, D[i, j - 1] + 1, D[i - 1, j - 1] + (a[i - 1] != b[j - 1]))
    return 1 - D[n, m] / max(n, m)


def norm(w):
    t = unicodedata.normalize("NFKD", w.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in t if not unicodedata.combining(c)))


# ------------------------------------------------------------------ 3) fronteiras sem treino
def fronteiras(f, ativo):
    from scipy.signal import find_peaks
    d = np.r_[0, np.linalg.norm(np.diff(f[:, :13], axis=0), axis=1)]
    d = np.convolve(d, np.ones(3) / 3, mode="same") * ativo
    pk, _ = find_peaks(d, distance=int(0.12 * SR / HOP), height=np.percentile(d[ativo], 70) if ativo.any() else 0)
    return pk * HOP / SR


def medir_fronteiras(fr, pal, dur):
    inicios = [s for s, _, _ in pal]
    perto = lambda t: any(abs(t - s) <= 0.08 for s in inicios)
    prec = np.mean([perto(t) for t in fr]) if len(fr) else 0.0
    rng = np.random.default_rng(11)
    acaso = np.mean([np.mean([perto(t) for t in rng.uniform(0, dur, len(fr))]) if len(fr) else 0 for _ in range(20)])
    cob = np.mean([any(abs(t - s) <= 0.08 for t in fr) for s in inicios]) if inicios else 0.0
    return round(float(prec), 3), round(float(acaso), 3), round(float(cob), 3)


# ------------------------------------------------------------------ grafo
def gravar_grafo(C, mu, sd, bigramas, palavra_unid, medidas):
    import orfeu_gep as G
    g = G._gep()
    try:
        with g.lote():
            nos = []
            for k in range(len(C)):
                nos.append(g.no(f"som_unidade_{k}", f"unidade de som {k} (grupo de quadros de 25 ms parecidos, achado pelo ORFEU)",
                                tipo="conceito", camada="audio"))
            for (a, b), c in bigramas.items():
                if c >= 3:
                    g.aresta(nos[a], nos[b], "antes_de", round(min(1.0, c / 50.0), 3))
            for w, cont in palavra_unid.items():
                nw = g.no(f"palavra_ouvida_{w}", f"palavra '{w}' (rótulo da régua de fora)", tipo="conceito", camada="audio")
                for u, c in cont.most_common(4):
                    g.aresta(nos[u], nw, "parte_de", round(min(1.0, c / 20.0), 3))
        cam = os.path.join(SAIDA, "unidades.npz")
        np.savez(cam, centros=C, media=mu, desvio=sd)
        G.registrar("ouvir_silabas", "pilar 4: núcleos de sílaba, unidades de som e fronteiras",
                    {k: float(v) for k, v in medidas.items() if isinstance(v, (int, float))}, cam, conceitos=["pilar 4", "ouvir sem texto"])
    finally:
        g.fechar()


def main(quantas=60):
    from collections import Counter
    os.makedirs(SAIDA, exist_ok=True)
    itens = sorted(glob.glob(os.path.join(GAL, "[0-9][0-9][0-9]", "item.json")))[:quantas]
    import exercicios_musica as X
    precisa = [f for f in itens if not os.path.exists(os.path.join(CACHE, os.path.basename(os.path.dirname(f)) + ".npz"))]
    dados = []
    if precisa:
        X.pegar_trava()
    try:
        for f in itens:
            try:
                voz, pal, it = preparar(f)
                if pal:
                    dados.append((voz, pal, it))
                    log("pronto", it["n"], len(pal), "palavras")
            except Exception as e:
                log("falhou", f, repr(e)[:150])
    finally:
        if precisa:
            X.soltar_trava()
    # 1) núcleos (a régua só é confiável onde ela ouviu bastante letra: pelo menos 1 palavra por segundo de trecho;
    #    nas músicas em que o leitor de fora quase não achou palavra, núcleo "fora de palavra" pode ser erro da régua)
    confiaveis = [(v, p, it) for v, p, it in dados if len(p) >= 0.8 * len(v) / SR]
    med_nuc = [m for m in (medir_nucleos(nucleos(v), p) for v, p, _ in confiaveis) if m]
    # 2) unidades: treina em 2/3 das músicas, mede nas outras 1/3 (às cegas)
    feats = [quadros(v) for v, _, _ in dados]
    corte = max(1, int(len(dados) * 2 / 3))
    treino = np.vstack([f[a] for f, a in feats[:corte]])
    mu, sd = treino.mean(0), treino.std(0) + 1e-6
    amostra = treino[np.random.default_rng(5).choice(len(treino), min(40000, len(treino)), replace=False)]
    C = kmeans((amostra - mu) / sd, K)
    iguais, diferentes = [], []
    bigramas, palavra_unid = Counter(), {}
    rng = np.random.default_rng(9)
    for idx, ((v, pal, it), (f, at)) in enumerate(zip(dados, feats)):
        lab = rotular(f, C, mu, sd)
        seqs = [(norm(w), seq_palavra(lab, at, s, e)) for s, e, w in pal]
        for s_ in seqs:
            for a, b in zip(s_[1], s_[1][1:]):
                bigramas[(a, b)] += 1
            if s_[0]:
                palavra_unid.setdefault(s_[0], Counter()).update(s_[1])
        if idx >= corte:                                           # medição às cegas
            por = {}
            for w, s_ in seqs:
                if len(w) >= 3 and s_:
                    por.setdefault(w, []).append(s_)
            for w, lst in por.items():
                for i in range(len(lst) - 1):
                    iguais.append(parecido(lst[i], lst[i + 1]))
                    outro = [s_ for w2, s_ in seqs if w2 != w and s_ and abs(len(s_) - len(lst[i])) <= 3]
                    if outro:
                        diferentes.append(parecido(lst[i], outro[rng.integers(len(outro))]))
    # 3) fronteiras
    fr = [medir_fronteiras(fronteiras(f, at), p, len(v) / SR) for (v, p, _), (f, at) in zip(dados, feats) if len(p) >= 0.8 * len(v) / SR]
    medidas = {
        "musicas": len(dados), "musicas_com_regua_confiavel": len(confiaveis),
        "nucleo_cobertura": round(float(np.mean([m["cobertura"] for m in med_nuc])), 3) if med_nuc else 0,
        "nucleo_precisao": round(float(np.mean([m["precisao"] for m in med_nuc])), 3) if med_nuc else 0,
        "nucleo_precisao_acaso": round(float(np.mean([m["precisao_acaso"] for m in med_nuc])), 3) if med_nuc else 0,
        "silabas_por_s_orfeu": round(float(np.mean([m["silabas_por_s_orfeu"] for m in med_nuc])), 2) if med_nuc else 0,
        "silabas_por_s_letra": round(float(np.mean([m["silabas_por_s_letra"] for m in med_nuc])), 2) if med_nuc else 0,
        "unidades_mesma_palavra": round(float(np.mean(iguais)), 3) if iguais else 0,
        "unidades_palavras_diferentes": round(float(np.mean(diferentes)), 3) if diferentes else 0,
        "pares_mesma_palavra": len(iguais),
        "fronteira_precisao": round(float(np.mean([x[0] for x in fr])), 3) if fr else 0,
        "fronteira_precisao_acaso": round(float(np.mean([x[1] for x in fr])), 3) if fr else 0,
        "fronteira_cobertura": round(float(np.mean([x[2] for x in fr])), 3) if fr else 0,
    }
    json.dump({"medidas": medidas, "por_musica": [dict(m, n=it["n"]) for m, (_, _, it) in zip(med_nuc, confiaveis)],
               "quando": time.strftime("%Y-%m-%d %H:%M")}, open(os.path.join(SAIDA, "resultado.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    gravar_grafo(C, mu, sd, bigramas, palavra_unid, medidas)
    log("medidas:", medidas)
    if len(dados) >= quantas * 0.8:
        open(os.path.join(SAIDA, "FIM.txt"), "w").write(time.strftime("%Y-%m-%d %H:%M"))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
