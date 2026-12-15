"""Independent CPU measurements for evidence, not a clone certification.
No external models or identity inference. Compare decoded signals at equal time.
"""
import hashlib
import subprocess
import math
from difflib import SequenceMatcher
import re

SR=16000
HOP=320
WIN=2048
MAX_SECONDS=120

def read_pcm(ff,path):
    import numpy as np
    raw=subprocess.run([ff,"-nostdin","-v","error","-i",str(path),"-t",str(MAX_SECONDS+1),
        "-vn","-ac","1","-ar",str(SR),"-f","f32le","-"],check=True,timeout=120,capture_output=True).stdout
    y=np.frombuffer(raw,dtype="<f4")
    if not len(y) or not np.isfinite(y).all():raise ValueError("Áudio decodificado vazio ou inválido.")
    if len(y)>MAX_SECONDS*SR:raise ValueError("Áudio acima do limite de análise de 120 segundos.")
    return y

def describe(y):
    import numpy as np
    y=np.asarray(y,dtype=np.float32)
    if y.ndim!=1 or not np.isfinite(y).all() or len(y)<SR*.25:raise ValueError("Áudio curto ou inválido.")
    rms=float(np.sqrt(np.mean(y*y)))
    if rms<1e-5:raise ValueError("Áudio silencioso.")
    padded=np.pad(y,(WIN//2,WIN//2))
    frames=np.lib.stride_tricks.sliding_window_view(padded,WIN)[::HOP]
    mag=np.abs(np.fft.rfft(frames*np.hanning(WIN),axis=1))
    energy=np.sqrt(np.mean(frames*frames,axis=1))
    active=energy>max(1e-5,float(np.max(energy))*.04)
    freq=np.fft.rfftfreq(WIN,1/SR)
    chroma=np.zeros((len(frames),12),dtype=np.float64)
    valid=(freq>=65)&(freq<=4000)
    notes=np.rint(69+12*np.log2(freq[valid]/440)).astype(int)%12
    # Compress spectral amplitudes, then collapse to pitch classes.
    for n in range(12):chroma[:,n]=(mag[:,valid][:,notes==n]**1.2).sum(axis=1)
    chroma/=np.maximum(np.linalg.norm(chroma,axis=1,keepdims=True),1e-12)
    # Positive changes in normalized log spectral bands, not a BPM guess.
    spec=np.log1p(mag/max(float(np.max(mag)),1e-12)*1000)
    flux=np.maximum(np.diff(spec,axis=0,prepend=spec[:1]),0).mean(axis=1)
    return {"duracao":len(y)/SR,"rms":rms,"pico":float(np.max(np.abs(y))),
            "chroma":chroma,"flux":flux,"active":active,
            "pcm_sha256":hashlib.sha256(np.asarray(y,dtype="<f4").tobytes()).hexdigest()}

def compare(a,b):
    import numpy as np
    n=min(len(a["active"]),len(b["active"]))
    both=a["active"][:n]&b["active"][:n]
    coverage=float(both.sum()/max(1,max(a["active"].sum(),b["active"].sum())))
    harmony=None
    if both.sum()>=10:
        harmony=float(np.clip(np.mean(np.sum(a["chroma"][:n][both]*b["chroma"][:n][both],axis=1)),0,1))
    # Fixed-time comparison: no time stretching, no alignment search that
    # could hide rhythmic displacement. A constant envelope is inconclusive.
    x,y=a["flux"][:n],b["flux"][:n]
    rhythm=None
    if n>=15 and np.std(x)>1e-6 and np.std(y)>1e-6:
        rhythm=float(np.clip(np.corrcoef(x,y)[0,1],-1,1))
    def rounded(x):return None if x is None else round(x,4)
    return {"metodo":"PCM mono 16 kHz; comparação temporal sem realinhamento",
            "duracao_original_s":round(a["duracao"],3),"duracao_candidata_s":round(b["duracao"],3),
            "diferenca_duracao_s":round(b["duracao"]-a["duracao"],3),
            "cobertura_ativa":rounded(coverage),"similaridade_harmonica":rounded(harmony),
            "correlacao_ataques":rounded(rhythm),"pcm_identico":a["pcm_sha256"]==b["pcm_sha256"],
            "pico_candidata":round(b["pico"],4),
            "identidade_vocal":"não medida","melodia_vocal":"não medida",
            "instrumentacao":"não medida"}

def text_score(requested,heard):
    tokenize=lambda s:re.findall(r"[^\W\d_]+",s.casefold())
    a,b=tokenize(requested),tokenize(heard)
    if not a or not b:return None
    return round(SequenceMatcher(None,a,b,autojunk=False).ratio(),4)
