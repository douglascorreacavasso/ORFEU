# -*- coding: utf-8 -*-
"""projetos.py - Central de Projetos (Tela 9). Agrupa sons/stems/mixes num projeto."""
import os
import json
import time

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.join(APP_DIR, "dados_aprendizado")
os.makedirs(DADOS, exist_ok=True)
PROJ = os.path.join(DADOS, "projetos.json")


def _load():
    try:
        with open(PROJ, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"projetos": []}


def _save(d):
    with open(PROJ, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def criar(nome):
    d = _load()
    p = {"id": int(time.time() * 1000) % 100000000, "nome": nome or "Projeto",
         "criado": time.strftime("%d/%m/%Y"), "itens": []}
    d["projetos"].insert(0, p)
    _save(d)
    return p


def listar():
    return [{"id": p["id"], "nome": p["nome"], "criado": p["criado"],
             "n": len(p["itens"])} for p in _load()["projetos"]]


def obter(pid):
    for p in _load()["projetos"]:
        if p["id"] == pid:
            return p
    return None


def add_item(pid, url):
    d = _load()
    for p in d["projetos"]:
        if p["id"] == pid:
            if url not in p["itens"]:
                p["itens"].append(url)
            _save(d)
            return p
    return None


def remove_item(pid, url):
    d = _load()
    for p in d["projetos"]:
        if p["id"] == pid:
            p["itens"] = [u for u in p["itens"] if u != url]
            _save(d)
            return p
    return None


def apagar(pid):
    d = _load()
    d["projetos"] = [p for p in d["projetos"] if p["id"] != pid]
    _save(d)
    return True
