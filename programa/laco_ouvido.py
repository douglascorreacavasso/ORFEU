# -*- coding: utf-8 -*-
"""
laco_ouvido.py - laco automatico de critica e refacao do OUVIDO do Orfeu (17/11/2026, Claude, infraestrutura).

Pedido do Douglas: varios criticos "tacando pau", o programa retestando, refazendo e aprendendo sem parar,
rodando sozinho pelo executor. Usa o MOTOR DE CRITICOS do VID&A (nucleo\\criticos.py: Critico, Banca; nucleo\\laco.py:
Laco) - nao cria outro.

Cada ciclo: muda 1 a 3 parametros do OUVIDO, ouve um lote de casos NOVOS com resposta conhecida (batidas de estilos
do catalogo com amostras reais), e a banca de 17 criticos julga. So fica o que sobe. O melhor conjunto de parametros vira
variavel do grafo E:\\NERAEL_GEP\\orfeu.gep.sqlite (origem simulacao_propria) e passa a ser o que o Orfeu usa.

Uso: python laco_ouvido.py [--ciclos 20] [--casos 120]
Parar com calma: criar E:\\ORFEU_TRABALHO\\laco_ouvido\\PARAR.txt
"""
import json
import os
import sys
import time
import types

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
VIDA = r"C:\Users\Douglas\Downloads\VIDA - Criar Videos"
if "cv2" not in sys.modules:
    try:
        import cv2  # noqa: F401
    except Exception:
        sys.modules["cv2"] = types.ModuleType("cv2")     # Critico/Banca/Laco nao usam o OpenCV (so os criticos de video)
sys.path.insert(0, VIDA)
from nucleo.criticos import Critico, Banca  # noqa: E402
from nucleo.laco import Laco  # noqa: E402
import ouvido as O  # noqa: E402

PASTA = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\laco_ouvido"
PARAR = os.path.join(PASTA, "PARAR.txt")

ESPACO = {
    "corte_grave": ("real", 80.0, 300.0), "corte_agudo": ("real", 3000.0, 9000.0),
    "bpm_centro": ("real", 80.0, 160.0), "bpm_largura": ("real", 0.3, 2.0),
    "limiar_bumbo": ("real", 0.05, 0.6), "limiar_caixa": ("real", 0.05, 0.6), "limiar_chimbal": ("real", 0.05, 0.6),
}


# ------------------------------------------------------------------ gerar = ouvir um lote de casos novos
def gerar_factory(casos):
    estilos = O._estilos_com_grade()
    cont = {"n": 0}

    def gerar(params, saida):
        cont["n"] += 1
        rng = np.random.default_rng(int(time.time() * 1000) % (2 ** 31))     # casos NOVOS a cada ciclo
        lin = []
        t0 = time.time()
        for _ in range(casos):
            ruidoso = rng.random() < 0.3
            y, v = O.gerar_caso(rng, estilos)
            if ruidoso:
                y = y + 0.05 * rng.standard_normal(len(y)).astype(np.float32)
            o = O.ouvir(y, params, estilos)
            c = O.conferir(o, v)
            lin.append({"estilo": v["estilo"], "bpm": v["bpm"], "bpm_ouvido": o["bpm"], "ok": c, "ruido": ruidoso,
                        "brasil": v["estilo"] in BRASIL, "swing": any(k in (next(e[2] for e in estilos if e[0] == v["estilo"]) or "")
                                                                     for k in ("swing", "shuffle"))})
        seg = time.time() - t0
        reais = []                                  # prova REAL: percussao brasileira com BPM anotado por humanos (BRID)
        import librosa
        for cam, ver in [BRID[i] for i in rng.choice(len(BRID), min(12, len(BRID)), replace=False)] if BRID else []:
            yb, _ = librosa.load(cam, sr=O.SR, mono=True, duration=30)
            b = O.ouvir(yb, params)["bpm"]
            reais.append({"arquivo": os.path.basename(cam), "verdade": ver, "ouvido": b, "exato": abs(b - ver) / ver <= 0.04})
        json.dump({"params": params, "casos": lin, "segundos": seg, "reais": reais}, open(saida, "w", encoding="utf-8"), ensure_ascii=False)
        return saida
    return gerar


def _ler(cam):
    return json.load(open(cam, encoding="utf-8"))


