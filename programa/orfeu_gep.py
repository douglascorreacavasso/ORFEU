# -*- coding: utf-8 -*-
"""
orfeu_gep.py - o Orfeu grava a experiencia de uso no GRAFO (contrato GEP V1).

Regra do Douglas (15/11/2026): todo programa tem por baixo um aprendizado em
grafo (nos, arestas, variaveis, episodios com feedback) no formato do cerebro do
Nerael, para encaixar no cerebro depois. Arquivo: E:\\NERAEL_GEP\\orfeu.gep.sqlite.
Usa a biblioteca unica gep.py (nao inventa formato). Nunca derruba o app: se
algo falhar aqui, o Orfeu segue e so registra no log.
"""
import os
import re
import sys
import threading
import json

from portabilidade import path_for
from data_root import data_path
GEP_DIR = path_for("ORFEU_GEP_DIR","integracoes/gep",r"C:\Users\Douglas\Downloads\ARCH-NEURAL 3D-MNLS v3\FORJA\CONTRATO_GRAFO_PROGRAMAS")
ARQ = path_for("ORFEU_GEP",data_path(os.path.dirname(os.path.abspath(__file__)),"dados_aprendizado","orfeu.gep.sqlite"),None if os.getenv("ORFEU_DATA_DIR") else r"E:\NERAEL_GEP\orfeu.gep.sqlite")
VERSAO = "V8-E 15/11/2026"
_lock = threading.Lock()

# o que cada ferramenta e (no tipo 'acao') e em que camada fica
ACOES = {
    "compor": ("compor musica com letra e estilo", "musica"),
    "trocar_trecho": ("regerar so um trecho da musica", "musica"),
    "recriar_estilo": ("recriar a musica em outro estilo", "musica"),
    "sugerir_letra": ("escrever letra a partir de uma ideia", "musica"),
    "locucao": ("ler um texto em voz alta", "voz"),
    "clonar_voz": ("falar um texto com uma voz clonada", "voz"),
    "efeitos": ("aplicar efeitos no som", "estudio"),
    "acabamento": ("dar acabamento profissional (master)", "estudio"),
    "limpeza": ("limpar ruido e defeitos do audio", "estudio"),
    "afinacao": ("afinar a voz nota a nota", "estudio"),
    "harmonia": ("criar vozes de harmonia", "estudio"),
    "extrair_faixas": ("separar as faixas de uma musica", "analise"),
    "separar_vozes": ("separar quem fala em cada trecho", "analise"),
    "ideia_de_fala": ("pedir ideia de texto para ler (auxiliar de linguagem)", "voz"),
    "mixar": ("misturar as faixas no Estudio (volume, pan, mudo, solo)", "estudio"),
    "editar_musica": ("editar a musica (cortar, remover trecho, inverter, velocidade, fade, final suave, amostra, mashup)", "estudio"),
    "codigo_musical": ("programar musica em codigo (mini-notacao estilo Strudel: batida, melodia, efeitos)", "musica"),
    "dj_mix": ("mixar como DJ (dois decks, crossfader, EQ, loop, sincronia de BPM)", "estudio"),
    "exportar_midi": ("exportar a faixa em MIDI (notas da melodia ou batidas da bateria)", "analise"),
    "avaliar_versao": ("o doug avalia uma versao gerada (joinha ou a melhor do grupo)", "musica"),
    "ouvir_silabas": ("4o pilar: ouvir silabas e unidades de som sem passar por texto", "analise"),
    "professor_karaoke": ("o karaoke da voz original ensina o ouvido: pronuncia palavra por palavra e fala robotica", "analise"),
    "anuncio": ("anuncio que vende: enfase nos pontos de venda e trilha com ducking", "anuncio"),
}


def pesos_anuncio(padrao):
    """Pesos das pistas de venda guardados no grafo (variaveis anuncio_peso_*);
    o que nao estiver la usa o padrao."""
    pesos = dict(padrao)
    try:
        import sqlite3
        if os.path.exists(ARQ):
            con = sqlite3.connect(ARQ)
            for nome, valor in con.execute("SELECT nome, valor FROM gep_variaveis WHERE nome LIKE 'anuncio_peso_%'"):
                try:
                    pesos[nome.replace("anuncio_peso_", "")] = float(valor)
                except Exception:
                    pass
            con.close()
    except Exception:
        pass
    return pesos


