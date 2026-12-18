"""Recuperação isolada e migração de esquemas sem sobrescrever dados ativos."""
import json
import re
import shutil
import tempfile
import threading
import uuid
import zipfile
from pathlib import Path
from backup_local import recuperar, verificar, _copy_hash
from persistencia_galeria import salvar_json

LOCK=threading.Lock()
NAME=re.compile(r"backup_orfeu_[A-Za-z0-9_-]+\.zip")
def listar(root):
    return [{"nome":p.name,"bytes":p.stat().st_size} for p in sorted((Path(root)/"gerados").glob("backup_orfeu_*.zip"),reverse=True) if NAME.fullmatch(p.name) and p.is_file() and not p.is_symlink()]
def sha(p):
    with p.open("rb") as r:return _copy_hash(r,None)[1]
def migrar(dest):
    from config import DEFAULTS as cfg
    from smr_studio import DEFAULT as smr
    d=Path(dest)/"dados_aprendizado";changes=[]
    for name,defaults in (("config.json",cfg),("smr_projeto.json",smr)):
        p=d/name
        if not p.is_file():continue
        old=json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(old,dict):raise ValueError("Configuração antiga inválida: "+name)
        new={**defaults,**old}
        if new!=old:salvar_json(p,new);changes.append(p.relative_to(dest).as_posix())
    for p in sorted((Path(dest)/"gerados"/".arranjos").glob("*.json")):
        doc=json.loads(p.read_text(encoding="utf-8"));changed=False
        for v in [doc]+doc.get("historico",[]):
            x=v.get("projeto")
            if not isinstance(x,dict) or not isinstance(x.get("pistas"),list) or not isinstance(x.get("clips"),list):raise ValueError("Arranjo antigo inválido: "+p.name)
            for obj,defaults in [(x,{"buses":[],"tail_ms":0})]+[(t,{"bus":"","fx":[],"automacao":{}}) for t in x["pistas"]]+[(c,{"warp":[]}) for c in x["clips"]]:
                for k,val in defaults.items():
                    if k not in obj:obj[k]=val;changed=True
        if changed:salvar_json(p,doc);changes.append(p.relative_to(dest).as_posix())
    return changes
def _recover(root,archive,permitir_historico=False):
    root=Path(root).resolve();parent=root/"recuperacoes";parent.mkdir(exist_ok=True)
    if parent.is_symlink() or not parent.resolve().is_relative_to(root):raise ValueError("Pasta de recuperação insegura.")
    if not LOCK.acquire(blocking=False):raise RuntimeError("Recuperação já em curso.")
    job=parent/("recuperacao_"+uuid.uuid4().hex)
    try:
        from backup_local import MANIFEST
        with zipfile.ZipFile(archive) as z:
            historico=MANIFEST not in z.namelist()
        if historico and not permitir_historico:
            raise ValueError("Manifesto ausente. Só use o resgate histórico com autorização explícita.")
        original=job/"restaurado";migrated=job/"migrado"
        job.mkdir(exist_ok=False)
        if historico:
            from backup_historico import extract
            manifest=extract(archive,original)
        else:
            manifest=verificar(archive)
            needed=sum(x["bytes"] for x in manifest["arquivos"].values())
            if shutil.disk_usage(parent).free<2*needed:raise OSError("Espaço insuficiente para as duas cópias.")
            recuperar(archive,original)
            for rel,item in manifest["arquivos"].items():
                if sha(original/rel)!=item["sha256"]:raise ValueError("Hash divergente: "+rel)
        shutil.copytree(original,migrated,copy_function=shutil.copy2)
        changes=migrar(migrated)
        report={"arquivos_verificados":0 if historico else len(manifest["arquivos"]),
                "arquivos_extraidos":len(manifest["arquivos"]),"sha256_confere":not historico,"historico_sem_manifesto":historico,
                "alterados_migracao":changes,"destino":str(job),"restaurado":str(original),"migrado":str(migrated),"aplicado_instalacao":False}
        salvar_json(job/"relatorio.json",report)
        return report
    except BaseException:
        if job.exists():shutil.rmtree(job)
        raise
    finally:LOCK.release()
def recuperar_local(root,name,permitir_historico=False):
    if not isinstance(name,str) or not NAME.fullmatch(name):raise ValueError("Nome inválido.")
    p=Path(root)/"gerados"/name
    if p.is_symlink() or not p.is_file():raise ValueError("Backup não localizado.")
    try:return _recover(root,p,permitir_historico)
    except zipfile.BadZipFile as e:raise ValueError("ZIP inválido.") from e
def importar_zip(root,stream,permitir_historico=False):
    with tempfile.TemporaryDirectory(dir=root,prefix=".orfeu-backup-") as tmp:
        p=Path(tmp)/"entrada.zip";n=0
        with p.open("xb") as w:
            while True:
                b=stream.read(1024*1024)
                if not b:break
                n+=len(b)
                if n>2*1024**3:raise ValueError("ZIP acima de 2 GiB; use um backup local.")
                w.write(b)
        try:return _recover(root,p,permitir_historico)
        except zipfile.BadZipFile as e:raise ValueError("ZIP inválido.") from e

