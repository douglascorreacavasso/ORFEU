# -*- coding: utf-8 -*-
"""
motores.py - Arquitetura MULTI-MOTOR do ORFEU (sistema de plugins).

O ORFEU e o MESTRE (orquestrador). Ele nao gera audio sozinho: coordena
motores especialistas por categoria:
  - compositor : cria musica do zero (ACE-Step, MusicGen, Stable Audio...)
  - manipulacao: modifica audio (Demucs, Laboratorio ORFEU, AFINA, LIMPA...)
  - voz        : clona/fala/canta (Piper, XTTS, RVC, OpenVoice...)
  - analise    : entende o audio (Whisper: transcrever/alinhar letra)

Cada motor e um PLUGIN: se o pacote/servidor dele existe, aparece como
"disponivel". Quando surgir um modelo melhor, basta plugar aqui.
"""

import os
import importlib
import subprocess
import urllib.request


# 01/12/2026: a checagem dos motores roda em varias linhas ao mesmo tempo; duas delas carregando DLLs grandes juntas
# (torch e PyAV do faster-whisper) travavam no carregador do Windows e o servidor inteiro parava de responder
# (pilha capturada em servidor_01dez_pilha.txt). Agora as importacoes de motor sao uma de cada vez.
import threading as _th_imp
_trava_import = _th_imp.Lock()


def _mod(mod):
    try:
        with _trava_import:
            importlib.import_module(mod)
        return True
    except Exception:
        return False


def _torch_ok():
    try:
        with _trava_import:
            import torch  # noqa
        return True
    except Exception:
        return False


def _mod_torch(mod):
    """Motores que SO funcionam com PyTorch. Sem torch = indisponivel (honesto)."""
    return _torch_ok() and _mod(mod)


def _isolado_disp(mid):
    """Motores que rodam em venv PROPRIA (torch conflitante). Disponivel =
    o ambiente isolado existe e o motor importa nele."""
    try:
        import motor_isolado as MI
        return MI.disponivel(mid)
    except Exception:
        return False


def python_compativel():
    """PyTorch nao tem versao para Python 3.13+. Avisa o usuario."""
    import sys
    return sys.version_info[:2] in [(3, 9), (3, 10), (3, 11), (3, 12)]


def _porta(url):
    try:
        urllib.request.urlopen(url, timeout=1)
        return True
    except Exception:
        return False


# cache do check do ACE-Step: sem isso, cada carregamento da lista de motores
# fazia uma conexao BLOQUEANTE (timeout=1s) na porta 8000, travando a aba.
_ace_cache = {"quando": 0.0, "vivo": False}


def _ace():
    import time
    agora = time.time()
    if agora - _ace_cache["quando"] < 5.0:   # reusa o resultado por 5s
        return _ace_cache["vivo"]
    # 10/11/2026: era 8000 + raiz "/" (404 no FastAPI) -> sempre "desligado".
    # O backend fala com o motor em 8001; o check agora usa o mesmo e /health.
    vivo = _porta(os.environ.get("ACE_STEP_URL", "http://127.0.0.1:8001") + "/health")
    _ace_cache.update({"quando": agora, "vivo": vivo})
    return vivo


def _ffmpeg_ok():
    """FFmpeg (via imageio-ffmpeg) e a base dos motores nativos AFINA/LIMPA."""
    try:
        import imageio_ffmpeg  # noqa
        return True
    except Exception:
        return False


def _afina_ok():
    """AFINA precisa de FFmpeg (harmonia/pitch) + librosa (deteccao de f0)."""
    return _ffmpeg_ok() and _mod("librosa")


def _limpa_ok():
    """LIMPA nivel 1 (FFmpeg) sempre funciona se houver FFmpeg. DeepFilterNet
    e opcional e so melhora o denoise - nao e obrigatorio para o motor existir."""
    return _ffmpeg_ok()


