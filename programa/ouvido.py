# -*- coding: utf-8 -*-
"""
ouvido.py - OUVIDO v1: o "Ocrota do audio" dentro do Orfeu (17/11/2026).

Pedido do Douglas: antes de compor, clonar ou pegar instrumentos, o Orfeu precisa
do basico - um sistema especializado em identificar sons pontualmente (rastreio e
identificacao), que se autotesta, se autoajusta e se autopercebe em escala
(1 milhao de casos ou mais).

Como funciona (sem modelo baixado):
  1. GERA um caso com resposta conhecida: monta uma batida de um estilo do catalogo
     (grade de bateria do GRAFO, BPM dentro da faixa do estilo) com amostras reais
     das bibliotecas livres (bumbo, caixa, chimbal, triangulo, agogo, pandeiro,
     palmas, shaker...), mais um instrumento harmonico e baixo.
  2. OUVE sem saber a resposta: acha o BPM, a "cabeca" do compasso e, em cada
     semicolcheia, se tocou bumbo, caixa ou chimbal -> reconstroi a grade -> diz
     qual estilo parece.
  3. CONFERE com a resposta: BPM (erro <= 4%), grade por peca (F1) e estilo.
  4. AUTOAJUSTE: os parametros do ouvido (faixas de frequencia, limiares, preferencia
     de BPM) sao variaveis do grafo. Um lote testa variacoes; so fica o que SOBE
     (regra do Douglas). Tudo vira episodio no grafo E:\\NERAEL_GEP\\orfeu.gep.sqlite.

Uso:
  python ouvido.py teste 200            -> mede com os parametros atuais
  python ouvido.py ajustar 50 300       -> 50 rodadas de ajuste, 300 casos cada
  python ouvido.py escala 1000000       -> roda em escala (executor), grava progresso
"""
import os
import sys
import json
import glob
import time
import random

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
BIB = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\BIBLIOTECA_LIVRE"
SR = 22050
PROGRESSO = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\ouvido_progresso.json"
SAIDA = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\TESTES_QUALIDADE\saida"

# ------------------------------------------------------------------------- amostras reais por peca
FONTES = {
    "bumbo": ["vcsl/**/Bass Drum 1/*.wav", "vcsl/**/Bass Drum 2/*.wav", "vsco2/**/drums/bass/*.wav"],
    "caixa": ["vcsl/**/Snare Drum, Modern 1/*.wav", "vcsl/**/Snare Drum, Modern 2/*.wav", "vcsl/**/Snare Drum, Modern 3/*.wav"],
    "chimbal": ["vcsl/**/Hi-Hat Cymbal/*.wav", "vcsl/**/Shaker, Small/*.wav"],
    "palma": ["vcsl/**/Claps/*.wav"],
    "triangulo": ["vcsl/**/Triangles/*.wav"],
    "agogo": ["vcsl/**/Agogo Bells/*.wav", "vcsl/**/Cowbells/*.wav"],
    "pandeiro": ["vcsl/**/Tambourine 1/*.wav", "vcsl/**/Tambourine 2/*.wav"],
    "conga": ["vcsl/**/Conga/*.wav", "vcsl/**/Bongos/*.wav"],
    "harmonia": ["vsco2/**/Upright Piano/*.wav", "vsco2/**/Violin Section/susVib/*.wav", "vsco2/**/Trumpet/sus/*.wav",
                 "vsco2/**/Organ/Loud/*.wav", "vsco2/**/Clarinet/**/*.wav"],
    "baixo": ["vsco2/**/Solo Contrabass/Pizz/*.wav"],
}
# que peca da grade do catalogo vira que amostra
CLASSE = {"bumbo": "bumbo", "caixa": "caixa", "palma": "caixa", "conga": "caixa", "chimbal": "chimbal",
          "triangulo": "chimbal", "pandeiro": "chimbal", "agogo": "chimbal"}
PECA_DA_GRADE = {"bumbo": "bumbo", "bumbo_808": "bumbo", "zabumba_grave": "bumbo", "surdo": "bumbo", "surdo_2": "bumbo",
                 "surdo_1": "bumbo", "surdo_fundo": "bumbo", "tamborzao": "bumbo", "tantan": "bumbo", "alfaia": "bumbo",
                 "caixa": "caixa", "aro_caixa": "caixa", "caixa_palma": "caixa", "palma": "palma", "zabumba_bacalhau": "caixa",
                 "aro_clave": "caixa", "chimbal": "chimbal", "triangulo": "triangulo", "shaker": "chimbal", "agogo": "agogo",
                 "pandeiro": "pandeiro", "tamborim": "agogo", "conga": "conga", "conga_tumbao": "conga", "repique_de_mao": "conga"}
