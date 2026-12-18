# -*- coding: utf-8 -*-
"""config.py - Preferencias do ORFEU que persistem e afetam o app."""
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

APP_DIR = os.path.dirname(os.path.abspath(__file__))
from data_root import data_path
DADOS = data_path(APP_DIR, "dados_aprendizado")
os.makedirs(DADOS, exist_ok=True)
CFG = os.path.join(DADOS, "config.json")

DEFAULTS = {
    "voz_padrao": 0,
    "ambiencia_padrao": "Nenhum",
    "formato_padrao": "mp3",
    "previa_ao_vivo": True,
    "qualidade": "alta",
    "motores_off": [],       # ids de motores desativados pelo usuario
    "motor_prioridade": {},  # id -> "alta"/"normal"/"baixa"
}


def _load():
    try:
        with open(CFG, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


@_locked
def obter():
    return {**DEFAULTS, **_load()}


@_locked
def salvar(parcial):
    d = obter()
    d.update(parcial or {})
    salvar_json(CFG,d,indent=2)
    return d