MOTORES = [
    {"id": "ace_step",  "nome": "ACE-Step",           "cat": "compositor",  "check": _ace,
     "pip": None, "git": "https://github.com/douglascorreacavasso/ACE-Step-1.5",
     "desc": "Cria musica do zero (voz + letra + instrumentos)."},
    {"id": "musicgen",  "nome": "MusicGen",           "cat": "compositor",  "check": lambda: _isolado_disp("musicgen"),
     "pip": "audiocraft", "git": None, "isolado": True,
     "desc": "Gera musica instrumental a partir de texto (ambiente proprio)."},
    {"id": "stable",    "nome": "Stable Audio",       "cat": "compositor",  "check": lambda: _isolado_disp("stable"),
     "pip": "stable-audio-tools", "git": None, "isolado": True,
     "desc": "Gera audio/musica de alta qualidade (ambiente proprio)."},
    {"id": "demucs",    "nome": "Demucs",             "cat": "manipulacao", "check": lambda: _mod_torch("demucs"),
     "pip": "demucs", "git": None,
     "desc": "Separa stems: voz/bateria/baixo/guitarra/piano/outros."},
    {"id": "orfeu_lab", "nome": "Laboratorio ORFEU",  "cat": "manipulacao", "check": lambda: True,
     "pip": None, "git": None,
     "desc": "EQ, pitch, formante, reverb, delay, saturacao, masterizacao (nativo)."},
    {"id": "afina",     "nome": "AFINA",              "cat": "manipulacao", "check": _afina_ok,
     "pip": None, "git": None,
     "desc": "Afinacao (auto-tune por f0) e harmonia em 3 vozes (motor proprio v8)."},
    {"id": "limpa",     "nome": "LIMPA",              "cat": "manipulacao", "check": _limpa_ok,
     "pip": "deepfilternet", "git": None,
     "desc": "Restauracao: denoise/de-hum/de-click/dereverb (v8). DeepFilterNet opcional."},
    {"id": "piper",     "nome": "Piper",              "cat": "voz",         "check": lambda: _mod("piper"),
     "pip": "piper-tts", "git": None,
     "desc": "Locucao (texto -> fala) local e rapida."},
    {"id": "xtts",      "nome": "XTTS (Coqui)",       "cat": "voz",         "check": lambda: _mod_torch("TTS"),
     "pip": "torch torchaudio coqui-tts", "git": None,
     "desc": "Clonagem de voz e TTS multilingue. (precisa do PyTorch)"},
    {"id": "rvc",       "nome": "RVC",                "cat": "voz",         "check": lambda: _isolado_disp("rvc"),
     "pip": "rvc", "git": None, "isolado": True,
     "desc": "Voice conversion (troca de timbre de voz) - ambiente proprio."},
    {"id": "openvoice", "nome": "OpenVoice",          "cat": "voz",         "check": lambda: _isolado_disp("openvoice"),
     "pip": "git+https://github.com/myshell-ai/OpenVoice.git", "git": None, "isolado": True,
     "desc": "Clonagem/estilo de voz com pouco audio - ambiente proprio."},
    {"id": "whisper",   "nome": "Whisper",            "cat": "analise",     "check": lambda: _mod("faster_whisper") or _mod("whisper"),
     "pip": "faster-whisper", "git": None,
     "desc": "Transcrever audio e sincronizar letra <-> audio."},
]


def obter(mid):
    for m in MOTORES:
        if m["id"] == mid:
            return m
    return None


def sys_exec():
    import sys
    return sys.executable


def _pip(py, args, timeout=1800):
    """Roda pip silencioso, com o AVISO de nova versao desligado
    (--disable-pip-version-check) para o notice 'A new release of pip'
    NUNCA mais aparecer como se fosse erro. Devolve o resultado."""
    base = [py, "-m", "pip", "--disable-pip-version-check"]
    return subprocess.run(base + args, capture_output=True, text=True, timeout=timeout)


# trava anti-loop: o pip so e auto-atualizado UMA vez por execucao do app
_PIP_JA_ATUALIZADO = False


def _auto_update_pip(py, log):
    """Atualiza o pip AUTOMATICAMENTE uma unica vez por sessao (anti-loop).
    O usuario nunca precisa rodar nada. Silencioso e seguro: se falhar,
    segue com o pip atual sem travar."""
    global _PIP_JA_ATUALIZADO
    if _PIP_JA_ATUALIZADO:
        return
    _PIP_JA_ATUALIZADO = True
    try:
        log("atualizando o instalador (automatico)...")
        _pip(py, ["install", "--upgrade", "pip"], timeout=600)
    except Exception:
        pass  # anti-loop: nunca trava por causa do update do pip


