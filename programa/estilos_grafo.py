# -*- coding: utf-8 -*-
"""
estilos_grafo.py - os ESTILOS musicais e suas regras DENTRO do grafo do Orfeu (16/11/2026).

1) instalar(): leva o catalogo (conhecimento/catalogo_estilos.py) para o grafo
   E:\\NERAEL_GEP\\orfeu.gep.sqlite. Origem 'claude_infraestrutura' e confianca
   'hipotese': quem escreveu foi o Claude, nao foi aprendido pelo Orfeu.
2) regras(estilo): o Orfeu LE AS REGRAS DO GRAFO (nao do arquivo .py). Assim, o que
   os exemplos confirmarem ou corrigirem (evidencias) muda o que ele usa.
3) evidencia(): grava uma medicao feita nos audios/MIDI de exemplo. A regra
   confirmada ganha peso; a desmentida perde. Nada e apagado.
4) para_pedido(estilo): transforma as regras em pedido para o compositor
   (BPM, compasso, instrumentos, voz), para "forro" sair forro.
"""
import os
import sys
import json
import sqlite3

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "conhecimento"))
GEP_DIR = r"C:\Users\Douglas\Downloads\ARCH-NEURAL 3D-MNLS v3\FORJA\CONTRATO_GRAFO_PROGRAMAS"
ARQ = os.environ.get("ORFEU_GEP", r"E:\NERAEL_GEP\orfeu.gep.sqlite")
INFRA = "claude_infraestrutura"


def _gep(arq=None):
    if GEP_DIR not in sys.path:
        sys.path.insert(0, GEP_DIR)
    import gep
    g = gep.GEP("orfeu", arq or ARQ, versao_programa="V9-E estilos 16/11/2026", autor="orfeu")
    g.con.execute("PRAGMA busy_timeout=30000")    # o aprendizado das musicas grava no mesmo arquivo
    return g, gep._slug


