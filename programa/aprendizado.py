# -*- coding: utf-8 -*-
"""
aprendizado.py - O que faz o estudio "melhorar quanto mais voce usa".

Guarda de forma persistente:
  - PRESETS de voz (voz + energia + tom + velocidade + volume + nome)
  - FEEDBACK (nota) de cada preset -> o app aprende SEU gosto e sugere os melhores
  - DICIONARIO de pronuncia -> voce ensina como falar nomes/palavras dificeis
  - BIBLIOTECA de vozes clonadas -> mais audios da mesma pessoa = clone melhor

Nota honesta: isto e aprendizado de PREFERENCIA e de PRONUNCIA (que funciona de
verdade). O modelo neural em si NAO se re-treina sozinho com o proprio audio;
isso nao e real e pioraria a voz.
"""

import os
import json

APP_DIR = os.path.dirname(os.path.abspath(__file__))
from data_root import data_path
DADOS = data_path(APP_DIR, "dados_aprendizado")
os.makedirs(DADOS, exist_ok=True)
PRESETS_PATH = os.path.join(DADOS, "presets.json")
PRON_PATH = os.path.join(DADOS, "pronuncia.json")
CLONES_PATH = os.path.join(DADOS, "clones.json")


def _load(caminho, padrao):
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def _save(caminho, dados):
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)


# --------------------------------------------------- PRESETS
def carregar_presets():
    return _load(PRESETS_PATH, {})


def salvar_preset(nome, config):
    p = carregar_presets()
    if nome in p:
        config = {**p[nome], **config}  # mantem nota/uso anteriores
    else:
        config.setdefault("nota", 0)
        config.setdefault("usos", 0)
    p[nome] = config
    _save(PRESETS_PATH, p)


def apagar_preset(nome):
    p = carregar_presets()
    if nome in p:
        del p[nome]
        _save(PRESETS_PATH, p)


def dar_feedback(nome, positivo):
    """+1 se gostou, -1 se nao. A nota vai guiando qual e o seu preferido."""
    p = carregar_presets()
    if nome not in p:
        return
    p[nome]["nota"] = p[nome].get("nota", 0) + (1 if positivo else -1)
    p[nome]["usos"] = p[nome].get("usos", 0) + 1
    _save(PRESETS_PATH, p)


def melhor_preset():
    """Retorna (nome, config) do preset com maior nota, ou None."""
    p = carregar_presets()
    if not p:
        return None
    nome = max(p, key=lambda k: p[k].get("nota", 0))
    return nome, p[nome]


# --------------------------------------------------- PRONUNCIA
def carregar_pronuncia():
    return _load(PRON_PATH, {})   # {"como_escreve": "como_falar"}


def ensinar_pronuncia(escrito, falar):
    d = carregar_pronuncia()
    d[escrito] = falar
    _save(PRON_PATH, d)


def aplicar_pronuncia(texto):
    d = carregar_pronuncia()
    for escrito, falar in d.items():
        texto = texto.replace(escrito, falar)
    return texto


# --------------------------------------------------- CLONES
def carregar_clones():
    return _load(CLONES_PATH, {})   # {"nome_pessoa": ["ref1.wav", "ref2.wav"]}


def adicionar_clone(nome, arquivos):
    c = carregar_clones()
    lista = c.get(nome, [])
    for a in arquivos:
        if a not in lista:
            lista.append(a)
    c[nome] = lista
    _save(CLONES_PATH, c)
    return lista