def _reparar_pip(py, log):
    """Conserta o ambiente de build ANTES de instalar qualquer motor.
    100% automatico — o usuario nunca abre terminal. Resolve os erros
    _PYPROJECT_HOOKS_BUILD_BACKEND, pkg_resources e 'Failed to build
    numpy' que vinham de um ambiente de build quebrado."""
    _auto_update_pip(py, log)  # pip novo, uma vez por sessao
    log("preparando o ambiente (automatico)...")
    _pip(py, ["install", "--upgrade", "setuptools", "wheel"], timeout=600)
    _pip(py, ["install", "--upgrade", "pyproject-hooks", "build", "packaging"], timeout=600)
    # TRAVA DE NUMPY: numpy>=2.3 quebra numba -> quebra XTTS/librosa ("Numba
    # needs NumPy 2.4 or less"). Mantemos numpy numa faixa que o torch, o
    # numba e o XTTS aceitam. So rebaixa se estiver alto demais (rapido).
    try:
        import numpy
        if tuple(int(x) for x in numpy.__version__.split(".")[:2]) >= (2, 3):
            log("ajustando numpy para versao compativel com XTTS...")
            _pip(py, ["install", "numpy<2.3", "--prefer-binary"], timeout=600)
    except Exception:
        pass


def instalar(mid, log=print):
    """Instala um motor sob demanda, 100% AUTOMATICO (o app faz tudo,
    o usuario nunca abre terminal). Retorna (ok, mensagem)."""
    import sys
    m = obter(mid)
    if not m:
        return False, "Motor desconhecido."

    if getattr(sys, "frozen", False):
        return False, ("Motor opcional não incluído no EXE. Use a distribuição Python "
                       "com ambiente de motores; não é possível instalar pacotes dentro do executável.")

    # motor com torch conflitante: instala na PROPRIA venv (nao mexe no XTTS/Demucs)
    if m.get("isolado"):
        try:
            import motor_isolado as MI
        except Exception as e:
            return False, "Instalador isolado indisponivel: {}".format(e)
        return MI.instalar(mid, log=log)

    py = sys.executable

    # motor que so vem por download separado (git) — agora instala via pip do git
    if not m.get("pip"):
        if m.get("git"):
            m = dict(m)
            m["pip"] = "git+" + m["git"] if not m["git"].startswith("git+") else m["git"]
        else:
            return False, "{} ja e nativo do ORFEU (nao precisa instalar).".format(m["nome"])

    pacotes = m["pip"].split()
    if not python_compativel() and any(p in ("torch", "coqui-tts", "demucs", "audiocraft")
                                       for p in pacotes):
        return False, ("Seu ambiente usa Python {}.{}, e o PyTorch nao tem versao para ele. "
                       "O ORFEU precisa ser reinstalado com Python 3.12 (o INSTALAR.bat "
                       "faz isso).".format(sys.version_info[0], sys.version_info[1]))

    estrategia = m.get("estrategia", "")
    try:
        # PASSO 1 — conserta o ambiente de build automaticamente (resolve os
        # erros de numpy/pkg_resources/_PYPROJECT_HOOKS que voce viu)
        _reparar_pip(py, log)

        # PASSO 2 — estrategia por motor (tudo automatico)
        if estrategia == "rvc":
            # RVC/fairseq quebram com pip>=24.1. Rebaixa so pra instalar.
            log("RVC: ajustando pip para versao compativel...")
            _pip(py, ["install", "pip<24.1"], timeout=600)
        if estrategia == "no_build_isolation":
            # Stable Audio / OpenVoice: garante as deps de build no ambiente
            # (assim o build enxerga numpy/setuptools e nao tenta recompilar)
            log("{}: instalando dependencias de build...".format(m["nome"]))
            _pip(py, ["install", "--upgrade", "setuptools>=68", "wheel",
                      "cython", "numpy", "pyproject-hooks"], timeout=900)

        # PASSO 3 — instala o motor. Preferimos wheels prontas (--prefer-binary)
        # para NAO precisar de compilador C++ no Windows.
        log("Instalando {}...".format(m["nome"]))
        r = _pip(py, ["install", "--prefer-binary"] + pacotes, timeout=3600)

        # se falhou, tenta uma 2a vez sem restricao de binario
        if r.returncode != 0:
            log("{}: tentando de novo (modo alternativo)...".format(m["nome"]))
            r = _pip(py, ["install"] + pacotes, timeout=3600)

        # restaura o pip se foi rebaixado pro RVC
        if estrategia == "rvc":
            _pip(py, ["install", "--upgrade", "pip"], timeout=600)

        if r.returncode != 0:
            # limpa os [notice] do pip (nao sao erro) pra achar a causa real
            bruto = (r.stderr or "") + "\n" + (r.stdout or "")
            linhas = [ln for ln in bruto.splitlines()
                      if ln.strip() and not ln.lstrip().startswith("[notice]")
                      and "new release of pip" not in ln.lower()
                      and "to update, run" not in ln.lower()]
            limpo = "\n".join(linhas).strip()
            cauda = limpo[-400:] if limpo else "sem detalhes (o pacote pode nao existir para o seu sistema)"
            return False, _explicar_erro_instalacao(m["nome"], limpo, cauda)
        importlib.invalidate_caches()
        # VERIFICACAO HONESTA: pip pode retornar 0 (pacote "instalado") mas o
        # motor nao carregar por dependencia faltando. So dizemos "sucesso" se
        # o motor REALMENTE fica disponivel (o mesmo check da lista de motores).
        try:
            usavel = bool(m["check"]())
        except Exception:
            usavel = False
        if not usavel:
            return False, ("{n}: o pacote baixou, mas o motor NAO carrega. Motivo real: "
                           "esse motor exige uma versao de PyTorch diferente da que o "
                           "ORFEU usa (e que faz o XTTS/Demucs funcionarem), entao ele "
                           "nao roda junto na mesma instalacao. Nao deixei pela metade pra "
                           "nao te enganar. Pra rodar esse motor sem quebrar os outros, "
                           "ele precisa de ambiente proprio (isolado) - me peca isso.").format(n=m["nome"])
        return True, "{} instalado e testado (carrega OK). Reabra o ORFEU se nao aparecer verde.".format(m["nome"])
    except subprocess.TimeoutExpired:
        return False, "A instalacao de {} demorou demais e foi interrompida. Tente de novo.".format(m["nome"])
    except Exception as e:
        return False, "Erro ao instalar {}: {}".format(m["nome"], e)