_cache = {}


def _amostras(peca, n=12):
    if peca in _cache:
        return _cache[peca]
    import librosa
    arqs = []
    for pad in FONTES.get(peca, []):
        arqs += glob.glob(os.path.join(BIB, pad), recursive=True)
    random.Random(7).shuffle(arqs)
    out = []
    for a in arqs[:n]:
        try:
            y, _ = librosa.load(a, sr=SR, mono=True, duration=2.5 if peca in ("harmonia", "baixo") else 1.2)
            if np.abs(y).max() > 1e-4:
                ini = int(np.argmax(np.abs(y) > 0.05 * np.abs(y).max()))
                y = y[max(0, ini - int(0.003 * SR)):]               # o ataque comeca no instante certo
                out.append(y / np.abs(y).max())
        except Exception:
            pass
    _cache[peca] = out
    return out


def _estilos_com_grade():
    """Estilos do GRAFO com grade de bateria (o aprendido dos bateristas vence a hipotese)."""
    import estilos_grafo as E
    out = []
    for eid, _ in E.lista():
        r = E.regras(eid)
        if not r:
            continue
        grades = {}
        for peca, g in (r.get("bateria") or {}).items():
            if peca in PECA_DA_GRADE and len(g) in (8, 16):
                grades[peca] = g
        for peca, info in (r.get("bateria_grafo") or {}).items():
            if info.get("origem") == "uso_programa" and info.get("grade") and peca in PECA_DA_GRADE:
                grades[peca] = info["grade"].replace("g", ".")      # aprendido dos bateristas reais
        if any(PECA_DA_GRADE[p] in ("bumbo", "caixa") for p in grades):
            out.append((eid, r["bpm"], r.get("sensacao", "reto"), grades))
    return out


# ------------------------------------------------------------------------- 1. gerar caso (resposta conhecida)
def gerar_caso(rng, estilos, compassos=8, ruido=True):
    eid, (lo, hi), sens, grades = estilos[rng.integers(len(estilos))]
    bpm = float(rng.uniform(lo, hi))
    passo = 60.0 / bpm / 4
    swing = 0.33 if ("swing" in (sens or "") or "shuffle" in (sens or "")) else 0.0
    dur = compassos * 16 * passo + 2.5
    y = np.zeros(int(dur * SR), np.float32)
    verdade = {"estilo": eid, "bpm": bpm, "grades": {}, "pecas": []}
    for peca_cat, grade in grades.items():
        peca = PECA_DA_GRADE[peca_cat]
        amos = _amostras(peca)
        if not amos:
            continue
        g16 = grade * 2 if len(grade) == 8 else grade
        cl = CLASSE.get(peca, peca)
        verdade["grades"][cl] = "".join("x" if (verdade["grades"].get(cl, "." * 16)[i] == "x" or c in "xXo") else "." for i, c in enumerate(g16))
        verdade["pecas"].append(peca)
        s = amos[rng.integers(len(amos))] * float(rng.uniform(0.5, 1.0))
        for c in range(compassos):
            for i, ch in enumerate(g16):
                if ch in "xXog":
                    t = (c * 16 + i) * passo + (swing * passo if (swing and i % 2 == 1) else 0.0)
                    t += float(rng.normal(0, 0.006))                  # humano: nao e maquina
                    k = max(0, int(t * SR))
                    v = (0.35 if ch == "g" else 1.0) * float(rng.uniform(0.8, 1.0))
                    n = min(len(s), len(y) - k)
                    if n > 0:
                        y[k:k + n] += v * s[:n]
    # harmonia: um acorde (nota) por compasso; baixo no tempo 1 e 3
    for peca, vol in (("harmonia", 0.35), ("baixo", 0.4)):
        amos = _amostras(peca)
        if amos and rng.random() < 0.85:
            s = amos[rng.integers(len(amos))]
            for c in range(compassos):
                for t16 in ((0,) if peca == "harmonia" else (0, 8)):
                    k = int((c * 16 + t16) * passo * SR)
                    n = min(len(s), len(y) - k)
                    if n > 0:
                        y[k:k + n] += vol * s[:n]
            verdade["pecas"].append(peca)
    if ruido:
        y += float(rng.uniform(0, 0.01)) * rng.standard_normal(len(y)).astype(np.float32)
    y /= (np.abs(y).max() + 1e-9)
    verdade["inicio"] = 0.0
    verdade["gemeos"] = _gemeos(eid, estilos)
    return y, verdade


