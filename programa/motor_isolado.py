# -*- coding: utf-8 -*-
"""
motor_isolado.py — motores que EXIGEM versoes de PyTorch/Python conflitantes
rodam cada um na SUA PROPRIA venv (isolada), sem encostar na venv do ORFEU.

Por que existe: MusicGen quer torch==2.1.0, Stable Audio quer torch==2.7.1, e
o ORFEU (XTTS/Demucs) usa torch==2.6.0. Os tres NAO cabem na mesma instalacao —
um rebaixa o outro e quebra o que funciona. A solucao correta e dar a cada motor
o proprio ambiente (como o ACE-Step ja faz como servidor). O ORFEU chama esses
motores por FORA (subprocesso), entao cada um usa o torch que precisa.

Cada motor vive em:  motores_env/<id>/   (venv completa e independente)
Estado: instalado = a venv existe E o modulo do motor importa nela.
"""
import os
import sys
import json
import shutil
import subprocess

RAIZ = os.path.dirname(os.path.abspath(__file__))
BASE_ENVS = os.path.join(RAIZ, "motores_env")


def _uv():
    """Acha o uv (gerencia Python de varias versoes sem sujar nada)."""
    cand = os.path.join(os.path.expanduser("~"), ".local", "bin", "uv.exe")
    if os.path.exists(cand):
        return cand
    return shutil.which("uv")


# Cada motor isolado. 'python' = versao exigida (uv baixa se faltar).
# 'pip' = lista de comandos pip (em ordem) rodados DENTRO da venv do motor.
# 'modulo' = o que precisa importar pra contar como instalado de verdade.
ISOLADOS = {
    "stable": {
        # pandas==2.0.2 (exigido pelo stable-audio-tools) so tem wheel ate py3.11
        "nome": "Stable Audio", "modulo": "stable_audio_tools", "python": "3.11",
        "pip": [
            ["install", "--upgrade", "pip", "setuptools", "wheel"],
            ["install", "--prefer-binary", "stable-audio-tools"],
        ],
        "desc": "Gera audio/musica de alta qualidade. Ambiente proprio (torch 2.7).",
    },
    "musicgen": {
        # audiocraft FIXA av==11.0.0, que nao tem wheel Windows (so codigo-fonte,
        # que exige libs do FFmpeg). Mas o audiocraft roda liso com av novo — o
        # problema e so o PIN. A receita 'override' instala as deps trocando o av
        # travado pelo av que tem wheel, e o audiocraft com --no-deps. Testado: importa.
        # (py3.11 porque o audiocraft pede torchtext 0.16, sem wheel p/ 3.12)
        "nome": "MusicGen", "modulo": "audiocraft", "python": "3.11",
        # trocar: av==11 (sem wheel) -> av novo. constraints: audiocraft tem pins
        # frouxos que resolvem p/ versoes NOVAS demais (numpy 2.4, transformers 5.x)
        # incompativeis com o torch 2.1.0 que ele exige — travamos nas compativeis.
        "override": {"pkg": "audiocraft==1.3.0", "trocar": {"av": "av"},
                     "constraints": ["numpy<2", "transformers<4.45", "tokenizers<0.20"]},
        "pip": [["install", "--upgrade", "pip", "setuptools", "wheel"]],
        "desc": "Gera musica instrumental a partir de texto. Ambiente proprio.",
    },
    "rvc": {
        # rvc puxa fairseq (sem py3.12). Em py3.10 tem mais wheels prontas.
        "nome": "RVC", "modulo": "rvc", "python": "3.10",
        "pip": [
            ["install", "--upgrade", "pip", "setuptools", "wheel"],
            ["install", "--prefer-binary", "rvc"],
        ],
        "desc": "Voice conversion (troca de timbre). Ambiente proprio.",
    },
    "openvoice": {
        # OpenVoice fixa deps ANTIGAS (numpy==1.22, faster-whisper==0.9.0) que
        # arrastam um av velho sem wheel (falha ate na resolucao). Mas ele roda
        # com deps MODERNAS. Receita: instala o conjunto moderno (todos com wheel)
        # e o OpenVoice com --no-deps. Testado: importa (se_extractor OK). py3.10.
        "nome": "OpenVoice", "modulo": "openvoice", "python": "3.10",
        "deps_modernas": ["numpy<2", "torch", "torchaudio", "librosa", "faster-whisper",
                          "av", "wavmark", "pydub", "unidecode", "inflect", "pypinyin",
                          "cn2an", "jieba", "eng_to_ipa", "langid", "whisper-timestamped",
                          "python-dotenv"],
        "pkg_nodeps": "git+https://github.com/myshell-ai/OpenVoice.git",
        "pip": [["install", "--upgrade", "pip", "setuptools", "wheel"]],
        "desc": "Clonagem/estilo de voz com pouco audio. Ambiente proprio.",
    },
}


