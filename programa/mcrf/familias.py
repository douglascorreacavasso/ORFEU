# -*- coding: utf-8 -*-
"""SUTIL · as 8 famílias de teste (lista fixa, tela 05). Claude, 20/11/2026.
Cada teste devolve um dicionário com a frase em português, quantas linhas sustentam o achado (N),
a chance de acaso pelo embaralhamento (p) e os dados para o gráfico. O ajuste por muitos testes é feito depois, em analise.py.
F1 repetição curta · F2 coocorrência rara · F3 intervalo regular · F4 subgrupo diferente · F5 tendência no tempo
F6 relação entre colunas (com o teste de tirar 1 linha) · F7 fórmula curta (+ variável fantasma) · F8 defeito que se repete"""
import math
import numpy as np
from .acaso import p_embaralhado, rank as _rank, corr as _corr, n_efetivo   # núcleo comum com o MCR

NOMES = {'F1': 'repetição curta', 'F2': 'coocorrência rara', 'F3': 'intervalo regular', 'F4': 'subgrupo diferente',
         'F5': 'tendência no tempo', 'F6': 'relação entre colunas', 'F7': 'fórmula curta', 'F8': 'defeito que se repete'}
MIN_CASOS = 5


def _autocorr1(v):
    if len(v) < 4: return 0.0
    v = v - v.mean(); d = v @ v
    return float((v[:-1] @ v[1:]) / d) if d > 0 else 0.0


def _p_normal(z):
    return math.erfc(abs(z) / math.sqrt(2))


def _null_spearman(n, m, rng):
    base = np.arange(n, dtype=float); base -= base.mean()
    P = np.argsort(rng.random((m, n)), axis=1).astype(float); P -= P.mean(1, keepdims=True)
    return np.abs(P @ base) / (base @ base)


def _resultado(fam, titulo, frase, n, estat, p, colunas, grafico=None, tipo='padrao', extra=None):
    return dict(familia=fam, nome_familia=NOMES[fam], titulo=titulo, frase=frase, n=int(n), estat=float(estat), p=float(p),
                colunas=list(colunas), grafico=grafico or {}, tipo=tipo, extra=extra or {})


# ---------------------------------------------------------------- F6 relação entre colunas
def f6_relacoes(cols, m, rng, ordem_tempo=True):
    out = []; nulos = {}
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            a, b = cols[i]['valores'], cols[j]['valores']; ok = np.isfinite(a) & np.isfinite(b); n = int(ok.sum())
            if n < 8: continue
            x, y = a[ok], b[ok]
            if np.ptp(x) == 0 or np.ptp(y) == 0: continue
            r = _corr(_rank(x), _rank(y))
            if n not in nulos: nulos[n] = _null_spearman(n, m, rng)
            p = p_embaralhado(abs(r), nulos[n])
            # vizinhos no tempo: duas colunas que mudam devagar parecem ligadas sem estar (n efetivo de Bartlett)
            ra, rb = _autocorr1(x), _autocorr1(y); f = (1 - ra * rb) / (1 + ra * rb) if ordem_tempo else 1.0
            n_ef = n_efetivo(ra, rb, n) if ordem_tempo else float(n)
            p_viz = _p_normal(r * math.sqrt(n_ef - 1))
            p = max(p, p_viz)
            # tirar 1 linha: o achado some?
            some = None
            if n <= 400 and p < 0.05:
                rr = []
                for k in range(n):
                    msk = np.ones(n, bool); msk[k] = False
                    rr.append(_corr(_rank(x[msk]), _rank(y[msk])))
                rr = np.array(rr); k = int(np.argmin(np.abs(rr)))
                lim = 1.96 / math.sqrt(n - 2)
                if abs(rr[k]) < lim or np.sign(rr[k]) != np.sign(r): some = int(np.flatnonzero(ok)[k]) + 2
            sentido = 'sobe junto com' if r > 0 else 'desce quando sobe'
            frase = f'"{cols[j]["nome"]}" {sentido} "{cols[i]["nome"]}" (força {abs(r):.2f} de 0 a 1, contando por posição).'
            if some: frase += f' Some quando se tira a linha {some}: um ponto decide tudo.'
            if f < 0.5: frase += ' As duas mudam devagar no tempo; a conta já desconta isso.'
            amostra = np.linspace(0, n - 1, min(n, 300)).astype(int)
            out.append(_resultado('F6', f'{cols[i]["nome"]} × {cols[j]["nome"]}', frase, n, abs(r), 1.0 if some else p,
                                  [cols[i]['nome'], cols[j]['nome']], dict(tipo='pontos', x=x[amostra].tolist(), y=y[amostra].tolist(),
                                  rx=cols[i]['nome'], ry=cols[j]['nome']), extra=dict(r=r, some_linha=some, n_efetivo=round(n_ef, 1))))
    return out


