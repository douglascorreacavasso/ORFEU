# -*- coding: utf-8 -*-
"""
vozes.py - Vozes criadas no Laboratorio.
Cada voz criada e uma cadeia de efeitos (tom/corpo/brilho/eco...) com nome.
Vira acervo do ORFEU: reusavel na Locucao e na mixagem.
"""
import os
import json

APP_DIR = os.path.dirname(os.path.abspath(__file__))
from data_root import data_path
DADOS = data_path(APP_DIR, "dados_aprendizado")
os.makedirs(DADOS, exist_ok=True)
VOZ = os.path.join(DADOS, "vozes_criadas.json")


def _load():
    try:
        with open(VOZ, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save(d):
    with open(VOZ, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def salvar(nome, params):
    d = _load()
    d[nome] = params
    _save(d)
    return d[nome]


def obter(nome):
    return _load().get(nome)


def listar():
    return _load()
