"""Backup verificável do patrimônio local; recuperação sempre para pasta nova."""
import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import threading
import uuid
import zipfile
from pathlib import Path, PurePosixPath

ROOTS=("dados_aprendizado","gerados","uploads","vozes_clonadas","processed")
MANIFEST="manifesto_backup.json"
LOCK=threading.Lock()
CHUNK=1024*1024
MAX_MANIFEST=16*1024*1024

def _inventory(root):
    result={}
    skipped=[]
    for dirname in ROOTS:
        folder=root/dirname
        if folder.is_symlink():raise ValueError("Pasta de dados é link: "+dirname)
        if not folder.exists():continue
        for current,dirs,files in os.walk(folder,followlinks=False):
            current=Path(current)
            for name in list(dirs):
                if (current/name).is_symlink():
                    raise ValueError("Link em pasta de dados: "+(current/name).relative_to(root).as_posix())
            for name in files:
                p=current/name;rel=p.relative_to(root).as_posix()
                if p.is_symlink():raise ValueError("Link em dados: "+rel)
                if dirname=="gerados" and current==folder and re.fullmatch(r"backup_orfeu_[A-Za-z0-9_-]+\.zip",name):
                    skipped.append(rel);continue
                if name==".keep":continue
                s=p.stat()
                if not stat.S_ISREG(s.st_mode):raise ValueError("Arquivo não regular: "+rel)
                result[rel]=(s.st_size,s.st_mtime_ns)
    return result,sorted(skipped)

def _copy_hash(src,dst):
    h=hashlib.sha256();n=0
    while True:
        chunk=src.read(CHUNK)
        if not chunk:break
        n+=len(chunk);h.update(chunk)
        if dst is not None:dst.write(chunk)
    return n,h.hexdigest()

def _safe_name(name):
    if not isinstance(name,str) or "\\" in name or ":" in name or "\x00" in name:
        raise ValueError("Caminho inseguro no backup.")
    pieces=name.split("/")
    if len(pieces)<2 or pieces[0] not in ROOTS or any(not p or p in (".","..") or p.endswith((" ",".")) for p in pieces):
        raise ValueError("Caminho inseguro no backup: "+name)
    return PurePosixPath(name)

def _manifest(z):
    infos=z.infolist();names=[i.filename for i in infos]
    if len(names)!=len(set(names)) or len(names)!=len({n.casefold() for n in names}):
        raise ValueError("Entradas duplicadas no backup.")
    if MANIFEST not in names:raise ValueError("Manifesto ausente.")
    if z.getinfo(MANIFEST).file_size>MAX_MANIFEST:raise ValueError("Manifesto excede limite.")
    d=json.loads(z.read(MANIFEST))
    if not isinstance(d,dict) or d.get("schema")!=1 or not isinstance(d.get("arquivos"),dict):
        raise ValueError("Manifesto inválido.")
    entries=d["arquivos"]
    if set(names)!={MANIFEST,*entries}:raise ValueError("Inventário divergente.")
    for name,item in entries.items():
        _safe_name(name)
        i=z.getinfo(name)
        if i.is_dir() or stat.S_ISLNK(i.external_attr>>16):raise ValueError("Tipo de entrada inválido.")
        if not isinstance(item,dict) or type(item.get("bytes")) is not int or item["bytes"]<0 or i.file_size!=item["bytes"] or type(item.get("mtime_ns")) is not int or item["mtime_ns"]<0 or not isinstance(item.get("sha256"),str) or not re.fullmatch("[0-9a-f]{64}",item["sha256"]):
            raise ValueError("Metadados inválidos: "+name)
    return d

def verificar(archive):
    with zipfile.ZipFile(archive) as z:
        d=_manifest(z)
        for name,item in d["arquivos"].items():
            with z.open(name) as src:n,h=_copy_hash(src,None)
            if (n,h)!=(item["bytes"],item["sha256"]):raise ValueError("Integridade divergente: "+name)
    return d

