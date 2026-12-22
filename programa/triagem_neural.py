"""Triagem técnica experimental de energia abaixo de 65 Hz. Sem DSP aplicado."""
import json
from pathlib import Path

import numpy as np

SCHEMA="orfeu.mlp-audio-triagem.v1"
MODEL=Path(__file__).parent/"conhecimento"/"triagem-neural-v1.json"
DIMS=8
HIDDEN=12
MIN_SECONDS=0.8


def extrair(samples,sr):
    y=np.asarray(samples,dtype=np.float64)
    if y.ndim==1:y=y[:,None]
    if (y.ndim!=2 or not 1<=y.shape[1]<=2 or not 8000<=sr<=96000 or
        len(y)<int(sr*MIN_SECONDS) or len(y)>sr*8 or not np.isfinite(y).all()):
        raise ValueError("Trecho fora dos limites: 0,8 a 8 s, mono ou estéreo, 8 a 96 kHz.")
    peak=float(np.max(np.abs(y))); rms=float(np.sqrt(np.mean(y*y)))
    if rms < .0008 or peak > .995:
        raise ValueError("Trecho silencioso, recortado ou quase no teto; faça a medição convencional.")
    n=int(sr*.20)
    frames=y[:len(y)//n*n].reshape(-1,n,y.shape[1])*np.hanning(n)[None,:,None]
    pow=np.mean(np.abs(np.fft.rfft(frames,axis=1))**2,axis=2)
    hz=np.fft.rfftfreq(n,1/sr)
    full=np.sum(pow[:,hz>=10],axis=1)+1e-12
    parts=np.stack([np.sum(pow[:,(hz>=lo)&(hz<hi)],axis=1)/full
                    for lo,hi in [(10,25),(25,45),(45,65),(65,100),(100,220)]],axis=1)
    return np.r_[np.median(parts,axis=0),np.quantile(parts[:,:3].sum(axis=1),.9),
                     np.std(parts[:,:3].sum(axis=1)),np.mean(np.abs(y.mean(axis=0)))]


def backward_train(rows,y):
    # Offline only: supervised MLP and deterministic Adam on synthetic examples.
    X=np.asarray(rows,dtype=float); y=np.asarray(y,dtype=float)
    mu=X.mean(axis=0); scale=np.maximum(X.std(axis=0),.015); X=(X-mu)/scale
    rng=np.random.default_rng(8421)
    params=[rng.normal(0,.22,(DIMS,HIDDEN)),np.zeros(HIDDEN),rng.normal(0,.22,HIDDEN),np.array(0.)]
    m=[np.zeros_like(p) for p in params]; v=[np.zeros_like(p) for p in params]
    losses=[]
    for step in range(1,651):
        a=np.tanh(X@params[0]+params[1]); z=a@params[2]+params[3]
        prob=1/(1+np.exp(-np.clip(z,-40,40)))
        d=(prob-y)/len(y); dh=d[:,None]*params[2]*(1-a*a)
        gs=[X.T@dh+.001*params[0],dh.sum(axis=0),a.T@d+.001*params[2],d.sum()]
        for i,g in enumerate(gs):
            m[i]=.9*m[i]+.1*g; v[i]=.999*v[i]+.001*g*g
            params[i]-=.012*m[i]/(1-.9**step)/(np.sqrt(v[i]/(1-.999**step))+1e-8)
        if step in (1,650):losses.append(float(np.mean(np.logaddexp(0,z)-y*z)))
    shape=dict(schema=SCHEMA,mean=mu.tolist(),scale=scale.tolist(),
      w=params[0].tolist(),b=params[1].tolist(),v=params[2].tolist(),c=float(params[3]))
    return shape,losses


def carregar(path=MODEL):
    p=Path(path)
    if p.stat().st_size>32*1024:raise ValueError("Pesos fora do limite.")
    d=json.loads(p.read_text("utf-8"))
    if not isinstance(d,dict) or d.get("schema")!=SCHEMA:
        raise ValueError("Formato dos pesos não aceito.")
    checked={}
    for k,shape in {"mean":(DIMS,),"scale":(DIMS,),"w":(DIMS,HIDDEN),"b":(HIDDEN,),"v":(HIDDEN,),"c":()}.items():
        a=np.asarray(d[k],dtype=float)
        if a.shape!=shape or not np.isfinite(a).all() or np.max(np.abs(a))>100:
            raise ValueError("Pesos inválidos.")
        checked[k]=a
    if np.min(checked["scale"])<.001:raise ValueError("Escala inválida.")
    return checked


def avaliar(x,m):
    if np.asarray(x).shape!=(DIMS,) or not np.isfinite(x).all():raise ValueError("Vetor inválido.")
    z=(x-m["mean"])/m["scale"]
    z1=float(np.tanh(z@m["w"]+m["b"])@m["v"]+m["c"])
    p=float(1/(1+np.exp(-np.clip(z1,-40,40))))
    fora=float(np.max(np.abs(z)))>5
    alert="abster" if fora or .12<p<.88 else ("revisar_grave" if p>=.88 else "sem_alerta")
    return {"modelo":SCHEMA,"estado":alert,"escore_nao_calibrado":round(p,5),"fora_do_suporte":fora,
            "aplicou_efeito":False,"treinou":False,"escopo":"sinais sintéticos: suspeita de energia subgrave; revisar, não corrigir"}


def consultar(path):
    import soundfile as sf
    p=Path(path)
    if p.suffix.casefold() not in {".wav",".flac"}:raise ValueError("A triagem aceita só WAV ou FLAC.")
    with sf.SoundFile(str(p)) as f:
        if not 8000<=f.samplerate<=96000 or not 1<=f.channels<=2:
            raise ValueError("Arquivo com canais ou taxa fora do perfil.")
        sr=f.samplerate
        # Apenas o primeiro trecho, limite máximo de memória independente do arquivo.
        x=f.read(frames=sr*8,dtype="float32",always_2d=True)
    result=avaliar(extrair(x,sr),carregar())
    result["segundos_lidos"]=round(len(x)/sr,3)
    return result
