"""Mesa SMR/ASMR: design sonoro offline, sem alegações clínicas."""
import json
import math
import os
import tempfile
import threading
import uuid
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import lfilter
from arranjo import fonte
from loops_studio import read_sample
from persistencia_galeria import salvar_json

SR=48000
LOCK=threading.Lock()
SAVE_LOCK=threading.RLock()
PRESETS={"Delta":2,"Theta":6,"Alpha":10,"SMR":13.5,"Beta":20,"Gamma":40}
MODES=("binaural","monaural","isocronico","texturas")
NOISE=("nenhum","branco","rosa","marrom")
DEFAULT={"modo":"binaural","portadora":220,"diferenca":13.5,"profundidade":.85,
         "tom_db":-18,"ruido":"rosa","ruido_db":-30,"duracao":30,"fade":2,
         "teto_db":-6,"seed":1234,"samples":[None,None],"timeline":[]}

def num(v,lo,hi,integer=False):
    if type(v) not in ((int,) if integer else (int,float)) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError("Valor fora dos limites.")
    return v

def validar(out,p):
    if not isinstance(p,dict) or any(k not in DEFAULT for k in p):raise ValueError("Projeto SMR inválido.")
    d={**DEFAULT,**p}
    if d["modo"] not in MODES or d["ruido"] not in NOISE:raise ValueError("Modalidade ou textura inválida.")
    for k,lo,hi in (("portadora",80,1000),("diferenca",.5,45),("profundidade",0,1),
                    ("tom_db",-60,0),("ruido_db",-60,0),("duracao",3,180),("fade",.05,10),("teto_db",-30,-6)):
        d[k]=num(d[k],lo,hi)
    d["seed"]=num(d["seed"],0,2147483647,True)
    if d["fade"]>d["duracao"]/2:raise ValueError("Fade excede metade da sessão.")
    if not isinstance(d["samples"],list) or len(d["samples"])!=2:raise ValueError("São necessários dois slots de sample.")
    samples=[]
    for s in d["samples"]:
        if s is None:samples.append(None);continue
        if not isinstance(s,dict):raise ValueError("Sample inválido.")
        info=fonte(out,s.get("url"))
        if s.get("identidade")!=info["identidade"]:raise ValueError("Sample alterado. Selecione novamente.")
        a=num(s.get("inicio_ms"),0,1800000,True);n=num(s.get("duracao_ms"),20,30000,True)
        if a+n>info["duracao_ms"]:raise ValueError("Recorte excede a fonte.")
        samples.append({"url":info["url"],"identidade":info["identidade"],"inicio_ms":a,"duracao_ms":n,
                        "ganho_db":num(s.get("ganho_db",-24),-60,0),"balanco":num(s.get("balanco",0),-1,1)})
    d["samples"]=samples
    d["timeline"]=validar_timeline(d["timeline"],d["duracao"])
    if d["modo"]=="texturas" and d["ruido"]=="nenhum" and not any(samples):raise ValueError("Selecione ao menos uma textura ou sample.")
    return d

def validar_timeline(raw,dur):
    if not isinstance(raw,list) or len(raw)>32:raise ValueError("Timeline: até 32 pontos.")
    points=[];last=-1
    for row in raw:
        if not isinstance(row,dict) or set(row)!={"t","portadora","diferenca"}:raise ValueError("Ponto de automação inválido.")
        t=num(row["t"],0,dur)
        if t<=last or (points and t-last<.01):raise ValueError("Tempos crescentes, distância mínima 10 ms.")
        points.append({"t":t,"portadora":num(row["portadora"],80,1000),"diferenca":num(row["diferenca"],.5,45)})
        last=t
    if points and (len(points)<2 or points[0]["t"]!=0 or points[-1]["t"]!=dur):raise ValueError("Timeline deve começar em 0 e terminar na duração da sessão.")
    return points

def fase_integrada(t,points,key):
    """Integral exata de frequência linear por trecho; fase contínua entre blocos."""
    times=np.asarray([p["t"] for p in points]);freq=np.asarray([p[key] for p in points])
    delta=np.diff(times);slopes=np.diff(freq)/delta
    integral=np.r_[0.,np.cumsum((freq[:-1]+freq[1:])*.5*delta)]
    i=np.clip(np.searchsorted(times,t,side="right")-1,0,len(times)-2)
    dt=t-times[i]
    return 2*np.pi*(integral[i]+freq[i]*dt+.5*slopes[i]*dt**2)

def ganho(db):return 10**(db/20)

