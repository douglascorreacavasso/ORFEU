# -*- coding: utf-8 -*-
"""Estúdio: separa as pistas de uma música, masteriza, mede e exporta.

A mixagem das pistas (volume, panorama, efeitos e automação) continua no motor
arranjo.py, que já existia. Tudo aqui grava arquivos novos; o original fica como está.
"""
import hashlib
import math
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

PISTAS = (("vocals", "Voz principal"), ("guitar", "Guitarra"), ("bass", "Baixo"), ("drums", "Bateria"), ("piano", "Piano"), ("other", "Efeitos"))
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
FORMATOS = {"wav": (16, 24, 32), "flac": (16, 24), "mp3": (128, 192, 256, 320)}
TAXAS = (44100, 48000, 96000)
CATEGORIAS = {"musica": (["musica", "master"], "musica"), "propaganda": (["anuncio", "propaganda", "locucao"], "locucao"), "locucao": (["locucao"], "locucao"), "remix": (["dj", "remix"], "dj"), "beatbox": (["beatbox"], "beatbox"), "asmr": (["asmr"], "asmr")}
PROIBIDO = r'[<>:"/\\|?*\x00-\x1f]'


def _n(v, lo, hi, padrao):
    v = padrao if v is None else v
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError("Ajuste fora do limite.")
    return float(v)


def cadeia_master(etapas):
    """Lista de etapas da tela para o filtro do ffmpeg, na ordem escolhida pela pessoa."""
    if not isinstance(etapas, list) or len(etapas) > 12:
        raise ValueError("Cadeia de masterização inválida.")
    f = []
    for e in etapas:
        if not isinstance(e, dict) or not e.get("ligado", True):
            continue
        t, p = e.get("tipo"), e.get("params") or {}
        if t == "eq":
            for b in (p.get("bandas") or [])[:8]:
                hz, db, q = _n(b.get("hz"), 20, 20000, 1000), _n(b.get("db"), -18, 18, 0), _n(b.get("q"), .1, 10, 1)
                nome = {"sino": "equalizer", "grave": "lowshelf", "agudo": "highshelf"}.get(b.get("tipo", "sino"))
                if not nome:
                    raise ValueError("Tipo de banda inválido.")
                if db:
                    f.append(f"{nome}=f={hz:.2f}:t=q:w={q:.3f}:g={db:.2f}")
        elif t == "compressor":
            f.append("acompressor=threshold={:.2f}dB:ratio={:.2f}:attack={:.2f}:release={:.1f}:knee={:.2f}:makeup={:.2f}dB:link=maximum:detection={}".format(
                _n(p.get("limiar"), -60, 0, -18), _n(p.get("razao"), 1, 20, 2.5), _n(p.get("ataque"), .1, 500, 10),
                _n(p.get("soltura"), 10, 2000, 120), _n(p.get("joelho"), 1, 8, 2.8), _n(p.get("ganho"), 0, 24, 0), "peak" if p.get("modo") == "pico" else "rms"))
        elif t == "dinamico":
            f.append("adynamicequalizer=threshold={:.4f}:dfrequency={hz:.1f}:tfrequency={hz:.1f}:dqfactor=1:tqfactor=1:ratio={:.2f}:mode=cutabove:range={:.1f}".format(
                _n(p.get("limiar"), 0, 100, 8), _n(p.get("razao"), 1, 20, 3), _n(p.get("faixa"), 1, 24, 6), hz=_n(p.get("hz"), 20, 18000, 3000)))
        elif t == "saturacao":
            q = _n(p.get("quanto"), 0, 100, 15) / 100
            if q:
                f.append(f"aresample=192000,asoftclip=type=tanh:threshold={1 - .55 * q:.3f},aresample=48000")
        elif t == "excitador":
            q = _n(p.get("quanto"), 0, 100, 20) / 100
            if q:
                f.append("aexciter=amount={:.3f}:freq={:.0f}:drive={:.2f}".format(q * 3, _n(p.get("hz"), 2000, 12000, 7500), 2 + 4 * q))
        elif t == "largura":
            l = 1 + _n(p.get("largura"), -100, 100, 0) / 100
            f.append("stereotools=mlev={:.4f}:slev={:.4f}".format(10 ** (_n(p.get("centro"), -12, 12, 0) / 20), l))
            mono = _n(p.get("mono"), 0, 300, 0)
            if mono:        # graves em mono, sem mexer no resto
                f.append(f"acrossover=split={max(20, mono):.0f}:order=4th[a][b];[a]pan=stereo|c0=.5*c0+.5*c1|c1=.5*c0+.5*c1[g];[g][b]amix=inputs=2:normalize=0")
        elif t == "limitador":
            teto = _n(p.get("teto"), -12, 0, -1)
            f.append(("volume={:.2f}dB,alimiter=limit={:.5f}:attack={:.2f}:release={:.1f}:level=false:latency=true" if p.get("modo") == "comum" else
                      "volume={:.2f}dB,aresample=192000,alimiter=limit={:.5f}:attack={:.2f}:release={:.1f}:level=false:latency=true,aresample=48000").format(
                _n(p.get("ganho"), 0, 24, 0), 10 ** ((teto - .1) / 20), _n(p.get("antecipa"), .1, 80, 1), _n(p.get("soltura"), 1, 8000, 100)))
        else:
            raise ValueError("Etapa de masterização desconhecida.")
    return ",".join(f) or "anull"