_gem = {}


def _gemeos(eid, estilos):
    """Estilos com a MESMA bateria e BPM que se cruza: pelo som da bateria nao da para separar (acerto justo)."""
    if eid in _gem:
        return _gem[eid]
    base = next(e for e in estilos if e[0] == eid)
    def norm(gr):
        out = {}
        for k, g in gr.items():
            pk = PECA_DA_GRADE[k]
            g16 = g * 2 if len(g) == 8 else g
            out[pk] = "".join("x" if c in "xXo" else "." for c in g16)
        return out
    nb = norm(base[3])
    gem = set()
    nb = _norm_grades(base[3])
    for e in estilos:
        ne = _norm_grades(e[3])
        if e[0] != eid and e[1][0] <= base[1][1] and base[1][0] <= e[1][1]                 and _f1(ne.get("bumbo", "."), nb.get("bumbo", ".")) >= 0.85 and _f1(ne.get("caixa", "."), nb.get("caixa", ".")) >= 0.85:
            gem.add(e[0])
    _gem[eid] = gem
    return gem


# ------------------------------------------------------------------------- 2. ouvir (sem saber a resposta)
PARAM_PADRAO = {"corte_grave": 150.0, "corte_agudo": 6000.0, "bpm_centro": 130.0, "bpm_largura": 0.9,
                "limiar_bumbo": 0.15, "limiar_caixa": 0.15, "limiar_chimbal": 0.15}


def _envelopes(y, p):
    import librosa
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=256))
    f = librosa.fft_frequencies(sr=SR, n_fft=1024)
    def banda(a, b):
        m = (f >= a) & (f < b)
        e = np.log1p(10 * S[m].sum(0))
        d = np.maximum(0, np.diff(e, prepend=e[:1]))
        return d / (d.max() + 1e-9)
    return {"bumbo": banda(30, p["corte_grave"]), "caixa": banda(p["corte_grave"] * 1.5, 3500),
            "chimbal": banda(p["corte_agudo"], 11000)}, SR / 256.0


def ouvir(y, p=None, estilos=None):
    p = dict(PARAM_PADRAO, **(p or {}))
    env, fr = _envelopes(y, p)
    total = env["bumbo"] + env["caixa"] + 0.5 * env["chimbal"]
    # BPM: autocorrelacao do envelope x preferencia (log-normal) - os parametros sao aprendidos
    x = total - total.mean()
    nfft = 1 << int(np.ceil(np.log2(2 * len(x))))
    F = np.fft.rfft(x, nfft)
    ac = np.fft.irfft(F * np.conj(F), nfft)[:len(x)]            # autocorrelacao rapida (FFT)
    ac = ac / (ac[0] + 1e-9)
    def acv(lag):                                                # valor entre quadros (interpolado)
        i = int(lag)
        if i + 1 >= len(ac):
            return 0.0
        f = lag - i
        return (1 - f) * ac[i] + f * ac[i + 1]
    grade_bpm = np.arange(50, 220, 0.25)
    nota = []
    for b in grade_bpm:
        lag = 60.0 * fr / b
        sc = acv(lag) + 0.5 * acv(2 * lag) + 0.5 * acv(4 * lag) + 0.25 * acv(lag / 2)     # pente: tempo, 2 e 4 tempos
        pr = np.exp(-0.5 * (np.log2(b / p["bpm_centro"]) / p["bpm_largura"]) ** 2)
        nota.append(sc * pr)
    bpm = float(grade_bpm[int(np.argmax(nota))])
    passo = 60.0 / bpm / 4 * fr                                   # semicolcheia em quadros
    # fase: deslocamento que mais alinha os ataques do grave a grade
    melhor_f, melhor_s = 0.0, -1
    for fase in np.arange(0, passo * 4, 0.5):
        idx = (fase + np.arange(0, (len(total) - fase) / passo) * passo).astype(int)
        idx = idx[idx < len(total)]
        s = env["bumbo"][idx].sum() + 0.5 * env["caixa"][idx].sum()
        if s > melhor_s:
            melhor_s, melhor_f = s, fase
    grades = _grades_por_molde(y, melhor_f, passo, p)
    # cabeca do compasso: gira a grade para o bumbo mais forte cair no passo 0
    b = grades["bumbo"]
    if "x" in b:
        rot = b.index("x")
        grades = {k: v[rot:] + v[:rot] for k, v in grades.items()}
    estilo = None
    if estilos:
        estilo = _parece_estilo(grades, bpm, estilos)
    return {"bpm": round(bpm, 1), "grades": grades, "estilo": estilo}