def _taxa(lin, chave, filtro=lambda l: True):
    sel = [l for l in lin if filtro(l)]
    if not sel:
        return 1.0, 0
    return sum(1 for l in sel if l["ok"][chave]) / len(sel), len(sel)


def _f1(lin, peca, filtro=lambda l: True):
    v = [l["ok"]["f1"][peca] for l in lin if filtro(l) and peca in l["ok"]["f1"]]
    return (float(np.mean(v)) if v else 1.0), len(v)


def _brid():
    import glob
    r = r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO\BIBLIOTECA_LIVRE\brid"
    out = []
    for cam in glob.glob(os.path.join(r, "Data", "Acoustic Mixtures", "**", "*.wav"), recursive=True):
        t = os.path.join(r, "Annotations", "tempo", os.path.basename(cam)[:-4] + ".bpm")
        if os.path.exists(t):
            out.append((cam, float(open(t).read().split()[0])))
    return out


BRID = _brid()

BRASIL = {"samba", "samba_enredo", "pagode", "bossa_nova", "choro", "baiao", "forro_pe_de_serra", "xote", "arrasta_pe", "xaxado",
          "forro_eletronico", "piseiro", "sertanejo_universitario", "funk_carioca", "funk_150", "axe", "samba_reggae", "frevo",
          "maracatu", "marchinha", "mpb_regional_ijexa", "rap_nacional", "trap_br"}


def _c(nome, fn, frase):
    def f(s, a, ctx):
        lin = _ler(s)["casos"]
        v, n = fn(lin)
        return v, frase.format(v=v * 100, n=n)
    return Critico(nome, f)


CRITICOS = [
    _c("bpm_exato", lambda L: _taxa(L, "bpm_ok"), "BPM certo (erro ate 4%) em {v:.0f}% de {n} casos"),
    _c("bpm_oitava", lambda L: _taxa(L, "bpm_oitava"), "BPM certo ou no dobro/metade em {v:.0f}%"),
    _c("bpm_lento", lambda L: _taxa(L, "bpm_ok", lambda l: l["bpm"] < 90), "musicas lentas (<90): BPM certo em {v:.0f}% de {n}"),
    _c("bpm_rapido", lambda L: _taxa(L, "bpm_ok", lambda l: l["bpm"] > 140), "musicas rapidas (>140): BPM certo em {v:.0f}% de {n}"),
    _c("bpm_com_ruido", lambda L: _taxa(L, "bpm_ok", lambda l: l["ruido"]), "com chiado: BPM certo em {v:.0f}% de {n}"),
    _c("bpm_swing", lambda L: _taxa(L, "bpm_ok", lambda l: l["swing"]), "com swing: BPM certo em {v:.0f}% de {n}"),
    _c("grade_bumbo", lambda L: _f1(L, "bumbo"), "onde bate o bumbo: {v:.0f}% (F1)"),
    _c("grade_caixa", lambda L: _f1(L, "caixa"), "onde batem caixa/palma: {v:.0f}% (F1)"),
    _c("grade_chimbal", lambda L: _f1(L, "chimbal"), "onde batem chimbal/triangulo/pandeiro: {v:.0f}% (F1)"),
    _c("grade_bumbo_ruido", lambda L: _f1(L, "bumbo", lambda l: l["ruido"]), "bumbo com chiado: {v:.0f}%"),
    _c("grade_brasil", lambda L: (np.mean([_f1(L, p, lambda l: l["brasil"])[0] for p in ("bumbo", "caixa", "chimbal")]),
                                  sum(1 for l in L if l["brasil"])), "ritmos brasileiros (grade): {v:.0f}% em {n} casos"),
    _c("estilo", lambda L: _taxa(L, "estilo_ok"), "estilo reconhecido em {v:.0f}% de {n}"),
    _c("estilo_brasil", lambda L: _taxa(L, "estilo_ok", lambda l: l["brasil"]), "estilo brasileiro reconhecido em {v:.0f}% de {n}"),
    _c("bpm_brasil", lambda L: _taxa(L, "bpm_ok", lambda l: l["brasil"]), "BPM de ritmo brasileiro em {v:.0f}% de {n}"),
    Critico("bpm_real_brasil", lambda s, a, ctx: (lambda R: ((sum(r["exato"] for r in R) / len(R)) if R else 1.0,
                 f"gravacoes REAIS de samba/partido alto/samba-enredo/marcha: BPM certo em "
                 f"{(sum(r['exato'] for r in R) / max(1, len(R))) * 100:.0f}% de {len(R)}"))(_ler(s).get("reais", [])), 2.0),
    Critico("velocidade", lambda s, a, ctx: (lambda d: (min(1.0, 0.25 / max(1e-6, d["segundos"] / len(d["casos"]))),
                                                         f"{d['segundos'] / len(d['casos']):.2f} s por caso (meta 0,25 s)"))(_ler(s)), 0.5),
    Critico("constancia", lambda s, a, ctx: (lambda L: (1 - float(np.std([l["ok"]["f1"].get("bumbo", 0) for l in L])),
                                                         "variacao do acerto do bumbo entre casos"))(_ler(s)["casos"]), 0.5),
]
BANCA = Banca(CRITICOS)


