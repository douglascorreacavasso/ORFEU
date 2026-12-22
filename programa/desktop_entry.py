"""Entrada do executável Windows: dados separados antes de importar o backend."""
import os
import sys
import traceback
from pathlib import Path

from data_root import APP, root_for, new_root, migrate

def prepare():
    # ORFEU_DATA_DIR explícito deve ter sido inicializado; não escolher outra pasta.
    if os.getenv("ORFEU_DATA_DIR"):
        return root_for()
    base=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/ "AppData"/"Local")))
    dest=(base/"ORFEU Studio Neural Candidato"/"Dados").resolve()
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():
        from backup_local import ROOTS, _inventory
        files,_=_inventory(APP)
        if files or any((APP/n).is_file() for n in ("gostos.json","aprendidos.json")):
            migrate(APP,dest)
        else:
            new_root(dest)
    os.environ["ORFEU_DATA_DIR"]=str(dest)
    return root_for()

def main():
    # Frozen builds are not Python interpreters: reject legacy engine subprocess
    # calls such as ORFEU.exe -m demucs rather than recursively launching the UI.
    if sys.argv[1:] not in ([], ["--smoke"]):
        return 2
    # PyInstaller windowed may expose stdout/stderr=None; capture real startup/CI log.
    try:
        root=prepare()
    except Exception as e:
        msg="ORFEU: não foi possível abrir a raiz de dados. "+str(e)
        if os.name=="nt" and "--smoke" not in sys.argv:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,msg,"ORFEU",0x10)
        elif sys.stderr is not None:
            print(msg,file=sys.stderr)
        return 1
    log=root/"lancador.log"
    old_stdout, old_stderr = sys.stdout, sys.stderr
    with log.open("a",encoding="utf-8",buffering=1) as f:
        if sys.stdout is None or "--smoke" in sys.argv:sys.stdout=f
        if sys.stderr is None or "--smoke" in sys.argv:sys.stderr=f
        try:
            if "--smoke" in sys.argv:
                from smoke_install import main as smoke
                smoke()
                print("ORFEU EXE: smoke aprovado.")
            else:
                from desktop import main as desktop
                desktop()
            return 0
        except Exception:
            traceback.print_exc(file=f)
            if os.name=="nt" and "--smoke" not in sys.argv:
                import ctypes
                ctypes.windll.user32.MessageBoxW(None,"Falha ao iniciar. Consulte "+str(log),"ORFEU",0x10)
            return 1
        finally:
            sys.stdout, sys.stderr = old_stdout, old_stderr

if __name__=="__main__":sys.exit(main())