def instalar(arq=None, log=print):
    import catalogo_estilos as C
    g, slug = _gep(arq)
    n0 = g.con.execute("SELECT COUNT(*) FROM gep_nos").fetchone()[0]
    a0 = g.con.execute("SELECT COUNT(*) FROM gep_arestas").fetchone()[0]
    with g.lote():
        raiz = g.no("estilos_musicais", "estilos musicais (generos) e suas regras", tipo="conceito", camada="estilos", origem=INFRA)
        fam = {}
        for k, nome in C.FAMILIAS.items():
            fam[k] = g.no("familia_" + k, nome, tipo="conceito", camada="estilos", origem=INFRA)
            g.aresta(fam[k], raiz, "parte_de", 1.0, origem=INFRA)
        prog = {}
        for k, desc in C.PROGRESSOES.items():
            prog[k] = g.no("progressao_" + slug(k), f"progressao {k}: {desc}"[:600], tipo="receita", camada="harmonia", origem=INFRA,
                           fatos={"acordes": k, "uso": desc})
        formas = {}
        for k, partes in C.FORMAS.items():
            formas[k] = g.no("forma_" + k, "forma " + k + ": " + " > ".join(partes), tipo="receita", camada="forma", origem=INFRA,
                             fatos={"partes": partes})
        tec = {}
        for t in C.TECNICAS_VOCAIS:
            tec[t["id"]] = g.no("tecnica_vocal_" + t["id"], t["nome"] + ": " + t["sinal"], tipo="conceito", camada="voz", origem=INFRA,
                                fatos={"sinal_acustico": t["sinal"], "confianca": "hipotese"})
        for fam_inst, movs in C.MOVIMENTOS.items():
            nf = g.no("instrumento_familia_" + fam_inst, fam_inst.replace("_", " "), tipo="conceito", camada="instrumentos", origem=INFRA)
            for m in movs:
                nm = g.no("movimento_" + slug(fam_inst + "_" + m), f"{fam_inst}: {m}", tipo="procedimento", camada="instrumentos", origem=INFRA)
                g.aresta(nm, nf, "parte_de", 1.0, origem=INFRA)
        est = {}
        for e in C.ESTILOS:
            fatos = dict(e)
            fatos["autoria"] = "regras escritas pelo Claude a partir de pesquisa; a confirmar nos exemplos"
            ne = g.no("estilo_" + e["id"], e["nome"], tipo="conceito", camada="estilos", origem=INFRA, fatos=fatos)
            est[e["id"]] = ne
            g.aresta(ne, fam[e["familia"]], "eh", 1.0, origem=INFRA)
            # BPM como variaveis do estilo (podem mudar com a evidencia)
            g.variavel(f"estilo_{e['id']}_bpm_min", e["bpm"][0], 30, 320, "bpm", de=ne, origem=INFRA)
            g.variavel(f"estilo_{e['id']}_bpm_max", e["bpm"][1], 30, 320, "bpm", de=ne, origem=INFRA)
            for peca, grade in e["bateria"].items():
                nr = g.no(f"ritmo_{e['id']}_{slug(peca)}", f"{e['nome']}: {peca} {grade}", tipo="regra", camada="ritmo", origem=INFRA,
                          fatos={"estilo": e["id"], "peca": peca, "grade": grade, "confianca": e["confianca"]})
                g.aresta(nr, ne, "parte_de", 0.5, origem=INFRA)
            for inst in e["instrumentos"]:
                ni = g.no("instrumento_" + slug(inst)[:60], inst, tipo="entidade", camada="instrumentos", origem=INFRA)
                g.aresta(ne, ni, "usa", 0.5, origem=INFRA)
            for h in e["harmonia"]:
                chave = h.split(" ")[0]
                if chave in prog:
                    g.aresta(ne, prog[chave], "usa", 0.5, origem=INFRA)
            for v in e["voz"]:
                nv = g.no("voz_" + slug(v)[:60], v, tipo="conceito", camada="voz", origem=INFRA)
                g.aresta(ne, nv, "usa", 0.5, origem=INFRA)
            if e["estrutura"] == C.EST_POP:
                g.aresta(ne, formas["pop"], "usa", 0.5, origem=INFRA)
            elif e["estrutura"] == C.EST_EDM:
                g.aresta(ne, formas["edm"], "usa", 0.5, origem=INFRA)
        for apelido, alvo in getattr(C, "APELIDOS", {}).items():
            if alvo in est:
                na = g.no("palavra_estilo_" + slug(apelido), apelido, tipo="palavra", camada="estilos", origem=INFRA)
                g.aresta(na, est[alvo], "nome_de", 1.0, origem=INFRA)
        for e in C.ESTILOS:
            for p in e["parentes"]:
                if p in est:
                    g.aresta(est[e["id"]], est[p], "similar_a", 0.5, origem=INFRA)
        for t in C.TECNICAS_VOCAIS:
            for u in t["usado_em"]:
                if u in est:
                    g.aresta(est[u], tec[t["id"]], "usa", 0.5, origem=INFRA)
    n1 = g.con.execute("SELECT COUNT(*) FROM gep_nos").fetchone()[0]
    a1 = g.con.execute("SELECT COUNT(*) FROM gep_arestas").fetchone()[0]
    g.fechar()
    log(f"estilos no grafo: +{n1 - n0} nos, +{a1 - a0} arestas ({len(C.ESTILOS)} estilos)")
    return n1 - n0, a1 - a0


# ---------------------------------------------------------------------------- leitura (o Orfeu usa o grafo)
def _con(arq=None):
    c = sqlite3.connect("file:" + (arq or ARQ).replace("\\", "/") + "?mode=ro", uri=True)
    c.execute("PRAGMA busy_timeout=30000")
    return c


def lista(arq=None):
    c = _con(arq)
    out = [(r[0].split("estilo_", 1)[1], r[1]) for r in c.execute("SELECT id, texto FROM gep_nos WHERE substr(id,1,13)='orfeu:estilo_' AND tipo='conceito'")]
    c.close()
    return out


