"""Resolução de caminhos por instalação e plataforma, preservando instalações antigas."""
import os
import shutil
from pathlib import Path
APP=Path(__file__).resolve().parent

def local_path(value,base=APP):
    p=Path(os.path.expandvars(str(value))).expanduser()
    return str((p if p.is_absolute() else Path(base)/p).resolve())

def path_for(var,default,legacy=None):
    value=os.environ.get(var)
    if value:return local_path(value)
    if os.name=="nt" and legacy and Path(legacy).exists():return str(Path(legacy).resolve())
    return local_path(default)

def venv_python(folder):
    root=Path(folder)
    for name in (("Scripts/python.exe","bin/python","bin/python3") if os.name=="nt" else ("bin/python","bin/python3")):
        p=root/name
        if p.is_file():return str(p)
    return None

def ace_command(folder):
    py=venv_python(Path(folder)/".venv")
    if py:return [py,"-m","acestep.api_server"]
    uv=shutil.which("uv")
    if not uv:
        p=Path.home()/".local"/"bin"/("uv.exe" if os.name=="nt" else "uv")
        uv=str(p) if p.is_file() else None
    if not uv:raise RuntimeError("ACE-Step: ambiente virtual ou uv não localizado. Configure ORFEU_ACE_DIR.")
    return [uv,"run","acestep-api"]

def browsers():
    found=[]
    if os.name=="nt":
        for env in ("ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA"):
            if os.environ.get(env):
                for rel in ("Microsoft/Edge/Application/msedge.exe","Google/Chrome/Application/chrome.exe"):
                    p=Path(os.environ[env])/rel
                    if p.is_file():found.append(str(p))
    else:
        for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome","/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"):
            if Path(p).is_file():found.append(p)
    for cmd in ("msedge","microsoft-edge","google-chrome","chromium","chromium-browser"):
        p=shutil.which(cmd)
        if p and p not in found:found.append(p)
    return found

# PLANO-MELHORIAS-2026-12-21: pasta de trabalho do ORFEU sem caminho fixo espalhado pelo código.
# Prioridade: variável ORFEU_TRABALHO_DIR > caminho legado do E: (comportamento antigo, inalterado no PC do doug).
TRABALHO_LEGADO=r"E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO"
def trabalho(*partes):
    base=os.environ.get("ORFEU_TRABALHO_DIR") or TRABALHO_LEGADO
    return os.path.join(base,*partes)