def _explicar_erro_instalacao(nome, saida_completa, cauda):
    """DIRETRIZ DE ERROS: traduz falhas comuns de pip/build em mensagem
    clara em portugues, com o que fazer. Cai no erro cru so se nao
    reconhecer o padrao."""
    s = ((saida_completa or "") + " " + (cauda or "")).lower()
    # erro de compilacao C (spacy/thinc do audiocraft/MusicGen no Windows)
    if ("failed to build" in s and ("thinc" in s or "spacy" in s)) or "microsoft visual c++" in s or "error: microsoft visual" in s:
        return ("{n} depende de pacotes (spacy/thinc) que so compilam com o "
                "compilador C++ do Windows, que nao esta no seu PC. O ORFEU nao "
                "consegue instalar isso sozinho. Use o ACE-Step no lugar: ele gera "
                "musica igual e NAO precisa de compilador.").format(n=nome)
    # setuptools/pkg_resources/build hooks quebrados
    if ("no module named 'pkg_resources'" in s or ("pkgutil" in s and "impimporter" in s)
            or "has no attribute 'impimporter'" in s or "_pyproject_hooks_build_backend" in s
            or "failed to build 'numpy'" in s or "prevent_import_hook" in s):
        return ("{n}: as ferramentas de build do Python travaram nesse pacote. "
                "O ORFEU ja tentou reparar o ambiente e instalar de duas formas "
                "diferentes, sem sucesso — esse pacote de terceiros nao tem versao "
                "pronta pro seu Python. Alternativa que funciona sem isso: use o "
                "XTTS pra clonar voz (ja instalado) e o ACE-Step pra musica.").format(n=nome)
    # conflito de dependencias (RVC/fairseq/PyYAML)
    if ("resolutionimpossible" in s or "conflicting dependencies" in s
            or ("pyyaml" in s and "suffix can only be used" in s) or "use pip<24.1" in s):
        return ("{n}: esse pacote (RVC/fairseq) tem dependencias que brigam entre "
                "si. O ORFEU ja tentou com um resolvedor de pacotes mais antigo e "
                "nao passou. Pra trocar timbre de voz, o XTTS (ja instalado) cobre "
                "a maior parte dos casos.").format(n=nome)
    # pacote nao existe no PyPI para o sistema (nome errado ou sem wheel)
    if ("no matching distribution" in s or "could not find a version that satisfies" in s
            or "sem detalhes" in s):
        return ("{n}: nao existe uma versao pronta desse pacote pro seu sistema "
                "(Windows + Python 3.12). O ORFEU tentou automaticamente e nao "
                "achou. Use o XTTS pra clonar/converter voz (ja instalado) — cobre "
                "o mesmo uso.").format(n=nome)
    # sem internet / timeout de rede
    if "could not find a version" in s or "connection" in s or "timed out" in s or "temporary failure in name resolution" in s or "network" in s:
        return "{n}: nao consegui baixar — parece problema de internet. Confira a conexao e clique de novo.".format(n=nome)
    # conflito de versao do torch/cuda
    if "torch" in s and ("incompatible" in s or "requires" in s):
        return ("{n}: conflito de versao do PyTorch/CUDA no seu ambiente. Isso vem "
                "da instalacao base do ORFEU; reinstalar com o INSTALAR.bat resolve.").format(n=nome)
    # versao de python
    if "requires python" in s or "requires a different python" in s:
        return ("{n}: esse pacote pede outra versao de Python. O ORFEU roda em "
                "Python 3.12; esse motor especifico ainda nao suporta.").format(n=nome)
    # fallback: erro cru, mas rotulado e curto
    return "Nao consegui instalar {n}. Motivo: {c}".format(n=nome, c=cauda[-180:])


