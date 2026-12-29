# -*- coding: utf-8 -*-
"""Volume em lote e restauração de vinil: uma fila de arquivos de fora, um de cada vez.

Nada daqui entra na mineração nem no aprendizado. O original nunca é alterado: cada
arquivo pronto é uma cópia nova na pasta escolhida.
"""
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path

from estudio_r53 import SEM_JANELA, ler
from qualidade_sonora import EXTENSOES

LIMITE = 5000
TAXA = 48000
SONS = {e.lower() for e in EXTENSOES} | {".caf", ".amr", ".3gp", ".aif", ".aiff", ".wma", ".ape", ".wv", ".mka", ".ac3"}
SAIDA = {".mp3": ["-c:a", "libmp3lame", "-b:a", "320k", "-id3v2_version", "3"], ".flac": ["-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"],
         ".wav": ["-c:a", "pcm_s24le"], ".m4a": ["-c:a", "aac", "-b:a", "256k"]}
ESTILOS = {"auto": ("w", 0), "vinil": ("v", 30), "goma": ("s", 45), "fita": ("w", 0)}
FAIXAS = {"larga": ("−22 a −12", 4, 15), "media": ("−20 a −13", 7, 11), "curta": ("−18 a −14", 11, 9)}
PADRAO = {"restaurar": True, "nivelar": True, "intensidade": .25, "picos": True, "dinamica": True, "estilo": "auto", "modo": "ambos",
          "alvo": -16, "faixa": "media", "teto": -1, "silencios": True, "destino": "", "biblioteca": False}
BAIXA = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)


def ajustes(d):
    """Confere os ajustes da tela; o que não veio fica no padrão."""
    a = {**PADRAO, **{k: v for k, v in (d or {}).items() if k in PADRAO}}
    numero = lambda v, lo, hi: isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi
    if any(not isinstance(a[k], bool) for k in PADRAO if isinstance(PADRAO[k], bool)) or not numero(a["intensidade"], 0, 1) or not numero(a["alvo"], -30, -6) \
            or not numero(a["teto"], -6, 0) or a["estilo"] not in ESTILOS or a["faixa"] not in FAIXAS or a["modo"] not in ("entre", "dentro", "ambos"):
        raise ValueError("Ajuste fora do limite.")
    a["destino"] = str(a["destino"] or "")[:400]
    return a


def refazer_picos(x, topo):
    """Topos achatados viram uma curva que continua a subida e a descida de cada lado.

    Vale também para MP3, em que o topo cortado fica quase reto, com uma ondulação pequena.
    A crista natural de uma onda chega devagar ao topo e não é mexida.
    """
    import numpy as np
    y, feitos = np.array(x, "f4"), 0
    if topo < .02:
        return y, 0
    for c in range(y.shape[1]):
        v, s = np.abs(x[:, c]), np.signbit(x[:, c])
        m = np.zeros(len(v) + 2, "i1")
        m[1:-1] = v > topo * .86
        m[2:-1][(s[1:] != s[:-1])] = 0                 # troca de sinal encerra o topo
        d = np.diff(m)
        for i, j in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
            if j - i < 4 or i < 4 or j > len(v) - 4:
                continue
            q = v[i:j]
            dentro = np.flatnonzero(q > q.max() * .96)       # só o maior pedaço reto e seguido
            partes = np.split(dentro, np.flatnonzero(np.diff(dentro) > 1) + 1)
            maior = max(partes, key=len)
            a, b = i + maior[0], i + maior[-1] + 1
            n = b - a
            if n < 4 or n > 2400:
                continue
            q = v[a:b]
            # inclinação na borda, já descontando que a onda vinha perdendo força
            sobe = min(v[a - 1] - v[a - 2], 3 * (v[a - 1] - v[a - 2]) - 2 * (v[a - 2] - v[a - 3]))
            desce = min(v[b] - v[b + 1], 3 * (v[b] - v[b + 1]) - 2 * (v[b + 1] - v[b + 2]))
            cunho, onda = min(sobe, desce) * n / 2, float(q.max() - q.min())
            if cunho < .05 * topo or cunho < 3 * onda:
                continue
            u = np.arange(1, n + 1) / (n + 1)
            curva = sobe * (n + 1) * u * (1 - u) ** 2 + desce * (n + 1) * u * u * (1 - u)
            alto = float(curva.max())
            if alto > .8 * topo:
                curva *= .8 * topo / alto
            y[a:b, c] = (q + curva) * (-1 if s[a] else 1)
            feitos += 1
    return y, feitos