def criar(root):
    root=Path(root).resolve();out=root/"gerados";out.mkdir(exist_ok=True)
    if not LOCK.acquire(blocking=False):raise RuntimeError("Backup já em execução.")
    try:
        inventory,skipped=_inventory(root)
        name="backup_orfeu_"+uuid.uuid4().hex+".zip"
        with tempfile.TemporaryDirectory(prefix=".orfeu-backup-",dir=root) as temp:
            stage=Path(temp)/name;records={}
            with zipfile.ZipFile(stage,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3,allowZip64=True) as z:
                for rel,(size,mtime) in sorted(inventory.items()):
                    _safe_name(rel);p=root/rel
                    if p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError("Fonte mudou: "+rel)
                    with p.open("rb") as src,z.open(rel,"w",force_zip64=True) as dst:n,h=_copy_hash(src,dst)
                    s=p.stat()
                    if n!=size or (s.st_size,s.st_mtime_ns)!=(size,mtime):raise RuntimeError("Arquivo alterado durante backup; feche tarefas e repita: "+rel)
                    records[rel]={"bytes":n,"mtime_ns":mtime,"sha256":h}
                if _inventory(root)[0]!=inventory:raise RuntimeError("Acervo alterado durante backup; feche tarefas e repita.")
                d={"schema":1,"arquivos":records,"backups_anteriores_omitidos":skipped,
                   "escopo":list(ROOTS),"aviso":"Cópia dos diretórios locais do aplicativo; referências externas e modelos não são incluídos."}
                raw=json.dumps(d,ensure_ascii=False,sort_keys=True)
                if len(raw.encode("utf-8"))>MAX_MANIFEST:raise ValueError("Inventário excede limite.")
                z.writestr(MANIFEST,raw)
            verificar(stage)
            os.replace(stage,out/name)
        return {"url":"/gerados/"+name,"arquivos":len(records),"bytes":(out/name).stat().st_size,
                "verificado":True,"escopo":list(ROOTS)}
    finally:LOCK.release()

def recuperar(archive,destination):
    """Never overwrites an installed app or existing directory."""
    dest=Path(destination).absolute()
    if dest.exists() or dest.is_symlink():raise FileExistsError("Escolha uma pasta que não existe.")
    if not dest.parent.is_dir():raise ValueError("Pasta pai inexistente.")
    with zipfile.ZipFile(archive) as z:
        d=_manifest(z)
        needed=sum(i["bytes"] for i in d["arquivos"].values())
        if shutil.disk_usage(dest.parent).free<needed:raise OSError("Espaço insuficiente.")
        # Create a new exclusive directory; failure cleans only this directory.
        dest.mkdir(exist_ok=False)
        try:
            for name,item in d["arquivos"].items():
                p=dest.joinpath(*_safe_name(name).parts);p.parent.mkdir(parents=True,exist_ok=True)
                with z.open(name) as src,p.open("xb") as dst:n,h=_copy_hash(src,dst)
                if (n,h)!=(item["bytes"],item["sha256"]):raise ValueError("Integridade divergente: "+name)
                os.utime(p,ns=(item["mtime_ns"],item["mtime_ns"]))
                if p.stat().st_mtime_ns!=item["mtime_ns"]:raise OSError("Sistema de arquivos não preserva timestamp necessário: "+name)
            (dest/MANIFEST).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
        except BaseException:
            shutil.rmtree(dest);raise
    return {"arquivos":len(d["arquivos"]),"destino":str(dest)}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    v=sub.add_parser("verificar");v.add_argument("zip")
    r=sub.add_parser("recuperar");r.add_argument("zip");r.add_argument("destino")
    args=parser.parse_args()
    print(json.dumps({"arquivos":len(verificar(args.zip)["arquivos"]),"verificado":True} if args.cmd=="verificar" else recuperar(args.zip,args.destino),ensure_ascii=False))
