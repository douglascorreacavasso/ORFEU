"""Optional deep musical evidence audit, using actual separated stems.

No claim of speaker identity, exact instrument recognition or perfect clone.
The separator is injectable for deterministic tests; production uses Demucs.
"""
import math
import numpy as np
from medir_evidencias import SR,describe,compare

GROUPS=("drums","bass","guitar","piano","other")
HOP=320

def mono16(y,sr):
    from scipy.signal import resample_poly
    y=np.asarray(y,dtype=np.float32)
    if y.ndim!=1 or not len(y) or not np.isfinite(y).all():raise ValueError("Faixa inválida.")
    if sr==SR:return y
    gcd=math.gcd(int(sr),SR)
    return resample_poly(y,SR//gcd,int(sr)//gcd).astype(np.float32)

def pitch(y):
    """YIN with periodicity and energy gating. Fixed absolute time grid."""
    import librosa
    if len(y)<2048:return np.empty(0,dtype=np.float32)
    f0=librosa.yin(y,fmin=65,fmax=1000,sr=SR,frame_length=2048,hop_length=HOP)
    padded=np.pad(y,(1024,1024))
    frames=np.lib.stride_tricks.sliding_window_view(padded,2048)[::HOP]
    n=min(len(f0),len(frames));frames=frames[:n];f0=f0[:n]
    rms=np.sqrt(np.mean(frames**2,axis=1))
    limit=max(1e-5,float(rms.max())*.06)
    out=np.full(n,np.nan,dtype=np.float32)
    for i in np.flatnonzero(rms>limit):
        lag=int(round(SR/f0[i]))
        if not 1<=lag<1024:continue
        a=frames[i,:-lag];b=frames[i,lag:]
        periodicity=float(np.dot(a,b)/max(1e-12,np.linalg.norm(a)*np.linalg.norm(b)))
        if periodicity>=.72:out[i]=f0[i]
    return out

def _validated_pitch_metadata(v):
    """Only evidence in the declared YIN measurement domain counts as voiced.
    Missing/invalid frames abstain; never fill or shift them.
    """
    v=np.asarray(v,dtype=np.float64)
    if v.ndim!=1:raise ValueError("Metadados de frequência devem ser unidimensionais.")
    valid=np.isfinite(v)&(v>=65.)&(v<=1000.)
    return v,valid

def pitch_compare(a,b):
    a,va=_validated_pitch_metadata(a);b,vb=_validated_pitch_metadata(b)
    n=min(len(a),len(b));both=va[:n]&vb[:n]
    coverage=float(both.sum()/max(1,va.sum(),vb.sum()))
    result={"cobertura_vozeada":round(coverage,4),"quadros_comparaveis":int(both.sum()),
            "erro_mediano_cents":None,"proporcao_ate_50_cents":None,"deslocamento_mediano_cents":None}
    if both.sum()>=10:
        cents=1200*np.log2(b[:n][both]/a[:n][both])
        result.update(erro_mediano_cents=round(float(np.median(np.abs(cents))),2),
            proporcao_ate_50_cents=round(float(np.mean(np.abs(cents)<=50)),4),
            deslocamento_mediano_cents=round(float(np.median(cents)),2))
    return result

def pitch_timeline(a,b,window_seconds=.5):
    """Compact fixed-time comparison; gaps are not bridged or invented."""
    a,va=_validated_pitch_metadata(a);b,vb=_validated_pitch_metadata(b)
    if isinstance(window_seconds,(bool,np.bool_)) or not isinstance(window_seconds,(int,float,np.integer,np.floating)) or not math.isfinite(window_seconds) or window_seconds<=0:
        raise ValueError("Janela temporal deve ser positiva e finita.")
    length=max(len(a),len(b))
    step=max(1,round(min(window_seconds,max(1,length)*HOP/SR)*SR/HOP))
    result=[]
    for i in range(0,length,step):
        x,y=a[i:i+step],b[i:i+step]
        vx,vy=va[i:i+step],vb[i:i+step]
        def median(v,valid):
            v=v[valid]
            return round(float(np.median(69+12*np.log2(v/440))),3) if len(v)>=3 else None
        n=min(len(x),len(y))
        valid=vx[:n]&vy[:n]
        err=None
        if valid.sum()>=3:err=round(float(np.median(np.abs(1200*np.log2(y[:n][valid]/x[:n][valid])))),1)
        result.append({"t":round(i*HOP/SR,3),"original":median(x,vx),"candidata":median(y,vy),"erro_cents":err})
    return result

def analyse(faixas,sr):
    from grafo_vozes import features
    if not all(k in faixas for k in ("vocals",*GROUPS)):raise ValueError("Separação de seis faixas incompleta.")
    stems={k:mono16(faixas[k],sr) for k in ("vocals",*GROUPS)}
    n=min(map(len,stems.values()))
    stems={k:v[:n] for k,v in stems.items()}
    vocal=stems["vocals"]
    energy={k:float(np.sum(stems[k].astype(np.float64)**2)) for k in GROUPS}
    total=sum(energy.values())
    shares={k:v/total for k,v in energy.items()} if total>1e-8 else None
    backing=sum(stems[k] for k in GROUPS)
    try:back=describe(backing)
    except ValueError:back=None
    try:timbre=features(vocal)["timbre"]
    except ValueError:timbre=None
    return {"pitch":pitch(vocal),"timbre":timbre,"shares":shares,"backing":back}

def compare_stems(a,b):
    from grafo_vozes import distance
    shares_a,shares_b=a["shares"],b["shares"]
    overlap=None
    if shares_a is not None and shares_b is not None:
        overlap=round(sum(min(shares_a[k],shares_b[k]) for k in GROUPS),4)
    timbre=None if a["timbre"] is None or b["timbre"] is None else round(distance(a["timbre"],b["timbre"]),4)
    return {"metodo":"Demucs 6 faixas; YIN/periodicidade; comparação temporal sem alinhamento",
        "melodia":pitch_compare(a["pitch"],b["pitch"]),
        "linha_melodica":pitch_timeline(a["pitch"],b["pitch"]),
        "distancia_timbre_mfcc":timbre,
        "identidade_vocal":"não confirmada; distância acústica não é identificação",
        "energia_original":{k:round(v,4) for k,v in shares_a.items()} if shares_a is not None else None,
        "energia_candidata":{k:round(v,4) for k,v in shares_b.items()} if shares_b is not None else None,
        "sobreposicao_grupos":overlap,
        "acompanhamento":compare(a["backing"],b["backing"]) if a["backing"] and b["backing"] else None,
        "instrumentacao":"grupos estimados pelo separador; não comprova troca de todos os instrumentos"}

def archive_stems(folder,source_hash,faixas,sr):
    """Store actual separated mono stems, atomically, in the portable row folder.
    Float audio is encoded as WAV PCM16 without individual normalization.
    A common gain avoids clipping while retaining relative levels.
    """
    import hashlib
    import os
    import tempfile
    import wave
    from pathlib import Path
    folder=Path(folder)
    names=("vocals",*GROUPS)
    if len(source_hash)!=64 or any(c not in "0123456789abcdef" for c in source_hash):
        raise ValueError("Hash de origem inválido.")
    if not all(k in faixas for k in names):raise ValueError("Separação incompleta.")
    tracks={k:mono16(faixas[k],sr) for k in names}
    n=min(map(len,tracks.values()))
    if n<1 or n>121*SR:raise ValueError("Duração de faixa inválida.")
    peak=max(float(np.max(np.abs(v[:n]))) for v in tracks.values())
    gain=min(1.,.999/max(peak,1e-12))
    result=[]
    for k in names:
        name="faixa_"+source_hash+"_"+k+".wav"
        path=folder/name
        fd,tmp=tempfile.mkstemp(prefix=".stem_",suffix=".tmp",dir=folder)
        os.close(fd)
        try:
            data=np.rint(np.clip(tracks[k][:n]*gain,-1.,1.)*32767).astype("<i2")
            with wave.open(tmp,"wb") as out:
                out.setnchannels(1);out.setsampwidth(2);out.setframerate(SR);out.writeframes(data.tobytes())
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        with path.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest() if hasattr(hashlib,"file_digest") else hashlib.sha256(f.read()).hexdigest()
        result.append({"grupo":k,"arquivo":name,"sha256":sha,"duracao_s":round(n/SR,3),"ganho_comum":round(gain,7)})
    return result

def demucs_cpu(path):
    from analise_musica import _separar
    return _separar(str(path),dispositivo="cpu")