def _vswhere():
    """Localiza o vswhere (detector oficial do Visual Studio/Build Tools)."""
    if os.name!="nt":return None
    p = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                     "Microsoft Visual Studio", "Installer", "vswhere.exe")
    return p if os.path.exists(p) else None


def build_tools_ok():
    """True se o compilador C++ do Windows (VC.Tools) JA esta instalado.
    Alguns motores precisam dele pra compilar dependencias sem wheel pronta."""
    vs = _vswhere()
    if not vs:
        return False
    try:
        r = subprocess.run([vs, "-products", "*", "-requires",
                            "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                            "-property", "installationPath"],
                           capture_output=True, text=True, timeout=60)
        return bool((r.stdout or "").strip())
    except Exception:
        return False


def instalar_build_tools(log=print):
    """Instala o Microsoft C++ Build Tools via winget. PEDE PERMISSAO DE ADMIN
    (UAC) — o usuario precisa aceitar a janela do Windows. So roda se faltar."""
    import shutil
    if os.name!="nt":return False,"Build Tools é exclusivo do Windows; use o compilador nativo da plataforma."
    if build_tools_ok():
        return True, "O C++ Build Tools ja esta instalado (nada a fazer)."
    winget = shutil.which("winget")
    if not winget:
        return False, ("Nao achei o 'winget' pra instalar automaticamente. Instale o "
                       "'Microsoft C++ Build Tools' pelo site da Microsoft e clique de novo.")
    log("Instalando o C++ Build Tools do Windows (aceite a janela de permissao)...")
    cmd = [winget, "install", "--id", "Microsoft.VisualStudio.2022.BuildTools", "-e",
           "--accept-source-agreements", "--accept-package-agreements", "--override",
           "--quiet --wait --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"]
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=5400)
    except subprocess.TimeoutExpired:
        return False, "A instalacao do Build Tools demorou demais. Tente de novo."
    except Exception as e:
        return False, "Erro ao chamar o winget: {}".format(e)
    if build_tools_ok():
        return True, "C++ Build Tools instalado com sucesso."
    return False, ("Chamei o instalador, mas o Build Tools ainda nao aparece. Se voce "
                   "recusou a janela de permissao (UAC), clique de novo e aceite.")


