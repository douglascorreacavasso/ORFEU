# -*- coding: utf-8 -*-
"""
catalogo_vozes_hipno.py - traz para o Orfeu as vozes que o HIPNO-LAB criou (17/11/2026, pedido do Douglas).

As vozes do HIPNO-LAB sao vozes sinteticas do XTTS (locutores embutidos do modelo, nao pessoas reais gravadas),
avaliadas pelo Douglas na rodada 2 (E:\\HIPNOLAB_PESQUISA\\vozes_100_rodada2\\FEEDBACK_DOUG_RODADA2.json).
Entram no catalogo de vozes do Orfeu (Estudio de Vozes) as que tiveram nota >= 0,85:
  - amostras copiadas para ORFEU\\vozes_catalogo\\<voz>\\
  - registro como clone (dados_aprendizado\\clones.json) com o nome "HIPNO <voz>" - aparece na tela de clonar
  - no grafo: no 'entidade' da voz + as amostras como 'arquivo' (origem modelo_externo_alvo: saida de modelo)
"""
import os
import sys
import json
import shutil

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
R2 = r"E:\HIPNOLAB_PESQUISA\vozes_100_rodada2"
CAT = os.path.join(AQUI, "vozes_catalogo")
NOTA_MIN = 0.85


def montar(log=print):
    import aprendizado as AP
    import estilos_grafo as E
    fb = json.load(open(os.path.join(R2, "FEEDBACK_DOUG_RODADA2.json"), encoding="utf-8"))
    itens = json.load(open(os.path.join(R2, "itens.json"), encoding="utf-8"))
    boas = {v["nome"]: v["media"] for v in fb["por_voz"] if (v.get("media") or 0) >= NOTA_MIN}
    os.makedirs(CAT, exist_ok=True)
    g, slug = E._gep()
    raiz = g.no("estudio_de_vozes", "Estudio de Vozes do Orfeu (catalogo de vozes para cantar e falar)", tipo="conceito",
                camada="voz", origem="claude_infraestrutura")
    feitas = []
    for nome, nota in sorted(boas.items(), key=lambda kv: -kv[1]):
        amostras = [it for it in itens if it.get("voz") == nome and os.path.exists(os.path.join(R2, it["arquivo"]))
                    and not it.get("falou_ponto")]
        if not amostras:
            continue
        pasta = os.path.join(CAT, slug(nome))
        os.makedirs(pasta, exist_ok=True)
        caminhos = []
        for it in amostras[:5]:
            dst = os.path.join(pasta, it["arquivo"])
            if not os.path.exists(dst):
                shutil.copyfile(os.path.join(R2, it["arquivo"]), dst)
            caminhos.append(dst)
        ficha = {"nome": nome, "genero": amostras[0].get("genero"), "nota_doug_rodada2": nota,
                 "origem": "voz sintetica do XTTS (locutor embutido), criada e avaliada no HIPNO-LAB",
                 "amostras": [os.path.basename(c) for c in caminhos],
                 "ajustes": sorted({it.get("ajuste") for it in amostras if it.get("ajuste")})}
        json.dump(ficha, open(os.path.join(pasta, "ficha.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        AP.adicionar_clone("HIPNO " + nome, caminhos)
        nv = g.no("voz_catalogo_" + slug(nome), f"voz {nome} ({ficha['genero']}), nota do doug {nota}", tipo="entidade", camada="voz",
                  origem="douglas_feedback", fatos=ficha)
        g.aresta(nv, raiz, "parte_de", 1.0, origem="claude_infraestrutura")
        for c in caminhos:
            na = g.no_arquivo(c, f"amostra da voz {nome} (HIPNO-LAB, XTTS)", origem="modelo_externo_alvo")
            g.aresta(na, nv, "exemplo_de", 1.0, origem="modelo_externo_alvo")
        feitas.append((nome, ficha["genero"], nota, len(caminhos)))
    g.fechar()
    for f in feitas:
        log("voz no catalogo:", f)
    return feitas


if __name__ == "__main__":
    montar()