_atrasos = {}


def atraso_do_ruido(ff):
    """O filtro de ruído entrega o som um pouco depois; mede quanto, para antes e depois ficarem alinhados."""
    if ff not in _atrasos:
        import numpy as np
        x = (np.random.default_rng(7).standard_normal(TAXA) * .2).astype("<f4")
        r = subprocess.run([ff, "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(TAXA), "-ac", "1", "-i", "pipe:0", "-af", "afftdn=nr=3:nf=-60:nt=w:tn=1", "-f", "f32le", "-"],
                           input=x.tobytes(), capture_output=True, timeout=60, creationflags=SEM_JANELA)
        y = np.frombuffer(r.stdout[:len(r.stdout) // 4 * 4], "<f4")
        m = min(len(x), len(y))
        c = np.fft.irfft(np.fft.rfft(y[:m], 2 * m) * np.conj(np.fft.rfft(x[:m], 2 * m)))[:m // 2] if m > 9000 else np.zeros(1)
        _atrasos[ff] = int(np.argmax(np.abs(c)))
    return _atrasos[ff]


def cadeia_restauro(a, ff):
    """Estalos e ruído de fundo. Os picos cortados já chegam refeitos; em ponto flutuante eles podem passar de 1."""
    i, (ruido, corte) = a["intensidade"], ESTILOS[a["estilo"]]
    f = ["aformat=sample_fmts=fltp:channel_layouts=stereo", f"aresample={TAXA}"]
    if i > 0:
        f += [*([f"highpass=f={corte}"] if corte else []), f"adeclick=t={12 - 10 * i:.2f}:b=2", f"afftdn=nr={2 + 20 * i:.1f}:nf={-62 + 22 * i:.1f}:nt={ruido}:tn=1"]
        n = atraso_do_ruido(ff)
        if n:
            f += [f"atrim=start_sample={n}", "asetpts=PTS-STARTPTS", f"apad=pad_len={n}"]
        if not a["dinamica"]:
            f.append("acompressor=threshold=-20dB:ratio=1.8:attack=20:release=250:makeup=1.3")
    return ",".join(f)


def cadeia(a, ff):
    f = [cadeia_restauro(a, ff) if a["restaurar"] else f"aformat=sample_fmts=fltp:channel_layouts=stereo,aresample={TAXA}"]
    if a["nivelar"] and a["modo"] != "entre":
        _, ganho, g = FAIXAS[a["faixa"]]
        f.append(f"dynaudnorm=f=500:g={g * 2 + 1}:p=0.9:m={10 ** (ganho / 20):.3f}" + (":t=0.01" if a["silencios"] else ""))
    return ",".join(f)


class Lote:
    def __init__(self, bib, estudio):
        self.bib, self.e = bib, estudio
        self.pasta = bib.dados / "lote_r53"
        self.trava = threading.RLock()
        self.itens, self.cfg, self.estado, self.rev = [], dict(PADRAO), "parado", 0
        self.gasto, self.desde, self.procs, self.linhas = 0.0, None, set(), []
        self._abrir()

    # ---------------------------------------------------------- guardar
    def _abrir(self):
        try:
            d = json.loads((self.pasta / "fila.json").read_text("utf-8"))
            self.cfg = ajustes(d.get("cfg"))
            self.itens = [x for x in d["itens"] if isinstance(x, dict) and x.get("caminho")][:LIMITE]
            self.gasto = float(d.get("gasto") or 0)
        except (OSError, ValueError, KeyError, TypeError):
            return
        for x in self.itens:
            if x["estado"] == "andando":        # o programa fechou no meio: refaz este do começo
                x.update(estado="fila", p=0)
        self.estado = "pausado" if any(x["estado"] == "fila" for x in self.itens) and self.gasto else "parado"

    def _gravar(self):
        self.rev += 1
        self.pasta.mkdir(parents=True, exist_ok=True)
        t = self.pasta / "fila.parcial"
        t.write_text(json.dumps({"cfg": self.cfg, "itens": self.itens, "gasto": self._tempo()}, ensure_ascii=False), "utf-8")
        os.replace(t, self.pasta / "fila.json")

    def _tempo(self):
        return self.gasto + (time.monotonic() - self.desde if self.desde else 0)

    # ---------------------------------------------------------- entrada
    def adicionar(self, caminhos, url=None, nome=None):
        novos, fora = [], 0
        with self.trava:
            ja = {os.path.normcase(x["caminho"]) for x in self.itens}
            for c in caminhos:
                p = Path(str(c))
                k = os.path.normcase(str(p))
                if k in ja:
                    continue
                if len(self.itens) + len(novos) >= LIMITE or not p.is_absolute() or p.suffix.lower() not in SONS or not p.is_file():
                    fora += 1
                    continue
                ja.add(k)
                novos.append({"id": secrets.token_hex(6), "nome": nome or p.name, "caminho": str(p), "url": url, "estado": "fila", "p": 0, "marcado": True})
            if novos:
                self.itens += novos
                self._gravar()
        return {"novos": len(novos), "fora": fora}

    def _janela(self, tipo, **k):
        try:
            import webview
            w = webview.windows[0]
        except (ImportError, IndexError):
            return None
        v = w.create_file_dialog(getattr(webview.FileDialog, tipo), directory=str(Path.home() / "Music") if (Path.home() / "Music").is_dir() else str(Path.home()), **k)
        return [str(x) for x in v] if isinstance(v, (list, tuple)) else [str(v)] if v else []

    def escolher(self, tipo):
        """Janelas do próprio Windows. Sem elas (navegador), a tela manda os arquivos pelo envio comum."""
        if tipo == "arquivos":
            v = self._janela("OPEN", allow_multiple=True, file_types=("Áudio e vídeo (" + ";".join("*" + e for e in sorted(SONS)) + ")", "Todos (*.*)"))
            return {"semJanela": True} if v is None else self.adicionar(v)
        if tipo == "pasta":
            v = self._janela("FOLDER")
            return {"semJanela": True} if v is None else self.adicionar_pasta(v[0]) if v else {"novos": 0, "fora": 0}
        if tipo == "lista":
            v = self._janela("OPEN", file_types=("Listas (*.txt;*.m3u;*.m3u8;*.csv)", "Todos (*.*)"))
            return {"semJanela": True} if v is None else self.lista(Path(v[0]).read_bytes(), Path(v[0]).parent) if v else {"novos": 0, "fora": 0}
        raise ValueError("Escolha arquivos, pasta ou lista.")

    def adicionar_pasta(self, v):
        raiz = Path(str(v).strip().strip('"'))
        if not raiz.is_absolute() or not raiz.is_dir():
            raise ValueError("Não encontrei esta pasta.")
        achados = []
        for onde, _, nomes in os.walk(raiz):
            achados += [os.path.join(onde, n) for n in nomes if os.path.splitext(n)[1].lower() in SONS]
            if len(achados) >= LIMITE:
                break
        if not achados:
            raise ValueError("Esta pasta não tem músicas.")
        return self.adicionar(sorted(achados, key=str.casefold))

    def lista(self, dados, base=None):
        if len(dados) > 4_000_000:
            raise ValueError("Lista grande demais.")
        try:
            t = dados.decode("utf-8-sig")
        except UnicodeDecodeError:
            t = dados.decode("cp1252", "replace")
        saida = []
        for l in t.splitlines():
            l = l.strip()
            if not l or l.startswith("#"):
                continue
            for c in (l, *re.split(r"[;,\t]", l)):          # caminho puro ou coluna de uma planilha
                c = c.strip().strip('"')
                if os.path.splitext(c)[1].lower() in SONS:
                    p = Path(c)
                    saida.append(str(p if p.is_absolute() or not base else base / p))
                    break
        if not saida:
            raise ValueError("Não achei caminhos de música nesta lista. Use um caminho completo por linha.")
        return self.adicionar(saida)

    def da_biblioteca(self, itens):
        r = {"novos": 0, "fora": 0}
        for x in itens if isinstance(itens, list) else []:
            p = self.bib.arquivo(x.get("url"))
            n = re.sub(r"\s+", " ", str(x.get("nome") or p.stem))[:120]
            q = self.adicionar([p], x["url"], n + p.suffix)
            r = {k: r[k] + q[k] for k in r}
        return r

    def receber(self, p, nome):
        """Arquivo enviado pela tela quando não há janela do Windows."""
        d = self.pasta / "recebidos" / secrets.token_hex(6)
        d.mkdir(parents=True)
        shutil.move(str(p), str(d / p.name))
        return self.adicionar([d / p.name], nome=nome)

    # ---------------------------------------------------------- comandos
    def ver(self, rev=-1):
        with self.trava:
            ats = [x for x in self.itens if x["estado"] == "andando"]
            at = ats[0] if ats else None
            total = [x for x in self.itens if x["marcado"] or x["estado"] in ("pronto", "andando")]
            ok = sum(x["estado"] in ("pronto", "erro") for x in total)
            falta, t = len(total) - ok, self._tempo()
            feito = ok + sum(x["p"] for x in ats) / 100
            d = {"rev": self.rev, "estado": self.estado, "cfg": self.cfg, "total": len(total), "prontos": ok, "erros": sum(x["estado"] == "erro" for x in total),
                 "geral": round(100 * feito / len(total), 1) if total else 0, "gasto": round(t), "resta": round(t / feito * (len(total) - feito)) if falta and feito >= .5 else None,
                 "atual": {"id": at["id"], "p": at["p"], "etapa": at.get("etapa", "")} if at else None, "atuais": [{"id": x["id"], "p": x["p"], "etapa": x.get("etapa", "")} for x in ats], "pasta": self.cfg["destino"] or self.padrao()}
            if rev != self.rev:
                d["itens"] = [{k: x.get(k) for k in ("id", "nome", "url", "estado", "p", "marcado", "erro", "medida")} for x in self.itens]
            return d

    def padrao(self):
        return str(Path(self.e.pasta_padrao()) / "Ajustadas")

    def configurar(self, d):
        with self.trava:
            self.cfg = ajustes({**self.cfg, **(d if isinstance(d, dict) else {})})
            self._gravar()
        return self.ver(self.rev)

    def marcar(self, ids, on):
        with self.trava:
            ids = set(ids) if isinstance(ids, list) else None
            for x in self.itens:
                if ids is None or x["id"] in ids:
                    x["marcado"] = bool(on)
                    if on and x["estado"] == "erro":
                        x.update(estado="fila", p=0, erro=None)
            self._gravar()

    def tirar(self, ids):
        """Tira da fila. O arquivo da pessoa fica onde está."""
        with self.trava:
            fora = [x for x in self.itens if x["id"] in set(ids) and x["estado"] != "andando"]
            self.itens = [x for x in self.itens if x not in fora]
            for x in fora:
                self._soltar(x)
            if not self.itens:
                self.gasto, self.estado = 0.0, "parado" if self.estado != "andando" else self.estado
            self._gravar()

    def _soltar(self, x):
        p = Path(x["caminho"])
        if p.parent.parent == self.pasta / "recebidos":       # só a cópia que o próprio programa recebeu
            shutil.rmtree(p.parent, ignore_errors=True)

    def comecar(self):
        with self.trava:
            if not (self.cfg["restaurar"] or self.cfg["nivelar"]):
                raise ValueError("Ligue a restauração ou o ajuste de volume.")
            if not any(x["estado"] == "fila" and x["marcado"] for x in self.itens):
                raise ValueError("Não há arquivos marcados esperando na fila.")
            self.e.preparar_pasta(self.cfg["destino"] or self.padrao())
            self.estado = "andando"
            self.desde = self.desde or time.monotonic()
            self._linhas()
            self._gravar()

    def _ajuste(self, k, padrao):
        c = getattr(self.bib, "config", None)
        return c.d["processo"][k] if c else padrao

    def _linhas(self):
        """Abre quantas músicas ao mesmo tempo as Configurações pedem."""
        self.linhas = [t for t in self.linhas if t.is_alive()]
        espera = sum(x["estado"] == "fila" and x["marcado"] for x in self.itens)
        for _ in range(min(espera, self._ajuste("simultaneos", 1) - len(self.linhas))):
            t = threading.Thread(target=self._andar, daemon=True, name="lote-r53")
            self.linhas.append(t)
            t.start()

    def pausar(self):
        """Termina a música que está no meio e para; assim nenhum trabalho se perde."""
        with self.trava:
            if self.estado == "andando":
                self.estado = "pausando"
                self._gravar()

    def cancelar(self):
        with self.trava:
            andava = any(t.is_alive() for t in self.linhas)
            self.estado = "cancelando" if andava else "parado"
            for p in self.procs:
                p.kill()
            if not andava:
                self.gasto = 0.0
            self._gravar()

    # ---------------------------------------------------------- trabalho
    def _andar(self):
        while True:
            with self.trava:
                x = next((x for x in self.itens if x["estado"] == "fila" and x["marcado"]), None) if self.estado == "andando" else None
                if x is None:
                    self.linhas = [t for t in self.linhas if t is not threading.current_thread() and t.is_alive()]
                    if self.linhas:                       # outra música ainda está no meio
                        return
                    self.gasto, self.desde = self._tempo(), None
                    if self.estado == "cancelando":
                        self.gasto = 0.0
                    self.estado = "pausado" if self.estado == "pausando" else "parado"
                    self._gravar()
                    return
                x.update(estado="andando", p=0, etapa="Preparando", erro=None)
                a = dict(self.cfg)
                self._gravar()
            try:
                x["medida"] = self._fazer(x, a)
                x.update(estado="pronto", p=100, etapa="")
            except Exception as e:                       # um arquivo ruim não derruba a fila inteira
                if self.estado == "cancelando":
                    x.update(estado="fila", p=0, etapa="")
                else:
                    x.update(estado="erro", p=0, etapa="", erro=(str(e) if isinstance(e, ValueError) else "Não consegui processar este arquivo.")[:200])
            with self.trava:
                self._gravar()

    def _rodar(self, cmd, x, de, ate, dura, entrada=None):
        """Roda o ffmpeg em prioridade baixa e acompanha o andamento."""
        import tempfile
        with tempfile.TemporaryFile() as erro:
            with self.trava:
                if self.estado == "cancelando":
                    raise RuntimeError("cancelado")
                p = subprocess.Popen([self.e.ffmpeg(), "-hide_banner", "-y", "-progress", "pipe:1", "-nostats", *cmd], stdin=subprocess.PIPE if entrada else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=erro, creationflags=SEM_JANELA | (BAIXA if self._ajuste("priorizar", True) else 0))
                self.procs.add(p)
            falha = []

            def alimentar():
                try:
                    for b in entrada:
                        p.stdin.write(b)
                except OSError:
                    pass                                 # cancelado no meio
                except Exception as e:
                    falha.append(e)
                    p.kill()
                finally:
                    entrada.close()
                    try:
                        p.stdin.close()
                    except OSError:
                        pass
            if entrada:
                fio = threading.Thread(target=alimentar, daemon=True)
                fio.start()
            for l in p.stdout:
                m = re.match(rb"out_time_(?:us|ms)=(\d+)", l)
                if m and dura:
                    x["p"] = round(de + (ate - de) * min(1, int(m[1]) / 1e6 / dura))
            p.wait()
            if entrada:
                fio.join(10)
            self.procs.discard(p)
            erro.seek(0)
            t = erro.read().decode("utf-8", "replace")
        if falha:
            raise falha[0]
        if p.returncode:
            raise RuntimeError(t[-300:])
        return t

    def _pedacos(self, src, seg=10):
        """Som decodificado aos poucos, para não encher a memória."""
        import numpy as np
        p = subprocess.Popen([self.e.ffmpeg(), "-nostdin", "-v", "error", "-i", str(src), "-map", "0:a:0", "-vn", "-ac", "2", "-ar", str(TAXA), "-f", "f32le", "-"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=SEM_JANELA | BAIXA)
        try:
            while True:
                b = p.stdout.read(seg * TAXA * 8)
                b = b[:len(b) // 8 * 8]
                if not b:
                    return
                yield np.frombuffer(b, "<f4").reshape(-1, 2)
        finally:
            p.kill()
            p.stdout.close()
            p.wait()

    def _topo(self, src):
        """Altura em que o som bate no teto. Um estalo solto não conta."""
        import numpy as np
        h = np.zeros(4001)
        for b in self._pedacos(src):
            h += np.histogram(np.minimum(np.abs(b), 2), 4001, (0, 2.0005))[0]
        c = np.cumsum(h)
        return float(np.searchsorted(c, c[-1] * .998)) / 2000 if c[-1] else 0.0

    def _refeito(self, src, x):
        """Entrega o som com os picos refeitos; a sobra entre pedaços evita emenda no meio de um topo."""
        import numpy as np
        topo, resto, borda, x["picos"] = self._topo(src), np.zeros((0, 2), "f4"), 4800, 0
        primeiro = True
        for b in self._pedacos(src):
            j = np.concatenate([resto, b])
            y, n = refazer_picos(j, topo)
            x["picos"] += n
            yield y[0 if primeiro else borda:len(j) - borda].astype("<f4").tobytes() if len(j) > 2 * borda else b""
            if len(j) > 2 * borda:
                resto, primeiro = j[-2 * borda:], False
            else:
                resto = j
        y, _ = refazer_picos(resto, topo)
        yield y[0 if primeiro else borda:].astype("<f4").tobytes()

    def _dura(self, p):
        r = subprocess.run([self.e.ffmpeg(), "-nostdin", "-hide_banner", "-i", str(p)], capture_output=True, text=True, errors="replace", timeout=60, creationflags=SEM_JANELA)
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
        if "Audio:" not in r.stderr:
            raise ValueError("Não encontrei som neste arquivo.")
        return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0

    @staticmethod
    def _medida(t):
        fim = t.rsplit("Summary:", 1)[-1]
        i, k = re.search(r"\bI:\s*(-?[\d.]+)\s*LUFS", fim), re.search(r"Peak:\s*(-?[\d.]+)\s*dBFS", fim)
        return (float(i[1]) if i and float(i[1]) > -69.9 else None), (float(k[1]) if k else None)

    def _fazer(self, x, a):
        src = Path(x["caminho"])
        if not src.is_file():
            raise ValueError("O arquivo não está mais neste lugar.")
        dura, destino = self._dura(src), self.e.preparar_pasta(a["destino"] or self.padrao())
        ext = src.suffix.lower() if src.suffix.lower() in SAIDA else ".m4a" if src.suffix.lower() == ".aac" else ".flac"
        meio, tmp = self.pasta / f"meio_{x['id']}.wav", destino / f".orfeu-{x['id']}{ext}"
        self.pasta.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.pasta).free < dura * TAXA * 8 + 300e6:
            raise ValueError("Falta espaço no disco para preparar este arquivo.")
        try:
            x["etapa"] = "Restaurando" if a["restaurar"] else "Medindo o volume"
            refaz = a["restaurar"] and a["picos"]
            de_onde = ["-f", "f32le", "-ar", str(TAXA), "-ac", "2", "-i", "pipe:0"] if refaz else ["-i", str(src)]
            t = self._rodar([*de_onde, "-map", "0:a:0", "-vn", "-af", cadeia(a, self.e.ffmpeg()) + ",ebur128=peak=true", "-c:a", "pcm_f32le", "-rf64", "auto", str(meio)], x, 0, 75, dura, self._refeito(src, x) if refaz else None)
            lufs, pico = self._medida(t)
            ganho = 0.0
            if a["nivelar"] and lufs is not None:
                ganho = max(-30.0, min(24.0, a["alvo"] - lufs))
            elif pico is not None and pico > a["teto"]:
                ganho = a["teto"] - pico                 # só restauração: abaixa por igual, sem apertar o som
            f = [f"volume={ganho:.2f}dB"]
            if a["nivelar"] and pico is not None and pico + ganho > a["teto"]:
                if a["dinamica"] and a["modo"] == "entre" and pico + ganho - a["teto"] > 6:
                    f = [f"volume={a['teto'] + 6 - pico:.2f}dB"]      # não esmaga: prefere ficar um pouco abaixo do alvo
                f += ["aresample=192000", f"alimiter=level=0:limit={10 ** ((a['teto'] - .1) / 20):.5f}:attack=4:release=80", f"aresample={TAXA}"]
            x["etapa"] = "Ajustando volume" if a["nivelar"] else "Gravando"
            base = ["-i", str(meio), "-i", str(src), "-map", "0:a:0"]
            fim = ["-af", ",".join(f) + ",ebur128=peak=true", "-ar", str(TAXA), *SAIDA[ext], "-map_metadata", "1", str(tmp)]
            capa = ["-map", "1:v:0", "-c:v", "copy", "-disposition:v:0", "attached_pic"] if ext in (".mp3", ".flac", ".m4a") and x.get("capa") is not False else []
            try:
                t = self._rodar([*base, *capa, *fim], x, 75, 100, dura)
            except RuntimeError:
                if not capa or self.estado == "cancelando":
                    raise
                x["capa"] = False                        # sem capa no arquivo: grava só o som
                t = self._rodar([*base, *fim], x, 75, 100, dura)
            depois, teto = self._medida(t)
            with self.trava:
                dst = self.e.livre(destino, self.e.nome_seguro(Path(x["nome"]).stem), ext[1:])
                os.replace(tmp, dst)
            x["saida"] = str(dst)
            if a["biblioteca"] and x.get("url"):
                import biblioteca as BIB
                q = self.bib.gerados / ("lote_" + secrets.token_hex(8) + ext)
                shutil.copyfile(dst, q)
                BIB.add_som(Path(x["nome"]).stem + " (ajustada)", "/gerados/" + q.name, tags=["musica", "master"], tipo="musica")
            return {"antes": lufs, "depois": depois, "pico": teto}
        finally:
            for p in (meio, tmp):
                try:
                    p.unlink(missing_ok=True)
                except OSError:
                    pass

    # ---------------------------------------------------------- detalhe do sinal
    def _achar(self, ident):
        x = next((x for x in self.itens if x["id"] == ident), None)
        if not x or not Path(x["caminho"]).is_file():
            raise ValueError("Este arquivo não está mais na fila.")
        return x

    def _par(self, x, ini, dura, a):
        """O mesmo pedaço antes e depois da restauração, alinhados."""
        import numpy as np
        margem = min(1.0, ini)
        p = Path(x["caminho"])
        o = ler(self.e.ffmpeg(), p, TAXA, ini - margem, dura + margem + 1)
        if x.get("topo") is None:
            x["topo"] = self._topo(p)
        ent = refazer_picos(o, x["topo"])[0] if a["picos"] else o
        r = subprocess.run([self.e.ffmpeg(), "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(TAXA), "-ac", "2", "-i", "pipe:0", "-af", cadeia_restauro(a, self.e.ffmpeg()), "-f", "f32le", "-ac", "2", "-ar", str(TAXA), "-"],
                           input=ent.astype("<f4").tobytes(), capture_output=True, timeout=300, creationflags=SEM_JANELA)
        n = np.frombuffer(r.stdout[:len(r.stdout) // 8 * 8], "<f4").reshape(-1, 2)
        if not len(n):
            raise ValueError("Não consegui preparar a comparação.")
        k = round(margem * TAXA)
        m = min(round(dura * TAXA), len(o) - k, len(n) - k)
        return o[k:k + m], n[k:k + m]

    def detalhe(self, d):
        import numpy as np
        a, x = ajustes({**self.cfg, "restaurar": True}), self._achar(d.get("id"))
        dura = float(d.get("dura") or .03)
        if not .002 <= dura <= 60:
            raise ValueError("Ampliação fora do limite.")
        total, ini = self._dura(x["caminho"]), d.get("inicio")
        if ini is None:
            ini = self._interessante(x, total) - dura / 2
        ini = max(0.0, min(max(0.0, total - dura), float(ini)))
        o, n = self._par(x, ini, max(dura, .06), a)
        o, n = (v[:max(8, round(dura * TAXA))] for v in (o, n))
        cortados = refazer_picos(o, x["topo"])[1]
        c = int(np.argmax(np.abs(o).max(axis=0)))
        o, n = o[:, c], n[:, c]
        t = 700
        if len(o) <= 2 * t:
            linhas = [[round(float(v), 4) for v in s] for s in (o, n)]
        else:
            corte = np.linspace(0, len(o), t + 1).astype(int)
            linhas = [[round(float(v), 4) for i, j in zip(corte[:-1], corte[1:]) for v in (s[i:j].min(), s[i:j].max())] for s in (o, n)]
        return {"inicio": ini, "dura": dura, "total": total, "original": linhas[0], "refeito": linhas[1], "cortados": cortados}

    def _interessante(self, x, total):
        """Começa no trecho com mais picos cortados; sem nenhum, no ponto mais forte."""
        import numpy as np
        if x.get("foco") is None:
            ini = max(0, total / 2 - 30)
            v = ler(self.e.ffmpeg(), x["caminho"], TAXA, ini, 60)
            v = v[:, int(np.argmax(np.abs(v).max(axis=0)))]
            x["topo"] = x.get("topo") or self._topo(x["caminho"])
            c = np.flatnonzero(refazer_picos(v[:, None], x["topo"])[0][:, 0] != v)
            i = int(np.argmax(np.bincount(c // 960))) * 960 + 480 if len(c) else int(np.argmax(np.abs(v)))
            x["foco"] = ini + i / TAXA
        return x["foco"]

    def escuta(self, d):
        """Trinta segundos antes, depois e só a diferença, para ouvir lado a lado."""
        import numpy as np
        a, x = ajustes({**self.cfg, "restaurar": True}), self._achar(d.get("id"))
        total = self._dura(x["caminho"])
        ini = max(0.0, min(max(0.0, total - 30), float(d.get("inicio") or 0) - 5))
        o, n = self._par(x, ini, min(30.0, total), a)
        g = min(1.0, .98 / max(1e-6, float(np.abs(n).max()), float(np.abs(o).max())))      # o mesmo ganho nos três: comparação justa
        self.e.previas.mkdir(parents=True, exist_ok=True)
        r = {"inicio": ini, "dura": len(o) / TAXA}
        for nome, v in (("original", o), ("refeito", n), ("diferenca", n - o)):
            q = self.e.previas / f"previa_{secrets.token_hex(8)}.wav"
            subprocess.run([self.e.ffmpeg(), "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", str(TAXA), "-ac", "2", "-i", "pipe:0", "-c:a", "pcm_s16le", str(q)],
                           input=(v * g).astype("<f4").tobytes(), check=True, timeout=60, creationflags=SEM_JANELA)
            r[nome] = self.e._url(q)
        self.e._arrumar()
        dif = float(np.sqrt(np.mean((n - o).astype("f8") ** 2)))
        r["diferenca_db"] = round(20 * math.log10(dif), 1) if dif > 1e-6 else None
        return r

    def abrir_pasta(self):
        p = self.e.preparar_pasta(self.cfg["destino"] or self.padrao())
        if hasattr(os, "startfile"):
            os.startfile(str(p))
        return {"pasta": str(p)}


def register(rota, corpo, bib, estudio, request, recebido, grande):
    l, post = Lote(bib, estudio), ("POST",)

    def enviar():
        f = request.files.get("arquivo")
        if not f:
            raise ValueError("Escolha um arquivo.")
        p = recebido(f)
        try:
            return l.lista(p.read_bytes()) if request.form.get("lista") else l.receber(p, f.filename)
        finally:
            shutil.rmtree(p.parent, ignore_errors=True)

    def comando():
        d = corpo()
        q = d.get("acao")
        if q in ("comecar", "pausar", "cancelar"):
            getattr(l, q)()
        elif q == "marcar":
            l.marcar(d.get("ids"), d.get("on"))
        elif q == "tirar":
            l.tirar(d.get("ids") or [])
        else:
            raise ValueError("Ação desconhecida.")
        return l.ver()
    rota("lote", lambda: l.ver(int(request.args.get("rev", -1))))
    rota("lote/ajustes", lambda: l.configurar(corpo()), post)
    rota("lote/comando", comando, post, 1_000_000)
    rota("lote/escolher", lambda: l.escolher(corpo().get("tipo")), post)
    rota("lote/pasta", lambda: l.adicionar_pasta(corpo().get("pasta")), post)
    rota("lote/biblioteca", lambda: l.da_biblioteca(corpo().get("itens")), post, 1_000_000)
    rota("lote/enviar", enviar, post, grande)
    rota("lote/detalhe", lambda: l.detalhe(corpo()), post)
    rota("lote/escuta", lambda: l.escuta(corpo()), post)
    rota("lote/abrir", l.abrir_pasta, post)
    return l
