"""Explicit native source grants for temporal metadata editor. No automatic audio."""
import pathlib,hashlib,secrets,wave,threading,os
from temporal_edit import Registry,compile_plan,sha_file,EditError
from temporal_edit_api import blueprint
from temporal_legacy_adapter import to_legacy_arranjo
from ops_review_desktop_r5 import flags
REG=None
LOCK=threading.RLock()
class LazyRegistry:
    """Routes mounted idle. A real Registry is constructed only after a native grant."""
    def __init__(self,root):self.root=pathlib.Path(root).resolve();self.rows={};self.active=None
    def grant(self,row):
        with LOCK:
            if len(self.rows)>=128:raise EditError("session grant limit")
            rows={**self.rows,row["id"]:row};r=Registry(self.root,list(rows.values()));r.verify(row["id"],row["sha256"]);self.rows=rows;self.active=r
    def verify(self,*a):
        with LOCK:
            if self.active is None:raise EditError("no authorized source")
            return self.active.verify(*a)
    def read_slice(self,*a):
        with LOCK:
            if self.active is None:raise EditError("no authorized source")
            return self.active.read_slice(*a)
def register_temporal_desktop(app,root):
    global REG
    from flask import request,jsonify
    if flags(root).get("temporal_edit") is not True:return None
    root=pathlib.Path(root).resolve();sources=root/"gerados"
    if not sources.is_dir() or sources.is_symlink() or sources.resolve().parent!=root:return None
    REG=LazyRegistry(sources)
    app.register_blueprint(blueprint(REG))
    @app.get("/api/r5/temporal/status")
    def temporal_cap():return jsonify(available=True,authorized_sources=len(REG.rows),metadata_only=True,playback=False)
    @app.post("/api/r5/temporal/legacy")
    def legacy():
        if request.remote_addr!="127.0.0.1" or request.headers.get("Origin")!=request.host_url.rstrip("/"):return jsonify(error="origin"),403
        if request.content_length is None or request.content_length>1000000:return jsonify(error="size"),413
        try:
            b=request.get_json()
            if type(b) is not dict or set(b)!={"project","confirmed"} or b["confirmed"] is not True:raise ValueError("confirmation")
            plan=compile_plan(REG,b["project"])
            urls={k:"/gerados/"+v["relative"] for k,v in REG.rows.items()}
            project=to_legacy_arranjo(REG,plan,urls,REG.root)
            from arranjo import validar
            # Existing canonical validator checks schema and source identities; no render.
            validar(REG.root,project)
            return jsonify(ok=True,project=project,plan_sha=plan["plan_sha"])
        except Exception:return jsonify(error="Plano nao representavel exatamente no arranjo legado; frames preservados, nenhum arredondamento."),422
    return REG
def select_temporal_source():
    import webview,psutil
    if REG is None or not webview.windows:return {"ok":False,"reason":"Editor temporal opcional indisponivel"}
    try:
        w=webview.windows[0];picked=w.create_file_dialog(webview.FileDialog.OPEN,directory=str(REG.root),allow_multiple=False,file_types=("PCM16 WAV (*.wav)",))
        if not picked or len(picked)!=1:return {"ok":False,"reason":"Selecao cancelada"}
        raw=pathlib.Path(picked[0]);p=raw.resolve()
        if raw.is_symlink() or not p.is_relative_to(REG.root) or p.suffix.lower()!=".wav" or not p.is_file() or p.stat().st_size>64*1024*1024:raise ValueError("path")
        if not w.create_confirmation_dialog("Autorizar recorte temporal",f"Autoriza usar explicitamente {p.name} como recorte deste projeto? Nenhum audio sera gerado ou tocado."):return {"ok":False,"reason":"Autorizacao cancelada"}
        if psutil.virtual_memory().available<8*2**30 or psutil.cpu_percent(interval=.15)>=65:raise ValueError("resources")
        with wave.open(str(p),"rb") as audio:
            if audio.getsampwidth()!=2 or audio.getframerate() not in (44100,48000) or audio.getnchannels() not in (1,2) or audio.getcomptype()!="NONE":raise ValueError("format")
            frames=audio.getnframes();sr=audio.getframerate();channels=audio.getnchannels()
        sha=sha_file(p);sid="asset-"+secrets.token_hex(12);auth=hashlib.sha256((sid+sha).encode()).hexdigest()
        row={"id":sid,"relative":p.relative_to(REG.root).as_posix(),"sha256":sha,"scope":"user_provided","authorization":auth,"sample_rate":sr,"frames":frames,"channels":channels}
        REG.grant(row)
        return {"ok":True,"source_id":sid,"name":p.name,"sha256":sha,"sample_rate":sr,"frames":frames,"channels":channels}
    except Exception:return {"ok":False,"reason":"Fonte PCM16 WAV previamente importada, 44,1/48 kHz e autorizacao explicita necessarias."}
