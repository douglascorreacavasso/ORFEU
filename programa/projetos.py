# -*- coding: utf-8 -*-
"""projetos.py - Central de Projetos (Tela 9). Agrupa sons/stems/mixes num projeto."""
import os
import json
import threading
import functools
from persistencia_galeria import salvar_json
_lock=threading.RLock()
def _locked(fn):
    @functools.wraps(fn)
    def wrapped(*args,**kwargs):
        with _lock:return fn(*args,**kwargs)
    return wrapped
import time

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.join(APP_DIR, "dados_aprendizado")
os.makedirs(DADOS, exist_ok=True)
PROJ = os.path.join(DADOS, "projetos.json")


def _load():
    try:
        with open(PROJ, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"projetos": []}


def _save(d):
    salvar_json(PROJ,d,indent=2)


@_locked
def criar(nome):
    d = _load()
    p = {"id": int(time.time() * 1000) % 100000000, "nome": nome or "Projeto",
         "criado": time.strftime("%d/%m/%Y"), "itens": []}
    d["projetos"].insert(0, p)
    _save(d)
    return p


@_locked
def listar():
    return [{"id": p["id"], "nome": p["nome"], "criado": p["criado"],
             "n": len(p["itens"])} for p in _load()["projetos"]]


@_locked
def obter(pid):
    for p in _load()["projetos"]:
        if p["id"] == pid:
            return p
    return None


@_locked
def add_item(pid, url):
    d = _load()
    for p in d["projetos"]:
        if p["id"] == pid:
            if url not in p["itens"]:
                p["itens"].append(url)
            _save(d)
            return p
    return None


@_locked
def remove_item(pid, url):
    d = _load()
    for p in d["projetos"]:
        if p["id"] == pid:
            p["itens"] = [u for u in p["itens"] if u != url]
            _save(d)
            return p
    return None


@_locked
def apagar(pid):
    d = _load()
    d["projetos"] = [p for p in d["projetos"] if p["id"] != pid]
    _save(d)
    return True
