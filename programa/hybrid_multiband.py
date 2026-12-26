"""Opt-in CPU three-band dynamic compressor and estimated intersample peak."""
import math, hashlib, json, os, tempfile, threading
from pathlib import Path
import numpy as np
from scipy import signal
from hybrid_spectral import audio_matrix
from hybrid_dsp_registry import canon,sha,Unavailable
VERSION="multiband.v1"
def num(x,lo,hi):
    if type(x) not in (int,float) or not math.isfinite(x) or not lo<=x<=hi:raise ValueError("parameter bound")
    return float(x)
def parameters(crossovers,bands,sr,ceiling):
    if type(crossovers) is not list or len(crossovers)!=2:raise ValueError("two crossovers")
    f=[num(v,80,.4*sr) for v in crossovers]
    if f[1]<2*f[0]:raise ValueError("crossover separation")
    if type(bands) is not list or len(bands)!=3:raise ValueError("three bands")
    bounds={"threshold_dbfs":(-60,0),"ratio":(1,20),"attack_ms":(5,200),"release_ms":(20,2000),"makeup_db":(-12,12)}
    cfg=[]
    for b in bands:
        if type(b) is not dict or set(b)!=set(bounds):raise ValueError("band contract")
        cfg.append({k:num(b[k],*v) for k,v in bounds.items()})
    return f,cfg,None if ceiling is None else num(ceiling,-12,-.1)
def peak(samples,sr):
    x=audio_matrix(samples,sr)
    estimate=0.
    # one channel at a time, 4x polyphase Kaiser interpolation (non-certified).
    for i in range(x.shape[1]):
        z=signal.resample_poly(x[:,i],4,1,window=("kaiser",8.6))
        estimate=max(estimate,float(np.max(np.abs(z))))
    p=max(float(np.max(np.abs(x))),estimate)
    return {"sample_peak":float(np.max(np.abs(x))),"estimated_intersample_peak":p,"estimated_peak_dbfs":20*math.log10(p) if p>0 else None,"oversample":4,"certified_dbtp":False}
def split(x,sr,f):
    # odd symmetric FIR, compensated offline centered convolution.
    # exact complementary algebra: low + (upper-low) + (x-upper) = x.
    taps=513
    lp=[signal.firwin(taps,v,fs=sr,window=("kaiser",8.0)) for v in f]
    low,upper=(signal.fftconvolve(x,h[:,None],mode="same",axes=0) for h in lp)
    return low,upper-low,x-upper
def compressor(x,sr,b):
    # Linked channels, peak detector per 5ms block, dB-domain attack/release
    # exponential smoothing, causal block gain ramp. No lookahead limiter.
    if b["ratio"]==1:
        return x*10**(b["makeup_db"]/20),{"max_reduction_db":0.,"mean_reduction_db":0.}
    n=len(x); hop=max(1,round(sr*.005)); count=math.ceil(n/hop)
    levels=np.max(np.abs(np.pad(x,((0,count*hop-n),(0,0))).reshape(count,hop,x.shape[1])),axis=(1,2))
    db=20*np.log10(np.maximum(levels,1e-12))
    targets=-np.maximum(db-b["threshold_dbfs"],0)*(1-1/b["ratio"])
    gains=np.empty(count+1);gains[0]=0
    for i,t in enumerate(targets):
        tau=(b["attack_ms"] if t<gains[i] else b["release_ms"])/1000
        alpha=math.exp(-hop/sr/tau);gains[i+1]=alpha*gains[i]+(1-alpha)*t
    curve=np.interp(np.arange(n),np.arange(count+1)*hop,gains)
    y=x*10**((curve[:,None]+b["makeup_db"])/20)
    return y,{"max_reduction_db":float(-np.min(curve)),"mean_reduction_db":float(-np.mean(curve))}