def renderizar(ff,out,p):
    d=validar(out,p);out=Path(out);n=round(d["duracao"]*SR)
    mix=np.zeros((n,2),dtype=np.float32)
    f=d["portadora"];delta=d["diferenca"];amp=ganho(d["tom_db"]);depth=d["profundidade"]
    for a in range(0,n,65536):
        z=mix[a:a+65536];t=np.arange(a,a+len(z),dtype=np.float64)/SR
        points=d["timeline"]
        carrier=fase_integrada(t,points,"portadora") if points else 2*np.pi*f*t
        beat=fase_integrada(t,points,"diferenca") if points else 2*np.pi*delta*t
        low=np.sin(carrier)
        if d["modo"]=="binaural":
            z[:,0]=amp*low;z[:,1]=amp*np.sin(carrier+beat)
        elif d["modo"]=="monaural":
            z[:]=(amp*.5*(low+np.sin(carrier+beat)))[:,None]
        elif d["modo"]=="isocronico":
            env=(1-depth)+depth*(.5+.5*np.cos(beat))
            z[:]=(amp*low*env)[:,None]
    if d["ruido"]!="nenhum":
        rng=np.random.default_rng(d["seed"])
        # Bounded, stateful approximations; not a calibrated noise generator.
        if d["ruido"]=="rosa":
            b=[.049922035,-.095993537,.050612699,-.004408786]
            a=[1,-2.494956002,2.017265875,-.5221894];scale=.55
        elif d["ruido"]=="marrom":
            b=[.02];a=[1,-.995];scale=2.
        else:b=[1];a=[1];scale=.25
        state=np.zeros(max(len(a),len(b))-1)
        for start in range(0,n,65536):
            z=mix[start:start+65536];x=rng.standard_normal(len(z))
            if len(state):x,state=lfilter(b,a,x,zi=state)
            x=np.tanh(x*scale)*ganho(d["ruido_db"])
            z+=x[:,None]
    with tempfile.TemporaryDirectory(dir=out,prefix=".smr-") as tmp:
        for s in d["samples"]:
            if s is None:continue
            x=read_sample(ff,out,s,Path(tmp))
            k=min(240,len(x)//2)
            if k>1:
                w=np.linspace(0,1,k,dtype=np.float32)[:,None];x[:k]*=w;x[-k:]*=w[::-1]
            x*=ganho(s["ganho_db"])
            x[:,0]*=min(1,1-s["balanco"]);x[:,1]*=min(1,1+s["balanco"])
            for start in range(0,n,len(x)):
                z=mix[start:start+len(x)];z+=x[:len(z)]
    fade=min(n//2,round(d["fade"]*SR))
    w=np.linspace(0,1,fade,dtype=np.float32)[:,None];mix[:fade]*=w;mix[-fade:]*=w[::-1]
    if not np.isfinite(mix).all():raise RuntimeError("Sinal inválido.")
    peak=float(np.max(np.abs(mix)));factor=min(1.,ganho(d["teto_db"])/max(peak,1e-12))
    mix*=factor
    rms=math.sqrt(sum(float(np.sum(z*z,dtype=np.float64)) for z in np.array_split(mix,max(1,n//65536)))/(n*2))
    meta={"frames":n,"taxa_hz":SR,"canais":2,"duracao_s":n/SR,
          "pico_dbfs":20*math.log10(max(peak*factor,1e-12)),"rms_dbfs":20*math.log10(max(rms,1e-12)),
          "ganho_global":factor,"modo":d["modo"],"pontos_timeline":len(d["timeline"])}
    return mix,meta

def registrar(app,out_dir,data_dir,ffmpeg,cadastrar):
    from flask import request,jsonify
    out=Path(out_dir).resolve();data=Path(data_dir).resolve();data.mkdir(parents=True,exist_ok=True)
    project=data/"smr_projeto.json"
    @app.get("/api/smr/catalogo")
    def smr_catalogo():return jsonify(default=DEFAULT,presets=PRESETS)
    @app.get("/api/smr/projeto")
    def smr_projeto():
        try:
            with SAVE_LOCK:
                if not project.exists():return jsonify(projeto=DEFAULT,salvo=False)
                # Preserve stale references so users can repair a missing sample.
                raw=json.loads(project.read_text(encoding="utf-8"))
                return jsonify(projeto={**DEFAULT,**raw},salvo=True)
        except (OSError,ValueError) as e:return jsonify(erro="Não foi possível ler o projeto salvo: "+str(e)),422
    @app.post("/api/smr/projeto")
    def smr_salvar():
        try:
            d=validar(out,request.get_json(silent=True))
            with SAVE_LOCK:salvar_json(project,d)
            return jsonify(projeto=d,salvo=True)
        except (ValueError,OSError,TypeError) as e:return jsonify(erro=str(e)),422
    @app.post("/api/smr/render")
    def smr_render():
        if not LOCK.acquire(blocking=False):return jsonify(erro="Render SMR em andamento."),409
        try:
            body=request.get_json(silent=True)
            if not isinstance(body,dict):raise ValueError("Pedido inválido.")
            x,meta=renderizar(ffmpeg(),out,body.get("projeto"))
            name="smr_"+uuid.uuid4().hex+".wav"
            with tempfile.TemporaryDirectory(dir=out,prefix=".smr-export-") as tmp:
                path=Path(tmp)/"audio.wav";sf.write(path,x,SR,subtype="FLOAT");os.replace(path,out/name)
            url="/gerados/"+name
            if body.get("biblioteca") is True:cadastrar("Mesa SMR / ASMR · "+meta["modo"],url,tags=["smr","asmr","design-sonoro"],tipo="som")
            return jsonify(url=url,**meta)
        except (ValueError,OSError,TypeError,RuntimeError) as e:return jsonify(erro=str(e)),422
        finally:LOCK.release()