# ---------------------------------------------------------------- F5 tendência no tempo
def f5_tendencia(cols, ordem):
    out = []
    for c in cols:
        v = c['valores'][ordem]; ok = np.isfinite(v); n = int(ok.sum())
        if n < 10 or np.ptp(v[ok]) == 0: continue
        t = np.arange(len(v))[ok]; y = v[ok]
        r = _corr(_rank(t.astype(float)), _rank(y))
        coef = np.polyfit(t, y, 1); res = y - np.polyval(coef, t)
        r1 = 0.0 if res.std() < 1e-9 * (y.std() + 1e-12) else _autocorr1(res)     # reta perfeita: não há sobra para medir vizinhos
        n_ef = max(4.0, n * (1 - r1) / (1 + r1)) if r1 > 0 else float(n)
        p = _p_normal(r * math.sqrt(n_ef - 1))
        frase = f'"{c["nome"]}" {"sobe" if r > 0 else "desce"} ao longo do tempo (força {abs(r):.2f}); ' \
                f'leituras vizinhas parecidas contam como menos dados ({n} viram {n_ef:.0f}).'
        passo = max(1, n // 300)
        out.append(_resultado('F5', f'tendência de {c["nome"]}', frase, n, abs(r), p, [c['nome']],
                              dict(tipo='linha', y=y[::passo].tolist(), rotulo=c['nome']), extra=dict(r=r, n_efetivo=round(n_ef, 1))))
    return out


# ---------------------------------------------------------------- F4 subgrupo diferente
def f4_subgrupos(cats, nums, m, rng):
    out = []
    for c in cats:
        vals = np.array(c['valores'], dtype=object)
        grupos = [g for g in sorted(set(vals)) if g and (vals == g).sum() >= MIN_CASOS]
        if len(grupos) < 2: continue
        for y in nums:
            ok = np.isfinite(y['valores']) & np.array([bool(v) for v in vals]); n = int(ok.sum())
            if n < 2 * MIN_CASOS: continue
            Y = y['valores'][ok]; G = vals[ok]
            gs = [g for g in grupos if (G == g).sum() >= MIN_CASOS and (G != g).sum() >= MIN_CASOS]
            if not gs: continue
            H = np.column_stack([(G == g).astype(float) for g in gs]); ng = H.sum(0); s = Y.std() or 1.0

            def estat(Yv):
                tot = Yv.sum(-1, keepdims=True) if Yv.ndim > 1 else Yv.sum()
                sg = Yv @ H; mg = sg / ng; mr = (tot - sg) / (n - ng)
                return np.abs(mg - mr) / (s * np.sqrt(1 / ng + 1 / (n - ng)))
            e = estat(Y); k = int(np.argmax(e))
            P = np.array([rng.permutation(Y) for _ in range(m)])
            nulo = estat(P).max(1)
            p = p_embaralhado(e[k], nulo)
            mg = Y[G == gs[k]].mean(); mr = Y[G != gs[k]].mean(); nk = int(ng[k])
            frase = f'Quando "{c["nome"]}" = "{gs[k]}" ({nk} linhas), "{y["nome"]}" fica em média {mg:.4g}, contra {mr:.4g} no resto.'
            out.append(_resultado('F4', f'{y["nome"]} por {c["nome"]}', frase, nk, e[k], p, [c['nome'], y['nome']],
                                  dict(tipo='barras', rotulos=[str(g) for g in gs], valores=[float(Y[G == g].mean()) for g in gs], rotulo=y['nome'])))
    return out


# ---------------------------------------------------------------- F2 coocorrência rara (duas colunas de texto)
def f2_coocorrencia(cats, m, rng):
    out = []
    for i in range(len(cats)):
        for j in range(i + 1, len(cats)):
            a = np.array(cats[i]['valores'], dtype=object); b = np.array(cats[j]['valores'], dtype=object)
            ok = np.array([bool(x) and bool(y) for x, y in zip(a, b)]); n = int(ok.sum())
            if n < 20: continue
            ua, ca = np.unique(a[ok], return_inverse=True); ub, cb = np.unique(b[ok], return_inverse=True)
            ka, kb = len(ua), len(ub)
            if ka < 2 or kb < 2: continue
            esp = np.outer(np.bincount(ca, minlength=ka), np.bincount(cb, minlength=kb)) / n

            def estat(cb_):
                obs = np.bincount(ca * kb + cb_, minlength=ka * kb).reshape(ka, kb)
                z = (obs - esp) / np.sqrt(esp + 1e-9); z[obs < MIN_CASOS] = 0; return z, obs
            z, obs = estat(cb); idx = np.unravel_index(np.argmax(z), z.shape)
            nulo = [estat(rng.permutation(cb))[0].max() for _ in range(m)]
            p = p_embaralhado(z[idx], nulo)
            frase = f'"{cats[i]["nome"]}" = "{ua[idx[0]]}" junto com "{cats[j]["nome"]}" = "{ub[idx[1]]}" aparece {int(obs[idx])} vezes; ' \
                    f'o acaso daria cerca de {esp[idx]:.1f}.'
            out.append(_resultado('F2', f'{ua[idx[0]]} com {ub[idx[1]]}', frase, int(obs[idx]), z[idx], p, [cats[i]['nome'], cats[j]['nome']],
                                  dict(tipo='barras', rotulos=['visto', 'acaso'], valores=[int(obs[idx]), float(esp[idx])], rotulo='vezes')))
    return out


# ---------------------------------------------------------------- F3 intervalo regular (texto que volta em ritmo fixo)
def f3_intervalo(cats, ordem, m, rng):
    out = []
    for c in cats:
        vals = np.array(c['valores'], dtype=object)[ordem]
        contagem = {g: int((vals == g).sum()) for g in set(vals) if g}
        for g, k in sorted(contagem.items(), key=lambda kv: -kv[1])[:15]:
            if k < MIN_CASOS or k > len(vals) * 0.5: continue
            pos = np.flatnonzero(vals == g); gaps = np.diff(pos)
            cv = gaps.std() / gaps.mean()
            nulo = []
            for _ in range(m):
                pp = np.sort(rng.choice(len(vals), k, replace=False)); gg = np.diff(pp); nulo.append(-(gg.std() / gg.mean()))
            p = p_embaralhado(-cv, nulo)
            frase = f'"{g}" (em "{c["nome"]}") volta a cada {gaps.mean():.1f} linhas em média, com pouca variação ({k} vezes; intervalos {", ".join(map(str, gaps[:8]))}{"…" if len(gaps) > 8 else ""}).'
            out.append(_resultado('F3', f'ritmo de {g}', frase, k, -cv, p, [c['nome']], dict(tipo='barras', rotulos=[str(i + 1) for i in range(len(gaps))],
                                  valores=gaps.tolist(), rotulo='intervalo')))
    return out


# ---------------------------------------------------------------- F1 repetição curta
def _simbolos(c, ordem):
    if c['tipo'] in ('numero',):
        v = c['valores'][ordem]; ok = np.isfinite(v)
        if ok.sum() < 12: return None, None
        q1, q2 = np.nanquantile(v, [1 / 3, 2 / 3])
        s = np.where(v <= q1, 0, np.where(v <= q2, 1, 2)); s[~ok] = 3; return s, ['baixo', 'médio', 'alto', 'falta']
    vals = np.array(c['valores'], dtype=object)[ordem]; u = sorted(set(vals))
    if len(u) > 12: return None, None
    mp = {x: i for i, x in enumerate(u)}; return np.array([mp[x] for x in vals]), [str(x) or 'vazio' for x in u]


def f1_repeticao(cols, ordem, m, rng):
    out, pulados = [], []
    for c in cols:
        s, rot = _simbolos(c, ordem)
        if s is None: continue
        if abs(_autocorr1(s.astype(float))) > 0.2:
            pulados.append(c['nome']); continue
        B = int(s.max()) + 1
        for k in (3, 4, 5):
            if len(s) < 4 * k: continue
            pot = B ** np.arange(k)

            def maior(sv):
                cod = np.lib.stride_tricks.sliding_window_view(sv, k) @ pot
                varios = np.lib.stride_tricks.sliding_window_view(sv, k)
                bom = varios.max(1) != varios.min(1)       # sequência toda igual não é desenho
                cont = np.bincount(cod[bom], minlength=B ** k) if bom.any() else np.zeros(1)
                return cont.max(), int(cont.argmax())
            obs, cod = maior(s)
            if obs < 3: continue
            nulo = [maior(rng.permutation(s))[0] for _ in range(m)]
            p = p_embaralhado(obs, nulo)
            seq = [rot[(cod // B ** i) % B] for i in range(k)]
            frase = f'Em "{c["nome"]}", a sequência {" → ".join(seq)} aparece {int(obs)} vezes; em tabelas embaralhadas o normal é até {np.quantile(nulo, 0.95):.0f}.'
            out.append(_resultado('F1', f'sequência em {c["nome"]}', frase, int(obs), obs, p, [c['nome']],
                                  dict(tipo='barras', rotulos=['visto', 'acaso (95%)'], valores=[int(obs), float(np.quantile(nulo, 0.95))], rotulo='vezes'),
                                  extra=dict(sequencia=seq, k=k)))
    return out, pulados


# ---------------------------------------------------------------- F7 fórmula curta + variável fantasma
def _expressoes(nums):
    E, nomes = [], []
    for i, a in enumerate(nums):
        E.append(a['valores']); nomes.append((a['nome'],))
    for i in range(len(nums)):
        for j in range(len(nums)):
            if i == j: continue
            a, b = nums[i]['valores'], nums[j]['valores']
            if i < j:
                E.append(a + b); nomes.append((nums[i]['nome'], '+', nums[j]['nome']))
                E.append(a * b); nomes.append((nums[i]['nome'], '×', nums[j]['nome']))
            E.append(a - b); nomes.append((nums[i]['nome'], '−', nums[j]['nome']))
            with np.errstate(divide='ignore', invalid='ignore'):
                E.append(np.where(np.abs(b) > 1e-12, a / b, np.nan)); nomes.append((nums[i]['nome'], '÷', nums[j]['nome']))
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            for k in range(j + 1, len(nums)):
                E.append(nums[i]['valores'] + nums[j]['valores'] + nums[k]['valores']); nomes.append((nums[i]['nome'], '+', nums[j]['nome'], '+', nums[k]['nome']))
    return np.column_stack(E), nomes


def _r2_prova(Y, E, treino):
    """Y: (m, n) ou (n,). Ajusta y = α + β·expr no treino e mede R² na prova, para todas as expressões de uma vez."""
    Y = np.atleast_2d(Y); te = ~treino
    Et, Ep = E[treino], E[te]; mt = Et.mean(0); vt = ((Et - mt) ** 2).sum(0) + 1e-12
    yt = Y[:, treino]; my = yt.mean(1, keepdims=True)
    beta = ((yt - my) @ (Et - mt)) / vt; alfa = my - beta * mt
    yp = Y[:, te]; nt = yp.shape[1]
    S_yy = (yp ** 2).sum(1, keepdims=True); S_y = yp.sum(1, keepdims=True); S_yE = yp @ Ep
    S_E = Ep.sum(0); S_EE = (Ep ** 2).sum(0)
    sse = S_yy - 2 * alfa * S_y - 2 * beta * S_yE + nt * alfa ** 2 + 2 * alfa * beta * S_E + beta ** 2 * S_EE
    sst = S_yy - S_y ** 2 / nt + 1e-12
    return 1 - sse / sst, alfa, beta


def f7_formulas(nums, m, rng, max_colunas=12):
    out = []
    nums = [c for c in nums if np.isfinite(c['valores']).all() and np.ptp(c['valores']) > 0]
    nums = sorted(nums, key=lambda c: -np.std(c['valores']) / (abs(np.mean(c['valores'])) + 1e-9))[:max_colunas]
    if len(nums) < 2: return out
    n = len(nums[0]['valores'])
    if n < 12: return out
    treino = np.arange(n) < int(n * 0.7); ja = set()
    for alvo in range(len(nums)):
        outros = [c for k, c in enumerate(nums) if k != alvo]
        E, nomes = _expressoes(outros); boa = np.isfinite(E).all(0) & (E.std(0) > 0); E, nomes = E[:, boa], [x for x, b in zip(nomes, boa) if b]
        y = nums[alvo]['valores']
        r2, alfa, beta = _r2_prova(y, E, treino); r2 = r2[0]
        simples = max([r2[k] for k, nm in enumerate(nomes) if len(nm) == 1] or [0])
        k = int(np.argmax(r2)); escala = np.abs(y).mean() + 1e-9
        # fórmula exata na maioria das linhas? (ajuste que ignora as linhas que fogem: base do teste de variável fantasma)
        exata_k, a, b = None, 0.0, 0.0
        tol = 1e-6 * escala + 1e-9
        for kk in np.argsort(-r2)[:8]:
            e = E[:, kk]; melhor = (0, 0.0, 0.0)
            for _ in range(40):            # sorteia 2 linhas, tira a reta que passa por elas e conta quantas linhas caem EXATAMENTE nela
                i, j = rng.choice(n, 2, replace=False)
                if abs(e[i] - e[j]) < 1e-12: continue
                bb = (y[i] - y[j]) / (e[i] - e[j]); aa = y[i] - bb * e[i]
                c = int((np.abs(y - aa - bb * e) < tol).sum())
                if c > melhor[0]: melhor = (c, aa, bb)
            if melhor[0] >= 0.5 * n:
                exata_k, a, b = int(kk), float(melhor[1]), float(melhor[2]); break
        melhora = len(nomes[k]) > 1 and r2[k] >= simples + 0.05
        if not melhora and exata_k is None: continue      # só fórmula que melhora sobre uma coluna sozinha (ou que é exata)
        if exata_k is not None: k = exata_k
        else: a, b = float(alfa[0, k]), float(beta[0, k])
        par = frozenset([nums[alvo]['nome']] + [x for x in nomes[k] if x not in '+−×÷'])
        if par in ja: continue            # "A = resultado − 20" é a mesma conta que "resultado = A + 20"
        ja.add(par)
        P = np.array([rng.permutation(y) for _ in range(min(m, 99))])
        nulo = _r2_prova(P, E, treino)[0].max(1)
        p = p_embaralhado(max(r2[k], 0), nulo)
        expr = ' '.join(nomes[k])
        pred = a + b * E[:, k]; res = y - pred
        frase = f'"{nums[alvo]["nome"]}" ≈ {a:+.4g} {b:+.4g} × ({expr}); acerta {r2[k] * 100:.1f}% da variação em linhas que não foram usadas para achar a fórmula (uma coluna sozinha: {max(simples, 0) * 100:.1f}%).'
        extra = dict(expr=expr, alfa=a, beta=b, r2_prova=float(r2[k]))
        # fantasma: a fórmula é exata na maioria das linhas e erra por um valor fixo nas outras?
        exata = np.abs(res) < 1e-6 * escala + 1e-9
        if exata.mean() >= 0.5: frase += f' A conta fecha EXATA em {int(exata.sum())} de {n} linhas.'
        if 0.5 <= exata.mean() < 1.0:
            sobra = np.round(res[~exata], 6); valores = np.unique(sobra)
            if len(valores) <= 3:
                linhas = np.flatnonzero(~exata) + 1; d = np.diff(linhas)
                ritmo = f'; acontece a cada {d[0]} linhas' if len(d) >= 2 and np.all(d == d[0]) else ''
                extra['fantasma'] = dict(valores=valores.tolist(), linhas=linhas.tolist()[:30], ritmo=ritmo)
                frase += f' Nas linhas {", ".join(map(str, linhas[:10]))} sobra sempre {", ".join(f"{v:+g}" for v in valores)}{ritmo}: ' \
                         f'pode faltar uma variável que não está na tabela (VARIÁVEL FANTASMA: hipótese, nunca dado; só vale se prever linhas novas).'
        out.append(_resultado('F7', f'fórmula para {nums[alvo]["nome"]}', frase, n, r2[k], p,
                              [nums[alvo]['nome']] + [x for x in nomes[k] if x not in '+−×÷'],
                              dict(tipo='pontos', x=pred[::max(1, n // 300)].tolist(), y=y[::max(1, n // 300)].tolist(), rx='fórmula', ry=nums[alvo]['nome']),
                              extra=extra))
    return out


# ---------------------------------------------------------------- F8 defeito que se repete (checagem direta, sem acaso)
def f8_defeitos(tab):
    out = []
    linhas = list(zip(*[c['bruto'] for c in tab.colunas]))
    vistos, dup = {}, []
    for k, l in enumerate(linhas):
        chave = tuple(str(x) for x in l)
        if chave in vistos: dup.append((vistos[chave] + 2, k + 2))
        else: vistos[chave] = k
    if dup:
        out.append(_resultado('F8', 'linhas repetidas', f'{len(dup)} linha(s) iguais a outra linha inteira (ex.: {", ".join(f"{a} e {b}" for a, b in dup[:4])}). Cópia?',
                              len(dup), len(dup), 0.0, [], tipo='defeito', extra=dict(pares=dup[:50])))
    quase = []
    for k in range(1, len(linhas)):
        dif = [j for j, (a, b) in enumerate(zip(linhas[k], linhas[k - 1])) if str(a) != str(b)]
        if len(dif) == 1 and len(linhas[k]) >= 4: quase.append(k + 2)
    if len(quase) >= 3:
        out.append(_resultado('F8', 'quase repetidas', f'{len(quase)} linhas repetem a anterior com só uma célula trocada (linhas {", ".join(map(str, quase[:8]))}). Pode ser cópia com correção à mão.',
                              len(quase), len(quase), 0.0, [], tipo='defeito', extra=dict(linhas=quase[:50])))
    for c in tab.colunas:
        if c['tipo'] != 'numero': continue
        v = c['valores']; f = v[np.isfinite(v)]
        if len(f) < 10: continue
        med = np.median(np.abs(f))
        if med <= 0: continue
        for fator in (1000, 100, 10):
            k = np.flatnonzero(np.isfinite(v) & (np.abs(v) >= 0.7 * fator * med) & (np.abs(v) <= 1.4 * fator * med))
            if 0 < len(k) <= max(3, len(f) // 20):
                out.append(_resultado('F8', f'{c["nome"]} ×{fator}', f'"{c["nome"]}": {len(k)} valor(es) cerca de {fator}× o normal (linhas {", ".join(str(i + 2) for i in k[:6])}). Vírgula ou unidade trocada?',
                                      len(k), fator, 0.0, [c['nome']], tipo='defeito', extra=dict(linhas=(k + 2).tolist()[:50])))
                break
    for c in tab.colunas:
        if c['tipo'] != 'data': continue
        v = c['valores']; f = v[np.isfinite(v)]
        if len(f) < 10: continue
        d = np.diff(f); volta = np.flatnonzero(d < 0); sobe = (d > 0).sum()
        if 0 < len(volta) <= max(2, len(d) // 20) and sobe > len(d) * 0.7:
            out.append(_resultado('F8', f'{c["nome"]} fora de ordem', f'"{c["nome"]}" vai sempre para a frente, menos em {len(volta)} ponto(s) (perto das linhas {", ".join(str(i + 3) for i in volta[:5])}). Data trocada (dia/mês)?',
                                  len(volta), len(volta), 0.0, [c['nome']], tipo='defeito'))
    return out