# ------------------------------------------------------------------------- moldes de cada peca (aprendidos das amostras)
MOLDES_PECAS = ("bumbo", "caixa", "chimbal", "palma", "triangulo", "agogo", "pandeiro", "conga", "harmonia", "baixo")
_moldes = None


def _mel(y):
    import librosa
    M = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=1024, hop_length=256, n_mels=48, fmax=11000)
    return np.log1p(100 * M)


def moldes():
    """Molde espectral do ATAQUE de cada peca (media das amostras reais). Fica no grafo depois do 1o calculo."""
    global _moldes
    if _moldes is not None:
        return _moldes
    W = []
    for peca in MOLDES_PECAS:
        vs = []
        for a in _amostras(peca):
            M = _mel(a[: int(0.25 * SR)])
            d = np.maximum(0, np.diff(M, axis=1, prepend=0))
            vs.append(d[:, :6].max(1))
        v = np.mean(vs, 0) if vs else np.zeros(48)
        W.append(v / (np.linalg.norm(v) + 1e-9))
    _moldes = np.array(W).T          # 48 x pecas
    return _moldes


def _nnls(W, v, it=60):
    h = np.full(W.shape[1], 0.1)
    WtW, Wtv = W.T @ W, W.T @ v
    for _ in range(it):                                   # atualizacao multiplicativa (sempre >= 0)
        h *= Wtv / (WtW @ h + 1e-9)
    return h


def _grades_por_molde(y, fase, passo, p):
    W = moldes()
    M = _mel(y)
    d = np.maximum(0, np.diff(M, axis=1, prepend=M[:, :1]))
    n = int((d.shape[1] - fase) / passo)
    ativ = np.zeros((16, W.shape[1]))
    cont = np.zeros(16)
    for k in range(n):
        i = int(round(fase + k * passo))
        j0, j1 = max(0, i - 1), min(d.shape[1], i + 3)
        if j1 <= j0:
            continue
        ativ[k % 16] += _nnls(W, d[:, j0:j1].max(1))
        cont[k % 16] += 1
    ativ /= np.maximum(cont, 1)[:, None]
    grades = {}
    for peca in ("bumbo", "caixa", "chimbal"):
        a = sum(ativ[:, j] for j, pc in enumerate(MOLDES_PECAS) if CLASSE.get(pc) == peca)
        if a.max() <= 1e-6:
            grades[peca] = "." * 16
            continue
        lo, hi = a.min(), a.max()                          # 2 grupos (tocou / nao tocou) em 1 dimensao
        c0, c1 = lo, hi
        for _ in range(20):
            m = np.abs(a - c1) < np.abs(a - c0)
            if m.all() or (~m).all():
                break
            c0, c1 = a[~m].mean(), a[m].mean()
        sep = c1 / (c0 + 1e-9)
        if sep < p["limiar_" + peca] * 10:                 # grupos parecidos demais: ou toca em tudo ou nada
            grades[peca] = ("x" * 16) if a.mean() > p["limiar_" + peca] * 0.5 * W.shape[1] * 0 + 0.02 else "." * 16
        else:
            grades[peca] = "".join("x" if abs(v - c1) < abs(v - c0) else "." for v in a)
    return grades


def _f1(a, b):
    A = {i for i, c in enumerate(a) if c == "x"}
    B = {i for i, c in enumerate(b) if c == "x"}
    if not A and not B:
        return 1.0
    if not A or not B:
        return 0.0
    return 2 * len(A & B) / (len(A) + len(B))


def _rotas(g):
    return [g[r:] + g[:r] for r in range(0, 16, 4)]


def _norm_grades(gr):
    out = {}
    for k, g in gr.items():
        pk = CLASSE.get(PECA_DA_GRADE[k], PECA_DA_GRADE[k])
        g16 = g * 2 if len(g) == 8 else g
        g16 = "".join("x" if c in "xXo" else "." for c in g16)
        out[pk] = "".join("x" if (out.get(pk, "." * 16)[i] == "x" or c == "x") else "." for i, c in enumerate(g16))
    return out


