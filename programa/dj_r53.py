# -*- coding: utf-8 -*-
"""DJ: mede andamento, batidas, tom e partes da música; deixa as fontes no andamento do set; guarda sets e gravações.

A mistura em si é feita na tela, pelo mesmo caminho de som na escuta e no arquivo final (web/telas/dj-som.js).
O original nunca é alterado: toda fonte ajustada é uma cópia.
"""
import hashlib
import json
import math
import os
import re
import secrets
import subprocess
import threading
import time

NOTAS = ("Dó", "Dó#", "Ré", "Ré#", "Mi", "Fá", "Fá#", "Sol", "Sol#", "Lá", "Lá#", "Si")
MAIOR = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
MENOR = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)
TAXA, SALTO, JANELA = 22050, 256, 1024
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PARTES = ("vocals", "guitar", "bass", "drums", "piano", "other")
SONS = ("impacto", "subida", "estalo", "sirene", "palma", "ruido")
MAX_S = 1800
VERSAO = 2          # muda quando a conta muda, para não reaproveitar medida antiga


# ------------------------------------------------------------------ medidas
def _ataques(x):
    """Quanto o som cresce a cada instante, no geral e só nos graves. Em blocos, para não pesar na memória."""
    import numpy as np
    jan = np.hanning(JANELA).astype("f4")
    n = max(1, 1 + (len(x) - JANELA) // SALTO)
    if len(x) < JANELA:
        x = np.pad(x, (0, JANELA - len(x)))
    tudo, grave, forca = np.zeros(n, "f4"), np.zeros(n, "f4"), np.zeros(n, "f4")
    antes = None
    for a in range(0, n, 4096):
        i = np.arange(a, min(n, a + 4096))
        q = np.stack([x[k * SALTO:k * SALTO + JANELA] for k in i]) * jan
        e = np.abs(np.fft.rfft(q, axis=1))
        forca[i] = np.sqrt((q ** 2).mean(1))
        m = np.log1p(20 * e)
        d = np.maximum(0, np.diff(m, axis=0, prepend=m[:1] if antes is None else antes))
        antes = m[-1:]
        tudo[i], grave[i] = d.sum(1), d[:, 1:8].sum(1)
    return tudo, grave, forca


def _andamento(env, fps):
    """Batidas por minuto e instante da primeira batida, medidos na música inteira."""
    import numpy as np
    from scipy.ndimage import uniform_filter1d
    e = np.maximum(0, env - uniform_filter1d(env, max(3, int(fps))))
    if e.max() <= 0 or len(e) < fps * 3:
        return None
    e = e / (np.sqrt((e ** 2).mean()) + 1e-9)
    n = 1 << int(math.ceil(math.log2(2 * len(e))))
    ac = np.fft.irfft(np.abs(np.fft.rfft(e, n)) ** 2, n)[:int(fps * 6)]
    ac = ac / ac[0]
    bpms = np.arange(60, 200, .25)

    def em(lag):
        return np.interp(lag, np.arange(len(ac)), ac)
    # repetição na batida, na metade e no compasso; ouvido humano prefere perto de 120
    nota = sum(p * em(fps * 60 / bpms * k) for k, p in ((1, 1), (2, .6), (4, .6), (.5, .15))) * np.exp(-.5 * (np.log2(bpms / 122) / .75) ** 2)
    b0 = float(bpms[int(np.argmax(nota))])
    t = np.arange(len(e)) / fps
    dura = len(e) / fps

    def coerencia(b):
        f = b / 60
        return sum(p * abs(np.dot(e, np.exp(-2j * np.pi * f * k * t))) for k, p in ((1, 1), (2, .5), (4, .25)))
    # três contra dois engana a repetição: decide pela batida de verdade. Dobro e metade a pessoa troca na tela
    def melhor_perto(b):
        c = np.linspace(b * .985, b * 1.015, 41)
        v = [coerencia(k) for k in c]
        return max(v), float(c[int(np.argmax(v))])
    opcoes = [(melhor_perto(b0 * k), k) for k in (1, 1.5, 2 / 3) if 60 <= b0 * k <= 200]
    b0 = max((v * math.exp(-.5 * (math.log2(b / 122) / .75) ** 2) * (1.12 if k == 1 else 1), b) for (v, b), k in opcoes)[1]
    passo = max(.004, 60 * .2 / dura)
    cand = np.arange(b0 * .97, b0 * 1.03, passo)
    if len(cand) > 700:
        cand = np.linspace(cand[0], cand[-1], 700)
    c = np.array([coerencia(b) for b in cand])
    k = int(np.argmax(c))
    b = float(cand[k])
    if 0 < k < len(c) - 1:
        a1, a2, a3 = c[k - 1:k + 2]
        d = a1 - 2 * a2 + a3
        if d < 0:
            b += float(.5 * (a1 - a3) / d * (cand[1] - cand[0]))
    # música feita em computador costuma ter andamento redondo: só arredonda se a medida não piorar
    for r in (round(b), round(b * 2) / 2, round(b, 1)):
        if abs(r - b) * dura / 60 < .08 and coerencia(r) >= .995 * c[k]:
            b = float(r)
            break
    T = 60 / b
    q = np.bincount(((t % T) / T * 200).astype(int) % 200, weights=e, minlength=200)
    q = np.convolve(np.concatenate((q[-3:], q, q[:3])), np.hanning(7), "valid")
    fase = (int(np.argmax(q)) + .5) / 200 * T
    certeza = float(c[k] / (1.75 * np.abs(e).sum() + 1e-9))
    return b, fase, certeza


def _tom(x):
    import numpy as np
    n = 8192
    jan = np.hanning(n)
    f = np.fft.rfftfreq(n, 1 / TAXA)
    ok = (f > 60) & (f < 2000)
    classe = np.round(12 * np.log2(np.maximum(f[ok], 1) / 440) + 9).astype(int) % 12
    soma = np.zeros(12)
    for i in np.linspace(0, max(0, len(x) - n), min(500, max(1, len(x) // n))).astype(int):
        q = x[i:i + n]
        if len(q) < n:
            q = np.pad(q, (0, n - len(q)))
        v = np.bincount(classe, np.abs(np.fft.rfft(q * jan))[ok] ** 1.0, 12)
        soma += v / (v.max() + 1e-9)
    if soma.max() < 1e-3:
        return None
    notas = [(float(np.corrcoef(np.roll(perfil, k), soma)[0, 1]), k, modo) for modo, perfil in ((1, MAIOR), (0, MENOR)) for k in range(12)]
    r, k, modo = max(notas)
    return {"nome": NOTAS[k] + (" maior" if modo else " menor"), "nota": k, "maior": bool(modo), "camelot": camelot(k, modo), "certeza": round(r, 2)}


def camelot(k, maior):
    """Roda que os DJs usam: números vizinhos combinam."""
    return f"{(8 + 7 * ((k if maior else k + 3) % 12) - 1) % 12 + 1}{'B' if maior else 'A'}"


def _partes(x, forca, fps, bpm, zero, dura):
    """Divide a música onde ela muda, sempre em começo de compasso. Os nomes são um palpite pela energia."""
    import numpy as np
    comp = 4 * 60 / bpm
    n = int((dura - zero) / comp)
    if n < 8:
        return [{"nome": "Intro", "batida": 0}]
    linhas = []
    for i in range(n):
        a = zero + i * comp
        q = x[int(max(0, a) * TAXA):int((a + comp) * TAXA)]
        if len(q) < 2048:
            q = np.pad(q, (0, 2048 - len(q)))
        e = np.abs(np.fft.rfft(q[:len(q) // 2 * 2])) ** 2
        g = np.fft.rfftfreq(len(q) // 2 * 2, 1 / TAXA)
        linhas.append([math.log10(1e-7 + float(e[(g >= lo) & (g < hi)].mean())) for lo, hi in ((30, 120), (120, 300), (300, 800), (800, 2000), (2000, 5000), (5000, 11000))])
    m = np.array(linhas)
    m = np.maximum(m, m.max(0) - 5)
    z = (m - m.mean(0)) / (m.std(0) + .15)
    nov = np.zeros(n)
    for i in range(4, n - 3):
        a, b = z[max(0, i - 4):i], z[i:i + 4]
        nov[i] = np.linalg.norm(a.mean(0) - b.mean(0))
    cortes = [0]
    for i in np.argsort(-nov):
        i = int(i)
        if nov[i] < .8 or len(cortes) > 9:
            break
        if all(abs(i - c) >= 4 for c in cortes) and n - i >= 3:
            cortes.append(i)
    cortes.sort()
    ener = [float(m[a:b].mean()) for a, b in zip(cortes, cortes[1:] + [n])]
    alto, baixo = np.quantile(ener, .72), np.quantile(ener, .2)
    r, ultimo = [], ""
    for k, (c, e) in enumerate(zip(cortes, ener)):
        nome = ("Intro" if k == 0 and len(cortes) > 1 else "Final" if k == len(cortes) - 1 and k and e < alto else "Refrão" if e >= alto else
                "Quebra" if e <= baixo and k > 1 else "Ponte" if ultimo == "Verso" and k > 2 else "Verso")
        r.append({"nome": nome, "batida": c * 4, "energia": round(e, 2)})
        ultimo = nome
    return r


def analisar(x, dura=None):
    """x: som mono a 22050 Hz."""
    import numpy as np
    dura = dura or len(x) / TAXA
    pico = float(np.abs(x).max(initial=0))
    if pico < 1e-4:
        raise ValueError("Este arquivo está em silêncio.")
    x = x / pico
    fps = TAXA / SALTO
    tudo, grave, forca = _ataques(x)
    r = _andamento(tudo, fps)
    bpm, fase, certeza = r or (120.0, 0.0, 0.0)
    T = 60 / bpm
    fase = (fase + JANELA * .71 / TAXA) % T         # o crescimento aparece um pouco antes do centro da janela
    n = max(1, int((dura - fase) / T))
    pos = np.clip(((fase + np.arange(n) * T - JANELA * .71 / TAXA) * fps).round().astype(int), 0, len(grave) - 1)
    peso = np.array([max(grave[max(0, p - 2):p + 3].max(initial=0), 0) for p in pos])
    nivel = np.array([forca[p:p + int(T * fps) + 1].mean() for p in pos])
    muda = np.maximum(0, np.diff(nivel, prepend=nivel[:1]))
    quatro = [peso[k::4].mean() / (peso.mean() + 1e-9) + 2 * muda[k::4].mean() / (muda.mean() + 1e-9) * .25 for k in range(4)] if n >= 8 else [1]
    zero = fase + int(np.argmax(quatro)) * T
    while zero - 4 * T >= -.02:
        zero -= 4 * T
    return {"versao": VERSAO, "duracao": round(dura, 3), "bpm": round(bpm, 3), "zero": round(zero, 4), "certeza": round(min(1, certeza), 2),
            "tom": _tom(x), "partes": _partes(x, forca, fps, bpm, zero, dura)}


# --------------------------------------------------------------- sons prontos
def fazer_som(nome, sr=48000):
    """Sons feitos por conta, sem amostra de ninguém."""
    import numpy as np
    from scipy.signal import butter, sosfilt
    r = np.random.default_rng(sum(map(ord, nome)))
    t = lambda s: np.arange(int(s * sr)) / sr
    filtro = lambda x, tipo, hz: sosfilt(butter(2, hz, tipo, fs=sr, output="sos"), x)
    if nome == "impacto":
        a = t(1.6)
        x = np.sin(2 * np.pi * (38 * a + 9 * (1 - np.exp(-a * 14)))) * np.exp(-a * 3.2) + .5 * filtro(r.standard_normal(len(a)), "low", 2600) * np.exp(-a * 7)
    elif nome == "subida":
        a = t(2.0)
        u = a / a[-1]
        x = sum(filtro(r.standard_normal(len(a)), "band", [f, f * 1.9]) * np.exp(-((u - c) / .22) ** 2) for f, c in ((400, .1), (900, .35), (2000, .6), (4500, .85), (8000, 1))) * u ** 1.6
        x += .25 * np.sin(2 * np.pi * np.cumsum(220 * 2 ** (u * 2)) / sr) * u ** 2
    elif nome == "estalo":
        a = t(.3)
        x = filtro(r.standard_normal(len(a)), "band", [1500, 7000]) * np.exp(-a * 55) + .4 * np.sin(2 * np.pi * 1900 * a) * np.exp(-a * 90)
    elif nome == "sirene":
        a = t(3.0)
        x = np.sin(2 * np.pi * np.cumsum(780 + 330 * np.sin(2 * np.pi * 1.33 * a)) / sr)
        x = np.tanh(1.8 * x) * np.minimum(1, a * 12) * np.minimum(1, (3 - a) * 3)
    elif nome == "palma":
        a = t(.5)
        q = filtro(r.standard_normal(len(a)), "band", [900, 4200])
        x = sum(np.where(a >= d, np.exp(-np.maximum(0, a - d) * v), 0) for d, v in ((0, 180), (.011, 180), (.023, 180), (.034, 16))) * q
    elif nome == "ruido":
        a = t(1.0)
        x = filtro(r.standard_normal(len(a)), "high", 3000) * np.minimum(1, a * 30) * np.exp(-a * 3)
    else:
        raise ValueError("Som desconhecido.")
    x = x / np.abs(x).max() * .8
    m = min(len(x), 480)
    x[-m:] *= np.linspace(1, 0, m)
    return x.astype("f4")


class DJ:
    def __init__(self, bib, ffmpeg):
        self.bib, self.ffmpeg = bib, ffmpeg
        self.pasta = bib.dados / "dj_r53"
        self.trava, self.vez = threading.RLock(), threading.Lock()

    def _gravar(self, p, d):
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix("." + secrets.token_hex(4) + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)

    # ------------------------------------------------------------ medidas
    def analise(self, d):
        import estudio_r53
        p = self.bib.arquivo(d.get("url"))
        q = self.pasta / "medidas" / (self.bib.estudio._chave(p) + ".json")
        try:
            r = json.loads(q.read_text(encoding="utf-8"))
            if r.get("versao") == VERSAO:
                return r
        except (OSError, ValueError):
            pass
        with self.vez:
            x = estudio_r53.ler(self.ffmpeg(), p, TAXA, 0, MAX_S).mean(1)
            r = analisar(x)
        self._gravar(q, r)
        return r

    # -------------------------------------------- fontes no andamento do set
    def _parte(self, p, parte):
        """Arquivo de uma pista separada. "base" é tudo menos a voz."""
        if parte == "mix":
            return p
        k = self.bib.estudio._chave(p)
        prontas = self.bib.estudio._prontas(k)
        if not prontas:
            raise ValueError("Separe as pistas desta música primeiro.")
        if parte in PARTES:
            return self.bib.gerados / f"pista_{k}_{parte}.wav"
        if parte != "base":
            raise ValueError("Pista desconhecida.")
        q = self.bib.gerados / f"pista_{k}_base.wav"
        if not q.is_file():
            ent = sum((["-i", str(self.bib.gerados / f"pista_{k}_{t}.wav")] for t in PARTES if t != "vocals"), [])
            self._ff([*ent, "-filter_complex", "amix=inputs=5:normalize=0,alimiter=limit=0.98:level=false:latency=true"], q)
        return q

    def _ff(self, args, q):
        tmp = q.with_name(q.stem + ".parcial.wav")
        try:
            r = subprocess.run([self.ffmpeg(), "-nostdin", "-v", "error", "-y", *args, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact", str(tmp)],
                               capture_output=True, text=True, errors="replace", timeout=1800, creationflags=SEM_JANELA)
            if r.returncode or not tmp.is_file():
                raise ValueError("Não consegui preparar a música: " + r.stderr[-160:])
            os.replace(tmp, q)
        finally:
            tmp.unlink(missing_ok=True)

    def preparar(self, d):
        """Cópia em WAV de 48 kHz, no andamento e no tom pedidos. A tela lê só o pedaço que vai tocar."""
        p = self.bib.arquivo(d.get("url"))
        vel, tom, manter = float(d.get("velocidade", 1)), float(d.get("tom", 0)), bool(d.get("manter", True))
        if not math.isfinite(vel) or not .4 <= vel <= 2.5 or not math.isfinite(tom) or not -12 <= tom <= 12:
            raise ValueError("Mudança de andamento grande demais.")
        with self.vez:
            src = self._parte(p, d.get("parte", "mix"))
            st = src.stat()
            k = hashlib.sha256(f"dj1|{src.name}|{st.st_size}|{st.st_mtime_ns}|{vel:.6f}|{tom:.2f}|{manter}".encode()).hexdigest()[:20]
            q = self.bib.gerados / f"pista_{k}_dj.wav"
            if not q.is_file():
                f = ["aresample=48000"]
                if not manter and abs(vel - 1) > 1e-6:      # como no prato: mais rápido fica mais agudo
                    f = [f"aresample=48000,asetrate={48000 * vel:.4f},aresample=48000"]
                    vel = 1
                if abs(vel - 1) > 1e-6 or tom:
                    f.append(f"rubberband=pitch={2 ** (tom / 12):.6f}:tempo={vel:.6f}")
                self._ff(["-i", str(src), "-map", "0:a:0", "-t", str(MAX_S), "-af", ",".join(f)], q)
            else:
                os.utime(q)
            return {"url": "/gerados/" + q.name, "duracao": (q.stat().st_size - 44) / 192000}

    def sons(self):
        import soundfile as sf
        r = {}
        for n in SONS:
            q = self.bib.gerados / f"pista_dj_{n}.wav"
            if not q.is_file():
                x = fazer_som(n)
                sf.write(str(q), __import__("numpy").stack([x, x], 1), 48000, subtype="PCM_16")
            r[n] = {"url": "/gerados/" + q.name, "duracao": sf.info(str(q)).duration}
        return r

    # --------------------------------------------------------------- sets
    def _arq(self, i):
        if not re.fullmatch(r"[0-9a-f]{16}", str(i)):
            raise ValueError("Set inválido.")
        return self.pasta / (i + ".json")

    def listar(self):
        r = []
        for p in self.pasta.glob("*.json") if self.pasta.is_dir() else []:
            if re.fullmatch(r"[0-9a-f]{16}", p.stem):
                try:
                    d = json.loads(p.read_text(encoding="utf-8"))
                    r.append({"id": p.stem, "titulo": d["titulo"], "fontes": [f["nome"] for f in d["fontes"]], "versoes": len(d["versoes"]), "quando": p.stat().st_mtime})
                except (OSError, ValueError, KeyError, TypeError):
                    continue
        r.sort(key=lambda x: -x["quando"])
        return {"sets": r, "sons": self.sons()}

    def abrir(self, i):
        p = self._arq(i)
        if not p.is_file():
            raise ValueError("Este set não existe mais.")
        return {"id": i, "set": json.loads(p.read_text(encoding="utf-8"))}

    def salvar(self, d):
        s = d.get("set")
        if not isinstance(s, dict) or not isinstance(s.get("titulo"), str) or not 1 <= len(s["titulo"].strip()) <= 160 or not all(isinstance(s.get(k), list) for k in ("fontes", "versoes", "gravacoes")):
            raise ValueError("Set inválido.")
        if len(s["fontes"]) > 26 or len(s["versoes"]) > 60:
            raise ValueError("O set aceita até 26 músicas e 60 versões.")
        for f in s["fontes"]:
            if not isinstance(f, dict) or not isinstance(f.get("nome"), str) or not isinstance(f.get("url"), str):
                raise ValueError("Música do set inválida.")
        i = d.get("id") or secrets.token_hex(8)
        with self.trava:
            self._gravar(self._arq(i), s)
        return {"id": i}

    def apagar(self, i):
        p = self._arq(i)
        if p.is_file():
            (self.pasta / "apagados").mkdir(exist_ok=True)
            os.replace(p, self.pasta / "apagados" / p.name)
        return {"ok": True}

    # --------------------------------------------------- gravação do ao vivo
    def gravacao(self, origem, nome):
        """O que saiu da mesa. Entra na lista do set e na biblioteca, porque foi feito aqui."""
        import biblioteca as BIB
        import formatos_r53 as FMT
        q = self.bib.gerados / f"set_{secrets.token_hex(8)}.flac"
        FMT.converter(self.ffmpeg(), origem, q, taxa=48000, canais=2)
        import soundfile as sf
        BIB.add_som(str(nome or "Set gravado")[:120], "/gerados/" + q.name, tags=["dj", "set-dj"], tipo="dj")
        return {"url": "/gerados/" + q.name, "duracao": sf.info(str(q)).duration, "quando": time.time()}

    def render(self, origem):
        """Mistura final feita pela tela, pronta para ouvir, exportar ou guardar."""
        import soundfile as sf
        i = sf.info(str(origem))
        if i.format != "WAV" or i.channels != 2 or not .1 <= i.duration <= MAX_S:
            raise ValueError("A mistura não chegou inteira. Tente de novo.")
        q = self.bib.estudio.previas / f"previa_{secrets.token_hex(8)}.wav"
        q.parent.mkdir(parents=True, exist_ok=True)
        self.bib.estudio._arrumar()
        os.replace(origem, q)
        return {"url": self.bib.estudio._url(q), "duracao": i.duration}


def register(rota, corpo, bib, ffmpeg, request, recebido, grande):
    import shutil
    d = DJ(bib, ffmpeg)
    post = ("POST",)
    rota("dj", d.listar)
    rota("dj/analise", lambda: d.analise(corpo()), post)
    rota("dj/preparar", lambda: d.preparar(corpo()), post)
    rota("dj/abrir", lambda: d.abrir(corpo()["id"]), post)
    rota("dj/salvar", lambda: d.salvar(corpo()), post, 8 << 20)
    rota("dj/apagar", lambda: d.apagar(corpo()["id"]), post)

    def chegou(fn):
        f = request.files.get("arquivo")
        if not f:
            raise ValueError("Não chegou nenhum som.")
        p = recebido(f)
        try:
            return fn(p)
        finally:
            shutil.rmtree(p.parent, ignore_errors=True)
    rota("dj/gravacao", lambda: chegou(lambda p: d.gravacao(p, request.form.get("nome"))), post, grande)
    rota("dj/render", lambda: chegou(d.render), post, grande)
    return d
