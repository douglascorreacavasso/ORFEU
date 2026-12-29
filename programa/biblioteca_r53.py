# -*- coding: utf-8 -*-
"""Biblioteca do ORFEU segundo a regra do dono (28/12/2026).

Só entram na biblioteca os trabalhos que o ORFEU criou e as vozes e instrumentos
clonados. Música importada é matéria-prima: serve para análise, aparece só na
mineração e nunca vira música da biblioteca. Esta camada soma rotas; não troca
nenhum motor de mineração, separação ou clonagem.
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import threading
import time
from contextlib import closing
from pathlib import Path

from flask import Response, jsonify, request, send_file

import biblioteca as BIB
import formatos_r53 as FMT
import instrumentos_r53 as INSTR
import vozes_r53 as VOZ
from vozes_r53 import gravar_json, ler_json

LOCAL = re.compile(r"^/gerados/[^/\\?#]+$")
# Pedaços extraídos de música importada: são material de análise, não criação.
EXTRAIDO = {"fonte_original", "importado", "r15", "separacao-local", "camada", "diarizacao", "voz-criada"}
ROTULOS = {"vocals": "Voz", "drums": "Bateria", "bass": "Baixo", "guitar": "Violão e guitarra", "piano": "Piano", "other": "Outros instrumentos"}


def criado_pelo_orfeu(x):
    return isinstance(x, dict) and bool(x.get("url")) and not EXTRAIDO & set(x.get("tags") or [])


def importado(x):
    return bool({"fonte_original", "importado"} & set(x.get("tags") or []))


def tipo_de_trabalho(x):
    tags = {str(t).lower() for t in x.get("tags") or []}
    tipo = str(x.get("tipo") or "").lower()
    url = str(x.get("url") or "").lower()
    if tipo == "video" or "video" in tags or url.endswith((".mp4", ".webm")):
        return "Vídeo"
    if "anuncio" in tags:
        return "Propaganda"
    if tags & {"smr", "asmr"} or tipo in ("smr", "asmr"):
        return "ASMR"
    if "beatbox" in tags or tipo == "beatbox":
        return "Beatbox"
    if tags & {"dj", "remix", "set-dj"} or tipo in ("dj", "remix"):
        return "Set de DJ"
    if tipo == "locucao" or "locucao" in tags:
        return "Locução"
    if tipo == "voz":
        return "Voz"
    if tipo == "musica" or "musica" in tags:
        return "Música"
    return "Áudio"


class Biblioteca:
    def __init__(self, app, raiz, ffmpeg, separador=None):
        self.app, self.raiz, self.ffmpeg = app, Path(raiz).resolve(), ffmpeg
        self.gerados = self.raiz / "gerados"
        self.dados = self.raiz / "dados_aprendizado"
        self.entrada = self.raiz / "uploads" / "entrada_r53"
        self.csrf = secrets.token_hex(32)
        self.trava = threading.RLock()
        self.vozes = VOZ.Vozes(self.raiz, ffmpeg, separador or self._separar_voz, self._registrar_clone)
        self.vigia = None
        self.instrumentos = INSTR.Instrumentos(self)
        with closing(self._ondas()) as c, c:
            c.execute("CREATE TABLE IF NOT EXISTS ondas(chave TEXT PRIMARY KEY, dados TEXT NOT NULL)")
        if ler_json(self.dados / "intencoes_r53.json", {}):
            self._vigiar()

    # ------------------------------------------------------------- arquivos
    def _ondas(self):
        self.dados.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.dados / "ondas_r53.sqlite3", timeout=20)

    def arquivo(self, url):
        """Endereço interno para caminho em disco. Nada fora das pastas do programa."""
        previa = re.fullmatch(r"/gerados/previas_r53/((?:master|previa)_[0-9a-f]{16}\.wav)", str(url))
        if previa:                  # escuta temporária do estúdio
            p = self.gerados / "previas_r53" / previa[1]
            if p.is_symlink() or not p.is_file():
                raise ValueError("A prévia expirou. Prepare de novo.")
            return p
        if isinstance(url, str) and LOCAL.match(url):
            p = self.gerados / url.rsplit("/", 1)[1]
        else:
            m = re.match(r"^/api/r53/voz/(v-[0-9a-f]{32})/([a-z-]{2,5})/([0-9a-f]{64})\.wav$", str(url))
            if m:
                return self.vozes.trecho(*m.groups())
            if str(url).startswith("/api/r53/instrumento/"):
                return self.instrumentos.arquivo(url)
            m = re.match(r"^/api/r53/entrada/([0-9a-f]{64})/audio$", str(url))
            if not m:
                raise ValueError("Endereço inválido.")
            return self._caminho_entrada(m.group(1))
        if p.is_symlink() or not p.is_file() or p.resolve().parent != self.gerados.resolve():
            raise ValueError("Arquivo não encontrado.")
        return p

    def arquivo_de_voz(self, url):
        """Amostra de voz de qualquer origem que a biblioteca mostra; só vale o que está no catálogo."""
        try:
            return self.arquivo(url)
        except ValueError:
            pass
        m = re.match(r"^/api/treino/vozes/audio/([0-9a-f]{64}\.wav)$", str(url))
        if m:
            achados = list(self.dados.rglob(m.group(1)))
        else:
            m = re.match(r"^/api/r32/profiles/([a-z]-[0-9a-f]{32})/audio/([0-9a-f]{64})$", str(url))
            achados = list((self.dados / "profile_samples_r32").rglob(m.group(2) + "*")) if m else []
        if not achados:
            raise ValueError("Amostra não encontrada.")
        return achados[0]

    def onda(self, url, n=96, inicio=None, fim=None):
        """Desenho do áudio inteiro ou, com início e fim, de um pedaço ampliado."""
        if str(url).startswith("/api/r53/instrumento/"):
            return self.instrumentos.onda(url, n)
        p = self.arquivo_de_voz(url)
        st = p.stat()
        chave = "%s|%d|%d|%d" % (p, st.st_size, st.st_mtime_ns, n)
        janela = []
        if inicio is not None and fim is not None:
            inicio, fim = float(inicio), float(fim)
            if not 0 <= inicio < fim <= inicio + 600:
                raise ValueError("Trecho inválido.")
            chave += "|%.3f|%.3f" % (inicio, fim)
            janela = ["-ss", "%.3f" % inicio, "-t", "%.3f" % (fim - inicio)]
        with closing(self._ondas()) as c:
            r = c.execute("SELECT dados FROM ondas WHERE chave=?", (chave,)).fetchone()
        if r:
            return json.loads(r[0])
        import numpy as np
        taxa = 4000
        r = subprocess.run([self.ffmpeg(), "-nostdin", "-hide_banner", "-loglevel", "error", *janela, "-i", str(p), "-map", "0:a:0", "-vn", "-ac", "1",
                            "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True, timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        x = np.abs(np.frombuffer(r.stdout[:len(r.stdout) // 2 * 2], dtype="<i2").astype(np.float32))
        if not len(x):
            raise ValueError("Não encontrei som neste arquivo.")
        cortes = np.linspace(0, len(x), n + 1).astype(int)
        picos = np.array([np.sqrt(np.mean(x[a:max(a + 1, b)] ** 2)) for a, b in zip(cortes[:-1], cortes[1:])])
        dados = {"duracao": round(len(x) / taxa, 2), "picos": [round(float(v), 3) for v in picos / max(float(picos.max()), 1.0)]}
        with closing(self._ondas()) as c, c:
            c.execute("INSERT OR REPLACE INTO ondas VALUES(?,?)", (chave, json.dumps(dados)))
        return dados

    # ------------------------------------------------------------- catálogo
    def _catalogo(self):
        r = self.app.view_functions["r5_catalog"]()
        return r.get_json()

    def listar(self):
        cat = self._catalogo()
        letras = self._letras()
        trabalhos, perfis = [], []
        for x in cat["items"]:
            if x["source_kind"] == "native_biblioteca":
                if criado_pelo_orfeu(x):
                    trabalhos.append({"id": x["candidate_id"], "url": x["url"], "nome": x["nome"], "tipo": tipo_de_trabalho(x), "capa": x.get("capa"),
                                      "capa_ajuste": x.get("cover_transform"), "favorito": bool(x.get("favorito")), "quando": x.get("quando") or 0,
                                      "tem_letra": bool(self._letra(x, letras)), "video": tipo_de_trabalho(x) == "Vídeo"})
            elif x["source_kind"] == "native_project":
                trabalhos.append({"id": x["candidate_id"], "projeto": x["id"], "url": None, "nome": x["nome"], "tipo": "Projeto", "capa": x.get("capa"),
                                  "favorito": bool(x.get("favorito")), "quando": 0, "tem_letra": False})
            elif x["tipo"] in ("voz", "instrumento"):
                perfis.append({"id": x["candidate_id"], "nome": x["nome"], "tipo": x["tipo"], "capa": x.get("capa"), "favorito": bool(x.get("favorito")),
                               "etiquetas": [t for t in x.get("tags") or [] if len(t) <= 24], "area": bool(x.get("area_r53")), "origem": x["source_kind"],
                               "amostras": [{"url": a["url"], "nome": a.get("nome") or x["nome"], "duracao": a.get("duration")}
                                            for a in x.get("samples") or [] if isinstance(a, dict) and a.get("url")]})
        trabalhos.sort(key=lambda x: -float(x["quando"]))
        return {"trabalhos": trabalhos, "vozes": [p for p in perfis if p["tipo"] == "voz"],
                "instrumentos": [p for p in perfis if p["tipo"] == "instrumento"], "imagens": cat["images"], "csrf": self.csrf,
                "idiomas": VOZ.IDIOMAS, "artistas": sorted(set(self._artistas().values()), key=str.casefold)}

    # ------------------------------------------------------------- lixeira
    def _ocultos(self):
        return ler_json(self.dados / "lixeira_r53.json", {})

    def apagar(self, ident):
        """Vai para a lixeira. O arquivo só some do disco em 'apagar de vez'."""
        with self.trava:
            if isinstance(ident, str) and LOCAL.match(ident):
                if not BIB.apagar(ident):
                    raise ValueError("Item não encontrado.")
                return
            cat = self._catalogo()
            x = next((x for x in cat["items"] if x["candidate_id"] == ident), None)
            if x is None:
                img = next((i for i in cat["images"] if i["id"] == ident), None)
                if img is None:
                    raise ValueError("Item não encontrado.")
                x = {"nome": img["name"], "tipo": "imagem", "url": img["url"], "source_kind": "imagem"}
            if x.get("source_kind") == "native_biblioteca":
                BIB.apagar(x["url"])
                return
            d = self._ocultos()
            d[ident] = {"nome": x["nome"], "tipo": x["tipo"], "url": x.get("url"), "origem": x["source_kind"], "quando": time.time()}
            gravar_json(self.dados / "lixeira_r53.json", d)

    def lixeira(self):
        itens = [{"id": x["url"], "nome": x.get("nome"), "tipo": "Importada" if importado(x) else tipo_de_trabalho(x)} for x in BIB.lixeira()]
        itens += [{"id": i, "nome": v["nome"], "tipo": {"voz": "Voz", "instrumento": "Instrumento", "imagem": "Imagem"}.get(v["tipo"], "Projeto")}
                  for i, v in self._ocultos().items()]
        return itens

    def restaurar(self, ident):
        with self.trava:
            if LOCAL.match(str(ident)):
                if not BIB.restaurar(ident):
                    raise ValueError("Item não encontrado na lixeira.")
                return
            d = self._ocultos()
            if ident not in d:
                raise ValueError("Item não encontrado na lixeira.")
            d.pop(ident)
            gravar_json(self.dados / "lixeira_r53.json", d)

    def _usado(self, nome):
        """Procura o nome do arquivo nos registros do programa, menos a própria lixeira."""
        alvo = nome.encode("utf-8")
        fora = {"biblioteca_sons.json", "lixeira_r53.json", "letras_r53.json", "artistas_r53.json", "ondas_r53.sqlite3"}
        ativos = json.dumps(BIB.listar(), ensure_ascii=False)
        if '/' + nome + '"' in ativos:
            return True
        for p in list(self.raiz.glob("*.json")) + list(self.dados.rglob("*")):
            if p.is_file() and p.suffix in (".json", ".sqlite3", ".sqlite", ".db") and p.name not in fora:
                with p.open("rb") as f:
                    resto = b""
                    for b in iter(lambda: f.read(1 << 20), b""):
                        if alvo in resto + b:
                            return True
                        resto = b[-len(alvo):]
        return False

    def apagar_de_vez(self, ident):
        """Só apaga cópias do programa. O arquivo original da pessoa, em outra pasta, nunca é tocado."""
        with self.trava:
            if LOCAL.match(str(ident)):
                if not any(x["url"] == ident for x in BIB.lixeira()):
                    raise ValueError("Mande para a lixeira antes de apagar de vez.")
                nome = ident.rsplit("/", 1)[1]
                if self._usado(nome):
                    raise ValueError("Este arquivo é usado em um projeto ou análise; ele fica na lixeira.")
                self._tirar_da_lixeira(ident)
                p = self.gerados / nome
                if p.is_file() and not p.is_symlink():
                    p.unlink()
                return
            d = self._ocultos()
            if ident not in d:
                raise ValueError("Mande para a lixeira antes de apagar de vez.")
            if VOZ.ID.match(ident) and ident in {v["id"] for v in self.vozes.listar()}:
                self.vozes.apagar_de_vez(ident)
                d.pop(ident)
            elif d[ident]["tipo"] == "imagem":
                nome = d[ident]["url"].rsplit("/", 1)[1]
                p = self.gerados / nome
                if p.is_file() and not p.is_symlink():
                    p.unlink()
                d.pop(ident)
            else:
                # Perfis minerados guardam recibos que outras análises usam: saem da tela para sempre, o recibo fica.
                d[ident]["definitivo"] = True
            gravar_json(self.dados / "lixeira_r53.json", d)

    @staticmethod
    def _tirar_da_lixeira(url):
        with BIB._lock:
            d = BIB._load()
            d["lixeira"] = [s for s in d.get("lixeira", []) if s["url"] != url]
            BIB._save(d)

    # ------------------------------------------------------------- letra
    def _letras(self):
        return ler_json(self.dados / "letras_r53.json", {})

    @staticmethod
    def _letra(x, letras):
        if x.get("url") in letras:
            return letras[x["url"]]
        return x.get("letra") or (x.get("source_metadata") or {}).get("letra") or ""

    def letra(self, url):
        x = next((x for x in BIB.listar() if x.get("url") == url), None)
        if x is None:
            raise ValueError("Música não encontrada.")
        return x.get("nome") or "letra", self._letra(x, self._letras())

    def gravar_letra(self, url, texto):
        self.letra(url)
        with self.trava:
            d = self._letras()
            d[url] = str(texto or "").replace("\r\n", "\n").strip()[:200000]
            gravar_json(self.dados / "letras_r53.json", d)

    # ------------------------------------------------------------- artista
    def _artistas(self):
        return ler_json(self.dados / "artistas_r53.json", {})

    def artista_de(self, x):
        a = self._artistas()
        return a.get(x.get("url")) or (x.get("source_metadata") or {}).get("group_label") or next(
            (t[14:] for t in x.get("tags") or [] if isinstance(t, str) and t.startswith("grupo_usuario:")), "")

    def marcar_artista(self, urls, nome):
        """Vale antes ou depois da análise. O rótulo original da mineração não muda,
        para não invalidar pontos de retomada já gravados."""
        from lazy_import_r44 import safe_group
        nome = safe_group(nome)
        if not isinstance(urls, list) or not 1 <= len(urls) <= 5000:
            raise ValueError("Escolha pelo menos uma música.")
        sons = {x["url"]: x for x in BIB.listar()}
        if any(u not in sons for u in urls):
            raise ValueError("Música não encontrada.")
        with self.trava:
            d = self._artistas()
            for u in urls:
                if nome:
                    d[u] = nome
                else:
                    d.pop(u, None)
            gravar_json(self.dados / "artistas_r53.json", d)
        ligadas = 0
        r50 = self.app.extensions.get("r50_artist_grouping")
        if r50 and nome:
            for u in urls:
                sha = self._sha(sons[u])
                if sha:
                    try:
                        r50.command({"action": "manual_credit", "confirmed": True, "source_sha256": sha, "label": nome, "kind": "artist", "role": "artist"})
                        ligadas += 1
                    except (ValueError, KeyError, sqlite3.Error):
                        pass   # ainda sem índice técnico: a marca acima já vale e o vínculo entra depois
        return {"marcadas": len(urls), "ligadas_ao_grafo": ligadas}

    def _sha(self, x):
        s = (x.get("source_metadata") or {}).get("source_sha256")
        if s:
            return s
        t = self.app.extensions.get("rms_incremental")
        return next((i["sha"] for i in t.status().get("items", []) if i["url"] == x["url"]), None) if t else None

    # ------------------------------------------------------------- entrada
    def _fila(self):
        q = self.app.extensions.get("lazy_import_r44")
        if q is None:
            raise ValueError("A fila de importação não está disponível.")
        return q

    def _caminho_entrada(self, ident):
        with closing(self._fila().conn()) as c:
            r = c.execute("SELECT path FROM entries WHERE id=?", (ident,)).fetchone()
        p = Path(r["path"]) if r else None
        if p is None or p.is_symlink() or not p.is_file():
            raise ValueError("Arquivo não encontrado.")
        return p

    def escolhidos(self):
        with closing(self._fila().conn()) as c:
            linhas = [dict(r) for r in c.execute("SELECT id,name,ext,size,group_name FROM entries WHERE state='pending' ORDER BY seq LIMIT 2000")]
        return [{"id": r["id"], "nome": r["name"], "artista": r["group_name"], "video": r["ext"] in FMT.EXTENSOES and r["ext"].startswith((".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi", ".mp")) and r["ext"] != ".mp3",
                 "url": "/api/r53/entrada/" + r["id"] + "/audio"} for r in linhas]

    def adicionar(self, caminhos):
        """Caminhos vindos do seletor do Windows ou de arquivos soltos na janela."""
        prontos, recusados = [], []
        for c in caminhos:
            try:
                prontos.append(str(FMT.preparar(self.ffmpeg(), c, self.entrada / secrets.token_hex(8))))
            except (ValueError, OSError, subprocess.SubprocessError) as e:
                recusados.append({"nome": os.path.basename(str(c)), "motivo": str(e)[:160] or "Arquivo não reconhecido."})
        r = self._fila().selected(prontos, "") if prontos else {"added": 0, "duplicate_paths": 0, "invalid": 0}
        if r["duplicate_paths"]:   # quem escolhe de novo um arquivo cancelado quer mesmo importá-lo
            with closing(self._fila().conn()) as c, c:
                for p in prontos:
                    c.execute("UPDATE entries SET state='pending',stage='reference_only',error=NULL WHERE path_key=? AND state='cancelled'", (os.path.normcase(str(Path(p).resolve())),))
        return {"adicionados": r["added"], "repetidos": r["duplicate_paths"], "recusados": recusados}

    def retirar(self, ident):
        with closing(self._fila().conn()) as c, c:
            if not c.execute("UPDATE entries SET state='cancelled',stage='cancelled_before_processing',updated=? WHERE id=? AND state IN ('pending','interrupted')", (time.time(), ident)).rowcount:
                raise ValueError("Esta música já está em análise.")

    def iniciar(self, d):
        from lazy_import_r44 import safe_group
        artista = safe_group(d.get("artista") or "")
        clonar = d.get("clonar") is True
        if clonar and d.get("autorizado") is not True:
            raise ValueError("Confirme que você tem autorização para usar a voz.")
        idioma = d.get("idioma") or "pt"
        if clonar and (idioma not in VOZ.IDIOMAS or not artista):
            raise ValueError("Para clonar a voz, diga de quem ela é e o idioma.")
        q = self._fila()
        with closing(q.conn()) as c, c:
            ids = [r["id"] for r in c.execute("SELECT id FROM entries WHERE state='pending'")]
            if artista:
                c.execute("UPDATE entries SET group_name=? WHERE state='pending'", (artista,))
        if not ids:
            raise ValueError("Escolha pelo menos uma música.")
        with self.trava:
            i = ler_json(self.dados / "intencoes_r53.json", {})
            for k in ids:
                i[k] = {"aprender": d.get("aprender") is not False, "clonar": clonar, "voz": artista, "idioma": idioma}
            gravar_json(self.dados / "intencoes_r53.json", i)
        q.analysis_mode = "mining" if d.get("analisar") is not False else "technical"
        q.start()
        self._vigiar()
        return len(ids)

    def _vigiar(self):
        with self.trava:
            if self.vigia is None or not self.vigia.is_alive():
                self.vigia = threading.Thread(target=self._colher, name="orfeu-colheita-r53", daemon=True)
                self.vigia.start()

    def _colher(self):
        """Quando a separação de uma música termina, leva a pista de voz para a pasta da voz pedida."""
        while True:
            try:
                if not self.colher_uma_vez():
                    return
            except (OSError, ValueError, KeyError, sqlite3.Error):
                pass
            time.sleep(6)

    def colher_uma_vez(self):
        q, pipe = self._fila(), self.app.extensions.get("r15_pipeline")
        pendentes = ler_json(self.dados / "intencoes_r53.json", {})
        jobs = pipe.status()["jobs"] if pipe else {}
        for k, i in list(pendentes.items()):
            with closing(q.conn()) as c:
                r = c.execute("SELECT state,sha,name FROM entries WHERE id=?", (k,)).fetchone()
            if r and r["state"] in ("pending", "interrupted", "processing"):
                continue
            if r and r["state"] in ("complete", "duplicate") and i["clonar"]:
                pista = next((p for p in (jobs.get(r["sha"]) or {}).get("products", []) if p["label"] == "vocals"), None)
                if pista:
                    voz = self.vozes.achar_por_nome(i["voz"]) or self.vozes.criar(i["voz"], "Canto", "", i["idioma"], True)
                    self.vozes.importar(voz, i["idioma"], self.arquivo(pista["url"]), r["name"], ja_separado=True)
            with self.trava:
                d = ler_json(self.dados / "intencoes_r53.json", {})
                d.pop(k, None)
                gravar_json(self.dados / "intencoes_r53.json", d)
            pendentes.pop(k)
        return len(pendentes)

    # ------------------------------------------------------------- mineração
    @staticmethod
    def _porcento(j):
        f = (j.get("completed_segments") or 0) / max(1, j.get("total_segments") or 1)
        a, b = {"technical": (2, 5), "decode": (5, 12), "vad": (12, 30), "separation": (30, 92), "validation": (92, 99), "review": (100, 100), "archived": (100, 100)}.get(j.get("stage"), (0, 2))
        return int(a + (b - a) * min(1.0, f))

    @staticmethod
    def _motivo(est, erro, j):
        """Explica em português simples por que a música parou."""
        if est == "pausada":
            return 'Ficou pela metade. Use "Continuar análise".'
        if est != "erro":
            return None
        t = (j.get("error") or erro or "").lower()
        if "dura" in t and ("600" in t or "10 min" in t or "limite" in t or "limit" in t):
            return "Passa de 10 minutos, o limite da análise."
        if "ausente" in t:
            return "O arquivo original não está mais no lugar. Escolha de novo."
        if "alterad" in t:
            return "O arquivo original mudou depois de escolhido. Escolha de novo."
        if "500 mib" in t:
            return "Passa de 500 MB, o limite da análise."
        return "Não consegui analisar esta música. O seu arquivo original está intacto."

    def mineracao(self):
        q, pipe = self._fila(), self.app.extensions.get("r15_pipeline")
        jobs = pipe.status()["jobs"] if pipe else {}
        with closing(q.conn()) as c:
            linhas = [dict(r) for r in c.execute("SELECT id,name,state,stage,error,sha,url,group_name FROM entries WHERE state!='cancelled' ORDER BY CASE state WHEN 'processing' THEN 0 WHEN 'interrupted' THEN 1 WHEN 'pending' THEN 2 ELSE 3 END, seq LIMIT 3000")]
            modo = q.mode(c)
        if modo in ("running", "resource_wait", "pausing") and not (q.worker and q.worker.is_alive()):
            modo = "paused"      # a fila parou de verdade: a tela oferece "Continuar análise"
        if modo == "resource_wait" and pipe and pipe.worker and pipe.worker.is_alive() and any(j["state"] == "running" for j in jobs.values()):
            modo = "running"     # há trabalho andando: não é espera
        m, medindo = jobs.get(q.medindo or ""), None
        if m:                    # separação toda pronta; as medidas técnicas terminam agora
            medindo = {"nome": m.get("title") or "", "faltam": sum(j.get("state") in ("awaiting_validation", "archived") and "pending_resources" in (j.get("analytics_state"), j.get("r48_state")) for j in jobs.values()) or 1}
        cat = {x["url"]: x for x in self._catalogo()["items"] if x["source_kind"] == "native_biblioteca"}
        saida, vistos = [], set()
        def linha(ident, nome, estado, url, sha, erro, grupo):
            j = jobs.get(sha) or {}
            x = cat.get(url) or {}
            est = {"pending": "fila", "interrupted": "pausada", "processing": "analise", "complete": "pronta", "duplicate": "pronta"}.get(estado, "erro")
            if j.get("state") == "archived":
                est = "revisada"
            fim = est in ("pronta", "revisada")
            saida.append({"id": ident, "nome": nome, "estado": est, "pct": 100 if fim else self._porcento(j) if j else 1 if est == "analise" else 0,
                          "etapa": j.get("stage_label") or "", "erro": self._motivo(est, erro, j), "url": url, "sha": sha, "capa": x.get("capa"), "capa_ajuste": x.get("cover_transform"), "ficha": x.get("candidate_id"), "duracao": j.get("duration_s"),
                          "artista": self.artista_de(x) if x else grupo,
                          "pistas": [{"rotulo": p["label"], "nome": ROTULOS.get(p["label"], p["label"]), "url": p["url"], "duracao": p.get("duration_s")} for p in j.get("products") or []]})
            vistos.update((url, sha))
        for r in linhas:
            linha(r["id"], r["name"], r["state"], r["url"], r["sha"], r["error"], r["group_name"])
        for sha, j in jobs.items():   # minerações feitas antes desta tela continuam visíveis
            if sha not in vistos and j.get("url") in cat:
                st = {"awaiting_validation": "complete", "archived": "complete", "running": "processing", "waiting_resources": "processing", "paused": "interrupted"}.get(j["state"], "blocked")
                linha(sha, j.get("title") or "Original local", st, j["url"], sha, j.get("error"), "")
        for u, x in cat.items():   # importadas pelo caminho antigo, ainda sem análise
            if importado(x) and u not in vistos:
                linha(x["candidate_id"], x["nome"], "avulsa", u, None, None, "")
                saida[-1]["estado"] = "guardada"
        ativos = [x for x in saida if x["estado"] in ("fila", "pausada", "analise", "pronta", "revisada", "erro")]
        feitos = sum(100 if x["estado"] in ("pronta", "revisada", "erro") else x["pct"] for x in ativos)
        return {"itens": saida, "modo": modo, "medindo": medindo, "geral": int(feitos / max(1, len(ativos))), "csrf": self.csrf,
                "separador": bool(pipe and pipe.adapter is not None), "artistas": sorted({x["artista"] for x in saida if x["artista"]}, key=str.casefold)}

    def detalhe(self, sha):
        """Estilo, ritmo e voz parecida da música escolhida; calculado só quando a tela pede."""
        from audio_banks_r32 import review_data
        fonte = next((x for x in review_data(self.raiz) if x["source_sha"] == sha), None)
        if fonte is None:
            return {"pistas": [], "bpm": None, "parecida": None}
        bpm = next((t["descriptor"].get("tempo_bpm_estimated") for t in fonte["tracks"] if t.get("descriptor") and t["descriptor"].get("tempo_bpm_estimated")), None)
        voz = next((t for t in fonte["tracks"] if t["kind"] == "voz"), None)
        parecida = None
        if voz:
            v = self._vetor(voz["url"])
            for x in self.vozes.listar():
                for ver in x["versoes"]:
                    s = VOZ.semelhanca(v, ver["vetor"])
                    if s >= 0.45 and (not parecida or s > parecida["nota"]):
                        parecida = {"id": x["id"], "nome": x["nome"], "idioma": ver["nome"], "nota": s, "url": (ver["amostras"] or [None])[0]}
            if voz["decision"] == "defer":
                dono = self.vozes.dono_do_audio(VOZ.sha_arquivo(self.arquivo(voz["url"])))
                if dono:
                    voz.update(decision="link_profile", profile_id=dono)
        return {"pistas": fonte["tracks"], "bpm": round(bpm) if bpm else None, "parecida": parecida, "titulo": fonte["title"], "duracao": fonte["duration"],
                "shas": self._shas(sha)}

    def vincular_voz(self, d):
        """Voz já separada de uma música entra na pasta da voz escolhida, no idioma escolhido."""
        if d.get("autorizado") is not True:
            raise ValueError("Confirme que você tem autorização para usar esta voz.")
        if not LOCAL.match(str(d.get("url"))):
            raise ValueError("Endereço inválido.")
        return {"arquivo": self.vozes.importar(d["id"], d["idioma"], self.arquivo(d["url"]), d.get("nome") or "Voz extraída", ja_separado=True)}

    def _shas(self, sha):
        pipe = self.app.extensions.get("r15_pipeline")
        j = pipe.status()["jobs"].get(sha) if pipe else None
        return {p["url"]: p["sha256"] for p in (j or {}).get("products", [])}

    def _vetor(self, url):
        import soundfile as sf
        p = self.arquivo(url)
        st = p.stat()
        chave = "vetor|%s|%d|%d" % (p, st.st_size, st.st_mtime_ns)
        with closing(self._ondas()) as c:
            r = c.execute("SELECT dados FROM ondas WHERE chave=?", (chave,)).fetchone()
        if r:
            return json.loads(r[0])
        import tempfile
        import numpy as np
        with tempfile.TemporaryDirectory(dir=self.dados, prefix=".vetor-") as t:
            y, _ = sf.read(FMT.converter(self.ffmpeg(), p, Path(t) / "v.wav", taxa=VOZ.TAXA, canais=1, limite_s=240), dtype="float32")
        v = [VOZ.medir(y[a["inicio"]:a["fim"]] * a["ganho"])["vetor"] for a in VOZ.recortar_trechos(y, total=60)]
        v = [round(float(x), 4) for x in np.mean(v, axis=0)] if v else []
        with closing(self._ondas()) as c, c:
            c.execute("INSERT OR REPLACE INTO ondas VALUES(?,?)", (chave, json.dumps(v)))
        return v

    # ------------------------------------------------------------- voz
    @staticmethod
    def _registrar_clone(nome, refs):
        import aprendizado as AP
        c = AP.carregar_clones()
        if refs:
            c[nome] = refs
        else:
            c.pop(nome, None)
        AP._save(AP.CLONES_PATH, c)

    def _separar_voz(self, fonte, trabalho):
        """Só a voz. Sem o separador local, devolve None e a tela avisa."""
        r = self._separar_pistas(fonte, trabalho, ("vocals",))
        return r and r["vocals"]

    def _separar_pistas(self, fonte, trabalho, pistas, avisar=lambda feito, total: None):
        """Usa o mesmo separador local da mineração, com a mesma espera por memória livre."""
        pipe = self.app.extensions.get("r15_pipeline")
        if pipe is None or pipe.adapter is None:
            return None
        from hybrid_desktop_r5 import guard
        from mining_duration_r16 import CHANNELS, RATE, assemble_stream, write_segments
        from mining_resume_r46 import verified_segment
        from separation_external_adapter import WORKER_PINS
        from mining_pipeline_r15 import digest
        import soundfile as sf

        def esperar(*_):
            fim = time.monotonic() + 6 * 3600
            while time.monotonic() < fim:
                if not (pipe.worker and pipe.worker.is_alive()):
                    try:
                        guard()
                        return
                    except Exception:
                        pass
                time.sleep(5)
            raise ValueError("O computador ficou ocupado demais para separar a voz.")

        bruto = Path(trabalho) / "bruto.wav"
        r = subprocess.run([self.ffmpeg(), "-nostdin", "-loglevel", "error", "-y", "-i", str(fonte), "-map", "0:a:0", "-vn", "-ac", str(CHANNELS), "-ar", str(RATE),
                            "-c:a", "pcm_f32le", str(bruto)], capture_output=True, timeout=1800, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode:
            raise ValueError("Não encontrei som neste arquivo.")
        partes, _ = write_segments(bruto, trabalho, lambda: None, lambda *_: None)
        for n, p in enumerate(partes):
            avisar(n, len(partes))
            ident = "r53-" + p["sha256"][:50]
            if ident not in pipe.adapter.registry.rows:
                pipe.adapter.registry.register(ident, Path(p["path"]), p["sha256"], authorized=True)
            esperar()
            rec = verified_segment(pipe.adapter, ident, "demucs", esperar)
            job = digest({"source_sha256": p["sha256"], "operation": "demucs", "worker": WORKER_PINS["separation_worker.py"]})
            p["result_dir"], p["files"] = str(pipe.adapter.jobs / job / "result" / ("separation-" + rec["id"])), rec["files"]
        saida = {}
        for nome in pistas:
            saida[nome] = Path(trabalho) / ("so-" + nome + ".wav")
            assemble_stream(partes, sf.info(bruto).frames, nome, saida[nome], lambda: None)
        return saida


def filtrar_ocultos(raiz, itens, imagens):
    """O que está na lixeira some do catálogo inteiro, não só desta tela."""
    o = ler_json(Path(raiz) / "dados_aprendizado" / "lixeira_r53.json", {})
    return [x for x in itens if x["candidate_id"] not in o], [x for x in imagens if x["id"] not in o]


def register(app, raiz, ffmpeg, separador=None):
    b = Biblioteca(app, raiz, ffmpeg, separador)
    app.extensions["biblioteca_r53"] = b

    def rota(caminho, fn, metodos=("GET",), limite=65536):
        nome = "r53_" + re.sub(r"\W+", "_", caminho) + metodos[0]

        def ver(**k):
            if request.remote_addr != "127.0.0.1":
                return jsonify(erro="Acesso só neste computador."), 403
            if metodos[0] != "GET":
                if request.headers.get("Origin") != request.host_url.rstrip("/") or request.headers.get("X-ORFEU-R53") != b.csrf:
                    return jsonify(erro="Atualize a tela e tente de novo."), 403
                if request.content_length is None or request.content_length > limite:
                    return jsonify(erro="Arquivo grande demais. O limite é 500 MB."), 413
            try:
                r = fn(**k)
                return r if isinstance(r, Response) else jsonify(r if r is not None else {"ok": True})
            except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, sqlite3.Error) as e:
                return jsonify(erro=(str(e) if isinstance(e, ValueError) else "Não consegui concluir: " + type(e).__name__)[:240]), 422
        app.add_url_rule("/api/r53/" + caminho, nome, ver, methods=list(metodos))

    def corpo():
        d = request.get_json(silent=True)
        if not isinstance(d, dict):
            raise ValueError("Pedido inválido.")
        return d

    def recebido(f):
        pasta = b.entrada / secrets.token_hex(8)
        pasta.mkdir(parents=True)
        p = pasta / FMT.nome_limpo(f.filename)
        f.save(p)
        return p

    post = ("POST",)
    grande = FMT.LIMITE + 1024 * 1024
    rota("biblioteca", b.listar)
    rota("onda", lambda: b.onda(request.args.get("url"), max(24, min(400, int(request.args.get("n", 96)))), request.args.get("inicio"), request.args.get("fim")))
    rota("lixeira", lambda: {"itens": [x for x in b.lixeira() if not b._ocultos().get(x["id"], {}).get("definitivo")]})
    rota("apagar", lambda: b.apagar(corpo()["id"]), post)
    rota("restaurar", lambda: b.restaurar(corpo()["id"]), post)
    rota("apagar-de-vez", lambda: b.apagar_de_vez(corpo()["id"]), post)

    def ver_letra():
        nome, texto = b.letra(request.args.get("url"))
        return {"nome": nome, "letra": texto}

    def baixar_letra():
        nome, texto = b.letra(request.args.get("url"))
        if not texto:
            raise ValueError("Esta música não tem letra.")
        from urllib.parse import quote
        arquivo = FMT.nome_limpo(nome + ".txt")
        return Response("\ufeff" + texto.replace("\n", "\r\n") + "\r\n", mimetype="text/plain; charset=utf-8",
                        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(arquivo)})

    def ler_letra():
        f = request.files.get("arquivo")
        if not f:
            raise ValueError("Escolha um arquivo de letra.")
        return {"letra": FMT.texto_da_letra(f.filename, f.stream.read(4 * 1024 * 1024 + 1))}

    rota("letra", ver_letra)
    rota("letra", lambda: b.gravar_letra(corpo()["url"], corpo().get("letra")), post, 1 << 20)
    rota("letra.txt", baixar_letra)
    rota("letra/ler-arquivo", ler_letra, post, 5 << 20)
    rota("artista", lambda: b.marcar_artista(corpo()["urls"], corpo().get("artista") or ""), post, 1 << 20)

    rota("entrada", lambda: {"itens": b.escolhidos(), "csrf": b.csrf})

    def receber():
        f = request.files.get("arquivo")
        if not f or not f.filename:
            raise ValueError("Escolha um arquivo.")
        if os.path.splitext(f.filename)[1].lower() in FMT.DOCUMENTOS:
            raise ValueError("Documento de texto só entra como letra de música.")
        r = b.adicionar([recebido(f)])
        if r["recusados"]:
            raise ValueError(r["recusados"][0]["motivo"])
        return r

    rota("entrada", receber, post, grande)
    rota("entrada/retirar", lambda: b.retirar(corpo()["id"]), post)
    rota("entrada/iniciar", lambda: {"iniciadas": b.iniciar(corpo())}, post)
    rota("entrada/<ident>/audio", lambda ident: send_file(b._caminho_entrada(ident), conditional=True))
    rota("mineracao", b.mineracao)
    rota("mineracao/<sha>", lambda sha: b.detalhe(sha))
    rota("instrumentos/<sha>", lambda sha: b.instrumentos.ver(sha))
    rota("instrumentos/corrigir", lambda: b.instrumentos.corrigir(corpo()), post)
    rota("instrumentos/vozes", lambda: b.instrumentos.corrigir_voz(corpo()), post)
    rota("instrumento/<sha>/<nome>", lambda sha, nome: send_file(b.instrumentos.arquivo("/api/r53/instrumento/%s/%s" % (sha, nome)), conditional=True))

    def comando():
        q, a = b._fila(), corpo().get("acao")
        if a == "pausar":
            q.pause()
            pipe = b.app.extensions.get("r15_pipeline")
            for k, j in (pipe.status()["jobs"] if pipe else {}).items():
                if j["state"] in ("running", "waiting_resources") and j.get("stage") in ("vad", "separation"):
                    try:
                        pipe.pause(k, True)
                    except ValueError:
                        pass
        elif a == "continuar":
            q.start()
        else:
            raise ValueError("Ação desconhecida.")
    rota("mineracao/comando", comando, post)

    rota("vozes", lambda: {"vozes": [{**v, "versoes": [{k: x for k, x in ver.items() if k != "vetor"} for ver in v["versoes"]]} for v in b.vozes.listar()],
                           "idiomas": VOZ.IDIOMAS, "separador": bool(b.app.extensions.get("r15_pipeline") and b.app.extensions["r15_pipeline"].adapter), "csrf": b.csrf})

    def criar_voz():
        d = corpo()
        return {"id": b.vozes.criar(d.get("nome"), d.get("tipo"), d.get("timbre"), d.get("idioma") or "pt", d.get("autorizado"))}

    def importar_voz():
        f = request.files.get("arquivo")
        if not f or request.form.get("autorizado") != "true":
            raise ValueError("Escolha o arquivo e confirme a autorização de uso da voz.")
        p = recebido(f)
        try:
            aid = b.vozes.importar(request.form.get("id"), request.form.get("idioma"), p, f.filename, request.form.get("so_voz") == "true")
        finally:
            shutil.rmtree(p.parent, ignore_errors=True)
        return {"arquivo": aid, "repetido": aid is None}

    rota("vozes", criar_voz, post)
    rota("vozes/versao", lambda: b.vozes.versao(corpo()["id"], corpo()["idioma"]), post)
    rota("vozes/editar", lambda: b.vozes.editar(corpo()["id"], corpo()), post)
    rota("vozes/importar", importar_voz, post, grande)
    import musica_r53
    b.musica = musica_r53.register(rota, corpo, b, ffmpeg)
    import estudio_r53
    b.estudio = estudio_r53.register(rota, corpo, b, ffmpeg)

    def para_o_estudio(como="importar"):
        f = request.files.get("arquivo")
        if not f:
            raise ValueError("Escolha um arquivo de áudio ou vídeo.")
        p = recebido(f)
        try:
            return getattr(b.estudio, como)(p)
        finally:
            shutil.rmtree(p.parent, ignore_errors=True)
    rota("estudio/importar", para_o_estudio, post, grande)
    rota("estudio/video-fundo", lambda: para_o_estudio("importar_video"), post, grande)
    import lote_r53
    b.lote = lote_r53.register(rota, corpo, b, b.estudio, request, recebido, grande)
    import audios_r53
    b.audios = audios_r53.register(rota, corpo, b, ffmpeg, request)
    import dj_r53
    b.dj = dj_r53.register(rota, corpo, b, ffmpeg, request, recebido, grande)
    import mesas_r53
    b.beat = mesas_r53.register(rota, corpo, b, ffmpeg, request, recebido, grande, "beat", "beatbox", ("tomadas", "kit", "padroes", "blocos"))
    b.asmr = mesas_r53.register(rota, corpo, b, ffmpeg, request, recebido, grande, "asmr", "asmr", ("fontes", "trechos", "objetos", "mics", "gravacoes"))
    import config_r53
    config_r53.register(rota, corpo, b, ffmpeg, request, recebido, grande)
    b.asmr.objetos(rota, request, recebido)
    rota("vozes/vincular", lambda: b.vincular_voz(corpo()), post)
    rota("vozes/apagar-arquivo", lambda: b.vozes.apagar_arquivo(corpo()["id"], corpo()["idioma"], corpo()["arquivo"]), post)
    rota("voz/<i>/<idioma>/<sha>.wav", lambda i, idioma, sha: send_file(b.vozes.trecho(i, idioma, sha), mimetype="audio/wav", conditional=True))
    return b