def achar(texto, arq=None):
    """'forro pe de serra', 'Trap BR', 'bossa' -> id do estilo mais parecido (ou None)."""
    import unicodedata
    def norm(s):
        s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
        return " ".join(s.replace("-", " ").replace("_", " ").replace("/", " ").split())
    t = norm(texto)
    if not t:
        return None
    c = _con(arq)     # 1o: o nome do dia a dia guardado no grafo (aresta nome_de)
    r = c.execute("SELECT a.para FROM gep_nos n JOIN gep_arestas a ON a.de=n.id AND a.tipo='nome_de' "
                  "WHERE n.tipo='palavra' AND n.camada='estilos' AND n.texto=? ORDER BY a.peso DESC LIMIT 1", (t,)).fetchone()
    c.close()
    if r:
        return r[0].split("estilo_", 1)[1]
    melhor, nota = None, 0.0
    for eid, nome in lista(arq):
        for cand in (norm(nome), norm(eid)):
            if cand == t:
                return eid
            if cand and (cand in t or t in cand):
                s = min(len(cand), len(t)) / max(len(cand), len(t)) + 0.5
            else:
                vazias = {"musica", "de", "da", "do", "para", "e", "a", "o", "estilo", "som"}
                pa = {w[:5] for w in cand.split() if w not in vazias}      # raiz da palavra: meditar ~ meditacao
                pb = {w[:5] for w in t.split() if w not in vazias}
                s = len(pa & pb) / max(1, len(pb))
            if s > nota:
                melhor, nota = eid, s
    return melhor if nota >= 0.5 else None


def regras(estilo, arq=None):
    """Regras do estilo como estao HOJE no grafo (com as evidencias aplicadas)."""
    c = _con(arq)
    nid = "orfeu:estilo_" + estilo
    r = c.execute("SELECT texto, fatos FROM gep_nos WHERE id=?", (nid,)).fetchone()
    if not r:
        c.close()
        return None
    f = json.loads(r[1])
    for lado in ("min", "max"):
        v = c.execute("SELECT valor FROM gep_variaveis WHERE nome=?", (f"estilo_{estilo}_bpm_{lado}",)).fetchone()
        if v and v[0] is not None:
            f["bpm"][0 if lado == "min" else 1] = float(v[0])
    # ritmos: o aprendido dos exemplos (uso_programa) vence a hipotese, se existir
    rit = {}
    for nid_r, fr, origem in c.execute("SELECT n.id, n.fatos, n.origem FROM gep_nos n JOIN gep_arestas a ON a.de=n.id "
                                       "WHERE a.para=? AND a.tipo='parte_de' AND n.camada='ritmo'", (nid,)):
        fr = json.loads(fr)
        peca = fr.get("peca")
        if peca not in rit or origem == "uso_programa":
            rit[peca] = {"grade": fr.get("grade"), "origem": origem, "confirmacao": fr.get("confirmacao")}
    f["bateria_grafo"] = rit
    ev = c.execute("SELECT fatos FROM gep_nos WHERE id=?", ("orfeu:evidencia_" + estilo,)).fetchone()
    f["evidencias"] = json.loads(ev[0]).get("medidas", []) if ev else []
    c.close()
    return f


def para_pedido(estilo, arq=None):
    """Regras -> pedido do compositor (ACE-Step): legenda em ingles + BPM + compasso."""
    r = regras(estilo, arq)
    if not r:
        return None
    bpm = int(round((r["bpm"][0] + r["bpm"][1]) / 2))
    comp = r.get("compasso", "4/4")
    ts = 3 if comp.startswith("3/4") else (2 if comp.startswith("2/4") else 4)
    partes = [r["nome"]] + r["instrumentos"][:5] + r["voz"][:2] + ([r["sensacao"]] if r.get("sensacao") not in ("reto", None) else [])
    return {"estilo": estilo, "legenda": ", ".join(partes), "legenda_en": _ingles(r, partes), "bpm": bpm, "bpm_faixa": r["bpm"], "compasso": ts,
            "escala": (r["escalas"] or ["maior"])[0], "estrutura": r["estrutura"], "regras_origem": "grafo"}


# o motor de musica entende melhor tags em ingles: troca palavra por palavra (o resto fica)
EN = {"sanfona": "accordion", "zabumba": "zabumba bass drum", "triangulo": "triangle", "violao": "acoustic guitar", "guitarra": "electric guitar",
      "baixo": "bass", "bateria": "drums", "pandeiro": "pandeiro", "surdo": "surdo", "tamborim": "tamborim", "cavaquinho": "cavaquinho",
      "cordas": "strings", "metais": "brass", "flauta": "flute", "sintetizador": "synthesizer", "sintetizadores": "synthesizers",
      "teclado": "keyboard", "orgao": "organ", "voz": "vocals", "coro": "choir", "coral": "choir", "piano eletrico": "electric piano",
      "distorcida": "distorted", "limpa": "clean", "grave": "deep", "aguda": "high", "romantica": "romantic", "anasalada": "nasal",
      "nordestina": "northeastern brazilian", "feminina": "female", "masculina": "male", "suave": "soft", "potente": "powerful",
      "rasgada": "raspy", "contratempo": "offbeat", "sopro": "wind", "acustica": "acoustic", "eletronica": "electronic", "batida": "beat",
      "viola caipira": "viola caipira (10-string guitar)", "dupla": "duo", "tercas": "thirds harmony", "swing": "swing", "meio tempo": "half-time"}


