"""Quem canta em cada trecho: retrato da voz e contagem de vozes na pista de voz.

O retrato vem do codificador de voz Resemblyzer (Resemble AI, licença Apache 2.0), refeito em
numpy puro. Ele diz se dois trechos parecem da mesma pessoa; não diz quem é a pessoa.
Só separa vozes que se revezam. Duas pessoas cantando juntas continuam no mesmo trecho.
"""
import threading
from pathlib import Path
import numpy as np

ARQ = Path(__file__).resolve().parent / "ouvido" / "voz-f16.npz"
TAXA, QUADRO, LARGO = 16000, 160, 160        # janela de 160 quadros de 10 ms
_trava, _rede = threading.Lock(), None


def _mel():
    """Filtros de mel no formato Slaney, o mesmo com que a rede foi treinada."""
    def para(f):
        f = np.asarray(f, float)
        return np.where(f < 1000, f * 3 / 200, 15 + np.log(np.maximum(f, 1e-9) / 1000) * 27 / np.log(6.4))
    def volta(m):
        return np.where(m < 15, m * 200 / 3, 1000 * np.exp((m - 15) * np.log(6.4) / 27))
    b = volta(np.linspace(0, para(TAXA / 2), 42))
    f = np.arange(201) * TAXA / 400
    w = np.maximum(0, np.minimum((f[:, None] - b[:-2]) / (b[1:-1] - b[:-2]), (b[2:] - f[:, None]) / (b[2:] - b[1:-1])))
    return (w * 2 / (b[2:] - b[:-2])).astype(np.float32)


def carregar():
    global _rede
    with _trava:
        if _rede is None:
            z = np.load(ARQ, allow_pickle=False)
            _rede = {k: z[k].astype(np.float32) for k in z.files}
        return _rede


def _lstm(x, wx, wh, b):
    n, h = len(x), wh.shape[1]
    a, c, saida = np.zeros((n, h), np.float32), np.zeros((n, h), np.float32), np.empty((n, x.shape[1], h), np.float32)
    px = x @ wx.T + b
    for t in range(x.shape[1]):
        g = px[:, t] + a @ wh.T
        s = 1 / (1 + np.exp(-np.clip(np.concatenate([g[:, :2 * h], g[:, 3 * h:]], 1), -40, 40)))
        c = s[:, h:2 * h] * c + s[:, :h] * np.tanh(g[:, 2 * h:3 * h])
        a = s[:, 2 * h:] * np.tanh(c)
        saida[:, t] = a
    return saida


def rede(m):
    """Janelas de mel [n, 160, 40] -> retratos [n, 256] de tamanho 1."""
    r, saida = carregar(), []
    for i in range(0, len(m), 64):
        x = m[i:i + 64]
        for c in range(3):
            x = _lstm(x, r["lstm_weight_ih_l%d" % c], r["lstm_weight_hh_l%d" % c], r["lstm_bias_ih_l%d" % c] + r["lstm_bias_hh_l%d" % c])
        v = np.maximum(0, x[:, -1] @ r["linear_weight"].T + r["linear_bias"])
        saida.append(v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9))
    return np.concatenate(saida)


def frases(x, silencio=.35, minimo=.4):
    """Trechos cantados, em quadros de 10 ms, e o volume de cada quadro."""
    n = len(x) // QUADRO
    if n < 40:
        return [], np.zeros(0)
    e = np.sqrt(np.mean(np.square(x[:n * QUADRO].reshape(n, QUADRO)), 1)) + 1e-9
    db = 20 * np.log10(e)
    db = np.convolve(np.pad(db, 2, "edge"), np.ones(5) / 5, "valid")
    ativo = db > max(-52.0, np.percentile(db, 95) - 28)
    saida, i = [], 0
    onde = np.flatnonzero(ativo)
    if not len(onde):
        return [], db
    cortes = np.flatnonzero(np.diff(onde) > silencio * 100)
    for a, b in zip(np.r_[0, cortes + 1], np.r_[cortes, len(onde) - 1]):
        if onde[b] - onde[a] >= minimo * 100:
            saida.append((int(onde[a]), int(onde[b]) + 1))
    return saida, db


