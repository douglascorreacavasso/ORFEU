"""Do som para a tabela pequena: cada linha é um pedaço do canto ou da nota, cada coluna uma medida fina."""
import numpy as np

TAXA, PULO = 16000, 160
MEDIDAS = {"altura": "altura da nota", "tremor": "tremor fino da afinação", "vibrato": "tamanho do vibrato", "ritmo_vibrato": "velocidade do vibrato",
           "deslize": "deslize entre notas", "sopro": "ar na voz", "balanco": "tremor do volume", "ataque": "força do ataque",
           "brilho": "brilho", "chiado": "chiado agudo", "queda": "queda dos agudos"}


def quadros(x):
    """Medidas a cada 10 ms: altura em semitons, periodicidade, volume, brilho, chiado e queda."""
    x = np.asarray(x, np.float32)
    n = len(x) // PULO
    if n < 1:
        return np.zeros((0, 6), np.float32)
    q = np.lib.stride_tricks.sliding_window_view(np.pad(x, (512, 1024)), 1024)[::PULO][:n]
    w = np.hanning(1024).astype(np.float32)
    f = np.fft.rfftfreq(2048, 1 / TAXA)
    ac_w = np.fft.irfft(np.abs(np.fft.rfft(w, 2048)) ** 2)[:512]
    a, b = TAXA // 1000, 16000 // 65
    ag, alto, meio = f > 5000, (f > 2000) & (f < 5000), (f > 100) & (f < 1000)
    saida = []
    for i in range(0, n, 2048):
        s = np.abs(np.fft.rfft(q[i:i + 2048] * w, 2048, axis=1)) ** 2
        s[:, f < 60] = 0
        r = np.fft.irfft(s, axis=1)[:, :512]
        r = r / (r[:, :1] + 1e-12) / (ac_w / ac_w[0] + 1e-3)
        z = r[:, a:b]
        topo = z.max(1, keepdims=True)
        k = (z > .9 * topo).argmax(1)                         # primeiro pico alto: evita cair uma oitava
        j = np.arange(len(z))
        while True:
            sobe = (k + 1 < z.shape[1]) & (z[j, np.minimum(k + 1, z.shape[1] - 1)] > z[j, k])
            if not sobe.any():
                break
            k = k + sobe
        t = k + a
        e, c, d = r[j, t - 1], r[j, t], r[j, np.minimum(t + 1, 511)]
        fino = t + np.clip(.5 * (e - d) / (e - 2 * c + d - 1e-9), -.5, .5)
        tot = s.sum(1) + 1e-9
        saida.append(np.stack([12 * np.log2(TAXA / fino / 55), np.clip(c, 0, 1), 10 * np.log10(tot),
                               np.log2((s @ f) / tot + 1), 10 * np.log10((s[:, ag].sum(1) + 1e-9) / tot),
                               10 * np.log10((s[:, alto].sum(1) + 1e-9) / (s[:, meio].sum(1) + 1e-9))], 1))
    return np.concatenate(saida).astype(np.float32)


def _media(v, n):
    return np.convolve(np.pad(v, (n // 2, n - 1 - n // 2), "edge"), np.ones(n) / n, "valid")


def linha(q):
    """Um pedaço de quadros vira uma linha da tabela."""
    v = q[:, 1] > .6
    m = dict.fromkeys(MEDIDAS, np.nan)
    if len(q) < 20:
        return m
    vol = q[:, 2] - _media(q[:, 2], 25)
    m.update(balanco=float(np.std(vol)), ataque=float(np.percentile(np.maximum(0, q[5:, 2] - q[:-5, 2]), 95)), brilho=float(np.median(q[:, 3])),
             chiado=float(np.median(q[:, 4])), queda=float(np.median(q[:, 5])), sopro=float(1 - np.median(q[:, 1])))
    cortes = np.flatnonzero(np.diff(v.astype(int))) + 1
    tr, vi, am, de, al = [], [], [], [], []
    for p in np.split(np.arange(len(q)), cortes):
        if not v[p[0]] or len(p) < 12:
            continue
        h = q[p, 0]
        h = h[1:-1]
        for c in np.split(h, np.flatnonzero(np.abs(np.diff(h)) > 1.5) + 1):       # salto de nota não é tremor
            if len(c) < 10:
                continue
            al.append(c)
            liso = _media(c, 5)
            tr.append((np.std(c - liso), len(c)))
            de.append((np.mean(np.abs(np.diff(_media(c, 9)))) * 100, len(c)))
            if len(c) >= 32:
                o = liso - _media(liso, 25)
                e = np.abs(np.fft.rfft(o * np.hanning(len(o)), 256))
                fx = np.arange(129) / 2.56
                faixa = (fx >= 3.5) & (fx <= 9)
                vi.append((np.std(o), len(c)))
                am.append((fx[faixa][e[faixa].argmax()], len(c)))
    peso = lambda z: float(np.average([a for a, _ in z], weights=[b for _, b in z])) if z else np.nan
    m.update(tremor=peso(tr), deslize=peso(de), vibrato=peso(vi), ritmo_vibrato=peso(am), altura=float(np.median(np.concatenate(al))) if al else np.nan)
    return m


def tabela(x, tempos):
    """Linhas para os trechos [(início, fim) em segundos]."""
    q = quadros(x)
    ls = [linha(q[int(a * 100):int(np.ceil(b * 100))]) for a, b in tempos]
    return {k: np.array([l[k] for l in ls], float) for k in MEDIDAS}
