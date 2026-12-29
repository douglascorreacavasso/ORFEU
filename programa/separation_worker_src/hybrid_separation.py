"""Offline opt-in measurement/separation of explicitly authorized local media."""
import os,math,json,hashlib,threading,importlib.util
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
from hybrid_dsp_registry import sha,canon,Unavailable
DEM_SHA="34c22ccb381c6f9fdbf324f04e1e2fe21aaaf293f5ded163a162697ff9a02ddd"
VAD_SHA="4cbf549b8326f60f80f2536d9eefeb450a9abe83365a098031c89719f1be17d2"
LABELS={"vocals","drums","bass","guitar","piano","other"}
def pin(p,h):
    return p.is_file() and not p.is_symlink() and sha(p)==h
def guard():
    import psutil
    if psutil.cpu_percent(.2)>=65 or psutil.virtual_memory().available<8*2**30:raise Unavailable("resource guard")
def enabled():return os.getenv("ORFEU_HYBRID_SEPARATION")=="1"
def convert(x,sr,dst):
    g=math.gcd(sr,dst);return resample_poly(x,dst//g,sr//g,axis=0).astype(np.float32)
class Service:
    def __init__(self,base,demucs_checkpoint,vad_checkpoint,device="cpu"):
        if device not in ("cpu","cuda"):raise ValueError("device")
        self.base=base;self.model=None;self.device=device
        self.dem=Path(demucs_checkpoint);self.vad=Path(vad_checkpoint)
    def status(self):
        deps=lambda names:all(importlib.util.find_spec(n) is not None for n in names)
        dem=enabled() and deps(("torch","demucs","scipy","soundfile")) and pin(self.dem,DEM_SHA)
        vad=enabled() and deps(("faster_whisper","onnxruntime","scipy","soundfile")) and pin(self.vad,VAD_SHA)
        return {"schema":"orfeu.hybrid.separation-status/1","enabled":enabled(),"demucs_local":dem,"vad_local":vad,"device":"cpu","manual_fallback":"Selecionar fontes A/B/E existentes, sem inventar stems.","scope":"Estimativas de separacao; VAD indica fala provavel, nao identidade, canto ou instrumento confirmado."}
    def vad_run(self,x,sr):
        from faster_whisper.vad import get_speech_timestamps,VadOptions
        from faster_whisper.utils import get_assets_path
        actual=Path(get_assets_path())/"silero_vad_v6.onnx"
        if actual.resolve()!=self.vad.resolve() or not pin(actual,VAD_SHA):raise Unavailable("VAD pin unavailable")
        mono=convert(x.mean(axis=1),sr,16000);segments=get_speech_timestamps(mono,VadOptions(threshold=.5,min_speech_duration_ms=180,min_silence_duration_ms=300,speech_pad_ms=80))
        seg=[{"start_s":int(s["start"])/16000,"end_s":int(s["end"])/16000} for s in segments]
        return {"analysis":"speech_activity_only","speech_likely":bool(seg),"segments":seg,"speech_seconds":sum(s["end_s"]-s["start_s"] for s in seg),"duration_s":len(mono)/16000,"threshold":.5,"identity_inferred":False,"singing_inferred":False,"instruments_confirmed":False,"model_sha256":VAD_SHA}
    def separate(self,x,sr,dest):
        import torch,soundfile as sf
        from demucs.states import load_model
        from demucs.apply import apply_model
        if not pin(self.dem,DEM_SHA):raise Unavailable("checkpoint absent")
        if self.model is None:
            self.model=load_model(self.dem).eval().to(self.device)
        if set(self.model.sources)!=LABELS or self.model.samplerate!=44100:raise Unavailable("model contract mismatch")
        y=convert(x,sr,44100)
        if y.shape[1]==1:y=np.repeat(y,2,axis=1)
        with torch.inference_mode():
            out=apply_model(self.model,torch.from_numpy(y.T.copy())[None],shifts=0,split=True,overlap=.25,device=self.device,num_workers=0)[0].cpu().numpy()
        if out.shape!=(6,2,len(y)) or not np.isfinite(out).all():raise RuntimeError("bad estimate")
        files={};metrics={}
        for i,name in enumerate(self.model.sources):
            p=dest/(name+".wav")
            with p.open("xb") as f:sf.write(f,out[i].T,44100,format="WAV",subtype="FLOAT")
            files[p.name]=sha(p);metrics[name]={"rms":float(np.sqrt(np.mean(out[i]**2))),"frames":len(y),"channels":2}
        error=float(np.sqrt(np.mean((out.sum(axis=0).T-y)**2)))
        return {"analysis":"estimated_source_separation","model_sha256":DEM_SHA,"checkpoint_name":"htdemucs_6s","estimates":metrics,"files":files,"sum_residual_rms":error,"sample_rate":44100,"frames":len(y),"device":self.device,"instrument_identity_confirmed":False,"quality_certified":False}
    def run(self,source_id,operation,confirmed):
        if confirmed is not True or operation not in ("vad","demucs"):raise ValueError("authorized analysis/edit required")
        if not self.status()[operation+"_local" if operation=="demucs" else "vad_local"]:raise Unavailable("checkpoint/dependency unavailable")
        guard()
        import soundfile as sf
        with self.base.lock:
            row=self.base.registry.get(source_id);info=sf.info(row["path"])
            limit=5 if operation=="demucs" else 30
            if info.frames>limit*info.samplerate or info.frames*info.channels*8>32*1024*1024:raise ValueError("bounded local analysis")
            contract={"schema":1,"source_sha256":row["sha"],"operation":operation,"model_sha256":DEM_SHA if operation=="demucs" else VAD_SHA,"device":self.device if operation=="demucs" else "cpu"}
            key=hashlib.sha256(canon(contract)).hexdigest();dest=self.base.out/("separation-"+key);rp=dest/"receipt.json"
            if dest.exists():
                if dest.is_symlink() or not rp.is_file() or rp.is_symlink():raise ValueError("partial result")
                r=json.loads(rp.read_bytes());expected={n+".wav" for n in LABELS} if operation=="demucs" else set()
                if r.get("contract")!=contract or r.get("id")!=key or set(r.get("files",{}))!=expected or any((dest/f).is_symlink() or sha(dest/f)!=h for f,h in r.get("files",{}).items()) or r.get("receipt_sha256")!=hashlib.sha256(canon({k:v for k,v in r.items() if k!="receipt_sha256"})).hexdigest():raise ValueError("receipt mismatch")
                return {**r,"reused":True}
            row,x,sr=self.base._load(source_id);dest.mkdir()
            r=self.vad_run(x,sr) if operation=="vad" else self.separate(x,sr,dest)
            self.base.registry.get(source_id)
            r.update(id=key,contract=contract,source_preserved=True,reused=False,files=r.get("files",{}))
            r["receipt_sha256"]=hashlib.sha256(canon(r)).hexdigest()
            with rp.open("x",encoding="utf8") as f:json.dump(r,f,allow_nan=False)
            return r
def register(app,svc):
    if not enabled():return False
    from flask import request,jsonify
    if app.extensions.get("orfeu_separation"):return True
    if {"/api/hybrid-separation/status","/api/hybrid-separation/run"}&{r.rule for r in app.url_map.iter_rules()}:raise ValueError("collision")
    def local():
        return request.remote_addr=="127.0.0.1" and request.host.split(":")[0]=="127.0.0.1"
    @app.get("/api/hybrid-separation/status")
    def status():
        return (jsonify(svc.status()) if local() else (jsonify(error="origin"),403))
    @app.post("/api/hybrid-separation/run")
    def run():
        if not local() or request.headers.get("Origin")!=request.host_url.rstrip("/"):return jsonify(error="origin"),403
        if not request.is_json or request.content_length is None or request.content_length>4096:return jsonify(error="size"),422
        try:
            b=request.get_json()
            if type(b) is not dict or set(b)!={"source_id","operation","confirmed"}:raise ValueError("schema")
            return jsonify(svc.run(**b))
        except Unavailable:return jsonify(error="checkpoint/dependency/resource unavailable; manual fallback"),503
        except (ValueError,TypeError,OSError):return jsonify(error="contract/source refused"),422
    app.extensions["orfeu_separation"]=True
    return True