def janelas(x):
    """(retratos, [(início, fim) em segundos], número da frase) de um áudio mono a 16 kHz."""
    x = np.asarray(x, np.float32)
    fr, db = frases(x)
    if not fr:
        return np.zeros((0, 256), np.float32), np.zeros((0, 2)), np.zeros(0, int)
    ganho = 10 ** ((-30 - np.percentile(db, 80)) / 20)       # mesmo volume do treino
    y = np.pad(x * ganho, 200, "reflect")
    q = np.lib.stride_tricks.sliding_window_view(y, 400)[::QUADRO]
    w = (.5 - .5 * np.cos(2 * np.pi * np.arange(400) / 400)).astype(np.float32)
    mel, partes, tempo, dono = _mel(), [], [], []
    for k, (a, b) in enumerate(fr):
        m = np.square(np.abs(np.fft.rfft(q[a:b] * w, axis=1))).astype(np.float32) @ mel
        for i in range(0, max(1, b - a - LARGO // 2), LARGO // 2):
            t = m[i:i + LARGO]
            if len(t) < LARGO and i:
                i = b - a - LARGO
                t = m[i:]
            partes.append(np.resize(t, (LARGO, 40)))         # frase curta se repete até encher a janela
            tempo.append(((a + i) / 100, min(b, a + i + LARGO) / 100))
            dono.append(k)
    return rede(np.stack(partes)), np.array(tempo), np.array(dono)


# ---------------------------------------------------------------- uma voz ou mais?
# Pesos ajustados com trechos de canto real (143 músicas, artistas da prova fora do ajuste).
PESOS = (34.325, -7.84, -37.817, 6.752, 7.665)
MINIMO, PARTE = 4.0, .08                      # segundos cantados e fração da voz para ganhar uma faixa


def _centro(r):
    c = r.mean(0)
    return c / (np.linalg.norm(c) + 1e-9)


def _dois(r):
    """Melhor divisão em dois grupos (Ward) e as medidas que dizem se ela é de verdade."""
    from sklearn.cluster import AgglomerativeClustering
    g = AgglomerativeClustering(2).fit_predict(r)
    a, b = _centro(r[g == 0]), _centro(r[g == 1])
    junto = float(np.r_[r[g == 0] @ a, r[g == 1] @ b].mean())
    return g, [float(a @ b), junto, float(np.abs(r @ a - r @ b).mean()), float(min((g == 0).mean(), (g == 1).mean()))]


def chance(m):
    """Chance de os dois grupos serem pessoas diferentes."""
    return float(1 / (1 + np.exp(-(np.dot(PESOS[1:], m) + PESOS[0]))))


# Sozinho, o ORFEU só divide com evidência muito forte. Em músicas reais este retrato confunde o
# mesmo cantor em tons diferentes com duas pessoas: solistas chegaram a 0,60 de semelhança e duplas
# de verdade a 0,89. Por isso o limite fica abaixo de todos eles, e quem ouve diz quantas são.
LIMITE, GRUPO = .55, .10


def _limite(corte):
    """Corte mais alto = mais exigente = os grupos precisam ser menos parecidos. 0,55 -> 0,75; 0,70 -> 0,55; 0,85 -> 0,35."""
    return LIMITE + (.7 - corte) * 4 / 3


def _sozinho(r, tempo, dono, limite, maximo):
    """Maior número de grupos em que todos soam como pessoas diferentes. Devolve (dono de cada janela, quantas, certeza)."""
    from sklearn.cluster import AgglomerativeClustering
    uma = np.zeros(len(r), int), 1, 1.0
    if len(r) < 8:
        return uma
    e = np.stack([_centro(r[[j for j in (i - 1, i, i + 1) if 0 <= j < len(r) and dono[j] == dono[i]]]) for i in range(len(r))])
    minimo = max(MINIMO, PARTE * _segundos(np.ones(len(r), bool), tempo, dono))
    for k in range(min(maximo + 1, len(r) - 1), 1, -1):
        q = AgglomerativeClustering(k).fit_predict(e)
        c = [_centro(e[q == j]) for j in range(k) if (q == j).mean() >= GRUPO]
        if not 2 <= len(c) <= maximo:
            continue
        perto = max(float(c[a] @ c[b]) for a in range(len(c)) for b in range(a))
        if perto > limite:
            continue
        g = _alisar((e @ np.stack(c).T).argmax(1), tempo, dono, len(c))
        if min(_segundos(g == j, tempo, dono) for j in range(len(c))) >= minimo:
            return g, len(c), min(.95, .7 + limite - perto)
    return uma


def _alisar(g, tempo, dono, n):
    """Dentro da mesma frase, uma troca de menos de 2 segundos é dúvida, não outra pessoa."""
    g = g.copy()
    for d in np.unique(dono):
        i = np.flatnonzero(dono == d)
        if tempo[i[-1], 1] - tempo[i[0], 0] <= 3.2:
            g[i] = np.bincount(g[i], minlength=n).argmax()
        else:
            v = np.pad(np.eye(n)[g[i]], ((1, 1), (0, 0)))
            g[i] = (v[:-2] + 1.01 * v[1:-1] + v[2:]).argmax(1)
    return g


def vozes(x, corte=.7, maximo=4, quantas=0):
    """Áudio da pista de voz -> [{certeza, segundos, trechos, retrato}], uma entrada por pessoa, na ordem em que cantam."""
    r, tempo, dono = janelas(x)
    if not len(r):
        return []
    g, n, certeza, fechados = np.zeros(len(r), int), 1, {0: 1.0}, set()
    maximo = quantas or maximo                 # a pessoa disse quantas são: divide até chegar lá
    if not quantas:
        g, n, c = _sozinho(r, tempo, dono, _limite(corte), maximo)
        certeza = dict.fromkeys(range(n), c)
    while quantas and n < maximo:
        opcoes = []
        for k in set(range(n)) - fechados:
            i = np.flatnonzero(g == k)
            if len(i) < 4:
                continue
            q, m = _dois(r[i])
            novo = g.copy()
            novo[i[q == 1]] = n
            novo = _alisar(novo, tempo, dono, n + 1)
            s = min(_segundos(novo == j, tempo, dono) for j in (k, n))
            c = chance(m)
            if s > 1:
                opcoes.append((c, k, novo))
            else:
                fechados.add(k)
        if not opcoes:
            break
        c, k, g = max(opcoes, key=lambda o: o[0])
        certeza[k] = certeza[n] = min(c, certeza[k])
        n += 1
    saida = []
    for k in range(n):
        t = _trechos(g == k, g, tempo, dono)
        if t:
            saida.append({"certeza": round(certeza[k], 2), "segundos": round(sum(b - a for a, b in t), 1), "trechos": t, "retrato": _centro(r[g == k])})
    return sorted(saida, key=lambda v: v["trechos"][0][0])


def _trechos(meu, g, tempo, dono):
    """Junta as janelas de uma voz; onde duas vozes se encontram, o corte fica no meio da sobreposição."""
    t = []
    for i in np.flatnonzero(meu):
        a, b = tempo[i]
        if i and dono[i - 1] == dono[i] and g[i - 1] != g[i]:
            a = (a + tempo[i - 1, 1]) / 2
        if i + 1 < len(g) and dono[i + 1] == dono[i] and g[i + 1] != g[i]:
            b = (b + tempo[i + 1, 0]) / 2
        if t and a <= t[-1][1] + .02:
            t[-1][1] = max(t[-1][1], b)
        else:
            t.append([a, b])
    return [[round(float(max(0, a - .08)), 2), round(float(b + .12), 2)] for a, b in t]


def _segundos(meu, tempo, dono):
    return sum(b - a for a, b in _trechos(meu, np.where(meu, 1, 0), tempo, dono))
