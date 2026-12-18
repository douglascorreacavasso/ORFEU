"""Raiz de dados externa opt-in, com migração por cópia verificada e sem apagar fontes."""
import argparse
import json
import os
import shutil
from pathlib import Path

APP=Path(__file__).resolve().parent
MARKER="orfeu_dados.json"
SCHEMA=1
LEARNED=("gostos.json","aprendidos.json")

def _absolute(value):
    p=Path(os.path.expandvars(str(value))).expanduser()
    if not p.is_absolute():
        raise ValueError("ORFEU_DATA_DIR deve ser um caminho absoluto.")
    return p.resolve()

def _separate(p,app):
    p,app=Path(p).resolve(),Path(app).resolve()
    if p==app or p.is_relative_to(app) or app.is_relative_to(p):
        raise ValueError("Escolha uma pasta de dados independente do código do ORFEU.")

def root_for(app=APP):
    """Default original (portátil); externo só com configuração explícita e marcador."""
    raw=os.environ.get("ORFEU_DATA_DIR")
    if not raw:
        return Path(app).resolve()
    p=_absolute(raw)
    _separate(p,app)
    marker=p/MARKER
    if marker.is_symlink() or not marker.is_file():
        raise ValueError("Raiz externa não inicializada. Use data_root.py --novo ou --migrar antes de iniciar.")
    doc=json.loads(marker.read_text(encoding="utf-8"))
    if not isinstance(doc,dict) or doc.get("schema")!=SCHEMA:
        raise ValueError("Marcador da raiz externa inválido.")
    return p

def data_path(app,*parts):
    return str(root_for(app).joinpath(*parts))

def learned_path(app,name):
    root=root_for(app)
    return str(root/"dados_aprendizado"/name if root!=Path(app).resolve() else root/name)

def _write_marker(root,report):
    from persistencia_galeria import salvar_json
    salvar_json(root/MARKER,{"schema":SCHEMA,**report})

def new_root(destination,app=APP):
    p=_absolute(destination);_separate(p,app);p.mkdir(exist_ok=False)
    try:
        from backup_local import ROOTS
        for name in ROOTS:(p/name).mkdir()
        report={"modo":"novo","arquivos":0,"sha256_verificado":True}
        _write_marker(p,report)
        return report
    except BaseException:
        shutil.rmtree(p);raise

def migrate(source,destination,app=APP):
    """Closed application required. Copies only recognized data, not models or code."""
    from backup_local import ROOTS,_inventory,_safe_name,_copy_hash
    from persistencia_galeria import salvar_json
    src=Path(source).resolve();dest=_absolute(destination);_separate(dest,app);_separate(dest,src)
    if not src.is_dir():raise ValueError("Origem inexistente.")
    before,skipped=_inventory(src)
    records={}
    allfiles={rel:(src/rel,size,mtime) for rel,(size,mtime) in before.items()}
    for name in LEARNED:
        old=src/name;rel="dados_aprendizado/"+name
        if old.is_symlink():raise ValueError("Aprendizado é link: "+name)
        if old.is_file():
            if rel in allfiles:
                # Never decide which of two differing copies belongs to the user.
                with old.open("rb") as a,allfiles[rel][0].open("rb") as b:
                    if _copy_hash(a,None)!=_copy_hash(b,None):
                        raise ValueError("Duas cópias divergentes de "+name+"; revise antes de migrar.")
            else:
                stat=old.stat();allfiles[rel]=(old,stat.st_size,stat.st_mtime_ns)
    if shutil.disk_usage(dest.parent).free<sum(x[1] for x in allfiles.values()):
        raise OSError("Espaço insuficiente para a cópia.")
    dest.mkdir(exist_ok=False)
    try:
        for name in ROOTS:(dest/name).mkdir()
        for rel,(p,size,mtime) in sorted(allfiles.items()):
            target=dest.joinpath(*_safe_name(rel).parts);target.parent.mkdir(parents=True,exist_ok=True)
            if p.is_symlink() or not p.resolve().is_relative_to(src):raise ValueError("Origem mudou: "+rel)
            with p.open("rb") as a,target.open("xb") as b:n,h=_copy_hash(a,b)
            st=p.stat()
            if (n,st.st_size,st.st_mtime_ns)!=(size,size,mtime):raise RuntimeError("Origem mudou: "+rel)
            os.utime(target,ns=(st.st_atime_ns,mtime))
            with target.open("rb") as a:
                if _copy_hash(a,None)!=(n,h) or target.stat().st_mtime_ns!=mtime:raise ValueError("Cópia divergente: "+rel)
            records[rel]={"bytes":n,"sha256":h,"mtime_ns":mtime}
        if _inventory(src)!=(before,skipped):raise RuntimeError("Origem alterada durante migração.")
        # Verify root-level legacy learning again; it was outside the inventory.
        for rel,(p,size,mtime) in allfiles.items():
            st=p.stat()
            if (st.st_size,st.st_mtime_ns)!=(size,mtime):raise RuntimeError("Origem alterada: "+rel)
        report={"modo":"migrado","origem":str(src),"arquivos":len(records),"sha256_verificado":True,
                "backups_anteriores_na_origem":skipped,
                "aviso":"Modelos, motores e referências externas não são copiados. Origem preservada."}
        salvar_json(dest/"inventario_migracao.json",{"arquivos":records,**report})
        _write_marker(dest,report)  # last step; partial copy cannot be opened
        return report
    except BaseException:
        shutil.rmtree(dest);raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--novo",type=Path,metavar="DESTINO")
    group.add_argument("--migrar",type=Path,metavar="DESTINO")
    parser.add_argument("--origem",type=Path,default=APP)
    a=parser.parse_args()
    print(json.dumps(new_root(a.novo) if a.novo else migrate(a.origem,a.migrar),ensure_ascii=False,indent=2))

if __name__=="__main__":main()