def _parece_estilo(grades, bpm, estilos):
    """Mesma rotacao para todas as pecas (a cabeca do compasso e uma so) + BPM continuo (quanto mais perto do meio
    da faixa, melhor). 17/11: antes cada peca girava sozinha e estilos errados ganhavam ponto de graca."""
    melhor, nota = None, -1e9
    for eid, (lo, hi), sens, gr in estilos:
        ng = _norm_grades(gr)
        melhor_rot = -1
        for r in range(0, 16, 2):
            s = 0.0
            for peca, g16 in ng.items():
                if peca in grades:
                    h = grades[peca][r:] + grades[peca][:r]
                    s += _f1(h, g16) * (1.5 if peca == "bumbo" else 1.0)
            melhor_rot = max(melhor_rot, s / max(1, len(ng)))
        meio, larg = (lo + hi) / 2, max(4.0, (hi - lo) / 2)
        db = min(abs(bpm - meio), abs(bpm * 2 - meio), abs(bpm / 2 - meio))
        s_bpm = float(np.exp(-0.5 * (db / larg) ** 2))
        total = melhor_rot + 0.6 * s_bpm
        if total > nota:
            melhor, nota = eid, total
    return melhor


# ------------------------------------------------------------------------- 3. conferir
def conferir(ouvido, verdade):
    b, v = ouvido["bpm"], verdade["bpm"]
    bpm_ok = abs(b - v) / v <= 0.04
    bpm_oitava = any(abs(b * k - v) / v <= 0.04 for k in (0.5, 1, 2, 2 / 3, 1.5))
    f1 = {}
    for peca, g in verdade["grades"].items():
        if peca in ouvido["grades"]:
            f1[peca] = max(_f1(r, g) for r in _rotas(ouvido["grades"][peca]))
    est_ok = ouvido.get("estilo") == verdade["estilo"] or ouvido.get("estilo") in verdade.get("gemeos", ())
    return {"bpm_ok": bpm_ok, "bpm_oitava": bpm_oitava, "f1": f1, "estilo_ok": est_ok}


def medir(n, p=None, semente=0, estilos=None, log=print):
    rng = np.random.default_rng(semente)
    estilos = estilos or _estilos_com_grade()
    tot = {"bpm_ok": 0, "bpm_oitava": 0, "estilo_ok": 0, "f1": {}}
    for i in range(n):
        y, v = gerar_caso(rng, estilos)
        o = ouvir(y, p, estilos)
        c = conferir(o, v)
        for k in ("bpm_ok", "bpm_oitava", "estilo_ok"):
            tot[k] += c[k]
        for peca, f in c["f1"].items():
            tot["f1"].setdefault(peca, []).append(f)
    res = {"casos": n, "bpm_exato": round(tot["bpm_ok"] / n, 3), "bpm_com_oitava": round(tot["bpm_oitava"] / n, 3),
           "estilo": round(tot["estilo_ok"] / n, 3), "grade_f1": {k: round(float(np.mean(v)), 3) for k, v in tot["f1"].items()},
           "estilos_possiveis": len(estilos)}
    res["nota"] = round(0.4 * res["bpm_exato"] + 0.3 * float(np.mean(list(res["grade_f1"].values()) or [0])) + 0.3 * res["estilo"], 4)
    return res


# ------------------------------------------------------------------------- 4. autoajuste (so fica o que sobe) + grafo
def _params_do_grafo():
    import sqlite3
    import estilos_grafo as E
    p = dict(PARAM_PADRAO)
    try:
        c = sqlite3.connect("file:" + E.ARQ.replace("\\", "/") + "?mode=ro", uri=True)
        for k in p:
            r = c.execute("SELECT valor FROM gep_variaveis WHERE nome=?", ("ouvido_" + k,)).fetchone()
            if r and r[0] is not None:
                p[k] = float(r[0])
        c.close()
    except Exception:
        pass
    return p


