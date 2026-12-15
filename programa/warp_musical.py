"""Warp não destrutivo por segmentos, via FFmpeg atempo a 48 kHz."""
import subprocess
import numpy as np

SR = 48000
MAX_MARKERS = 32
MAX_MS = 300000
MIN_WARP_MS = 250


def validar_warp(raw, duration):
    if not isinstance(raw, list) or len(raw) > MAX_MARKERS:
        raise ValueError("Warp aceita até 32 marcadores.")
    if not raw:
        return []
    if len(raw) < 2:
        raise ValueError("Warp exige início e fim.")
    pts = []
    for p in raw:
        if not isinstance(p, dict):
            raise ValueError("Marcador inválido.")
        a, b = p.get("fonte_ms"), p.get("destino_ms")
        if type(a) is not int or type(b) is not int or not 0 <= a <= MAX_MS or not 0 <= b <= MAX_MS:
            raise ValueError("Tempo de warp inválido.")
        pts.append({"fonte_ms": a, "destino_ms": b})
    if pts[0] != {"fonte_ms": 0, "destino_ms": 0} or pts[-1]["destino_ms"] != duration:
        raise ValueError("Marcadores devem começar em zero e terminar na duração do clip.")
    for l, r in zip(pts, pts[1:]):
        a = r["fonte_ms"]-l["fonte_ms"]
        b = r["destino_ms"]-l["destino_ms"]
        if a < 20 or b < 20 or not .5 <= a/b <= 2:
            raise ValueError("Intervalos crescentes e velocidade entre 0,5x e 2x.")
        if a != b and min(a, b) < MIN_WARP_MS:
            raise ValueError("Segmentos alterados precisam de pelo menos 250 ms em cada eixo.")
    return pts


def esticar(ff, x, n):
    if len(x) == n:
        return x.copy()
    # Contexto refletido apenas depois do trecho, para absorver a latência de cauda
    # do atempo. A saída é cortada no alvo; nunca completar com silêncio artificial.
    tail = min(len(x)-1, SR//5)
    padded = np.concatenate((x, x[-tail-1:-1][::-1]), axis=0)
    speed = len(x)/n
    cmd = [ff, "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", str(x.shape[1]),
           "-i", "pipe:0", "-af", f"atempo={speed:.12f}", "-f", "f32le", "-c:a", "pcm_f32le", "pipe:1"]
    r = subprocess.run(cmd, input=np.asarray(padded, dtype="<f4").tobytes(), capture_output=True, timeout=180)
    if r.returncode:
        raise RuntimeError("Falha no warp: " + r.stderr.decode(errors="replace")[-400:])
    y = np.frombuffer(r.stdout, dtype="<f4").reshape(-1, x.shape[1])
    if len(y) < n or not np.isfinite(y).all():
        raise RuntimeError("Motor de warp não devolveu amostras suficientes ou válidas.")
    return y[:n].copy()


def aplicar(ff, x, markers, duration):
    pts = validar_warp(markers, duration)
    if not pts:
        if len(x) != duration*48:
            raise ValueError("Duração sem warp incompatível.")
        return x
    if len(x) != pts[-1]["fonte_ms"]*48:
        raise ValueError("Duração da fonte incompatível com warp.")
    out = np.empty((duration*48, x.shape[1]), dtype=np.float32)
    for l, r in zip(pts, pts[1:]):
        a, b = l["fonte_ms"]*48, r["fonte_ms"]*48
        start, end = l["destino_ms"]*48, r["destino_ms"]*48
        y = esticar(ff, x[a:b], end-start)
        if b-a != end-start:
            # Suavizar bordas do segmento alterado sem mexer na duração ou
            # nos segmentos de velocidade 1x. Não é crossfade entre pistas.
            k = min(240, len(y)//2)
            w = np.linspace(0, 1, k, dtype=np.float32)[:, None]
            y[:k] = x[a]*(1-w) + y[:k]*w
            y[-k:] = y[-k:]*(1-w) + x[b-1]*w
        out[start:end] = y
    return out
