"""Ouvido do ORFEU: reconhece quais instrumentos tocam em um áudio, segundo a segundo.

Três partes, todas locais e só de leitura:
1. YAMNet (Google, licença Apache 2.0), treinado com sons reais do AudioSet, aqui refeito em
   numpy puro para não pedir nenhum motor novo. Entrega um retrato do som a cada 0,96 s.
2. As medidas finas do MCRF (padrões de dados menores), tiradas da mesma onda.
3. A cabeça de instrumentos do ORFEU, treinada com o banco de instrumentos (ouvido/LEIA-ME.md).
"""
import json, threading
from pathlib import Path
import numpy as np

PASTA = Path(__file__).resolve().parent / "ouvido"
TAXA, JANELA = 16000, 0.96
_trava, _rede, _cabeca = threading.Lock(), None, None


def _mel(bandas=64, fft=512, de=125.0, ate=7500.0):
    m = lambda f: 1127.0 * np.log(1.0 + np.asarray(f, float) / 700.0)
    freq = m(np.arange(fft // 2 + 1) * TAXA / fft)
    b = np.linspace(m(de), m(ate), bandas + 2)
    sobe = (freq[:, None] - b[None, :-2]) / (b[1:-1] - b[:-2])
    desce = (b[None, 2:] - freq[:, None]) / (b[2:] - b[1:-1])
    w = np.maximum(0, np.minimum(sobe, desce))
    w[0] = 0
    return w.astype(np.float32)


def retratos(x, passo=0.96):
    """Espectros logarítmicos [n, 96, 64] do áudio mono a 16 kHz."""
    x = np.asarray(x, np.float32)
    minimo = 400 + 95 * 160
    if len(x) < minimo:
        x = np.pad(x, (0, minimo - len(x)))
    n = 1 + (len(x) - 400) // 160
    q = np.lib.stride_tricks.sliding_window_view(x, 400)[::160][:n]
    jan = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(400) / 400)).astype(np.float32)
    mel, partes = _mel(), []
    for a in range(0, n, 4096):
        buf = np.zeros((len(q[a:a + 4096]), 512), np.float32)
        buf[:, 56:456] = q[a:a + 4096] * jan
        partes.append(np.log(np.abs(np.fft.rfft(buf, axis=1)).astype(np.float32) @ mel + 0.001))
    s = np.concatenate(partes)
    p = max(1, round(passo * 100))
    return np.stack([s[a:a + 96] for a in range(0, len(s) - 95, p)])


def _folga(t, passo):
    total = max(0, 3 - (passo if t % passo == 0 else t % passo))
    return total // 2, total - total // 2


def _ampliar(x, passo):
    return np.pad(x, ((0, 0), _folga(x.shape[1], passo), _folga(x.shape[2], passo), (0, 0)))


def carregar():
    global _rede, _cabeca
    with _trava:
        if _rede is None:
            z = np.load(PASTA / "yamnet-f16.npz", allow_pickle=False)
            r = {k: z[k].astype(np.float32) for k in z.files}
            if (PASTA / "cabeca.npz").exists():
                c = np.load(PASTA / "cabeca.npz", allow_pickle=False)
                _cabeca = {k: c[k] for k in c.files}
            _rede = r
    return _rede, _cabeca


def rede(lote, r=None):
    """Lote [n,96,64] -> (retrato de 1024 medidas, notas das 521 classes do AudioSet)."""
    r = r or carregar()[0]
    x = _ampliar(lote[..., None], 2)
    n, a, l, _ = x.shape
    v = np.lib.stride_tricks.sliding_window_view(x[..., 0], (3, 3), axis=(1, 2))[:, ::2, ::2]
    x = np.maximum(v.reshape(n, v.shape[1], v.shape[2], 9) @ r["c1"].reshape(9, -1) + r["b1"], 0)
    for i in range(2, 15):
        k, passo = r["d%d" % i], int(r["s%d" % i])
        y = _ampliar(x, passo)
        a, l = (x.shape[1] + passo - 1) // passo, (x.shape[2] + passo - 1) // passo
        s = 0
        for j in range(3):
            for m in range(3):
                s = s + y[:, j:j + passo * (a - 1) + 1:passo, m:m + passo * (l - 1) + 1:passo] * k[j, m]
        x = np.maximum(np.maximum(s + r["e%d" % i], 0) @ r["p%d" % i] + r["b%d" % i], 0)
    m = x.mean((1, 2))
    return m, m @ r["w"] + r["b"]


def escutar(x, passo=JANELA, avisar=None):
    """Áudio mono 16 kHz -> (retratos com as medidas finas, notas, volume em dB) por janela. Silêncio não gasta conta."""
    s = retratos(x, passo)
    p = round(passo * TAXA)
    vol = np.array([20 * np.log10(np.sqrt(np.mean(np.square(x[i * p:i * p + 15600]))) + 1e-9) if i * p < len(x) else -180 for i in range(len(s))])
    ativo = np.flatnonzero(vol > -55)
    e, c = np.zeros((len(s), 1024), np.float32), np.full((len(s), 521), -12, np.float32)
    for a in range(0, len(ativo), 8):
        k = ativo[a:a + 8]
        e[k], c[k] = rede(s[k])
        if avisar:
            avisar(min(1, (a + 8) / len(ativo)))
    return np.hstack([e, finas(x, len(s))]), c, vol


def classes():
    c = carregar()[1]
    if c is None:
        raise ValueError("O banco de instrumentos não está instalado.")
    return [str(x) for x in c["classes"]]


def finas(x, n):
    """Medidas finas do MCRF (afinação, tremor, ataque, brilho...) em cada janela do ouvido."""
    from mcrf import ondas
    t = ondas.tabela(x, [(i * JANELA, i * JANELA + .98) for i in range(n)])
    v = np.stack([t[k] for k in ondas.MEDIDAS], 1).astype(np.float32)
    return np.hstack([np.nan_to_num(v), np.isnan(v).astype(np.float32)])


def _aperto(retrato, notas, c):
    # retrato = 1024 medidas do YAMNet seguidas das 22 do MCRF
    x = (np.hstack([retrato[:, :1024], notas[:, c["quais"]], retrato[:, 1024:]]) - c["media"].astype(np.float32)) / c["desvio"].astype(np.float32)
    return (x @ c["a"].astype(np.float32)) * c["ea"]


def resumo(retrato, notas):
    """O timbre em 56 números, no tamanho 1, para comparar um som com outro."""
    v = _aperto(retrato, notas, carregar()[1])
    return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)


def instrumentos(retrato, notas):
    """Nota de 0 a 1 de cada família de instrumento, por janela."""
    c = carregar()[1]
    x = np.maximum(_aperto(retrato, notas, c) @ c["b"].astype(np.float32) + c["b1"], 0)
    return 1 / (1 + np.exp(-np.clip(x @ c["w2"] + c["b2"], -30, 30)))
