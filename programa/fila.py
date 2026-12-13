# -*- coding: utf-8 -*-
"""
fila.py - FILA DE TAREFAS ASSINCRONA (ORFEU v8).

Operacoes pesadas (Demucs, XTTS, ACE-Step, analise em lote) travavam a janela
porque rodavam no mesmo request HTTP. Agora elas viram JOBS numa fila com
worker em background:

  - enfileirar()  -> devolve um id de job na hora (nao bloqueia a UI)
  - status(id)    -> {estado, progresso, resultado, erro}
  - cancelar(id)  -> marca para cancelar (cooperativo)
  - listar()      -> painel de jobs

HONESTO: e uma fila local com ThreadPoolExecutor (sem Celery/Redis, que seriam
overkill offline). "Pausar" real de um subprocesso ja em execucao no meio de um
modelo nao e confiavel, entao expomos CANCELAR (coopera nos pontos de checagem)
e deixamos claro o que cada estado significa. Nao ha promessa de pausar um
tensor no meio da GPU - isso seria mentira.

Estados: 'fila' -> 'rodando' -> 'ok' | 'erro' | 'cancelado'
"""

import time
import uuid
import threading
from concurrent.futures import ThreadPoolExecutor

# 1 worker por padrao: a GPU/CPU local geralmente nao ganha rodando 2 modelos
# pesados juntos. Da para subir se a maquina aguentar.
_MAX_WORKERS = 1
_executor = ThreadPoolExecutor(max_workers=_MAX_WORKERS)
_jobs = {}
_lock = threading.Lock()


class _Cancelado(Exception):
    pass


def _novo_id():
    return uuid.uuid4().hex[:12]


def enfileirar(nome, funcao, *args, **kwargs):
    """
    Agenda uma funcao para rodar em background.
    A funcao recebe um 'ctx' como primeiro argumento com:
        ctx.progresso(0..100, "mensagem")
        ctx.checar_cancelamento()   (levanta _Cancelado se pediram cancel)
    Retorna o id do job imediatamente.
    """
    jid = _novo_id()
    with _lock:
        _jobs[jid] = {
            "id": jid, "nome": nome, "estado": "fila", "progresso": 0,
            "mensagem": "Na fila...", "resultado": None, "erro": None,
            "criado": time.time(), "inicio": None, "fim": None,
            "_cancelar": False,
        }
    _executor.submit(_rodar, jid, funcao, args, kwargs)
    return jid


class _Ctx:
    def __init__(self, jid):
        self.jid = jid

    def progresso(self, pct, msg=None):
        with _lock:
            j = _jobs.get(self.jid)
            if not j:
                return
            j["progresso"] = int(max(0, min(100, pct)))
            if msg:
                j["mensagem"] = msg

    def checar_cancelamento(self):
        with _lock:
            j = _jobs.get(self.jid)
            if j and j["_cancelar"]:
                raise _Cancelado()


def _rodar(jid, funcao, args, kwargs):
    with _lock:
        j = _jobs.get(jid)
        if not j:
            return
        if j["_cancelar"]:
            j["estado"] = "cancelado"
            j["fim"] = time.time()
            return
        j["estado"] = "rodando"
        j["inicio"] = time.time()
        j["mensagem"] = "Processando..."
    ctx = _Ctx(jid)
    try:
        res = funcao(ctx, *args, **kwargs)
        with _lock:
            j = _jobs.get(jid)
            if j:
                j["estado"] = "ok"
                j["progresso"] = 100
                j["mensagem"] = "Concluido"
                j["resultado"] = res
                j["fim"] = time.time()
    except _Cancelado:
        with _lock:
            j = _jobs.get(jid)
            if j:
                j["estado"] = "cancelado"
                j["mensagem"] = "Cancelado pelo usuario"
                j["fim"] = time.time()
    except Exception as e:
        with _lock:
            j = _jobs.get(jid)
            if j:
                j["estado"] = "erro"
                j["erro"] = str(e)
                j["mensagem"] = "Erro: {}".format(e)
                j["fim"] = time.time()


def status(jid):
    with _lock:
        j = _jobs.get(jid)
        if not j:
            return {"erro": "Job nao encontrado."}
        return _publico(j)


def cancelar(jid):
    with _lock:
        j = _jobs.get(jid)
        if not j:
            return {"erro": "Job nao encontrado."}
        if j["estado"] in ("ok", "erro", "cancelado"):
            return {"ok": False, "motivo": "Job ja terminou ({}).".format(j["estado"])}
        j["_cancelar"] = True
        if j["estado"] == "fila":
            j["estado"] = "cancelado"
            j["mensagem"] = "Cancelado antes de iniciar"
            j["fim"] = time.time()
        return {"ok": True}


def listar(limite=50):
    with _lock:
        js = sorted(_jobs.values(), key=lambda x: -x["criado"])[:limite]
        return [_publico(j) for j in js]


def limpar_concluidos():
    with _lock:
        vivos = {k: v for k, v in _jobs.items()
                 if v["estado"] in ("fila", "rodando")}
        removidos = len(_jobs) - len(vivos)
        _jobs.clear()
        _jobs.update(vivos)
    return removidos


def _publico(j):
    dur = None
    if j.get("inicio"):
        fim = j.get("fim") or time.time()
        dur = round(fim - j["inicio"], 1)
    return {
        "id": j["id"], "nome": j["nome"], "estado": j["estado"],
        "progresso": j["progresso"], "mensagem": j["mensagem"],
        "resultado": j["resultado"], "erro": j["erro"],
        "duracao_s": dur,
    }