def _gravar(p, res, entrada):
    import estilos_grafo as E
    g, slug = E._gep()
    acao = g.no("ouvido", "OUVIDO: identificar sons pontualmente (BPM, batidas, pecas, estilo)", tipo="acao", camada="ouvido",
                origem="claude_infraestrutura")
    nos = [acao]
    for k, v in p.items():
        nos.append(g.variavel("ouvido_" + k, float(v), de=acao, origem="simulacao_propria"))
    nos.append(g.variavel("ouvido_nota", float(res["nota"]), 0, 1, de=acao, origem="simulacao_propria"))
    ep = g.episodio(entrada=entrada + " " + json.dumps(res, ensure_ascii=False)[:400], nos=nos, origem="simulacao_propria")
    g.feedback(ep, max(0.0, min(1.0, res["nota"])), "autoteste com resposta conhecida", origem="simulacao_propria")
    g.fechar()


def ajustar(rodadas=30, casos=200, log=print):
    p = _params_do_grafo()
    estilos = _estilos_com_grade()
    base = medir(casos, p, semente=1, estilos=estilos)
    log("ponto de partida:", json.dumps(base, ensure_ascii=False))
    rng = np.random.default_rng(int(time.time()))
    for r in range(rodadas):
        novo = dict(p)
        k = list(PARAM_PADRAO)[rng.integers(len(PARAM_PADRAO))]
        novo[k] = float(p[k] * rng.uniform(0.75, 1.3))
        res = medir(casos, novo, semente=1, estilos=estilos)
        if res["nota"] > base["nota"]:
            confirma = medir(casos, novo, semente=2, estilos=estilos)     # confere em casos novos antes de aceitar
            ant = medir(casos, p, semente=2, estilos=estilos)
            if confirma["nota"] > ant["nota"]:
                p, base = novo, res
                log(f"rodada {r}: {k} -> {novo[k]:.3f} SUBIU para {res['nota']} (confirmado {confirma['nota']} > {ant['nota']})")
                _gravar(p, res, f"autoajuste rodada {r}: {k}")
                continue
        log(f"rodada {r}: {k} -> {novo[k]:.3f} nao subiu ({res['nota']} <= {base['nota']}), descartado")
    final = medir(casos * 2, p, semente=99, estilos=estilos)
    _gravar(p, final, "medida final (casos nunca usados no ajuste)")
    log("FINAL em casos novos:", json.dumps(final, ensure_ascii=False))
    os.makedirs(SAIDA, exist_ok=True)
    json.dump({"parametros": p, "final": final}, open(os.path.join(SAIDA, "ouvido_ajuste.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return p, final


def escala(total=1000000, lote=500, log=print):
    """Roda em escala (executor): mede lotes com sementes novas, ajusta 1 parametro por lote, grava progresso."""
    prog = json.load(open(PROGRESSO, encoding="utf-8")) if os.path.exists(PROGRESSO) else {"casos": 0, "lotes": 0, "historico": []}
    p = _params_do_grafo()
    estilos = _estilos_com_grade()
    rng = np.random.default_rng(prog["casos"] + 12345)
    while prog["casos"] < total:
        sem = prog["casos"] + 1000
        base = medir(lote, p, semente=sem, estilos=estilos)
        novo = dict(p)
        k = list(PARAM_PADRAO)[rng.integers(len(PARAM_PADRAO))]
        novo[k] = float(p[k] * rng.uniform(0.85, 1.18))
        res = medir(lote, novo, semente=sem, estilos=estilos)
        if res["nota"] > base["nota"]:
            p, base = novo, res
            _gravar(p, res, f"escala: {k} subiu")
        prog["casos"] += 2 * lote
        prog["lotes"] += 1
        prog["historico"] = (prog["historico"] + [{"casos": prog["casos"], "nota": base["nota"], "bpm": base["bpm_exato"],
                                                   "estilo": base["estilo"], "f1": base["grade_f1"]}])[-500:]
        json.dump(prog, open(PROGRESSO, "w", encoding="utf-8"), ensure_ascii=False)
        log(time.strftime("%H:%M"), prog["casos"], "casos, nota", base["nota"])
    open(PROGRESSO.replace("progresso.json", "FIM.txt"), "w").write(json.dumps(base))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "teste":
        print(json.dumps(medir(int(sys.argv[2]) if len(sys.argv) > 2 else 100, _params_do_grafo()), ensure_ascii=False, indent=1))
    elif cmd == "ajustar":
        ajustar(int(sys.argv[2]) if len(sys.argv) > 2 else 30, int(sys.argv[3]) if len(sys.argv) > 3 else 200)
    elif cmd == "escala":
        escala(int(sys.argv[2]) if len(sys.argv) > 2 else 1000000)
    else:
        print(__doc__)
