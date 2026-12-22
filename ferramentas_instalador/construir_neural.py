"""Build only after installing requirements in the dedicated Windows Python 3.12 environment."""
import sys, shutil
from pathlib import Path
import construir as c
import configuracao as config

def main():
    if sys.version_info[:2]!=(3,12) or sys.prefix==sys.base_prefix:
        raise SystemExit("Use um venv Python 3.12 exclusivo do ORFEU.")
    import numpy, numba, PyInstaller
    if numpy.__version__!="2.2.6" or numba.__version__!="0.61.2":
        raise SystemExit("Ambiente fora do pin do candidato.")
    root=Path(__file__).resolve().parents[1]
    out=Path(sys.argv[1]).resolve()
    cfg=config.carregar(root/"instalador.json")
    if cfg["app_id"]!="douglas.orfeu.studio.neural.candidato":raise SystemExit("Perfil incorreto.")
    c.pip=lambda *args:None  # This build never writes venv/global Python dependencies.
    payload=c.modo_python(cfg,root,out)
    (payload/"versao.txt").write_text(cfg["versao"]+"\n",encoding="ascii")
    shutil.copyfile(root/"documentos"/"AVISOS_ORFEU_NEURAL.md",payload/"AVISOS_ORFEU_NEURAL.md")
    print("PAYLOAD="+str(payload))
if __name__=="__main__":main()
