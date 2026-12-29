"""Régua do acaso do MCRF. No programa original estas contas vêm do núcleo comum com o MCR
(_NUCLEO_MCR/mcr_nucleo.py), que fica fora do repositório; aqui estão as que as famílias usam."""
import numpy as np


def rng(semente=0):
    return np.random.default_rng(semente)


def p_embaralhado(obs, nulo):
    """Quantas tabelas embaralhadas chegam ao mesmo valor. O +1 impede chance zero."""
    nulo = np.asarray(nulo, float)
    return float((1 + np.sum(nulo >= obs - 1e-12)) / (1 + len(nulo)))


def bh(ps):
    """Benjamini-Hochberg: todos os testes feitos entram na conta."""
    p = np.asarray(ps, float)
    n, o = len(p), np.argsort(p)
    q = np.minimum.accumulate((p[o] * n / np.arange(1, n + 1))[::-1])[::-1]
    r = np.empty(n)
    r[o] = np.minimum(q, 1)
    return r


def rank(v):
    v = np.asarray(v, float)
    _, inv, cont = np.unique(v, return_inverse=True, return_counts=True)
    fim = np.cumsum(cont)
    return (fim - (cont - 1) / 2)[inv]


def corr(a, b):
    a, b = a - np.mean(a), b - np.mean(b)
    d = np.sqrt((a @ a) * (b @ b))
    return float(a @ b / d) if d > 0 else 0.0


def n_efetivo(ra, rb, n):
    return max(4.0, min(float(n), n * (1 - ra * rb) / (1 + ra * rb)))
