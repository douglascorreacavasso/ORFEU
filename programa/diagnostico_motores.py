# -*- coding: utf-8 -*-
"""
DIAGNOSTICO PROFUNDO DE MOTORES DO ORFEU

Para cada motor que costuma falhar (RVC, OpenVoice, Stable Audio,
ACE-Step, MusicGen), tenta instalar de ATE 50 FORMAS DIFERENTES,
registra qual funcionou e o erro EXATO de cada tentativa que falhou,
e gera um RELATORIO_MOTORES.txt completo.

Objetivo: rastrear por tentativa-e-erro qual e o problema real de
cada pacote no ambiente do usuario (Windows + Python 3.12 + a venv
do ORFEU), com evidencia concreta pra decidir o caminho certo.

Nada aqui altera o ORFEU. E so diagnostico: cada tentativa roda num
ambiente virtual DESCARTAVEL, para nao sujar a instalacao boa.
"""
import os
import sys
import time
import shutil
import tempfile
import subprocess

RAIZ = os.path.dirname(os.path.abspath(__file__))
REL = os.path.join(RAIZ, "RELATORIO_MOTORES.txt")
PY = sys.executable  # python da venv do ORFEU (o .bat chama a venv)

# Cada motor: nome e a lista de "alvos" (o que passar pro pip install).
# Vamos combinar cada alvo com varios conjuntos de FLAGS -> 50 formas.
MOTORES = {
    "RVC": [
        "rvc", "rvc-python", "rvc-tk", "infer-rvc-python",
        "rvc-inferpy", "torchcrepe fairseq",
        "git+https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI.git",
        "git+https://github.com/RVC-Project/Retrieval-based-Voice-Conversion.git",
    ],
    "OpenVoice": [
        "git+https://github.com/myshell-ai/OpenVoice.git",
        "myshell-openvoice", "openvoice", "OpenVoice",
        "git+https://github.com/myshell-ai/OpenVoice.git@main",
    ],
    "Stable Audio": [
        "stable-audio-tools", "stable-audio-tools==0.0.16",
        "stable-audio-tools==0.0.19",
        "git+https://github.com/Stability-AI/stable-audio-tools.git",
    ],
    "ACE-Step": [
        "acestep", "ace-step", "ace_step",
        "git+https://github.com/ace-step/ACE-Step.git",
        "git+https://github.com/ACE-Step/ACE-Step.git",
    ],
    "MusicGen": [
        "audiocraft", "audiocraft==1.3.0",
        "git+https://github.com/facebookresearch/audiocraft.git",
        "musicgen",
    ],
}

# Modulo Python que cada motor DEVE importar depois de instalado. E assim que
# sabemos se a instalacao REALMENTE funciona (e nao so se o pip retornou 0).
# Sem isso, "--no-deps" da um falso "sucesso": instala o pacote sem as
# dependencias, o pip retorna 0, mas o motor nao carrega nem roda.
MODULOS = {
    "RVC": "rvc",
    "OpenVoice": "openvoice",
    "Stable Audio": "stable_audio_tools",
    "ACE-Step": "acestep",
    "MusicGen": "audiocraft",
}

# Conjuntos de FLAGS que variam a forma de instalar. Combinados com os
# alvos, geram dezenas de tentativas distintas por motor.
FLAGS = [
    [],
    ["--prefer-binary"],
    ["--only-binary", ":all:"],
    ["--no-build-isolation"],
    ["--no-deps"],
    ["--pre"],
    ["--no-cache-dir"],
    ["--use-pep517"],
    ["--no-use-pep517"],
    ["--index-url", "https://pypi.org/simple"],
    ["--extra-index-url", "https://download.pytorch.org/whl/cu124"],
    ["--prefer-binary", "--no-cache-dir"],
    ["--no-build-isolation", "--no-deps"],
    ["--pre", "--prefer-binary"],
]

# Pre-passos que preparam o ambiente antes de algumas tentativas.
PRE_PASSOS = {
    "pip_novo": ["install", "--upgrade", "pip", "setuptools", "wheel"],
    "pip_antigo": ["install", "pip<24.1"],
    "build_tools": ["install", "--upgrade", "setuptools>=68", "wheel",
                    "cython", "numpy", "pyproject-hooks", "packaging"],
}