def process(samples,sr,crossovers,bands,ceiling=None):
    x=audio_matrix(samples,sr)
    f,cfg,ceil=parameters(crossovers,bands,sr,ceiling)
    if len(x)>sr*60 or x.nbytes>64*1024*1024:raise ValueError("bounded 60s/64MiB")
    bypass=all(b["ratio"]==1 and b["makeup_db"]==0 for b in cfg)
    metrics=[]
    if bypass:
        y=x.copy();metrics=[{"max_reduction_db":0.,"mean_reduction_db":0.} for _ in cfg]
    else:
        y=np.zeros_like(x)
        for part,b in zip(split(x,sr,f),cfg):
            z,m=compressor(part,sr,b);y+=z;metrics.append(m)
    before=peak(x,sr); pre=peak(y,sr); attenuation=1.
    if ceil is not None and pre["estimated_intersample_peak"]>10**(ceil/20):
        attenuation=10**(ceil/20)/pre["estimated_intersample_peak"];y*=attenuation
    if not np.isfinite(y).all():raise RuntimeError("nonfinite")
    return y,{"schema":"orfeu.hybrid.multiband/1","engine":VERSION,"crossovers":f,"bands":cfg,"ceiling_estimated_dbfs":ceil,"sample_rate":sr,"frames":len(x),"channels":x.shape[1],"bypass":bypass and attenuation==1.,"band_reduction":metrics,"input_peak":before,"before_ceiling":pre,"output_peak":peak(y,sr),"global_attenuation_db":20*math.log10(attenuation),"group_delay_compensated":True,"crossover_taps":513,"generative":False,"certified_dbtp":False}
class Service:
    def __init__(self,base):self.base=base;self.lock=base.lock
    def render(self,source_id,crossovers,bands,ceiling_estimated_dbfs,confirmed):
        if confirmed is not True:raise ValueError("confirm edit")
        if os.getenv("ORFEU_HYBRID_MULTIBAND")!="1":raise Unavailable("disabled")
        import soundfile as sf,psutil
        if psutil.cpu_percent(.2)>=65 or psutil.virtual_memory().available<8*2**30:raise Unavailable("resource guard")
        with self.lock:
            row=self.base.registry.get(source_id); info=sf.info(row["path"])
            f,cfg,ceil=parameters(crossovers,bands,info.samplerate,ceiling_estimated_dbfs)
            contract={"version":VERSION,"source_sha256":row["sha"],"crossovers":f,"bands":cfg,"ceiling_estimated_dbfs":ceil}
            key=hashlib.sha256(canon(contract)).hexdigest();out=self.base.out/(key+".wav");rp=self.base.out/(key+".json")
            if out.exists() or rp.exists():
                if not out.is_file() or not rp.is_file() or out.is_symlink() or rp.is_symlink():raise ValueError("partial output")
                r=json.loads(rp.read_bytes())
                if r.get("id")!=key or r.get("contract")!=contract or r.get("output_sha256")!=sha(out) or r.get("receipt_sha256")!=hashlib.sha256(canon({k:v for k,v in r.items() if k!="receipt_sha256"})).hexdigest():raise ValueError("invalid receipt")
                return {**r,"reused":True}
            if info.frames>info.samplerate*60 or info.frames*info.channels*8>64*1024*1024:raise ValueError("bound")
            row,x,sr=self.base._load(source_id);y,r=process(x,sr,f,cfg,ceil)
            fd,tmp=tempfile.mkstemp(dir=self.base.out,suffix=".wav");os.close(fd)
            try:
                sf.write(tmp,y,sr,subtype="FLOAT")
                self.base.registry.get(source_id)
                os.link(tmp,out)
                r.update(id=key,contract=contract,source_id=source_id,source_preserved=True,output_file=out.name,output_sha256=sha(out),reused=False)
                r["receipt_sha256"]=hashlib.sha256(canon(r)).hexdigest()
                with rp.open("x",encoding="utf8") as w:json.dump(r,w,allow_nan=False)
                return r
            finally:
                Path(tmp).unlink(missing_ok=True)
def register(app,svc):
    if os.getenv("ORFEU_HYBRID_MULTIBAND")!="1":return False
    if app.extensions.get("orfeu_multiband"):return True
    if "/api/hybrid-dsp/multiband" in {r.rule for r in app.url_map.iter_rules()}:raise ValueError("route collision")
    from flask import request,jsonify
    @app.post("/api/hybrid-dsp/multiband")
    def route():
        if request.remote_addr!="127.0.0.1" or request.host.split(":")[0]!="127.0.0.1" or request.headers.get("Origin")!=request.host_url.rstrip("/"):return jsonify(error="origin"),403
        if not request.is_json or request.content_length is None or request.content_length>16000:return jsonify(error="JSON bound"),422
        try:
            b=request.get_json()
            if type(b) is not dict or set(b)!={"source_id","crossovers","bands","ceiling_estimated_dbfs","confirmed"}:raise ValueError("schema")
            return jsonify(svc.render(**b))
        except Unavailable:return jsonify(error="disabled/resource"),503
        except (ValueError,TypeError,OSError):return jsonify(error="contract/source refused"),422
    app.extensions["orfeu_multiband"]=True
    return True