def env_dir(mid):
    return os.path.join(BASE_ENVS, mid)


def env_python(mid):
    d = env_dir(mid)
    py = os.path.join(d, "Scripts", "python.exe")
    if not os.path.exists(py):
        py = os.path.join(d, "bin", "python")
    return py


def _erro_util(saida):
    """Extrai as linhas de ERRO reais do pip, jogando fora barras de progresso
    e ruido de download (senao a mensagem final vira lixo tipo '2.4 MB)')."""
    ruim = ("mb)", "kb)", "eta ", "downloading", "using cached", "sha256=",
            "----", "requirement already", "[notice]", "stored in directory",
            "collecting ", "installing ", "preparing ", "building wheel")
    uteis = []
    for ln in saida.splitlines():
        s = ln.strip()
        if not s:
            continue
        low = s.lower()
        if any(r in low for r in ruim):
            continue
        if any(k in low for k in ["error", "failed", "no matching", "could not",
                                  "cannot install", "conflict", "no module named",
                                  "requires", "incompatible", "resolutionimpossible"]):
            uteis.append(s)
    if uteis:
        return " | ".join(uteis[-4:])[:400]
    return (saida.strip()[-200:] or "sem detalhes")


def _instalar_override(py, ov, extra, log):
    """Instala um pacote cujo unico bloqueio e um PIN de dependencia sem wheel.
    Resolve a arvore de deps (--dry-run --report), troca o(s) pacote(s) travado(s)
    por versao com wheel, instala as deps + o pacote principal com --no-deps.
    Retorna (ok, msg). Foi assim que o MusicGen (audiocraft/av==11) passou a rodar."""
    import json
    import tempfile
    pkg = ov["pkg"]
    trocar = ov.get("trocar", {})
    env = {**os.environ, "PYTHONUTF8": "1"}

    # constraints: limita versoes de deps com pin frouxo (ex.: numpy<2) para a
    # resolucao ja escolher versoes compativeis com o resto (torch 2.1 etc).
    cfile = None
    if ov.get("constraints"):
        cfile = os.path.join(tempfile.gettempdir(), "orfeu_constraints.txt")
        with open(cfile, "w", encoding="utf-8") as f:
            f.write("\n".join(ov["constraints"]))
    cargs = ["-c", cfile] if cfile else []

    def pip(args, t=2400):
        return subprocess.run([py, "-m", "pip", "--disable-pip-version-check"] + args,
                              capture_output=True, text=True, timeout=t, env=env)

    log("resolvendo dependencias de {} (sem instalar)...".format(pkg))
    rp = os.path.join(tempfile.gettempdir(), "orfeu_override_report.json")
    r = pip(["install", pkg] + cargs + ["--dry-run", "--ignore-installed", "--quiet", "--report", rp], 900)
    if r.returncode != 0 or not os.path.exists(rp):
        return False, "nao consegui resolver as dependencias: {}".format(_erro_util(r.stderr or r.stdout))
    try:
        rep = json.load(open(rp, encoding="utf-8"))
    except Exception as e:
        return False, "relatorio de deps ilegivel: {}".format(e)

    alvo_nome = pkg.split("==")[0].lower()
    deps = []
    for i in rep.get("install", []):
        nome = i["metadata"]["name"]
        low = nome.lower()
        ver = i["metadata"]["version"]
        if low == alvo_nome:
            continue                       # o principal vai com --no-deps
        if low in trocar:
            deps.append(trocar[low])       # troca o pin quebrado (ex.: 'av')
        else:
            deps.append("{}=={}".format(nome, ver))
    log("instalando {} dependencias (trocando: {})...".format(len(deps), ", ".join(trocar) or "-"))
    r = pip(["install", "--prefer-binary"] + cargs + extra + deps)
    if r.returncode != 0:
        return False, "falha nas dependencias: {}".format(_erro_util(r.stderr or r.stdout))
    log("instalando {} (sem re-checar deps)...".format(pkg))
    r = pip(["install", "--no-deps"] + extra + [pkg])
    if r.returncode != 0:
        return False, "falha no pacote principal: {}".format(_erro_util(r.stderr or r.stdout))
    return True, "ok"