def julgar(caminho):
    return BANCA.julgar(caminho, None)


def ao_registrar(params, j, subiu):
    if not subiu:
        return
    import estilos_grafo as E
    g, slug = E._gep()
    acao = g.no("ouvido", "OUVIDO: identificar sons pontualmente (BPM, batidas, pecas, estilo)", tipo="acao", camada="ouvido",
                origem="claude_infraestrutura")
    nos = [acao] + [g.variavel("ouvido_" + k, float(v), de=acao, origem="simulacao_propria") for k, v in params.items()]
    nos.append(g.variavel("ouvido_nota_banca", float(j["nota"]), 0, 1, de=acao, origem="simulacao_propria"))
    pior = j["criticas"][0]
    ep = g.episodio(entrada=f"laco de criticos: nota {j['nota']} | pior: {pior['critico']} - {pior['critica']}"[:600], nos=nos,
                    origem="simulacao_propria")
    g.feedback(ep, max(0.0, min(1.0, j["nota"])), "banca de 17 criticos (resposta conhecida)", origem="simulacao_propria")
    g.fechar()


if __name__ == "__main__":
    args = sys.argv[1:]
    ciclos = int(args[args.index("--ciclos") + 1]) if "--ciclos" in args else 20
    casos = int(args[args.index("--casos") + 1]) if "--casos" in args else 120
    try:
        sys.path.insert(0, r"C:\Users\Douglas\Downloads\ARCH-NEURAL 3D-MNLS v3\FORJA\FABRICA_REGRAS_V1\DESTILACAO_PAGINADA_V1")
        import paginacao
        paginacao.limitar(os.getpid(), 3)
    except Exception:
        pass
    os.makedirs(PASTA, exist_ok=True)
    # calibracao (regra do motor de criticos): o ouvido PERFEITO (resposta = verdade) tem de dar ~1 em todo critico;
    # quem nao der e regua quebrada e fica com peso 0
    perfeito = os.path.join(PASTA, "alvo_perfeito.json")
    casos_p = []
    for i in range(60):
        casos_p.append({"estilo": "samba", "bpm": 70 + i * 2.0, "bpm_ouvido": 70 + i * 2.0, "ruido": i % 3 == 0, "brasil": i % 2 == 0,
                        "swing": i % 5 == 0, "ok": {"bpm_ok": True, "bpm_oitava": True, "estilo_ok": True,
                                                    "f1": {"bumbo": 1.0, "caixa": 1.0, "chimbal": 1.0}}})
    json.dump({"params": {}, "casos": casos_p, "segundos": 0.1 * len(casos_p),
               "reais": [{"arquivo": "x", "verdade": 100.0, "ouvido": 100.0, "exato": True}] * 12},
              open(perfeito, "w", encoding="utf-8"), ensure_ascii=False)
    teto = BANCA.calibrar(perfeito)
    print("calibracao (nota do ouvido perfeito):", teto, "| quebrados:", BANCA.quebrados, flush=True)
    laco = Laco(gerar_factory(casos), julgar, ESPACO, PASTA, base=O._params_do_grafo(), ext=".json", aoregistrar=ao_registrar,
                meta=0.95, meta_pior=0.9)
    laco.rodar(ciclos=ciclos, parar_se=PARAR, log=lambda *a: print(time.strftime("%H:%M"), *a, flush=True))
