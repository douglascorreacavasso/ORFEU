# -*- coding: utf-8 -*-
"""
sugerir_estilos.py - "✨ ORFEU sugere" de verdade (01/12/2026; antes eram 3 estilos fixos e o "Usar" não fazia nada).

Escolhe os 3 estilos do GRAFO do ORFEU que mais combinam com o que o doug escreveu (descrição + letra), somando:
  - palavras do pedido que aparecem nas regras do estilo (nome, instrumentos, voz, sensação, região, família, parentes);
  - o GOSTO do doug: episódios com nota dele (▲/▼/⭐) que usaram aquele estilo (positivo soma, negativo tira).
Devolve, para cada um, o BPM do meio da faixa (como está hoje no grafo, com as evidências aplicadas), a escala, a legenda
que vai para o motor e o "por quê" em português.
"""
import json
import re
import sqlite3
import unicodedata

import estilos_grafo as EG

VAZIAS = {"de", "da", "do", "das", "dos", "a", "o", "as", "os", "e", "um", "uma", "com", "sem", "para", "pra", "que", "em", "no", "na",
          "musica", "som", "estilo", "voz", "sobre", "bem", "mais", "muito", "uma", "the", "and"}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s)


def _raizes(s):
    return {w[:5] for w in _norm(s).split() if len(w) >= 3 and w not in VAZIAS}


def _gosto(con):
    """estilo -> soma das notas do doug (nota-0,5) nos episódios que usaram o nó do estilo."""
    g = {}
    try:
        for nos, nota in con.execute("SELECT nos, nota FROM gep_episodios WHERE nota IS NOT NULL AND origem!='simulacao_propria'"):
            for n in json.loads(nos or "[]"):
                if n.startswith("orfeu:estilo_"):
                    e = n.split("estilo_", 1)[1]
                    g[e] = g.get(e, 0.0) + (float(nota) - 0.5)
    except Exception:
        pass
    return g


def sugerir(descricao, n=3):
    pedido = _raizes(descricao)
    palavra = {}
    for w in _norm(descricao).split():                    # para mostrar a palavra inteira que o doug escreveu
        if len(w) >= 3 and w not in VAZIAS:
            palavra.setdefault(w[:5], w)
    con = sqlite3.connect(EG.GEP_ARQ if hasattr(EG, "GEP_ARQ") else r"E:\NERAEL_GEP\orfeu.gep.sqlite")
    gosto = _gosto(con)
    con.close()
    cand = []
    for eid, nome in EG.lista():
        r = EG.regras(eid)
        if not r:
            continue
        campos = " ".join([r.get("nome", ""), eid, r.get("familia", ""), r.get("sensacao", ""), r.get("regiao", ""),
                           " ".join(r.get("instrumentos", [])), " ".join(r.get("voz", [])), " ".join(r.get("parentes", []))])
        bate = pedido & _raizes(campos)
        nome_bate = bool(pedido & _raizes(r.get("nome", "") + " " + eid))
        pont = len(bate) + (2.0 if nome_bate else 0.0) + (1.5 * gosto.get(eid, 0.0) if bate else 0.0)   # gosto só desempata o que combina
        if pont <= 0:
            continue
        cand.append((pont, eid, r, sorted(palavra.get(b, b) for b in bate)))
    cand.sort(key=lambda x: -x[0])
    out = []
    for pont, eid, r, bate in cand[:n]:
        pp = EG.para_pedido(eid) or {}
        porque = []
        if bate:
            porque.append("combina com: " + ", ".join(bate[:5]))
        if gosto.get(eid, 0) > 0:
            porque.append("você gostou deste estilo antes")
        out.append({"estilo": eid, "nome": r.get("nome", eid), "bpm": pp.get("bpm"), "bpm_faixa": r.get("bpm"),
                    "escala": pp.get("escala"), "legenda": pp.get("legenda", r.get("nome", eid)),
                    "por_que": "; ".join(porque) or "parecido com o pedido", "pontos": round(pont, 2)})
    return out
