# -*- coding: utf-8 -*-
"""
cache.py - CACHE INTELIGENTE POR HASH (ORFEU v8).

Se voce pedir exatamente o mesmo processamento, com os mesmos parametros, no
mesmo arquivo de origem - nao ha razao para gastar GPU/CPU de novo. Este modulo
guarda um indice: hash(operacao + parametros + origem) -> arquivo ja gerado.

Uso tipico:
    chave = cache.chave("masterizar", {"tipo": "..."}, src_path)
    pronto = cache.obter(chave)
    if pronto: return pronto
    ... gera o arquivo ...
    cache.guardar(chave, destino, {"op": "masterizar"})

HONESTO: cacheia RESULTADOS DE PROCESSAMENTO DETERMINISTICO (efeitos, DNA,
analise, masterizacao). NAO cacheia geracao criativa que use semente aleatoria,
a menos que a semente entre nos parametros - senao o usuario esperaria variacao
e receberia sempre a mesma coisa. O caller decide o que faz sentido cachear.

Persistencia: dados_aprendizado/cache_index.json (so o indice; os audios ficam
em gerados/ como sempre).
"""

import os
import json
import hashlib
import time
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
IDX = os.path.join(DADOS, "cache_index.json")


def _load():
    try:
        with open(IDX, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save(d):
    salvar_json(IDX,d)


def _assinatura_arquivo(caminho):
    """Assinatura barata do arquivo de origem: tamanho + mtime.
    (Evita ler o arquivo inteiro; se o conteudo mudar, mtime/tamanho mudam.)"""
    try:
        st = os.stat(caminho)
        return "{}:{}".format(int(st.st_size), int(st.st_mtime))
    except Exception:
        return "0:0"


def chave(operacao, parametros, origem=None):
    """Gera a chave de cache determinística para (operacao, parametros, origem)."""
    base = {
        "op": operacao,
        "p": parametros or {},
        "src": _assinatura_arquivo(origem) if origem else None,
    }
    blob = json.dumps(base, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:16]


@_locked
def obter(chave_):
    """Retorna a URL do resultado cacheado se o arquivo ainda existir, senao None."""
    d = _load()
    it = d.get(chave_)
    if not it:
        return None
    url = it.get("url", "")
    # confere que o arquivo fisico ainda existe
    nome = os.path.basename(url)
    caminho = data_path(APP_DIR, "gerados", nome)
    if os.path.exists(caminho):
        it["hits"] = it.get("hits", 0) + 1
        it["ultimo_uso"] = time.time()
        _save(d)
        return url
    # arquivo sumiu -> limpa entrada obsoleta
    d.pop(chave_, None)
    _save(d)
    return None


@_locked
def guardar(chave_, url, meta=None):
    d = _load()
    d[chave_] = {
        "url": url,
        "meta": meta or {},
        "criado": time.time(),
        "ultimo_uso": time.time(),
        "hits": 0,
    }
    _save(d)
    return url


@_locked
def invalidar(chave_):
    d = _load()
    if chave_ in d:
        d.pop(chave_, None)
        _save(d)
        return True
    return False


@_locked
def limpar():
    """Zera o indice (nao apaga os audios, so o mapeamento)."""
    _save({})
    return True


@_locked
def estatisticas():
    d = _load()
    total = len(d)
    hits = sum(it.get("hits", 0) for it in d.values())
    return {"entradas": total, "reaproveitamentos": hits,
            "backend": "hash SHA1 local"}

@_locked
def limpar_contagem():
    n=len(_load())
    _save({})
    return n
