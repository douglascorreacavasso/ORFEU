"""Opt-in split storage for mining only; data root, DBs and legacy receipts stay put."""
import json, os, re, shutil
from pathlib import Path, PurePosixPath

CONFIG="mining_storage.json"
MARKER="orfeu_mining_artifacts.json"
KINDS={"gerados","hybrid_separation_jobs"}
FORBIDDEN=re.compile(r"nerae|arch[ _-]*neural",re.I)
MIN_FREE=10*2**30

def _link(p):
    try:
        s=p.lstat()
        return p.is_symlink() or bool(getattr(s,"st_file_attributes",0)&0x400)
    except FileNotFoundError:return False
def _checked(p):
    p=Path(p)
    if not p.is_absolute() or ".." in p.parts or any(FORBIDDEN.search(x) for x in p.parts):
        raise ValueError("storage scope")
    for a in (p,*p.parents):
        if _link(a):raise ValueError("storage link/reparse")
    return p.resolve()
def _child(root,name):
    if not isinstance(name,str) or not name or "\\" in name or ":" in name:
        raise ValueError("artifact name")
    q=PurePosixPath(name)
    if q.is_absolute() or any(x in (".","..") for x in q.parts) or FORBIDDEN.search(name):
        raise ValueError("artifact traversal")
    p=_checked(Path(root).joinpath(*q.parts))
    if not p.is_relative_to(Path(root).resolve()):raise ValueError("artifact traversal")
    return p
def external(root):
    root=Path(root).resolve(); p=root/"dados_aprendizado"/CONFIG
    if not p.exists():return None
    if _link(p) or not p.is_file() or p.stat().st_size>16384:raise ValueError("storage config")
    c=json.loads(p.read_text(encoding="utf8"))
    if set(c)!={"schema","external_root"} or c["schema"]!=1:raise ValueError("storage config")
    dst=_checked(c["external_root"])
    if dst==root or dst.is_relative_to(root) or root.is_relative_to(dst):raise ValueError("separate storage")
    if not dst.is_dir():raise ValueError("storage absent")
    m=dst/MARKER
    if _link(m) or not m.is_file() or m.stat().st_size>16384:raise ValueError("storage marker")
    if json.loads(m.read_text(encoding="utf8"))!={"schema":1,"data_root":str(root)}:raise ValueError("storage owner mismatch")
    return dst
def roots(root,kind):
    if kind not in KINDS:raise ValueError("storage kind")
    root=Path(root).resolve(); old=_checked(root/kind); dst=external(root)
    if dst is None:return (old,)
    new=_checked(dst/kind)
    if not new.is_dir():raise ValueError("storage subdir missing")
    return (old,new)
def output_root(root,kind="gerados"):
    return roots(root,kind)[-1]
def locate_in_roots(roots_,name,required=True):
    paths=[_child(r,name) for r in roots_]
    found=[p for p in paths if p.exists()]
    if len(found)>1:raise ValueError("ambiguous artifact in both roots")
    if found:return found[0]
    if required:raise ValueError("artifact absent")
    return paths[-1]
def generated(root,name,required=True):
    return locate_in_roots(roots(root,"gerados"),name,required)
def work(root,key,required=True):
    if not isinstance(key,str) or not re.fullmatch("[a-f0-9]{64}",key):raise ValueError("source key")
    return generated(root,".r15-"+key,required)
def directory(adapter,key):
    # Compatibility for integrations using a single-root fake/legacy adapter.
    method=getattr(adapter,"job_dir",None)
    return method(key) if method else _child(adapter.jobs,key)
def job_roots(adapter):
    return tuple(getattr(adapter,"job_roots",(adapter.jobs,)))
def source_root(registry,p):
    method=getattr(registry,"source_root",None)
    return method(p) if method else registry.root
def ensure_free(root,*dirs):
    # Only the explicitly enabled split configuration changes the legacy floor.
    if external(root) is not None and any(shutil.disk_usage(p).free<MIN_FREE for p in dirs):
        raise OSError("Mining storage reserve below 10 GiB; checkpoint preserved.")

def status(root):
    dst=external(root)
    return {"enabled":dst is not None,"data_root":str(Path(root).resolve()),
            "new_generated":str(output_root(root)),"new_separation_jobs":str(output_root(root,"hybrid_separation_jobs")),
            "legacy_read_roots":[str(x) for x in roots(root,"gerados")],
            "minimum_free_bytes":MIN_FREE,"scope":"local authorized mining; no migration; originals and checkpoints retained"}
def prepare(root,dest):
    """Execute only while ORFEU is closed; no copies, moves, links or deletion."""
    root=_checked(root); dest=_checked(dest)
    if not (root/"orfeu_dados.json").is_file():raise ValueError("invalid data root")
    cfg=root/"dados_aprendizado"/CONFIG
    if cfg.exists() or _link(cfg):raise ValueError("storage already configured")
    if dest==root or dest.is_relative_to(root) or root.is_relative_to(dest):raise ValueError("separate storage")
    if dest.exists():raise ValueError("new dedicated destination required")
    if shutil.disk_usage(dest.parent).free<MIN_FREE:raise OSError("insufficient target reserve")
    # Refuse a live queue owner instead of attempting a restart or kill.
    import sqlite3
    db=root/"dados_aprendizado"/"lazy_import_r44.sqlite3"
    if db.is_file():
        import psutil
        with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as con:
            row=con.execute("select v from control where k='owner'").fetchone()
            if row:
                owner=json.loads(row[0])
                if isinstance(owner,list) and len(owner)==2:
                    try:
                        if abs(psutil.Process(int(owner[0])).create_time()-float(owner[1]))<1:raise ValueError("ORFEU queue owner still live")
                    except psutil.NoSuchProcess:pass
                elif owner:raise ValueError("unrecognized queue owner; inspect before configuration")
    dest.mkdir()
    for name in KINDS:(dest/name).mkdir()
    (dest/MARKER).write_text(json.dumps({"schema":1,"data_root":str(root)},indent=2),encoding="utf8")
    tmp=cfg.with_suffix(".new")
    with tmp.open("x",encoding="utf8") as f:
        json.dump({"schema":1,"external_root":str(dest)},f)
        f.flush();os.fsync(f.fileno())
    os.replace(tmp,cfg)
    return status(root)

if __name__=="__main__":
    import argparse
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--root",required=True,type=Path)
    a.add_argument("--prepare",type=Path)
    opt=a.parse_args()
    print(json.dumps(prepare(opt.root,opt.prepare) if opt.prepare else status(opt.root),ensure_ascii=False,indent=2))
