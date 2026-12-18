# -*- coding: utf-8 -*-
"""
memoria_vetorial.py - BANCO VETORIAL LOCAL (ORFEU v8).

Guarda um vetor numerico (o "_vetor" do DNA sonoro) por audio e permite
busca por SIMILARIDADE: "ache sons parecidos com este", sem depender de
tags escritas a mao.

HONESTO sobre a tecnologia:
  - Se o FAISS estiver instalado, usamos ele (rapido, escala para milhares).
  - Se NAO estiver, cai num fallback em numpy puro (distancia coseno). Para
    uma biblioteca pessoal (centenas/poucos milhares de itens) o fallback e
    perfeitamente usavel; nao vamos forcar o usuario a baixar FAISS.
  - O vetor aqui NAO e um embedding de rede neural (isso exigiria baixar um
    encoder de audio de varios GB). E o proprio DNA SONORO medido - 17
    caracteristicas acusticas reais. Funciona muito bem para "parecido
     acusticamente" (chuva ~ cachoeira ~ chuveiro). Quando/se um encoder
    neural local for plugado, basta trocar a origem do vetor - a busca aqui
    continua igual.

Persistencia: dados_aprendizado/vetores.json  (lista de {url,nome,tipo,vetor})
"""

import os
import json
import math

APP_DIR = os.path.dirname(os.path.abspath(__file__))
from data_root import data_path
DADOS = data_path(APP_DIR, "dados_aprendizado")
os.makedirs(DADOS, exist_ok=True)
BASE = os.path.join(DADOS, "vetores.json")


def _load():
    try:
        with open(BASE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"itens": []}


def _save(d):
    tmp = BASE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, BASE)


def _faiss_ok():
    try:
        import faiss  # noqa
        import numpy  # noqa
        return True
    except Exception:
        return False


def backend_nome():
    return "FAISS" if _faiss_ok() else "numpy (fallback local)"


# ------------------------------------------------------------ escrita
def indexar(url, vetor, nome="", tipo="som"):
    """Adiciona/atualiza o vetor de um audio. vetor = lista de floats."""
    if not vetor:
        return False
    d = _load()
    for it in d["itens"]:
        if it["url"] == url:
            it["vetor"] = vetor
            it["nome"] = nome or it.get("nome", "")
            it["tipo"] = tipo or it.get("tipo", "som")
            _save(d)
            return True
    d["itens"].append({"url": url, "nome": nome, "tipo": tipo, "vetor": vetor})
    _save(d)
    return True


def remover(url):
    d = _load()
    antes = len(d["itens"])
    d["itens"] = [it for it in d["itens"] if it["url"] != url]
    if len(d["itens"]) != antes:
        _save(d)
        return True
    return False


def total():
    return len(_load()["itens"])


def tem(url):
    return any(it["url"] == url for it in _load()["itens"])


# ------------------------------------------------------------ busca
def _coseno(a, b):
    if len(a) != len(b):
        n = min(len(a), len(b))
        a, b = a[:n], b[:n]
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1e-9
    nb = math.sqrt(sum(y * y for y in b)) or 1e-9
    return dot / (na * nb)


def buscar_por_vetor(vetor, k=8, excluir_url=None, tipo=None):
    """Retorna ate k itens mais parecidos: [{url,nome,tipo,similaridade}]."""
    d = _load()
    itens = d["itens"]
    if tipo:
        itens = [it for it in itens if it.get("tipo") == tipo]
    if excluir_url:
        itens = [it for it in itens if it["url"] != excluir_url]
    if not itens:
        return []

    if _faiss_ok() and len(itens) > 50:
        return _buscar_faiss(vetor, itens, k)

    # fallback numpy/python puro
    scored = []
    for it in itens:
        sim = _coseno(vetor, it.get("vetor", []))
        scored.append((sim, it))
    scored.sort(key=lambda x: -x[0])
    out = []
    for sim, it in scored[:k]:
        out.append({"url": it["url"], "nome": it.get("nome", ""),
                    "tipo": it.get("tipo", "som"),
                    "similaridade": int(round(max(0, min(1, sim)) * 100))})
    return out


def _buscar_faiss(vetor, itens, k):
    import numpy as np
    import faiss
    dim = len(vetor)
    mat = np.array([_pad(it.get("vetor", []), dim) for it in itens], dtype="float32")
    # normaliza para usar produto interno como coseno
    faiss.normalize_L2(mat)
    index = faiss.IndexFlatIP(dim)
    index.add(mat)
    q = np.array([_pad(vetor, dim)], dtype="float32")
    faiss.normalize_L2(q)
    sims, idx = index.search(q, min(k, len(itens)))
    out = []
    for sim, i in zip(sims[0], idx[0]):
        if i < 0:
            continue
        it = itens[int(i)]
        out.append({"url": it["url"], "nome": it.get("nome", ""),
                    "tipo": it.get("tipo", "som"),
                    "similaridade": int(round(max(0, min(1, float(sim))) * 100))})
    return out


def _pad(v, dim):
    v = list(v)[:dim]
    if len(v) < dim:
        v = v + [0.0] * (dim - len(v))
    return v


def buscar_por_url(url, k=8):
    """Acha o vetor de um item ja indexado e busca os parecidos com ele."""
    d = _load()
    alvo = next((it for it in d["itens"] if it["url"] == url), None)
    if not alvo:
        return {"erro": "Este audio ainda nao foi indexado (calcule o DNA primeiro)."}
    return {"base": alvo.get("nome", url),
            "parecidos": buscar_por_vetor(alvo["vetor"], k=k, excluir_url=url)}


def misturar(url_a, url_b, peso_a=0.5):
    """Cria um vetor-alvo interpolado entre dois audios e busca o mais proximo.
    Implementa a ideia 'crie algo entre este e aquele' de forma honesta:
    NAO gera audio novo - encontra o item existente mais parecido com a mistura
    dos dois DNAs. (Geracao real dependeria de um motor generativo.)"""
    d = _load()
    a = next((it for it in d["itens"] if it["url"] == url_a), None)
    b = next((it for it in d["itens"] if it["url"] == url_b), None)
    if not a or not b:
        return {"erro": "Preciso do DNA dos dois audios."}
    va, vb = a["vetor"], b["vetor"]
    n = min(len(va), len(vb))
    alvo = [va[i] * peso_a + vb[i] * (1 - peso_a) for i in range(n)]
    return {"alvo": "{}% {} + {}% {}".format(int(peso_a * 100), a.get("nome", "A"),
                                             int((1 - peso_a) * 100), b.get("nome", "B")),
            "parecidos": buscar_por_vetor(alvo, k=8)}