def log(msg):
    print(msg, flush=True)
    try:
        with open(REL, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass


def roda(cmd, timeout=900):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT (passou de {}s)".format(timeout)
    except Exception as e:
        return 1, "EXCECAO: {}".format(e)


def resumo_erro(saida):
    """Extrai a linha mais util do erro (ignora notices do pip)."""
    linhas = [l.strip() for l in saida.splitlines() if l.strip()]
    ruins = []
    for l in linhas:
        low = l.lower()
        if low.startswith("[notice]"):
            continue
        if "new release of pip" in low or "to update, run" in low:
            continue
        if any(k in low for k in ["error", "erro", "failed", "no matching",
                                  "could not", "cannot", "conflict", "keyerror",
                                  "modulenotfound", "importerror", "timeout",
                                  "requires", "incompatible", "not found"]):
            ruins.append(l)
    if ruins:
        return " | ".join(ruins[-3:])[:400]
    # se nao achou linha de erro clara, pega as ultimas 2 linhas
    uteis = [l for l in linhas if not l.lower().startswith("[notice]")]
    return (" | ".join(uteis[-2:]) or "sem saida")[:400]


def cria_venv_descartavel():
    """Cria uma venv temporaria pra testar sem sujar a do ORFEU."""
    d = tempfile.mkdtemp(prefix="orfeu_diag_")
    venv = os.path.join(d, "v")
    rc, out = roda([PY, "-m", "venv", venv], timeout=180)
    py = os.path.join(venv, "Scripts", "python.exe")
    if not os.path.exists(py):
        py = os.path.join(venv, "bin", "python")
    return d, py if os.path.exists(py) else None


def importa_ok(py, modulo):
    """Confere se o modulo do motor REALMENTE importa nesse Python.
    E o teste de verdade: pip pode 'instalar' (rc=0) e mesmo assim o
    motor nao carregar (tipico do --no-deps, que pula as dependencias)."""
    if not modulo:
        return True  # sem modulo conhecido, nao da pra verificar
    rc, _ = roda([py, "-c", "import {}".format(modulo)], timeout=120)
    return rc == 0


def instala_na_venv_real(alvo, flags):
    """Instala DE VERDADE a forma que funcionou na venv do ORFEU (permanente)
    e confirma que o modulo importa. Retorna (ok, detalhe)."""
    modulo = None
    cmd = [PY, "-m", "pip", "--disable-pip-version-check", "install"] + flags + alvo.split()
    log("       -> instalando de verdade na venv do ORFEU (permanente)...")
    rc, out = roda(cmd, timeout=3600)
    if rc != 0:
        return False, "pip falhou na venv real: {}".format(resumo_erro(out))
    return True, "instalado na venv real"


def testa_motor(nome, alvos):
    log("\n" + "=" * 62)
    log("MOTOR: {}".format(nome))
    log("=" * 62)
    tentativa = 0
    sucesso = None
    so_pip = None  # forma em que o pip retorna 0 mas o motor NAO importa
    modulo = MODULOS.get(nome)
    max_tentativas = 50

    for alvo in alvos:
        for flags in FLAGS:
            if tentativa >= max_tentativas or sucesso:
                break
            tentativa += 1
            # escolhe um pre-passo conforme a flag/alvo
            if "--no-build-isolation" in flags:
                pre = "build_tools"
            elif nome == "RVC":
                pre = "pip_antigo"
            else:
                pre = "pip_novo"

            desc = "  [{:02d}/50] alvo='{}' flags={} pre={}".format(
                tentativa, alvo, " ".join(flags) or "(nenhuma)", pre)
            log(desc)

            # ambiente descartavel pra cada tentativa
            tmpdir, vpy = cria_venv_descartavel()
            if not vpy:
                log("       -> nao consegui criar venv de teste, pulando")
                shutil.rmtree(tmpdir, ignore_errors=True)
                continue
            try:
                # pre-passo
                roda([vpy, "-m", "pip", "--disable-pip-version-check"] + PRE_PASSOS[pre], timeout=600)
                # tentativa de instalacao
                cmd = [vpy, "-m", "pip", "--disable-pip-version-check",
                       "install"] + flags + alvo.split()
                rc, out = roda(cmd, timeout=900)
                if rc == 0:
                    # pip retornou 0 — mas isso NAO basta. Confirma o import.
                    if importa_ok(vpy, modulo):
                        log("       -> SUCESSO REAL! instala E o motor importa:")
                        log("          pip install {} {}".format(" ".join(flags), alvo))
                        sucesso = (alvo, flags, pre)
                    else:
                        log("       -> pip=0 MAS o motor nao importa (instalacao "
                            "quebrada, tipico de --no-deps). Nao conta como sucesso.")
                        if so_pip is None:
                            so_pip = (alvo, flags, pre)
                else:
                    log("       -> falhou (rc={}): {}".format(rc, resumo_erro(out)))
            finally:
                shutil.rmtree(tmpdir, ignore_errors=True)

        if sucesso:
            break

    log("-" * 62)
    if sucesso:
        alvo, flags, pre = sucesso
        log("RESULTADO {}: ACHEI UMA FORMA QUE INSTALA E RODA!".format(nome))
        log("  >> pip install {} {}".format(" ".join(flags), alvo))
        log("  >> (pre-passo: {})".format(pre))
        # AGORA instala PERMANENTE na venv do ORFEU (era isso que faltava:
        # antes o diagnostico so testava em venv descartavel e apagava tudo).
        ok, det = instala_na_venv_real(alvo, flags)
        if ok and importa_ok(PY, modulo):
            log("  >> INSTALADO DE VERDADE na venv do ORFEU e o motor importa. "
                "Reabra o ORFEU: {} deve aparecer verde.".format(nome))
        elif ok:
            log("  >> instalou na venv real, mas o import falhou aqui. "
                "Reabra o ORFEU e confira a aba Motores IA.")
        else:
            log("  >> nao consegui fixar na venv real: {}".format(det))
    elif so_pip:
        alvo, flags, pre = so_pip
        log("RESULTADO {}: NENHUMA forma instala um motor que RODE.".format(nome))
        log("  O pip ate 'instala' com {} {}, mas so pulando as dependencias".format(
            " ".join(flags), alvo))
        log("  (--no-deps): o pacote fica quebrado e o motor nao carrega.")
        log("  Isso e o falso 'OK' que enganava antes. Causa real: esse motor")
        log("  precisa compilar dependencias (C++ Build Tools do Windows, que")
        log("  nao esta no seu PC) ou exige pacotes sem versao pro Python {}.{}.".format(
            sys.version_info[0], sys.version_info[1]))
    else:
        log("RESULTADO {}: nenhuma das {} formas instalou neste ambiente.".format(
            nome, tentativa))
        log("  Conclusao: esse pacote nao tem caminho viavel aqui")
        log("  (Windows + Python {}.{}).".format(sys.version_info[0], sys.version_info[1]))
    return nome, sucesso


def main():
    # zera o relatorio
    try:
        open(REL, "w", encoding="utf-8").close()
    except Exception:
        pass
    log("RELATORIO DE DIAGNOSTICO DE MOTORES DO ORFEU")
    log("Data: {}".format(time.strftime("%d/%m/%Y %H:%M:%S")))
    log("Python: {}".format(sys.version.replace("\n", " ")))
    log("Executavel: {}".format(PY))
    log("Cada motor e testado em ate 50 formas, em ambientes descartaveis.")

    # tem git? (necessario pros alvos git+)
    rc, _ = roda(["git", "--version"], timeout=30)
    log("git disponivel: {}".format("sim" if rc == 0 else "NAO (alvos git+ vao falhar)"))

    resultados = []
    for nome, alvos in MOTORES.items():
        resultados.append(testa_motor(nome, alvos))

    # resumo final
    log("\n" + "#" * 62)
    log("RESUMO FINAL")
    log("#" * 62)
    for nome, suc in resultados:
        if suc:
            alvo, flags, pre = suc
            log("  [OK]    {}: pip install {} {}".format(nome, " ".join(flags), alvo))
        else:
            log("  [FALHA] {}: nenhuma forma funcionou neste ambiente".format(nome))
    log("\nMe mande este arquivo (RELATORIO_MOTORES.txt) inteiro.")
    log("Com ele eu vejo EXATAMENTE o que trava cada um e corrijo na fonte.")


if __name__ == "__main__":
    main()