def _ingles(r, partes):
    import re as _re
    out = []
    for p in partes:
        q = p.lower()
        for pt, en in sorted(EN.items(), key=lambda kv: -len(kv[0])):
            q = _re.sub(r"\b" + _re.escape(pt) + r"\b", en, q)
        out.append(q)
    return ", ".join(dict.fromkeys(out))


# ---------------------------------------------------------------------------- evidencia
def evidencia(estilo, fonte, medida, confirma, detalhe=None, novo_bpm=None, grade_aprendida=None, arq=None):
    """Grava o que os exemplos mostraram. confirma: True/False/None (sem conclusao).
    novo_bpm=(min,max): faixa medida nos exemplos (substitui a hipotese, guardando o historico).
    grade_aprendida={'peca': '16 caracteres'}: padrao de bateria aprendido do exemplo."""
    g, slug = _gep(arq)
    ne = "orfeu:estilo_" + estilo
    if not g.con.execute("SELECT 1 FROM gep_nos WHERE id=?", (ne,)).fetchone():
        g.fechar()
        return False
    nev = g.no("evidencia_" + estilo, "evidencias medidas para o estilo " + estilo, tipo="estado", camada="estilos", origem="uso_programa",
               fatos={"medidas": []})
    f = json.loads(g.con.execute("SELECT fatos FROM gep_nos WHERE id=?", (nev,)).fetchone()[0])
    f.setdefault("medidas", []).append({"fonte": fonte, "medida": medida, "confirma": confirma, "detalhe": detalhe})
    f["medidas"] = f["medidas"][-50:]
    g.con.execute("UPDATE gep_nos SET fatos=? WHERE id=?", (json.dumps(f, ensure_ascii=False), nev))
    g.aresta(nev, ne, "exemplo_de", 1.0, origem="uso_programa")
    if confirma is not None:   # a ligacao estilo<-familia ganha/perde forca com o que foi medido
        col = "sucessos" if confirma else "falhas"
        g.con.execute(f"UPDATE gep_arestas SET {col}={col}+1, peso=MAX(0.05, peso+?) WHERE de=? AND tipo IN ('eh','usa')",
                      (0.05 if confirma else -0.05, ne))
    if novo_bpm:
        g.variavel(f"estilo_{estilo}_bpm_min", float(novo_bpm[0]), 30, 320, "bpm", de=ne, origem="uso_programa")
        g.variavel(f"estilo_{estilo}_bpm_max", float(novo_bpm[1]), 30, 320, "bpm", de=ne, origem="uso_programa")
    for peca, grade in (grade_aprendida or {}).items():
        nr = g.no(f"ritmo_aprendido_{estilo}_{slug(peca)}", f"{estilo}: {peca} {grade} (aprendido de {fonte})", tipo="padrao",
                  camada="ritmo", origem="uso_programa", fatos={"estilo": estilo, "peca": peca, "grade": grade, "fonte": fonte,
                                                               "confirmacao": detalhe})
        g.con.execute("UPDATE gep_nos SET fatos=? WHERE id=?", (json.dumps({"estilo": estilo, "peca": peca, "grade": grade, "fonte": fonte,
                                                                            "confirmacao": detalhe}, ensure_ascii=False), nr))
        g.aresta(nr, ne, "parte_de", 1.0, origem="uso_programa")
        hip = f"orfeu:ritmo_{estilo}_{slug(peca)}"
        if g.con.execute("SELECT 1 FROM gep_nos WHERE id=?", (hip,)).fetchone():
            g.aresta(nr, hip, "corrige", 1.0, origem="uso_programa")
    g._commit()
    g.fechar()
    return True


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "instalar":
        instalar()
    else:
        print(json.dumps(para_pedido(achar(" ".join(sys.argv[1:]) or "forro")), ensure_ascii=False, indent=1))
