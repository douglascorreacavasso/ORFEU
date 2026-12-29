"""Cadeias DSP offline, buses em estrela e sidechain de sinal seco. PCM 48 kHz."""
import math
import numpy as np
from scipy.signal import butter, sosfilt

SR=48000
BLOCK=480
MAX_FX=8
# (default, min, max, step)
CATALOGO={
    "eq":{"nome":"EQ paramétrico","params":{"hz":[1000,40,18000,10],"db":[0,-18,18,.5],"q":[1,.2,10,.1]}},
    "compressor":{"nome":"Compressor / sidechain","params":{"threshold_db":[-24,-60,0,.5],"ratio":[4,1,20,.1],"attack_ms":[10,1,500,1],"release_ms":[100,10,2000,5],"makeup_db":[0,-12,12,.5]}},
    "gate":{"nome":"Gate","params":{"threshold_db":[-45,-80,0,.5],"range_db":[-60,-80,0,.5],"attack_ms":[5,1,500,1],"release_ms":[100,10,2000,5]}},
    "deesser":{"nome":"De-esser (banda alta)","params":{"hz":[6000,2000,12000,100],"threshold_db":[-28,-60,0,.5],"ratio":[4,1,20,.1]}},
    "delay":{"nome":"Delay multitap","params":{"ms":[250,10,1000,1],"feedback":[.35,0,.75,.01],"mix":[.25,0,1,.01]}},
    "reverb":{"nome":"Reverb curto (reflexões)","params":{"room":[.5,.1,1,.01],"mix":[.2,0,1,.01]}},
    "limiter":{"nome":"Limitador de pico de amostra","params":{"ceiling_db":[-1,-12,0,.1]}},
}

def validar_cadeia(raw,ids,own=""):
    if not isinstance(raw,list) or len(raw)>MAX_FX:
        raise ValueError("Limite de oito efeitos por cadeia.")
    out=[]
    for e in raw:
        if not isinstance(e,dict) or not isinstance(e.get("tipo"),str) or e["tipo"] not in CATALOGO:
            raise ValueError("Efeito inválido.")
        tipo=e["tipo"];spec=CATALOGO[tipo]["params"];p=e.get("params",{})
        if not isinstance(p,dict) or any(k not in spec for k in p):
            raise ValueError("Parâmetro de efeito inválido.")
        vals={}
        for k,(default,lo,hi,_) in spec.items():
            v=p.get(k,default)
            if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
                raise ValueError("Parâmetro fora dos limites: "+k)
            vals[k]=v
        enabled=e.get("ativo",True);key=e.get("chave","")
        if type(enabled) is not bool or not isinstance(key,str) or (key and (tipo!="compressor" or key not in ids or key==own)):
            raise ValueError("Bypass ou chave de sidechain inválida.")
        out.append({"tipo":tipo,"params":vals,"ativo":enabled,"chave":key})
    return out

def detector(x):
    # RMS estéreo vinculado por janela de 10 ms (sem cancelamento de fase).
    result=[]
    for i in range(0,len(x),BLOCK*256):
        z=x[i:i+BLOCK*256];n=len(z)//BLOCK
        if n:result.extend(np.sqrt(np.mean(z[:n*BLOCK].reshape(n,BLOCK,2)**2,axis=(1,2),dtype=np.float64)))
        if len(z)>n*BLOCK:result.append(np.sqrt(np.mean(z[n*BLOCK:]**2,dtype=np.float64)))
    return np.asarray(result,dtype=np.float64)

def ganho_dinamico(level,p,gate=False):
    db=20*np.log10(np.maximum(level,1e-9))
    if gate:
        desired=np.where(db<p["threshold_db"],p["range_db"],0.)
    else:
        desired=-np.maximum(0,db-p["threshold_db"])*(1-1/p["ratio"])
    a=math.exp(-10/p["attack_ms"]);r=math.exp(-10/p["release_ms"])
    result=np.empty(len(desired),dtype=np.float64);prev=0.
    for i,target in enumerate(desired):
        opening=target>prev if gate else target<prev
        coef=a if opening else r
        prev=coef*prev+(1-coef)*target;result[i]=prev
    return result

def aplicar_ganho(x,db,makeup=0):
    times=np.arange(1,len(db)+1,dtype=np.int64)*BLOCK
    xp=np.r_[0,times];fp=np.r_[0.,db]
    for i in range(0,len(x),65536):
        b=x[i:i+65536];g=10**((np.interp(np.arange(i,i+len(b)),xp,fp)+makeup)/20)
        b*=g[:,None]

def filtrar(x,sos):
    # Preserve state across chunks; no discontinuity at internal boundaries.
    state=np.zeros((len(sos),2,2))
    for i in range(0,len(x),65536):
        b=x[i:i+65536];y,state=sosfilt(sos,b,axis=0,zi=state);b[:]=y
    return x

def eq_sos(hz,db,q):
    a=10**(db/40);w=2*np.pi*hz/SR;alpha=np.sin(w)/(2*q);c=np.cos(w)
    return np.array([[1+alpha*a,-2*c,1-alpha*a,1+alpha/a,-2*c,1-alpha/a]])/(1+alpha/a)

def cadeia(x,fx,keys=None,curva_reverb=None):
    keys=keys or {}
    for e in fx:
        if not e["ativo"]:continue
        t,p=e["tipo"],e["params"]
        if t=="eq":
            if p["db"]:filtrar(x,eq_sos(p["hz"],p["db"],p["q"]))
        elif t in ("compressor","gate"):
            level=keys.get(e["chave"]) if e["chave"] else detector(x)
            if level is None:level=np.zeros((len(x)+BLOCK-1)//BLOCK)
            db=ganho_dinamico(level,p,t=="gate")
            aplicar_ganho(x,db,p.get("makeup_db",0))
        elif t=="deesser":
            high=filtrar(x.copy(),butter(2,p["hz"],btype="highpass",fs=SR,output="sos"))
            x-=high
            db=ganho_dinamico(detector(high),{**p,"attack_ms":5,"release_ms":60})
            aplicar_ganho(high,db);x+=high
        elif t in ("delay","reverb"):
            dry=x.copy();wet=p["mix"]
            if t=="reverb" and curva_reverb:      # quantidade de reverb desenhada na automação
                wet=np.interp(np.arange(len(x)),[q["ms"]*48 for q in curva_reverb],[q["valor"] for q in curva_reverb]).astype(np.float32)[:,None]
            elif not wet:continue
            x*=1-wet
            if t=="delay":
                step=round(p["ms"]*48)
                taps=[(step*k,p["feedback"]**(k-1),False) for k in range(1,13)]
            else:
                taps=[(round(ms*p["room"]*48),g,swap) for ms,g,swap in
                      [(19,.42,False),(31,.29,True),(47,.21,False),(73,.16,True),(109,.10,False),(151,.07,True),(211,.04,False)]]
            for offset,g,swap in taps:
                if 0<offset<len(x) and g:
                    w=wet[offset:] if isinstance(wet,np.ndarray) else wet
                    x[offset:]+=dry[:-offset,::-1]*(w*g) if swap else dry[:-offset]*(w*g)
        elif t=="limiter":
            ceiling=10**(p["ceiling_db"]/20)
            for i in range(0,len(x),65536):
                b=x[i:i+65536];peak=np.max(np.abs(b),axis=1)
                b*=np.minimum(1.,ceiling/np.maximum(peak,1e-12))[:,None]
        if not np.isfinite(x).all():raise RuntimeError("Efeito produziu sinal não finito: "+t)
    return x
