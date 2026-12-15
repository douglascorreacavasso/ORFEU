"""Síntese aditiva/subtrativa local, parâmetros por canal e envelopes ADSR."""
import math
import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000
OSC = ("seno","triangulo","serra","quadrada")
PRESETS = {
    "piano": {"onda":"triangulo","ataque_ms":5,"decay_ms":180,"sustain":.35,"release_ms":120,"cutoff_hz":6500,"detune_cents":0,"mistura":0,"ganho_db":-3,"balanco":0},
    "baixo": {"onda":"serra","ataque_ms":8,"decay_ms":140,"sustain":.7,"release_ms":80,"cutoff_hz":850,"detune_cents":0,"mistura":0,"ganho_db":-6,"balanco":0},
    "pad": {"onda":"triangulo","ataque_ms":280,"decay_ms":400,"sustain":.8,"release_ms":500,"cutoff_hz":4200,"detune_cents":9,"mistura":.45,"ganho_db":-6,"balanco":0},
    "lead": {"onda":"quadrada","ataque_ms":12,"decay_ms":100,"sustain":.8,"release_ms":150,"cutoff_hz":4500,"detune_cents":5,"mistura":.25,"ganho_db":-6,"balanco":0},
}
DEFAULT={"onda":"seno","ataque_ms":5,"decay_ms":0,"sustain":1,"release_ms":100,"cutoff_hz":18000,"detune_cents":0,"mistura":0,"ganho_db":0,"balanco":0}
BOUNDS={"ataque_ms":(0,2000),"decay_ms":(0,2000),"sustain":(0,1),"release_ms":(0,2000),
        "cutoff_hz":(40,20000),"detune_cents":(-50,50),"mistura":(0,1),"ganho_db":(-60,6),"balanco":(-1,1)}

def validar_patch(raw):
    if not isinstance(raw,dict) or any(k not in DEFAULT for k in raw):
        raise ValueError("Parâmetros de sintetizador inválidos.")
    p={**DEFAULT,**raw}
    if p["onda"] not in OSC:raise ValueError("Oscilador inválido.")
    for k,(lo,hi) in BOUNDS.items():
        v=p[k]
        if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
            raise ValueError("Valor de sintetizador inválido: "+k)
    return p

def validar_patches(raw):
    if not isinstance(raw,dict) or len(raw)>16:
        raise ValueError("Patches por canal inválidos.")
    result={}
    for k,v in raw.items():
        if k not in {str(i) for i in range(16)} or k=="9":
            raise ValueError("Canal de síntese tonal inválido.")
        result[k]=validar_patch(v)
    return result

def envelope(held,p):
    # Attack/decay start at note-on. Release begins at the actual note-off
    # level, including notes shorter than attack or decay.
    attack=round(p["ataque_ms"]*48)
    decay=round(p["decay_ms"]*48)
    release=max(1,round(p["release_ms"]*48))
    t=np.arange(held,dtype=np.float64)
    level=np.ones(held,dtype=np.float64)
    if attack:
        level=np.minimum(1,t/attack)
    if decay:
        level=np.where(t>=attack,1-(1-p["sustain"])*np.minimum(1,(t-attack)/decay),level)
    else:
        level=np.where(t>=attack,p["sustain"],level)
    start=min(1,held/attack) if attack and held<attack else (1-(1-p["sustain"])*min(1,(held-attack)/decay) if decay else p["sustain"])
    return np.concatenate((level,np.linspace(start,0,release,endpoint=True)))

def oscillator(freq,frames,wave):
    phase=2*np.pi*freq*np.arange(frames,dtype=np.float64)/SR
    if freq>=SR*.45:return np.zeros(frames,dtype=np.float64)
    if wave=="seno":return np.sin(phase)
    limit=min(24,int(SR*.45/freq))
    y=np.zeros_like(phase)
    for k in range(1,limit+1):
        if wave=="triangulo":
            if k%2:y+=(-1)**((k-1)//2)*np.sin(k*phase)/(k*k)
        elif wave=="quadrada":
            if k%2:y+=np.sin(k*phase)/k
        else:y+=(-1)**(k+1)*np.sin(k*phase)/k
    return y*({"triangulo":8/np.pi**2,"quadrada":4/np.pi,"serra":2/np.pi}[wave])

def sintetizar(p,patches):
    patches=validar_patches(patches)
    notes=p["notas"]
    if not notes:raise ValueError("Adicione notas.")
    if any(n["canal"]==9 for n in notes):
        raise ValueError("Canal 10 é percussão; instrumento de bateria ainda não disponível.")
    scale=p["tempo"]*SR/(480*1e6)
    voices=[]
    for n in notes:
        patch=patches.get(str(n["canal"]),DEFAULT)
        a=round(n["inicio"]*scale)
        held=max(1,round((n["inicio"]+n["duracao"])*scale)-a)
        release=max(1,round(patch["release_ms"]*48))
        voices.append((a,held,release,n,patch))
    if sum(h+r for _,h,r,_,_ in voices)>600*SR:
        raise ValueError("Síntese excede 600 segundos somados de notas e caudas.")
    end=max(a+h+r for a,h,r,_,_ in voices)
    if end>302*SR:raise ValueError("Arranjo MIDI com cauda excede 302 segundos.")
    out=np.zeros((end,2),dtype=np.float32)
    for a,h,r,n,patch in voices:
        freq=440*2**((n["nota"]-69)/12);frames=h+r
        y=oscillator(freq,frames,patch["onda"])
        mix=patch["mistura"]
        if mix:
            y=(1-mix)*y+mix*oscillator(freq*2**(patch["detune_cents"]/1200),frames,patch["onda"])
        y*=envelope(h,patch)
        # Filter after the envelope. Taper the last 2 ms to avoid truncating
        # the remaining filter response at the bounded note tail.
        y=sosfilt(butter(2,patch["cutoff_hz"],fs=SR,output="sos"),y)
        taper=min(96,len(y))
        if taper>1:y[-taper:]*=np.linspace(1,0,taper)
        y*=.15*(n["velocidade"]/127)*10**(patch["ganho_db"]/20)
        pan=patch["balanco"]
        out[a:a+frames,0]+=np.asarray(y*min(1,1-pan),dtype=np.float32)
        out[a:a+frames,1]+=np.asarray(y*min(1,1+pan),dtype=np.float32)
    if not np.isfinite(out).all():raise RuntimeError("Síntese não finita.")
    peak=float(np.max(np.abs(out)));gain=min(1,.95/max(peak,1e-12));out*=gain
    return out,{"taxa_hz":SR,"frames":end,"pico_antes":peak,"ganho_global":gain,"onda":"patches","canais":2,"patches":patches}
