# -*- coding: utf-8 -*-
"""config.py - Preferencias do ORFEU que persistem e afetam o app."""
import os
import json

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.join(APP_DIR, "dados_aprendizado")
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
    except Exception:
        return {}


def obter():
    return {**DEFAULTS, **_load()}


def salvar(parcial):
    d = obter()
    d.update(parcial or {})
    with open(CFG, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    return d
