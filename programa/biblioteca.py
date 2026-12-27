# -*- coding: utf-8 -*-
"""
biblioteca.py - Biblioteca de sons/camadas etiquetados.

Cada som salvo (uma camada extraida, um instrumento subido, uma locucao)
pode receber ETIQUETAS. A biblioteca vai crescendo e fica pesquisavel.

Honesto: isto e uma biblioteca ROTULADA que cresce com o uso (util de
verdade: reusar, filtrar por etiqueta, o Oraculo puxar dela). Nao e um
modelo neural se treinando - isso exigiria treino offline pesado. O que
"aprende" aqui e a sua colecao organizada de sons.
"""

import os
import json
import time
import threading
import functools
import tempfile

_lock = threading.RLock()

def _locked(fn):
    @functools.wraps(fn)
    def wrapped(*args, **kwargs):
        with _lock:
            return fn(*args, **kwargs)
    return wrapped

APP_DIR = os.path.dirname(os.path.abspath(__file__))
from data_root import data_path
DADOS = data_path(APP_DIR, "dados_aprendizado")
os.makedirs(DADOS, exist_ok=True)
BIB = os.path.join(DADOS, "biblioteca_sons.json")


def _load():
    try:
        with open(BIB, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"sons": [],"lixeira":[]}


def _save(d):
    fd, tmp = tempfile.mkstemp(dir=DADOS, prefix=".bib-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        os.replace(tmp, BIB)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


@_locked
def add_som(nome, url, tags=None, tipo="som", source_metadata=None):
    d = _load()
    # evita duplicar mesma url
    for s in d["sons"]:
        if s["url"] == url:
            s["tags"] = sorted(set(s.get("tags", []) + (tags or [])))
            _save(d)
            return s
    som = {"id": int(time.time() * 1000) % 10_000_000, "nome": nome, "url": url,
           "tipo": tipo, "tags": sorted(set(tags or [])), "quando": time.time()}
    if source_metadata is not None:
        som["source_metadata"] = dict(source_metadata)
    d["sons"].insert(0, som)
    d["lixeira"]=[s for s in d.get("lixeira",[]) if s["url"]!=url]
    _save(d)
    return som


@_locked
def etiquetar(url, tags):
    d = _load()
    for s in d["sons"]:
        if s["url"] == url:
            s["tags"] = sorted(set(s.get("tags", []) + tags))
            _save(d)
            return s
    return add_som(os.path.basename(url), url, tags)


def listar(filtro_tag=None):
    d = _load()
    sons = d["sons"]
    if filtro_tag:
        sons = [s for s in sons if filtro_tag in s.get("tags", [])]
    return sons


def tags_frequentes():
    d = _load()
    cont = {}
    for s in d["sons"]:
        for t in s.get("tags", []):
            cont[t] = cont.get(t, 0) + 1
    return sorted(cont.items(), key=lambda x: -x[1])


@_locked
def apagar(url):
    """Retira o cadastro, nunca a mídia referenciada por outros projetos."""
    d=_load()
    found=[s for s in d["sons"] if s["url"]==url]
    if not found:return False
    d["sons"]=[s for s in d["sons"] if s["url"]!=url]
    d["lixeira"]=[s for s in d.get("lixeira",[]) if s["url"]!=url]+found
    _save(d)
    return True


@_locked
def lixeira():
    return _load().get("lixeira",[])


@_locked
def restaurar(url):
    d=_load()
    item=next((s for s in d.get("lixeira",[]) if s["url"]==url),None)
    if item is None:return False
    if not any(s["url"]==url for s in d["sons"]):d["sons"].insert(0,item)
    d["lixeira"]=[s for s in d["lixeira"] if s["url"]!=url]
    _save(d)
    return True


@_locked
def favoritar(url, fav=True):
    d = _load()
    for s in d["sons"]:
        if s["url"] == url:
            s["favorito"] = bool(fav)
            _save(d)
            return s
    return None


def favoritos():
    return [s for s in _load()["sons"] if s.get("favorito")]


@_locked
def set_dna(url, dna):
    d = _load()
    for s in d["sons"]:
        if s["url"] == url:
            s["dna"] = dna
            _save(d)
            return s
    return None