def ajustar_pesos_anuncio(episodio_id, nota, padrao, log=print):
    """Joinha num anuncio: as pistas usadas com enfase ganham (nota>0,5) ou perdem
    peso (nota<0,5), +-0,05 por avaliacao, entre 0,1 e 2,0. Nada e apagado."""
    try:
        with _lock:
            g = _gep()
            try:
                r = g.con.execute("SELECT nos FROM gep_episodios WHERE id=?", (episodio_id,)).fetchone()
                if not r:
                    return
                nos = json.loads(r[0])
                if "orfeu:anuncio" not in nos:
                    return
                pesos = pesos_anuncio(padrao)
                delta = 0.1 * (float(nota) - 0.5)
                acao = g.no("anuncio", ACOES["anuncio"][0], tipo="acao", camada="anuncio")
                for n in nos:
                    if n.startswith("orfeu:pista_venda_"):
                        p = n.replace("orfeu:pista_venda_", "")
                        novo = max(0.1, min(2.0, pesos.get(p, 0.5) + delta))
                        g.variavel("anuncio_peso_" + p, round(novo, 3), minimo=0.1, maximo=2.0, de=acao, origem="douglas_feedback")
            finally:
                g.fechar()
    except Exception as e:
        log("GEP: ajuste dos pesos do anuncio falhou: {!r}".format(e))


def registrar_alvo(acao, entrada, caminho, descricao="", params=None, log=print):
    """Saida de modelo externo (ex.: texto do gemma3) entra SO como alvo de
    imitacao: no tipo arquivo, origem modelo_externo_alvo (regra do Douglas)."""
    try:
        with _lock:
            g = _gep()
            try:
                texto, camada = ACOES.get(acao, (acao, "geral"))
                no_acao = g.no(acao, texto, tipo="acao", camada=camada)
                nos = [no_acao, g.no_arquivo(caminho, descricao or "saida do auxiliar", origem="modelo_externo_alvo")]
                for nome, valor in (params or {}).items():
                    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
                        nos.append(g.variavel("{}_{}".format(acao, nome), float(valor), de=no_acao))
                    elif isinstance(valor, str) and valor.strip() and len(valor) <= 120:
                        nos.append(g.no("{}_{}_{}".format(acao, nome, valor), "{} = {}".format(nome, valor), tipo="variavel", camada=camada))
                return g.episodio(entrada=entrada, saida_arquivo=caminho, nos=nos, origem="uso_programa")
            finally:
                g.fechar()
    except Exception as e:
        log("GEP: nao gravei o alvo ({}): {!r}".format(acao, e))
        return None


def _gep():
    if GEP_DIR not in sys.path:
        sys.path.insert(0, GEP_DIR)
    from gep import GEP
    return GEP("orfeu", ARQ, versao_programa=VERSAO, autor="orfeu")


def _palavras_estilo(texto):
    """'rock pesado, guitarra distorcida' -> ['rock pesado', 'guitarra distorcida'] (curtas)."""
    partes = [p.strip().lower() for p in re.split(r"[,;/|]+", texto or "") if p.strip()]
    return [p[:60] for p in partes if 1 < len(p) <= 60][:8]


def registrar(acao, entrada="", params=None, saida_arquivo=None, conceitos=(), log=print, nos_extra=()):
    """Grava 1 episodio de uso. Devolve o id do episodio (ou None se falhar)."""
    try:
        with _lock:
            g = _gep()
            try:
                texto, camada = ACOES.get(acao, (acao, "geral"))
                no_acao = g.no(acao, texto, tipo="acao", camada=camada)
                nos = [no_acao]
                for nome, valor in (params or {}).items():
                    if isinstance(valor, bool):
                        valor = 1.0 if valor else 0.0
                    if isinstance(valor, (int, float)):
                        nos.append(g.variavel("{}_{}".format(acao, nome), float(valor), de=no_acao))
                    elif isinstance(valor, str) and valor.strip() and len(valor) <= 120:
                        nos.append(g.no("{}_{}_{}".format(acao, nome, valor), "{} = {}".format(nome, valor),
                                        tipo="variavel", camada=camada))
                for c in conceitos:
                    nc = g.no("conceito_" + c, c, tipo="conceito", camada=camada)
                    g.aresta(nc, no_acao, "usa", 0.5)
                    nos.append(nc)
                for n in nos_extra:      # nos que ja existem no grafo (ex.: a regra do estilo usada) entram no episodio
                    if g.con.execute("SELECT 1 FROM gep_nos WHERE id=?", (n,)).fetchone():
                        nos.append(n)
                if saida_arquivo and os.path.isfile(saida_arquivo):
                    nos.append(g.no_arquivo(saida_arquivo, "saida de " + acao))
                return g.episodio(entrada=entrada, saida_arquivo=saida_arquivo if saida_arquivo and os.path.isfile(saida_arquivo) else None,
                                  nos=nos, origem="uso_programa")
            finally:
                g.fechar()
    except Exception as e:
        log("GEP: nao gravei o episodio ({}): {!r}".format(acao, e))
        return None


def feedback(episodio_id, nota, texto="", log=print):
    try:
        with _lock:
            g = _gep()
            try:
                g.feedback(episodio_id, max(0.0, min(1.0, float(nota))), texto, origem="douglas_feedback")
                return True
            finally:
                g.fechar()
    except Exception as e:
        log("GEP: feedback nao gravado: {!r}".format(e))
        return False