def _importa(py, modulo, timeout=120):
    """Confere se o modulo do motor importa NAQUELA venv (teste real)."""
    try:
        r = subprocess.run([py, "-c", "import {}".format(modulo)],
                           capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0
    except Exception:
        return False


def disponivel(mid):
    """Instalado de verdade = a venv existe E o motor importa nela."""
    cfg = ISOLADOS.get(mid)
    if not cfg:
        return False
    py = env_python(mid)
    if not os.path.exists(py):
        return False
    return _importa(py, cfg["modulo"])


def _criar_venv(mid, cfg, log):
    """Cria a venv isolada com a versao de Python que o motor pede (via uv)."""
    uv = _uv()
    d = env_dir(mid)
    os.makedirs(BASE_ENVS, exist_ok=True)
    if os.path.exists(d):
        shutil.rmtree(d, ignore_errors=True)
    pyver = cfg.get("python", "3.12")
    if uv:
        log("preparando Python {} (isolado, so na 1a vez)...".format(pyver))
        subprocess.run([uv, "python", "install", pyver],
                       capture_output=True, text=True, timeout=1800)
        # --seed: instala pip/setuptools/wheel na venv (sem isso, 'python -m pip'
        # nao existe e a instalacao do motor quebra logo no comeco).
        r = subprocess.run([uv, "venv", "--seed", "--python", pyver, d],
                           capture_output=True, text=True, timeout=600)
        if os.path.exists(env_python(mid)):
            return True
        log("uv falhou ({}), tentando com o Python atual...".format(
            (r.stderr or "").strip()[-160:]))
    # fallback: venv com o Python atual (pode nao bater a versao exigida)
    subprocess.run([sys.executable, "-m", "venv", d],
                   capture_output=True, text=True, timeout=600)
    return os.path.exists(env_python(mid))


def instalar(mid, log=print):
    """Instala um motor na SUA venv isolada. Retorna (ok, mensagem).
    So diz sucesso se o modulo do motor importar de verdade."""
    cfg = ISOLADOS.get(mid)
    if not cfg:
        return False, "Motor isolado desconhecido."
    if disponivel(mid):
        return True, "{} ja esta instalado (ambiente proprio).".format(cfg["nome"])

    log("== {} vai rodar em ambiente PROPRIO (nao mexe no seu XTTS/Demucs) ==".format(cfg["nome"]))
    if not _criar_venv(mid, cfg, log):
        return False, "Nao consegui criar o ambiente isolado de {}.".format(cfg["nome"])

    py = env_python(mid)
    # WHEELHOUSE: fonte extra de wheels prontas (resolve os pacotes sem wheel
    # oficial p/ Windows: av==11 do MusicGen, fairseq do RVC, etc). Pode vir do
    # config do motor ("find_links") ou de um repo/pasta global via variavel de
    # ambiente ORFEU_WHEELHOUSE (ex.: a URL raw do seu git com os .whl).
    fl = cfg.get("find_links") or os.environ.get("ORFEU_WHEELHOUSE", "")
    extra = ["--find-links", fl] if fl else []
    if fl:
        log("usando wheelhouse: {}".format(fl))
    # RECEITA OVERRIDE: para motores cujo unico bloqueio e um PIN quebrado
    # (ex.: audiocraft fixa av==11 sem wheel). Instala as deps trocando o pacote
    # travado por uma versao com wheel, e o pacote principal com --no-deps.
    ov = cfg.get("override")
    if ov:
        ok, msg = _instalar_override(py, ov, extra, log)
        if not ok:
            return False, "{}: {}".format(cfg["nome"], msg)

    # RECEITA DEPS-MODERNAS: para motores cujos PINS antigos nao instalam (ex.:
    # OpenVoice fixa faster-whisper==0.9.0 -> av velho). Instala um conjunto
    # moderno equivalente (tudo com wheel) e o pacote com --no-deps. Testado.
    if cfg.get("deps_modernas"):
        log("instalando dependencias modernas ({} pacotes)...".format(len(cfg["deps_modernas"])))
        r = subprocess.run([py, "-m", "pip", "--disable-pip-version-check", "install",
                            "--prefer-binary"] + extra + cfg["deps_modernas"],
                           capture_output=True, text=True, timeout=3600,
                           env={**os.environ, "PYTHONUTF8": "1"})
        if r.returncode != 0:
            return False, "{}: falha nas dependencias modernas: {}".format(
                cfg["nome"], _erro_util(r.stderr or r.stdout))
        log("instalando {} (sem re-checar deps)...".format(cfg["nome"]))
        r = subprocess.run([py, "-m", "pip", "--disable-pip-version-check", "install",
                            "--no-deps"] + extra + [cfg["pkg_nodeps"]],
                           capture_output=True, text=True, timeout=3600,
                           env={**os.environ, "PYTHONUTF8": "1"})
        if r.returncode != 0:
            return False, "{}: falha ao instalar o pacote: {}".format(
                cfg["nome"], _erro_util(r.stderr or r.stdout))

    ult = None
    for passo in cfg["pip"]:
        # so injeta o --find-links nos passos de 'install' de motor (nao no upgrade do pip)
        p = passo + extra if (passo and passo[0] == "install" and "--upgrade" not in passo) else passo
        alvo = " ".join(p)
        log("pip {}...".format(alvo[:60]))
        try:
            ult = subprocess.run([py, "-m", "pip", "--disable-pip-version-check"] + p,
                                 capture_output=True, text=True, timeout=3600)
        except subprocess.TimeoutExpired:
            return False, "A instalacao de {} demorou demais e foi interrompida.".format(cfg["nome"])
        if ult.returncode != 0 and passo[0] == "install" and passo[1] != "--upgrade":
            return False, "Falha ao instalar {} no ambiente proprio: {}".format(
                cfg["nome"], _erro_util((ult.stderr or "") + "\n" + (ult.stdout or "")))

    if _importa(py, cfg["modulo"]):
        return True, "{} instalado e testado no ambiente proprio (importa OK).".format(cfg["nome"])
    return False, ("{}: o pacote baixou no ambiente proprio, mas o modulo nao importa. "
                   "Pode faltar uma dependencia especifica desse motor.").format(cfg["nome"])


RUNNERS = os.path.join(RAIZ, "runners")


def rodar(mid, args, timeout=1800, log=print):
    """PONTE: executa o motor na venv ISOLADA dele como subprocesso e devolve
    o resultado. Chama runners/<mid>_run.py passando os parametros em JSON; o
    runner faz o trabalho pesado (na venv com o torch certo) e imprime, na
    ultima linha, um JSON {"ok":bool,"arquivo":caminho,"erro":str}.
    Retorna (ok, arquivo_ou_mensagem). E assim que o app USA os motores isolados
    sem conflitar com o proprio ambiente."""
    import json
    cfg = ISOLADOS.get(mid)
    py = env_python(mid)
    if not cfg:
        return False, "Motor isolado desconhecido: {}".format(mid)
    if not os.path.exists(py):
        return False, "{} nao esta instalado (ambiente proprio ausente).".format(mid)
    script = os.path.join(RUNNERS, "{}_run.py".format(mid))
    if not os.path.exists(script):
        return False, "Runner de {} nao encontrado ({}).".format(mid, script)
    log("rodando {} no ambiente proprio (pode baixar o modelo na 1a vez)...".format(cfg["nome"]))
    try:
        r = subprocess.run([py, script, json.dumps(args)], capture_output=True, text=True,
                           timeout=timeout, env={**os.environ, "PYTHONUTF8": "1"})
    except subprocess.TimeoutExpired:
        return False, "{} demorou demais e foi interrompido.".format(cfg["nome"])
    # o resultado e a ULTIMA linha que for um JSON valido (ignora prints do modelo)
    saida = (r.stdout or "").strip().splitlines()
    for linha in reversed(saida):
        linha = linha.strip()
        if linha.startswith("{") and linha.endswith("}"):
            try:
                res = json.loads(linha)
                if res.get("ok"):
                    return True, res.get("arquivo", "")
                return False, res.get("erro", "falhou sem detalhe")
            except Exception:
                continue
    err = _erro_util((r.stderr or "") + "\n" + (r.stdout or ""))
    return False, "{}: nao consegui gerar ({}).".format(cfg["nome"], err)


def remover(mid):
    """Apaga o ambiente isolado do motor (libera espaco)."""
    d = env_dir(mid)
    if os.path.exists(d):
        shutil.rmtree(d, ignore_errors=True)
        return True
    return False


if __name__ == "__main__":
    mid = sys.argv[1] if len(sys.argv) > 1 else "stable"
    ok, msg = instalar(mid)
    print("\n[RESULTADO]", "OK" if ok else "FALHOU", "-", msg)
    sys.exit(0 if ok else 1)