def ler(ff, p, taxa=48000, inicio=0, dura=None):
    import numpy as np
    r = subprocess.run([ff, "-nostdin", "-v", "error", "-ss", f"{inicio:.3f}", *(["-t", f"{dura:.3f}"] if dura else []), "-i", str(p), "-map", "0:a:0", "-vn",
                        "-ac", "2", "-ar", str(taxa), "-f", "f32le", "-"], capture_output=True, timeout=300, creationflags=SEM_JANELA)
    x = np.frombuffer(r.stdout[:len(r.stdout) // 8 * 8], dtype="<f4").reshape(-1, 2)
    if not len(x):
        raise ValueError("Não encontrei som neste arquivo.")
    return x


def medir(ff, p, inicio=0, dura=None, n=8192, janela="hann", leitura="media"):
    """Volume (LUFS), pico real, níveis, correlação, espectro e pontos da fase, tudo do próprio áudio."""
    import numpy as np
    r = subprocess.run([ff, "-nostdin", "-hide_banner", "-ss", f"{inicio:.3f}", *(["-t", f"{dura:.3f}"] if dura else []), "-i", str(p), "-map", "0:a:0", "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace", timeout=600, creationflags=SEM_JANELA)
    fim = r.stderr.rsplit("Summary:", 1)

    def ultimo(rx, t):
        m = re.findall(rx, t)
        v = float(m[-1]) if m and m[-1] not in ("-inf", "inf", "nan") else None
        return v if v is not None and v > -69.9 else None
    curtos = [float(x) for x in re.findall(r"\bS:\s*(-?[\d.]+)", fim[0])]
    x = ler(ff, p, 48000, inicio, min(dura or 180, 180))
    if n not in (2048, 4096, 8192, 16384) or janela not in ("hann", "hamming", "blackman") or leitura not in ("media", "pico"):
        raise ValueError("Opção do analisador inválida.")
    if len(x) < n:
        x = np.pad(x, ((0, n - len(x)), (0, 0)))
    passos = np.linspace(0, len(x) - n, min(120, max(1, len(x) // n))).astype(int)
    jan = {"hann": np.hanning, "hamming": np.hamming, "blackman": np.blackman}[janela](n)[:, None]
    esp = np.sqrt((np.max if leitura == "pico" else np.mean)([np.abs(np.fft.rfft(x[i:i + n] * jan, axis=0)) ** 2 for i in passos], axis=0)) / (jan.sum() / 2)
    f = np.fft.rfftfreq(n, 1 / 48000)
    bordas = np.geomspace(20, 20000, 129)
    faixas = [[round(float(20 * np.log10(max(1e-6, esp[(f >= a) & (f < max(b, a + 49000 / n)), c].max(initial=0)))), 1) for a, b in zip(bordas[:-1], bordas[1:])] for c in (0, 1)]
    e = np.sqrt(np.mean(x.astype("f8") ** 2, axis=0))
    div = float(np.sqrt((x[:, 0].astype("f8") ** 2).sum() * (x[:, 1].astype("f8") ** 2).sum()))
    pontos = x[np.linspace(0, len(x) - 1, 700).astype(int)]
    escala = max(1e-6, float(np.abs(x).max()))
    return {"lufs": ultimo(r"\bI:\s*(-?[\d.]+|-inf|nan)\s*LUFS", fim[-1]), "curto": max(curtos) if curtos and max(curtos) > -69.9 else None,
            "pico": ultimo(r"Peak:\s*(-?[\d.]+|-inf)\s*dBFS", fim[-1]), "lra": ultimo(r"LRA:\s*([\d.]+)\s*LU", fim[-1]),
            "niveis": [round(float(20 * math.log10(max(1e-5, v))), 1) for v in e], "correlacao": round(float((x[:, 0].astype("f8") * x[:, 1]).sum()) / div, 3) if div else 0.0,
            "espectro": faixas, "fase": [[round(float(a) / escala, 3), round(float(b) / escala, 3)] for a, b in pontos], "duracao": len(x) / 48000 if not dura else dura}


class Estudio:
    def __init__(self, bib, ffmpeg):
        self.bib, self.ffmpeg = bib, ffmpeg
        self.previas = bib.gerados / "previas_r53"
        self.trava, self.mesa = threading.Lock(), threading.Lock()

    # ------------------------------------------------------------ pistas
    def _chave(self, p):
        st = p.stat()
        return hashlib.sha256(f"{p.name}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:20]

    def _prontas(self, k):
        import soundfile as sf
        r = []
        for tipo, nome in PISTAS:
            p = self.bib.gerados / f"pista_{k}_{tipo}.wav"
            if not p.is_file():
                return None
            st, i = p.stat(), sf.info(str(p))
            # o pico diz se a pista tem som: o separador sempre devolve as seis, mesmo as vazias
            pico = max((float(abs(b).max()) for b in sf.blocks(str(p), 1 << 20, dtype="float32")), default=0)
            r.append({"tipo": tipo, "nome": nome, "url": "/gerados/" + p.name, "duracao_ms": i.frames * 1000 // i.samplerate,
                      "identidade": f"{st.st_size}:{st.st_mtime_ns}", "vazia": pico < .01})
        return r

    def separar(self, d):
        p = self.bib.arquivo(d.get("url"))
        k = self._chave(p)
        pronto = self._prontas(k)
        if pronto:
            return {"pistas": pronto}
        pipe = self.bib.app.extensions.get("r15_pipeline")
        if pipe is None or pipe.adapter is None:
            raise ValueError("O separador de pistas não está disponível neste computador.")
        import fila

        def tarefa(ctx):
            with self.trava, tempfile.TemporaryDirectory(dir=self.bib.dados, prefix=".pistas-") as t:
                if not self._prontas(k):
                    s = self.bib._separar_pistas(p, t, [x for x, _ in PISTAS], lambda n, m: (ctx.checar_cancelamento(), ctx.progresso(5 + 90 * n // m, f"Separando as pistas, parte {n + 1} de {m}")))
                    for tipo, arq in s.items():
                        os.replace(arq, self.bib.gerados / f"pista_{k}_{tipo}.wav")
                return {"pistas": self._prontas(k)}
        return {"job": fila.enfileirar("Separar pistas", tarefa)}

    def importar(self, origem):
        """Som trazido para dentro do estúdio: é material da mesa, não música da biblioteca."""
        import formatos_r53 as FMT
        p = self.bib.gerados / f"pista_{secrets.token_hex(10)}_fonte.wav"
        FMT.converter(self.ffmpeg(), origem, p, taxa=48000, limite_s=600)
        return {"url": "/gerados/" + p.name}

    def importar_video(self, origem):
        """Fundo do karaokê: vídeo mudo, em formato que a janela do programa e o motor leem."""
        p = self.bib.gerados / f"pista_{secrets.token_hex(10)}_fundo.mp4"
        tmp = p.with_suffix(".parcial.mp4")
        for codec in (["-c", "copy"], ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]):
            r = subprocess.run([self.ffmpeg(), "-nostdin", "-v", "error", "-y", "-i", str(origem), "-map", "0:v:0", "-an", *codec, "-movflags", "+faststart", "-t", "900", str(tmp)], capture_output=True, text=True, errors="replace", timeout=1800, creationflags=SEM_JANELA)
            if not r.returncode and (codec[0] != "-c" or self._h264(tmp)):
                os.replace(tmp, p)
                return {"url": "/gerados/" + p.name}
        tmp.unlink(missing_ok=True)
        raise ValueError("Não encontrei imagem de vídeo neste arquivo.")

    def _h264(self, p):
        r = subprocess.run([self.ffmpeg(), "-hide_banner", "-i", str(p)], capture_output=True, text=True, errors="replace", timeout=60, creationflags=SEM_JANELA)
        return "Video: h264" in r.stderr and "yuv420p" in r.stderr

    # ----------------------------------------------------- masterização
    def _nova(self, previa, ext=".wav"):
        pasta = self.previas if previa else self.bib.gerados
        pasta.mkdir(parents=True, exist_ok=True)
        if previa:
            self._arrumar()
        return pasta / ("master_" + secrets.token_hex(8) + ext)

    def _arrumar(self):
        """Guarda só as últimas prévias de cada tipo; a que está tocando no Windows fica para a próxima."""
        for tipo in ("master_*.wav", "previa_*.wav"):
            for q in sorted(self.previas.glob(tipo), key=lambda q: q.stat().st_mtime)[:-8]:
                try:
                    q.unlink()
                except OSError:
                    pass

    def mixar(self, d):
        """Junta as pistas pelo motor do arranjo. A mesma mesa não é refeita."""
        import arranjo as ARR
        p = ARR.validar(self.bib.gerados, d.get("projeto"))
        k = hashlib.sha256(repr(sorted((c, v) for c, v in p.items() if c != "titulo")).encode()).hexdigest()[:16]
        q = self.previas / f"previa_{k}.wav"
        self.previas.mkdir(parents=True, exist_ok=True)
        with self.mesa:
            if not q.is_file():
                tmp = self.previas / f".{k}.wav"
                try:
                    ARR.renderizar(self.ffmpeg(), self.bib.gerados, p, tmp)
                    os.replace(tmp, q)
                finally:
                    tmp.unlink(missing_ok=True)
                self._arrumar()
            else:
                os.utime(q)
        return {"url": self._url(q)}

    def _url(self, p):
        return "/gerados/" + p.relative_to(self.bib.gerados).as_posix()

    def fonte(self, url):
        return self.bib.arquivo(url)

    def master(self, d):
        ff, p, af = self.ffmpeg(), self.fonte(d.get("url")), cadeia_master(d.get("etapas"))
        previa, inteira = bool(d.get("previa")), bool(d.get("inteira"))
        ini = _n(d.get("inicio"), 0, 7200, 0) if previa and not inteira else 0
        q = self._nova(previa)
        corte = ["-ss", f"{ini:.3f}", "-t", "30"] if previa and not inteira else []
        r = subprocess.run([ff, "-nostdin", "-v", "error", "-y", *corte, "-i", str(p), "-filter_complex", "[0:a:0]aformat=channel_layouts=stereo,aresample=48000," + af + "[s]", "-map", "[s]", "-ar", "48000", "-c:a", "pcm_s24le", str(q)],
                           capture_output=True, text=True, errors="replace", timeout=900, creationflags=SEM_JANELA)
        if r.returncode or not q.is_file():
            q.unlink(missing_ok=True)
            raise ValueError("A masterização falhou: " + r.stderr[-160:])
        if not previa:
            import biblioteca as BIB
            BIB.add_som(str(d.get("nome") or "Masterizada")[:120], self._url(q), tags=["musica", "master"], tipo="musica", source_metadata={"letra": str(d.get("letra") or "")[:20000]})
        return {"url": self._url(q), "inicio": ini, "medidas": medir(ff, q)}

    def medidas(self, d):
        ini, dura = _n(d.get("inicio"), 0, 7200, 0), d.get("dura")
        return medir(self.ffmpeg(), self.fonte(d.get("url")), ini, _n(dura, 1, 7200, 30) if dura else None, d.get("n", 8192), d.get("janela", "hann"), d.get("leitura", "media"))

    # ---------------------------------------------------------- exportar
    def pasta_padrao(self):
        c = getattr(self.bib, "config", None)
        return str(c.pasta("exportacoes") if c else self.pasta_de_fabrica())

    def pasta_de_fabrica(self):
        m = Path.home() / "Music"
        return str((m if m.is_dir() else self.bib.dados) / "ORFEU")

    def nome_seguro(self, v):
        return re.sub(PROIBIDO, " ", str(v or "Música")).strip(" .")[:100] or "Música"

    def preparar_pasta(self, v):
        pasta = Path(str(v or self.pasta_padrao()).strip())
        if not pasta.is_absolute():
            raise ValueError("Escreva o caminho completo da pasta, por exemplo C:\\Músicas.")
        try:
            pasta.mkdir(parents=True, exist_ok=True)
        except OSError:
            raise ValueError("Não consegui criar esta pasta. Escolha outra.") from None
        return pasta

    def livre(self, pasta, base, ext):
        dst, i = pasta / f"{base}.{ext}", 1
        while dst.exists():
            i += 1
            dst = pasta / f"{base} ({i}).{ext}"
        return dst

    def escolher_pasta(self):
        """Janela de pastas do próprio Windows. Sem a janela do programa, a pessoa escreve o caminho."""
        try:
            import webview
            w = webview.windows[0]
        except (ImportError, IndexError):
            raise ValueError("Escreva o caminho da pasta no campo.") from None
        v = w.create_file_dialog(webview.FileDialog.FOLDER, directory=str(Path.home()))
        return {"pasta": str(v[0] if isinstance(v, (list, tuple)) else v) if v else ""}

    def exportar(self, d):
        """Grava os arquivos na pasta escolhida. Nome repetido ganha número; nada é sobrescrito."""
        ff = self.ffmpeg()
        nome = self.nome_seguro(d.get("nome"))
        itens, formatos = d.get("itens"), d.get("formatos")
        if not isinstance(itens, list) or not 1 <= len(itens) <= 20 or not isinstance(formatos, list) or not 1 <= len(formatos) <= 6:
            raise ValueError("Escolha o conteúdo e pelo menos um formato.")
        plano = []
        for it in itens:
            src = self.fonte(it.get("url"))
            for f in formatos:
                t, q, taxa = f.get("tipo"), f.get("qualidade"), f.get("taxa", 48000)
                if t not in FORMATOS or q not in FORMATOS[t] or taxa not in TAXAS or (t == "mp3" and taxa > 48000):
                    raise ValueError("Formato de exportação inválido.")
                plano.append((src, re.sub(PROIBIDO, " ", str(it.get("nome") or ""))[:60].strip(), t, q, taxa))
        capa = self._capa(d.get("capa"))
        tags = {k: str((d.get("tags") or {}).get(v) or "")[:200] for k, v in (("title", "titulo"), ("artist", "artista"), ("album", "album"), ("genre", "genero"), ("date", "ano"))}
        pasta = self.preparar_pasta(d.get("pasta"))
        guardar = self.fonte(d["biblioteca"]) if d.get("biblioteca") else None
        import fila

        def tarefa(ctx):
            feitos = []
            for n, (src, parte, t, q, taxa) in enumerate(plano):
                ctx.checar_cancelamento()
                ctx.progresso(100 * n // len(plano), f"Gravando {n + 1} de {len(plano)}")
                dst = self.livre(pasta, nome + (" - " + parte if parte else ""), t)
                codec = (["-c:a", {16: "pcm_s16le", 24: "pcm_s24le", 32: "pcm_f32le"}[q]] if t == "wav" else
                         ["-c:a", "flac", "-sample_fmt", "s16" if q == 16 else "s32", *(["-bits_per_raw_sample", "24"] if q == 24 else [])] if t == "flac" else ["-c:a", "libmp3lame", "-b:a", f"{q}k"])
                com_capa = capa and t in ("mp3", "flac")
                tmp = pasta / (".orfeu-" + secrets.token_hex(6) + "." + t)
                cmd = [ff, "-nostdin", "-v", "error", "-y", "-i", str(src), *(["-i", str(capa)] if com_capa else []), "-map", "0:a:0",
                       *(["-map", "1:v:0", "-c:v", "mjpeg", "-vf", "scale='min(1400,iw)':-2", "-disposition:v:0", "attached_pic"] if com_capa else ["-vn"]),
                       "-ar", str(taxa), *codec, "-map_metadata", "-1", *sum((["-metadata", f"{k}={v}"] for k, v in tags.items() if v), []), *(["-id3v2_version", "3"] if t == "mp3" else []), str(tmp)]
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=900, creationflags=SEM_JANELA)
                    if r.returncode:
                        raise RuntimeError("Não consegui gravar " + dst.name + ": " + r.stderr[-160:])
                    os.replace(tmp, dst)
                finally:
                    tmp.unlink(missing_ok=True)
                feitos.append({"arquivo": dst.name, "bytes": dst.stat().st_size})
            if guardar:
                import biblioteca as BIB
                q = self._nova(False)
                shutil.copyfile(guardar, q)
                tags_bib, tipo_bib = CATEGORIAS.get(d.get("categoria"), CATEGORIAS["musica"])
                BIB.add_som(nome, self._url(q), tags=tags_bib, tipo=tipo_bib, source_metadata={"letra": str(d.get("letra") or "")[:20000]})
            if d.get("abrir") and hasattr(os, "startfile"):
                os.startfile(str(pasta))        # abre a pasta no Explorador, só quando a pessoa marcou a opção
            return {"pasta": str(pasta), "arquivos": feitos}
        return {"job": fila.enfileirar("Exportar " + nome, tarefa)}

    def _capa(self, url):
        m = re.fullmatch(r"/gerados/([\w.-]+\.(?:png|jpe?g|webp))", str(url or ""), re.I)
        p = self.bib.gerados / m[1] if m else None
        return p if p and p.is_file() and not p.is_symlink() else None


def register(rota, corpo, bib, ffmpeg):
    e = Estudio(bib, ffmpeg)
    post = ("POST",)
    rota("estudio/separar", lambda: e.separar(corpo()), post)
    rota("estudio/master", lambda: e.master(corpo()), post)
    rota("estudio/mixar", lambda: e.mixar(corpo()), post)
    rota("estudio/medidas", lambda: e.medidas(corpo()), post)
    rota("estudio/pasta", lambda: {"pasta": e.pasta_padrao()})
    rota("estudio/exportar", lambda: e.exportar(corpo()), post)
    rota("estudio/escolher-pasta", e.escolher_pasta, post)
    import karaoke_r53
    k = karaoke_r53.Karaoke(e)
    rota("estudio/transpor", lambda: k.transpor(corpo()), post)
    rota("estudio/video", lambda: k.video(corpo()), post)
    return e
