# -*- coding: utf-8 -*-
"""Configurações do ORFEU: preferências, pastas, cópias de recuperação dos projetos, uso do PC e versões."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

VERSAO = "1.0.46"
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TIPOS = {"musica": "Música", "audios": "Áudios", "dj": "DJ", "beat": "Beatbox", "asmr": "ASMR"}
PASTAS = ("projetos", "gravacoes", "exportacoes", "backups")
PADRAO = {
    "geral": {"abrir": "bibliotecaR5", "ordenar": "edicao", "escala": 100, "lapis": True, "dicas": True},
    "audio": {"entrada": "", "ganho": 0, "saida": "", "volume": 100, "taxa": 48000, "buffer": 256},
    "atalhos": {},
    "pastas": {k: "" for k in PASTAS},
    "protecao": {"auto": True, "cada": 5, "manter": 10},
    "processo": {"aceleracao": "auto", "simultaneos": 2, "priorizar": True, "minimizar": True, "porcento": True},
}
OPCOES = {
    ("geral", "ordenar"): ("edicao", "nome", "artista"), ("geral", "escala"): (90, 100, 110), ("audio", "taxa"): (44100, 48000, 96000),
    ("audio", "buffer"): (128, 256, 512, 1024, 2048), ("protecao", "cada"): (1, 5, 10, 30, 60), ("protecao", "manter"): (5, 10, 20, 50),
    ("processo", "aceleracao"): ("auto", "processador"), ("processo", "simultaneos"): (1, 2, 3, 4),
}
FAIXAS = {("audio", "ganho"): (-24, 24), ("audio", "volume"): (0, 100)}
MIDIA = re.compile(r"/gerados/[\w./-]+")
REPO = "https://api.github.com/repos/douglascorreacavasso/ORFEU/releases?per_page=20"
BAIXAR = "https://github.com/douglascorreacavasso/ORFEU/releases/download/"
COMBO = re.compile(r"(?:(?:ctrl|alt|shift)\+){0,3}[^\s+]{1,12}|(?:(?:ctrl|alt|shift)\+){0,3}(?:espaco|\+)")


def juntar(base, novo):
    """Preferências conferidas: o que não existe ou está fora do limite não entra."""
    r = {k: dict(v) for k, v in base.items()}
    for area, d in (novo if isinstance(novo, dict) else {}).items():
        if area not in PADRAO or not isinstance(d, dict):
            raise ValueError("Preferência desconhecida.")
        if area == "atalhos":
            if len(d) > 60 or not all(isinstance(k, str) and re.fullmatch(r"[a-z-]{2,30}", k) and isinstance(v, str) and COMBO.fullmatch(v) for k, v in d.items()):
                raise ValueError("Atalho inválido.")
            r[area] = dict(d)
            continue
        for k, v in d.items():
            if k not in PADRAO[area]:
                raise ValueError("Preferência desconhecida.")
            p = PADRAO[area][k]
            if isinstance(p, bool) != isinstance(v, bool) or isinstance(p, str) and not isinstance(v, str) or not isinstance(p, str) and not isinstance(v, (int, float)):
                raise ValueError("Valor inválido.")
            if (area, k) in OPCOES and v not in OPCOES[area, k]:
                raise ValueError("Opção inválida.")
            if (area, k) in FAIXAS and not FAIXAS[area, k][0] <= v <= FAIXAS[area, k][1]:
                raise ValueError("Valor fora do limite.")
            if isinstance(v, str) and len(v) > 400:
                raise ValueError("Valor grande demais.")
            r[area][k] = v
    return r


def gravar(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_name(p.name + ".parcial")
    t.write_text(json.dumps(d, ensure_ascii=False), "utf-8")
    os.replace(t, p)


def marca(projeto):
    return hashlib.sha256(json.dumps(projeto, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def numeros(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:4])


class Config:
    def __init__(self, bib, ffmpeg):
        self.bib, self.ffmpeg = bib, ffmpeg
        self.arq = bib.dados / "config_r53.json"
        self.trava, self.trava_copia = threading.RLock(), threading.Lock()
        self.ultimas, self._gpu, self._lancamentos = {}, (0, None), (0, None)
        self.baixando = {"estado": "", "p": 0}
        self.minimizado, self.pausei = False, False
        try:
            self.d = juntar(PADRAO, json.loads(self.arq.read_text("utf-8")))
        except (OSError, ValueError):
            self.d = juntar(PADRAO, {})
        self._valer()

    # ---------------------------------------------------------- preferências
    def ver(self):
        return {"cfg": self.d, "padrao": PADRAO, "versao": VERSAO, "pastas": {k: str(self.pasta(k)) for k in PASTAS}, "janela": self._janela() is not None}

    def salvar(self, d):
        novo = juntar(self.d, d)
        for k in PASTAS:
            v = novo["pastas"][k].strip().strip('"')
            if v and v != self.d["pastas"][k]:
                p = self.bib.estudio.preparar_pasta(v)
                t = p / (".orfeu-" + os.urandom(4).hex())
                try:
                    t.write_text("ok")
                    t.unlink()
                except OSError:
                    raise ValueError("O Windows não deixa gravar em " + str(p) + ". Escolha outra pasta.") from None
            novo["pastas"][k] = v
        with self.trava:
            antes, self.d = self.d, novo
            gravar(self.arq, novo)
            self._valer()
        if antes["pastas"]["projetos"] != novo["pastas"]["projetos"] and novo["pastas"]["projetos"]:
            threading.Thread(target=self.espelhar, daemon=True).start()
        return self.ver()

    def _valer(self):
        """O separador e as vozes olham esta variável quando abrem; quem já está aberto troca na próxima vez."""
        if self.d["processo"]["aceleracao"] == "processador":
            os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
        elif os.environ.get("CUDA_VISIBLE_DEVICES") == "-1":
            del os.environ["CUDA_VISIBLE_DEVICES"]

    # ---------------------------------------------------------- pastas
    def pasta(self, k):
        v = self.d["pastas"][k]
        if v:
            return Path(v)
        return {"projetos": self.bib.dados, "gravacoes": self.bib.gerados, "exportacoes": self.bib.estudio.pasta_de_fabrica(), "backups": self.bib.dados / "copias_r53"}[k]

    def abrir_pasta(self, k):
        if k not in PASTAS:
            raise ValueError("Pasta desconhecida.")
        p = self.pasta(k)
        p.mkdir(parents=True, exist_ok=True)
        if hasattr(os, "startfile"):
            os.startfile(str(p))
        return {"pasta": str(p)}

    def gravacao(self, origem, nome):
        """Cópia de cada gravação de microfone na pasta escolhida. Sem pasta escolhida, nada muda."""
        if not self.d["pastas"]["gravacoes"]:
            return {"copiada": False}
        import formatos_r53 as FMT
        p = self.bib.estudio.preparar_pasta(self.d["pastas"]["gravacoes"])
        q = self.bib.estudio.livre(p, self.bib.estudio.nome_seguro(nome) + time.strftime(" %d-%m-%Y %Hh%M"), "flac")
        FMT.converter(self.ffmpeg(), origem, q, taxa=48000, canais=2)
        return {"copiada": True, "arquivo": str(q)}

    # ---------------------------------------------------------- projetos e cópias
    def _mesa(self, tipo):
        if tipo not in TIPOS:
            raise ValueError("Tipo de projeto desconhecido.")
        return getattr(self.bib, tipo)

    def projetos(self):
        for tipo in TIPOS:
            m = self._mesa(tipo)
            try:
                if tipo == "musica":
                    todos = json.loads(m.arq.read_text("utf-8")) if m.arq.is_file() else {}
                    for i, p in todos.items():
                        if isinstance(p, dict) and not p.get("lixeira"):
                            yield tipo, i, p, p.get("quando", 0)
                else:
                    for q in m.pasta.glob("*.json") if m.pasta.is_dir() else []:
                        if re.fullmatch(r"[0-9a-f]{16}", q.stem):
                            yield tipo, q.stem, json.loads(q.read_text("utf-8")), q.stat().st_mtime
            except (OSError, ValueError):
                continue

    def _onde(self, tipo, ident):
        if tipo not in TIPOS or not re.fullmatch(r"[\w-]{4,40}", str(ident)):
            raise ValueError("Projeto inválido.")
        return self.pasta("backups") / "Projetos" / f"{tipo}-{ident}"

    def _arquivos(self, pasta):
        return sorted((p for p in pasta.glob("*.json") if re.fullmatch(r"\d{8}-\d{6}-(auto|manual)", p.stem)), reverse=True) if pasta.is_dir() else []

    def copiar(self, origem="auto", so=None):
        """Guarda os projetos que mudaram desde a última cópia."""
        n = 0
        with self.trava_copia:
            for tipo, i, p, _ in list(self.projetos()):
                if so and (tipo, i) != so:
                    continue
                m, d = marca(p), self._onde(tipo, i)
                if self.ultimas.get(str(d)) is None:
                    ant = self._arquivos(d)
                    try:
                        self.ultimas[str(d)] = json.loads(ant[0].read_text("utf-8"))["sha256"] if ant else ""
                    except (OSError, ValueError, KeyError):
                        self.ultimas[str(d)] = ""
                if self.ultimas[str(d)] == m and origem == "auto":
                    continue
                agora = time.time()
                gravar(d / (time.strftime("%Y%m%d-%H%M%S-", time.localtime(agora)) + origem + ".json"),
                       {"schema": "orfeu.copia/1", "tipo": tipo, "id": i, "titulo": str(p.get("titulo") or "Sem nome"), "quando": agora, "origem": origem, "sha256": m, "projeto": p})
                self.ultimas[str(d)] = m
                n += 1
                for velho in [q for q in self._arquivos(d) if q.stem.endswith("auto")][self.d["protecao"]["manter"]:]:
                    velho.unlink(missing_ok=True)
        self.espelhar()
        return n

    def espelhar(self):
        """Com uma pasta de projetos escolhida, ela guarda sempre a última versão de cada um."""
        v = self.d["pastas"]["projetos"]
        if not v:
            return
        for tipo, i, p, quando in list(self.projetos()):
            fim = f" [{TIPOS[tipo]} {i[-6:]}].orfeu.json"
            q = Path(v) / (self.bib.estudio.nome_seguro(p.get("titulo")) + fim)
            try:
                if q.is_file() and q.stat().st_mtime >= quando:
                    continue
                gravar(q, {"schema": "orfeu.copia/1", "tipo": tipo, "id": i, "titulo": p.get("titulo"), "quando": quando, "origem": "projeto", "sha256": marca(p), "projeto": p})
                for velho in Path(v).glob("*.orfeu.json"):       # o mesmo projeto com o nome antigo
                    if velho.name.endswith(fim) and velho != q:
                        velho.unlink()
            except OSError:
                continue

    def lista(self):
        """Projetos que existem hoje ou que ainda têm cópia guardada."""
        r = {(t, i): {"tipo": t, "id": i, "titulo": str(p.get("titulo") or "Sem nome"), "quando": q, "copias": 0} for t, i, p, q in self.projetos()}
        raiz = self.pasta("backups") / "Projetos"
        for d in raiz.iterdir() if raiz.is_dir() else []:
            t, _, i = d.name.partition("-")
            a = self._arquivos(d) if t in TIPOS else []
            if not a:
                continue
            if (t, i) not in r:
                try:
                    c = json.loads(a[0].read_text("utf-8"))
                    r[t, i] = {"tipo": t, "id": i, "titulo": c["titulo"], "quando": c["quando"], "copias": 0, "apagado": True}
                except (OSError, ValueError, KeyError):
                    continue
            r[t, i]["copias"] = len(a)
        import recuperacao_local
        return {"projetos": sorted(r.values(), key=lambda x: -float(x["quando"] or 0)), "tipos": TIPOS, "acervo": len(recuperacao_local.listar(self.bib.raiz))}

    def _ler_copia(self, tipo, ident, arquivo):
        if not re.fullmatch(r"\d{8}-\d{6}-(auto|manual)", str(arquivo)):
            raise ValueError("Cópia inválida.")
        q = self._onde(tipo, ident) / (arquivo + ".json")
        try:
            c = json.loads(q.read_text("utf-8"))
        except (OSError, ValueError):
            raise ValueError("Esta cópia não abre mais.") from None
        return c, q

    def copias(self, tipo, ident):
        """Data, tamanho e conferência de cada cópia. O tamanho soma os áudios que o projeto usa."""
        r = []
        for q in self._arquivos(self._onde(tipo, ident)):
            try:
                c = json.loads(q.read_text("utf-8"))
                inteira = marca(c["projeto"]) == c["sha256"]
                nomes = set(MIDIA.findall(json.dumps(c["projeto"], ensure_ascii=False)))
                tam, faltam = q.stat().st_size, 0
                for u in nomes:
                    p = self.bib.gerados / u[len("/gerados/"):]
                    if p.is_file():
                        tam += p.stat().st_size
                    else:
                        faltam += 1
                r.append({"arquivo": q.stem, "quando": c["quando"], "origem": c["origem"], "titulo": c["titulo"], "bytes": tam, "inteira": inteira, "faltam": faltam})
            except (OSError, ValueError, KeyError):
                r.append({"arquivo": q.stem, "quando": q.stat().st_mtime, "origem": q.stem.rsplit("-", 1)[1], "titulo": "", "bytes": 0, "inteira": False, "faltam": 0})
        return {"copias": r}

    def recuperar(self, d):
        """Sempre cria um projeto novo; o atual não é tocado."""
        c, _ = self._ler_copia(d.get("tipo"), d.get("id"), d.get("arquivo"))
        if marca(c["projeto"]) != c["sha256"]:
            raise ValueError("Esta cópia está danificada. Escolha outra data.")
        p, nome = dict(c["projeto"]), re.sub(r"\s+", " ", str(d.get("nome") or "")).strip()[:120]
        if not nome:
            raise ValueError("Dê um nome para a cópia.")
        p["titulo"] = nome
        p.pop("id", None)
        m = self._mesa(c["tipo"])
        r = m.salvar(p if c["tipo"] == "musica" else {"set" if c["tipo"] == "dj" else "projeto": p})
        return {"tipo": c["tipo"], "id": r["id"], "titulo": nome}

    def acervo(self):
        import recuperacao_local
        r = []
        for x in recuperacao_local.listar(self.bib.raiz):
            r.append({"nome": x["nome"], "bytes": x["bytes"], "quando": (self.bib.gerados / x["nome"]).stat().st_mtime})
        tam = 0
        for a in ("dados_aprendizado", "gerados", "uploads", "vozes_clonadas", "processed"):
            for onde, _, nomes in os.walk(self.bib.raiz / a):
                tam += sum(os.path.getsize(os.path.join(onde, n)) for n in nomes if not n.startswith("backup_orfeu_") and os.path.isfile(os.path.join(onde, n)))
        return {"copias": sorted(r, key=lambda x: -x["quando"]), "tamanho": tam, "livre": shutil.disk_usage(self.bib.raiz).free}

    # ---------------------------------------------------------- uso do PC
    def uso(self):
        import psutil
        agora = time.monotonic()
        if agora - self._gpu[0] > 1.4:
            self._gpu = (agora, self._ler_gpu())
        f = self.fila()
        return {"cpu": psutil.cpu_percent(interval=None), "ram": psutil.virtual_memory().percent, "gpu": self._gpu[1], "fila": f}

    def _ler_gpu(self):
        try:
            r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,name", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=3, creationflags=SEM_JANELA)
            v, _, nome = r.stdout.splitlines()[0].partition(",")
            return {"uso": float(v), "nome": nome.strip()}
        except (OSError, ValueError, IndexError, subprocess.SubprocessError):
            return None

    def fila(self):
        """O que está sendo processado agora, para o aviso da barra do Windows e para a atualização."""
        l = self.bib.lote.ver(self.bib.lote.rev)
        if l["estado"] in ("andando", "pausando"):
            return {"nome": "Volume em lote", "p": round(l["geral"]), "tipo": "lote"}
        b = self._mineracao()
        if b:
            itens = b.data.get("items") or []
            feitos = sum(x["state"] in ("complete", "blocked") for x in itens)
            return {"nome": "Mineração", "p": round(100 * feitos / max(1, len(itens))), "tipo": "mineracao"}
        return None

    def _mineracao(self):
        b = self.bib.app.extensions.get("r52_mining_batch")
        return b if b and b.data.get("mode") in ("running", "waiting_resources", "pausing") else None

    # ---------------------------------------------------------- janela do Windows
    @staticmethod
    def _janela():
        try:
            import webview
            return webview.windows[0]
        except (ImportError, IndexError):
            return None

    def _minimizou(self, sim):
        self.minimizado = sim
        if self.d["processo"]["minimizar"]:
            return
        l, b = self.bib.lote, self._mineracao()
        if sim:
            self.pausei = [n for n, liga in (("lote", l.estado == "andando"), ("mineracao", b is not None)) if liga]
            if "lote" in self.pausei:
                l.pausar()
            if b:
                b.pause()
        elif self.pausei:
            q, self.pausei = self.pausei, False
            try:
                if "lote" in q:
                    l.comecar()
                if "mineracao" in q:
                    self.bib.app.extensions["r52_mining_batch"].resume()
            except ValueError:
                pass                     # ainda está terminando a música: a pessoa continua pela tela

    def _titulo(self):
        f = self.fila() if self.minimizado else None
        if not f:
            return "ORFEU - estudio"
        return f"{f['p']}%" if self.d["processo"]["porcento"] else f"ORFEU · {f['nome']} {f['p']}%"

    def rodar(self):
        """Cópias de tempo em tempo e o título da janela, que aparece ao passar o mouse no ícone."""
        w, titulo, copia = None, None, time.monotonic()
        while True:
            time.sleep(2)
            try:
                if w is None:
                    w = self._janela()
                    if w is not None:
                        w.events.minimized += lambda *_: threading.Thread(target=self._minimizou, args=(True,), daemon=True).start()
                        w.events.restored += lambda *_: threading.Thread(target=self._minimizou, args=(False,), daemon=True).start()
                if w is not None and self._titulo() != titulo:
                    titulo = self._titulo()
                    w.set_title(titulo)
                p = self.d["protecao"]
                if p["auto"] and time.monotonic() - copia >= p["cada"] * 60:
                    copia = time.monotonic()
                    self.copiar()
            except Exception:            # nada aqui pode derrubar o programa
                self.bib.app.logger.exception("configuracoes")
                time.sleep(20)

    # ---------------------------------------------------------- versões
    def versoes(self, forcar=False):
        """Lê a lista pública de versões. Só acontece quando a pessoa pede."""
        if forcar or self._lancamentos[1] is None:
            try:
                q = urllib.request.Request(REPO, headers={"User-Agent": "ORFEU", "Accept": "application/vnd.github+json"})
                with urllib.request.urlopen(q, timeout=15) as r:
                    d = json.loads(r.read(3_000_000))
            except (OSError, ValueError):
                raise ValueError("Não consegui consultar as versões. Confira a internet e tente de novo.") from None
            saida = []
            for x in d if isinstance(d, list) else []:
                a = next((a for a in x.get("assets") or [] if re.fullmatch(r"[\w.-]+\.exe", a.get("name", "")) and str(a.get("browser_download_url", "")).startswith(BAIXAR)), None)
                if x.get("draft") or not a:
                    continue
                texto = [re.sub(r"[*_`#>]|\[([^\]]*)\]\([^)]*\)", r"\1", l).strip(" -•\t") for l in str(x.get("body") or "").splitlines()]
                saida.append({"versao": ".".join(map(str, numeros(x.get("tag_name")))), "quando": x.get("published_at"), "teste": bool(x.get("prerelease")), "bytes": a["size"], "url": a["browser_download_url"],
                              "sha256": str(a.get("digest") or "").removeprefix("sha256:"), "mudou": [l[:200] for l in texto if l][:8]})
            self._lancamentos = (time.time(), sorted(saida, key=lambda x: numeros(x["versao"]), reverse=True))
        l = self._lancamentos[1]
        nova = next((x for x in l if not x["teste"] and numeros(x["versao"]) > numeros(VERSAO)), None)
        return {"versao": VERSAO, "nova": nova, "todas": l, "quando": self._lancamentos[0], "fila": self.fila(), "baixando": self.baixando}

    def atualizar(self, d):
        """Baixa o instalador escolhido, confere e abre quando a fila terminar. O instalador aparece na tela, como em qualquer programa."""
        x = next((x for x in self._lancamentos[1] or [] if x["versao"] == d.get("versao")), None)
        if not x:
            raise ValueError("Verifique as versões de novo.")
        if self.baixando["estado"] in ("baixando", "esperando"):
            raise ValueError("Uma atualização já está em andamento.")
        if not x["sha256"]:
            raise ValueError("Esta versão não traz a marca de conferência. Por segurança, não instalo.")
        self.baixando = {"estado": "baixando", "p": 0, "versao": x["versao"]}
        threading.Thread(target=self._atualizar, args=(x, d.get("copia") is not False), daemon=True).start()
        return self.baixando

    def cancelar_atualizacao(self):
        self.baixando = {"estado": "", "p": 0}
        return self.baixando

    def _atualizar(self, x, copia):
        meu = self.baixando
        try:
            pasta = self.pasta("backups") / "Instaladores"
            pasta.mkdir(parents=True, exist_ok=True)
            q = pasta / f"ORFEU-{x['versao']}.exe"
            h, n, t = hashlib.sha256(), 0, q.with_suffix(".parcial")
            with urllib.request.urlopen(urllib.request.Request(x["url"], headers={"User-Agent": "ORFEU"}), timeout=60) as r, t.open("wb") as w:
                while b := r.read(1 << 20):
                    if self.baixando is not meu:
                        return
                    h.update(b)
                    w.write(b)
                    n += len(b)
                    meu["p"] = round(100 * n / max(1, x["bytes"]))
            if h.hexdigest() != x["sha256"]:
                t.unlink()
                raise ValueError("O arquivo chegou diferente do publicado. Não instalei.")
            os.replace(t, q)
            meu.update(estado="esperando", p=100)
            while self.fila():
                time.sleep(2)
                if self.baixando is not meu:
                    return
            if copia:
                self.copiar("manual")
            meu.update(estado="abrindo")
            if not hasattr(os, "startfile"):
                raise ValueError("O instalador só abre no Windows. Ele está em " + str(q))
            os.startfile(str(q))
        except Exception as e:
            meu.update(estado="erro", erro=str(e) if isinstance(e, ValueError) else "Não consegui baixar a atualização.")
        finally:
            for p in (self.pasta("backups") / "Instaladores").glob("*.parcial"):
                p.unlink(missing_ok=True)


def register(rota, corpo, bib, ffmpeg, request, recebido, grande):
    c, post = Config(bib, ffmpeg), ("POST",)
    bib.config = c

    def gravacao():
        f = request.files.get("arquivo")
        if not f:
            raise ValueError("Falta o áudio.")
        p = recebido(f)
        try:
            return c.gravacao(p, request.form.get("nome") or "Gravação")
        finally:
            shutil.rmtree(p.parent, ignore_errors=True)
    rota("config", c.ver)
    rota("config", lambda: c.salvar(corpo()), post)
    rota("config/abrir-pasta", lambda: c.abrir_pasta(corpo().get("pasta")), post)
    rota("config/gravacao", gravacao, post, grande)
    rota("config/projetos", c.lista)
    rota("config/copias", lambda: c.copias(request.args.get("tipo"), request.args.get("id")))
    rota("config/copiar", lambda: {"copiados": c.copiar("manual", (corpo()["tipo"], corpo()["id"]))}, post)
    rota("config/recuperar", lambda: c.recuperar(corpo()), post)
    rota("config/acervo", c.acervo)
    rota("config/uso", c.uso)
    rota("config/versoes", lambda: c.versoes(request.args.get("agora") == "1"))
    rota("config/atualizar", lambda: c.atualizar(corpo()), post)
    rota("config/atualizar/cancelar", c.cancelar_atualizacao, post)
    threading.Thread(target=c.rodar, daemon=True, name="config-r53").start()
    return c
