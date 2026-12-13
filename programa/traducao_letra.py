# -*- coding: utf-8 -*-
"""
traducao_letra.py - traducao de LETRA DE MUSICA no ORFEU (30/11/2026, pedido do doug).

Usa um programa de traducao PRONTO e local (Argos Translate, codigo livre, pacotes en/es<->pt em
E:\\MODELOS_AI\\argos_pacotes) - nao e o Orfeu aprendendo a traduzir do zero.
Respeita a construcao da musica:
  - junta as linhas cantadas em FRASES (ate a pontuacao, no maximo 3 linhas) e traduz a frase inteira - o sentido
    nao quebra no meio; depois reparte a traducao no MESMO numero de linhas, pelo tamanho de cada linha;
  - frases que se REPETEM (refrao) sao traduzidas UMA vez e repetidas iguais - o refrao continua refrao;
  - o portugues sai do Brasil: troca formas de Portugal (ti, contigo, "estou a fazer", rapariga...) pelas do Brasil.
A traducao entra no grafo como referencia de fora (modelo_externo_alvo).
"""
import difflib
import os
import re
import unicodedata

os.environ.setdefault("ARGOS_PACKAGES_DIR", r"E:\MODELOS_AI\argos_pacotes")
PROGRAMA = "Argos Translate (codigo livre, local; pacotes OPUS-MT en/es<->pt)"

PT_BR = [
    (r"\bcontigo\b", "com você"), (r"\bti\b", "você"), (r"\btu\b", "você"),
    (r"\bteu\b", "seu"), (r"\btua\b", "sua"), (r"\bteus\b", "seus"), (r"\btuas\b", "suas"),
    (r"\brapariga\b", "garota"), (r"\braparigas\b", "garotas"), (r"\bmiúda\b", "menina"), (r"\bmiúdo\b", "menino"),
    (r"\bcomboio\b", "trem"), (r"\bautocarro\b", "ônibus"), (r"\becrã\b", "tela"), (r"\btelemóvel\b", "celular"),
    (r"\bapanhar\b", "pegar"), (r"\bapanha\b", "pega"), (r"\bfixe\b", "legal"), (r"\bpequeno-almoço\b", "café da manhã"),
    (r"\bequipa\b", "time"), (r"\bfacto\b", "fato"), (r"\bóptimo\b", "ótimo"), (r"\bactual\b", "atual"),
    (r"\bestás\b", "está"), (r"\bés\b", "é"), (r"\btens\b", "tem"), (r"\bpodes\b", "pode"), (r"\bqueres\b", "quer"),
    (r"\bsabes\b", "sabe"), (r"\bvais\b", "vai"), (r"\bfazes\b", "faz"),
]


def _gerundio(m):
    v = m.group(2)
    for fim, ger in (("ar", "ando"), ("er", "endo"), ("ir", "indo"), ("or", "ondo")):
        if v.lower().endswith(fim):
            return m.group(1) + " " + v[: -len(fim)] + ger
    return m.group(0)


def para_brasil(t):
    t = re.sub(r"(^|[.!?]\s+)(\w+?)-(me|te|se|nos)\b", lambda m: m.group(1) + m.group(3).capitalize() + " " + m.group(2).lower(), t)
    t = re.sub(r"\b(\w+?)-(me|te|se|nos)\b", r"\2 \1", t)       # no Brasil o pronome vem antes: "me sinto"
    for a, b in PT_BR:
        t = re.sub(a, b, t, flags=re.I)
    t = re.sub(r"\b(estou|está|estás|estamos|estão|estava|estavam|estive|fico|fica|ficam|continua|continuo|ando|anda|andam)\s+a\s+(\w+)\b",
               _gerundio, t, flags=re.I)
    return t


def _norm(t):
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", t).strip()


def _frases(linhas, secoes=None):
    grupos, atual = [], []
    for i, l in enumerate(linhas):
        atual.append(i)
        troca = secoes is not None and i + 1 < len(linhas) and secoes[i + 1] != secoes[i]    # frase nao atravessa secao
        if re.search(r"[.!?;]$", l.strip()) or len(atual) >= 3 or troca:
            grupos.append(atual)
            atual = []
    if atual:
        grupos.append(atual)
    return grupos


def _repartir(texto, tamanhos):
    """reparte o texto traduzido em len(tamanhos) linhas, proporcional ao numero de palavras de cada linha original."""
    w = texto.split()
    if len(tamanhos) == 1 or not w:
        return [texto] + [""] * (len(tamanhos) - 1)
    tot = sum(tamanhos) or 1
    out, pos, acum = [], 0, 0
    for k, t in enumerate(tamanhos):
        acum += t
        fim = len(w) if k == len(tamanhos) - 1 else max(pos + 1, round(len(w) * acum / tot))
        if k < len(tamanhos) - 1:                      # corta onde a frase respira (virgula/ponto) se estiver perto
            perto = [j for j in range(max(pos + 1, fim - 2), min(len(w) - 1, fim + 2) + 1) if re.search(r"[,.;!?]$", w[j - 1])]
            if perto:
                fim = min(perto, key=lambda j: abs(j - fim))
        out.append(" ".join(w[pos:fim]))
        pos = fim
    return out


def traduzir_linhas(linhas, de, para, secoes=None):
    import argostranslate.translate as T
    out = [""] * len(linhas)
    feitas = []
    for g in _frases(linhas, secoes):
        orig = " ".join(linhas[i].strip() for i in g)
        tr = next((t for o, t in feitas if difflib.SequenceMatcher(None, _norm(o), _norm(orig)).ratio() >= 0.85), None)
        if tr is None:
            tr = T.translate(orig, de, para).strip()
            if para == "pt":
                tr = para_brasil(tr)
            feitas.append((orig, tr))
        for i, parte in zip(g, _repartir(tr, [len(linhas[i].split()) for i in g])):
            out[i] = parte
    return out
