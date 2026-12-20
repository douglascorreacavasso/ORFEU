# -*- coding: utf-8 -*-
"""
Auto-atualizacao do ORFEU, automatica e com SEGURANCA ANTI-LOOP.

Como funciona:
  - verificar(): olha se ha novidade no repositorio (git) sem aplicar.
  - aplicar(): faz o git pull e devolve se algo mudou.
  - reiniciar(): fecha e reabre o proprio app.

Anti-loop (o ponto critico que o usuario pediu):
  - Toda tentativa de auto-update grava um registro em .update_guard.json
    com a hora. Se houver muitas tentativas em pouco tempo (ex.: 3 em
    10 minutos), o auto-update se DESLIGA sozinho ate a proxima abertura
    manual. Assim o app nunca entra em ciclo de reiniciar pra sempre.
  - O reinicio so acontece se aplicar() disse que algo MUDOU de verdade.
    Sem mudanca -> sem reinicio.
"""
import os
import sys
import json
import time
import subprocess

RAIZ = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(RAIZ, ".update_guard.json")

# limites do anti-loop
JANELA_SEG = 600      # 10 minutos
MAX_TENTATIVAS = 3    # no maximo 3 auto-updates dentro da janela


def _ler_guard():
    try:
        with open(GUARD, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"tentativas": []}


def _gravar_guard(d):
    try:
        with open(GUARD, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except Exception:
        pass


def pode_tentar():
    """True se ainda esta dentro do limite anti-loop."""
    g = _ler_guard()
    agora = time.time()
    recentes = [t for t in g.get("tentativas", []) if agora - t < JANELA_SEG]
    return len(recentes) < MAX_TENTATIVAS


def _registrar_tentativa():
    g = _ler_guard()
    agora = time.time()
    recentes = [t for t in g.get("tentativas", []) if agora - t < JANELA_SEG]
    recentes.append(agora)
    _gravar_guard({"tentativas": recentes})


def _git(args, timeout=120):
    return subprocess.run(["git"] + args, cwd=RAIZ,
                          capture_output=True, text=True, timeout=timeout)


def tem_git():
    """Se a pasta e um repositorio git (necessario pra auto-update)."""
    return os.path.isdir(os.path.join(RAIZ, ".git"))


def verificar():
    """Verifica se ha atualizacao disponivel SEM aplicar.
    Retorna dict: {disponivel: bool, motivo: str}."""
    if getattr(sys, "frozen", False):
        return {"disponivel": False, "motivo": "Distribuição EXE: use o atalho ORFEU - Verificar atualizações no menu Iniciar."}
    if not tem_git():
        return {"disponivel": False, "motivo": "Esta versao nao veio por git (sem auto-update)."}
    try:
        _git(["fetch", "--quiet"])
        local = _git(["rev-parse", "HEAD"]).stdout.strip()
        remoto = _git(["rev-parse", "@{u}"]).stdout.strip()
        if not remoto:
            return {"disponivel": False, "motivo": "Sem branch remoto configurado."}
        if local and remoto and local != remoto:
            return {"disponivel": True, "motivo": "Ha uma atualizacao disponivel."}
        return {"disponivel": False, "motivo": "Voce ja esta na versao mais nova."}
    except Exception as e:
        return {"disponivel": False, "motivo": "Nao consegui verificar: {}".format(e)}


def aplicar():
    """Aplica a atualizacao (git pull), respeitando o anti-loop.
    Retorna dict: {ok, mudou, msg}."""
    if getattr(sys, "frozen", False):
        return {"ok": False, "mudou": False, "msg": "Use o atualizador do instalador no menu Iniciar; git pull não se aplica ao EXE."}
    if not tem_git():
        return {"ok": False, "mudou": False, "msg": "Esta versao nao veio por git."}
    if not pode_tentar():
        return {"ok": False, "mudou": False,
                "msg": "Auto-update pausado por seguranca (muitas tentativas seguidas). "
                       "Reabra o ORFEU pra tentar de novo."}
    _registrar_tentativa()
    try:
        antes = _git(["rev-parse", "HEAD"]).stdout.strip()
        r = _git(["pull", "--ff-only"], timeout=180)
        depois = _git(["rev-parse", "HEAD"]).stdout.strip()
        mudou = bool(antes and depois and antes != depois)
        if r.returncode != 0:
            saida = (r.stderr or r.stdout or "").strip()
            return {"ok": False, "mudou": False,
                    "msg": "Nao consegui atualizar: {}".format(saida[-200:])}
        if mudou:
            return {"ok": True, "mudou": True, "msg": "Atualizado! Reiniciando o ORFEU..."}
        return {"ok": True, "mudou": False, "msg": "Ja estava atualizado."}
    except Exception as e:
        return {"ok": False, "mudou": False, "msg": "Erro ao atualizar: {}".format(e)}


def limpar_guard():
    """Zera o anti-loop (chamado numa abertura BEM sucedida do app)."""
    _gravar_guard({"tentativas": []})


def reiniciar():
    """Reinicia o proprio ORFEU: abre uma nova instancia e fecha a atual.
    Usado apos aplicar() com mudanca. Detecta ORFEU.py ou desktop.py."""
    app = None
    for cand in ("ORFEU.py", "desktop.py"):
        p = os.path.join(RAIZ, cand)
        if os.path.exists(p):
            app = p
            break
    if not app:
        return False
    # usa o mesmo Python que esta rodando (nunca depende de associacao .py)
    py = sys.executable
    pyw = py.replace("python.exe", "pythonw.exe")
    exe = pyw if os.path.exists(pyw) else py
    try:
        # abre a nova instancia desacoplada
        if os.name == "nt":
            subprocess.Popen([exe, app], cwd=RAIZ,
                             creationflags=0x00000008)  # DETACHED_PROCESS
        else:
            subprocess.Popen([exe, app], cwd=RAIZ, start_new_session=True)
        return True
    except Exception:
        return False