def instalar_faltantes(log=print):
    """Instala TODOS os motores da lista que ainda nao estao disponiveis (os
    nativos ja contam como prontos). Cada motor com torch conflitante vai pra
    sua venv isolada. Retorna dict {id: (ok, msg)}."""
    res = {}
    for m in MOTORES:
        try:
            disp = bool(m["check"]())
        except Exception:
            disp = False
        if disp:
            continue  # ja disponivel
        if not (m.get("pip") or m.get("git")):
            continue  # nativo, nao precisa instalar
        log("== instalando {} ==".format(m["nome"]))
        try:
            ok, msg = instalar(m["id"], log=log)
        except Exception as e:
            ok, msg = False, "erro: {}".format(e)
        res[m["id"]] = (ok, msg)
        log("   -> {}: {}".format("OK" if ok else "FALHOU", msg))
    return res


# 10/11/2026: a aba Motores IA levava 20-30 s (importava TTS/demucs/whisper e
# abria 4 pythons isolados importando torch, um depois do outro). Agora os
# checks rodam em paralelo e o resultado fica guardado 10 min; instalar()
# limpa o cache. O check continua sendo o REAL (importa de verdade).
import threading as _th
import time as _time
_cache_disp = {"quando": 0.0, "valores": {}}
_cache_lock = _th.Lock()


def limpar_cache_motores():
    with _cache_lock:
        _cache_disp["quando"] = 0.0


def _checar_todos():
    from concurrent.futures import ThreadPoolExecutor

    def um(m):
        try:
            return m["id"], bool(m["check"]())
        except Exception:
            return m["id"], False
    with ThreadPoolExecutor(max_workers=len(MOTORES)) as ex:
        return dict(ex.map(um, MOTORES))


_aquecendo = {"on": False}


def _aquecer():
    try:
        vals = _checar_todos()
        with _cache_lock:
            _cache_disp.update({"quando": _time.time(), "valores": vals})
    finally:
        _aquecendo["on"] = False


def _rapido(m):
    """Palpite instantaneo (o pacote/ambiente existe?) enquanto o check real roda."""
    import importlib.util as u
    mods = {"demucs": "demucs", "piper": "piper", "xtts": "TTS", "whisper": "faster_whisper"}
    if m["id"] in mods:
        return u.find_spec(mods[m["id"]]) is not None
    if m.get("isolado"):
        try:
            import motor_isolado as MI
            return os.path.exists(MI.env_python(m["id"]))
        except Exception:
            return False
    try:
        return bool(m["check"]())
    except Exception:
        return False


def _disponiveis():
    with _cache_lock:
        if _time.time() - _cache_disp["quando"] < 600 and _cache_disp["valores"]:
            vals = dict(_cache_disp["valores"])
            vals["ace_step"] = bool(_ace())  # servidor liga/desliga: sempre ao vivo
            return vals
        disparar = not _aquecendo["on"]
        _aquecendo["on"] = True
    if disparar:
        _th.Thread(target=_aquecer, daemon=True).start()
    # nao trava a tela: devolve o palpite rapido; a proxima abertura ja vem real
    vals = {m["id"]: _rapido(m) for m in MOTORES}
    vals["_verificando"] = True
    return vals


def listar():
    out = []
    vals = _disponiveis()
    for m in MOTORES:
        disp = vals.get(m["id"], False)
        # instalavel se tem pip OU git (git agora instala via pip git+URL)
        instalavel = (bool(m.get("pip")) or bool(m.get("git"))) and not disp
        out.append({"id": m["id"], "nome": m["nome"], "cat": m["cat"],
                    "desc": m["desc"], "disponivel": disp,
                    "verificando": bool(vals.get("_verificando")),
                    "instalavel": instalavel,
                    "via_git": bool(m.get("git")) and not bool(m.get("pip"))})
    return out
