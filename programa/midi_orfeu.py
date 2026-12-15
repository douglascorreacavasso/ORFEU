# -*- coding: utf-8 -*-
"""
midi_orfeu.py - exportar MIDI de uma faixa (01/12/2026; lacuna "exportar MIDI" da doc técnica, seção 11).

Feito por conta, sem modelo de fora:
  - faixa com melodia (voz, baixo, guitarra, piano, outros): o tom de cada instante pelo pYIN (algoritmo de
    processamento de sinal do librosa, não é rede neural), cortado em notas onde o tom muda ou a voz para;
  - faixa de bateria: cada batida (início de som) vira bumbo, caixa ou chimbal pelo "brilho" do som
    (centroide do espectro): grave = bumbo (36), médio = caixa (38), agudo = chimbal (42), no canal 10;
  - o arquivo .mid é escrito à mão (formato padrão SMF tipo 0), com o BPM medido da faixa.
Exportação padrão usa pYIN monofônico; modo experimental de acordes usa picos espectrais com supressão heurística de harmônicos.
"""
import math
import struct

import numpy as np

PPQ = 480


def _vlq(n):
    b = [n & 0x7F]
    n >>= 7
    while n:
        b.insert(0, (n & 0x7F) | 0x80)
        n >>= 7
    return bytes(b)


def escrever_midi(caminho, notas, bpm, nome="ORFEU"):
    """notas: [(ini_s, fim_s, nota_midi, velocidade, canal)]"""
    tick = lambda s: int(round(s * bpm / 60.0 * PPQ))
    ev = []
    for ini, fim, nota, vel, canal in notas:
        a, b = tick(ini), max(tick(ini) + 1, tick(fim))
        ev.append((a, 1, bytes([0x90 | canal, int(nota), int(vel)])))
        ev.append((b, 0, bytes([0x80 | canal, int(nota), 0])))
    ev.sort(key=lambda x: (x[0], x[1]))
    us = int(round(60e6 / bpm))
    nome_b = nome.encode("utf-8")[:60]
    trilha = bytearray(b"\x00\xff\x03" + bytes([len(nome_b)]) + nome_b)
    trilha += b"\x00\xff\x51\x03" + us.to_bytes(3, "big") + b"\x00\xff\x58\x04\x04\x02\x18\x08"
    ult = 0
    for t, _, msg in ev:
        trilha += _vlq(t - ult) + msg
        ult = t
    trilha += b"\x00\xff\x2f\x00"
    with open(caminho, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, PPQ) + b"MTrk" + struct.pack(">I", len(trilha)) + bytes(trilha))


def notas_melodia(y, sr, fmin=50.0, fmax=1000.0):
    import librosa
    hop = 256
    f0, voz, prob = librosa.pyin(y, fmin=fmin, fmax=fmax, sr=sr, frame_length=2048, hop_length=hop)
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0]
    n = min(len(f0), len(rms))
    midi = np.where(voz[:n] & np.isfinite(f0[:n]), librosa.hz_to_midi(np.nan_to_num(f0[:n], nan=1.0)), np.nan)
    t = librosa.frames_to_time(np.arange(n), sr=sr, hop_length=hop)
    notas, ini, buf = [], None, []

    def fecha(fim_i):
        if ini is not None and buf:
            dur = t[fim_i] - t[ini]
            if dur >= 0.08:
                nota = int(round(np.median(buf)))
                forca = float(np.median(rms[ini:fim_i + 1]))
                notas.append([float(t[ini]), float(t[fim_i]), nota, forca])

    for i in range(n):
        m = midi[i]
        if np.isnan(m):
            fecha(i)
            ini, buf = None, []
            continue
        if ini is None:
            ini, buf = i, [m]
        elif abs(m - np.median(buf[-6:])) >= 0.8:      # mudou de nota
            fecha(i)
            ini, buf = i, [m]
        else:
            buf.append(m)
    fecha(n - 1)
    if notas:
        mx = max(x[3] for x in notas) or 1.0
        notas = [(a, b, c, int(np.clip(30 + 97 * (f / mx) ** 0.6, 1, 127)), 0) for a, b, c, f in notas]
    return notas


def notas_polifonicas(y,sr,max_vozes=6):
    """Estimativa espectral local, para acordes em instrumentos isolados.
    Não separa fontes nem resolve todos os harmônicos de instrumentos reais."""
    y=np.asarray(y,dtype=np.float32).reshape(-1)
    if not len(y) or not np.isfinite(y).all() or sr<8000:return []
    size=4096;hop=256;nfft=16384;win=np.hanning(size)
    padded=np.pad(y,(size//2,size//2))
    rms_floor=max(1e-5,float(np.sqrt(np.mean(y*y)))*.025)
    frames=[];limit=min(6,max(1,int(max_vozes)))
    for i in range(0,len(y),hop):
        frame=padded[i:i+size];current={}
        if np.sqrt(np.mean(frame*frame))>=rms_floor:
            mag=np.abs(np.fft.rfft(frame*win,n=nfft))
            peaks=np.flatnonzero((mag[1:-1]>mag[:-2])&(mag[1:-1]>=mag[2:]))+1
            peaks=peaks[(peaks*sr/nfft>=55)&(peaks*sr/nfft<=2200)]
            if len(peaks):
                cutoff=max(float(mag[peaks].max())*.13,1e-6)
                candidates=[]
                for k in peaks:
                    amp=float(mag[k])
                    if amp<cutoff:continue
                    a,b,c=np.log(np.maximum(mag[k-1:k+2],1e-12))
                    den=a-2*b+c
                    offset=float(np.clip(.5*(a-c)/den,-.5,.5)) if abs(den)>1e-12 else 0.
                    f=(k+offset)*sr/nfft
                    note=int(round(69+12*np.log2(f/440)))
                    if 33<=note<=96:candidates.append((f,note,amp))
                # Suppress weak integer harmonics only if a fundamental exists.
                # Strong octaves remain candidates: ambiguity is inherent in spectra.
                fundamentals=[]
                for f,n,a in sorted(candidates):
                    if any(2<=round(f/f0)<=5 and abs(f/f0-round(f/f0))<.035 and a<.68*a0 for f0,_,a0 in fundamentals):continue
                    fundamentals.append((f,n,a))
                for _,n,a in sorted(fundamentals,key=lambda x:-x[2])[:limit]:
                    current[n]=max(a,current.get(n,0.))
        frames.append(current)
    notes=[];dt=hop/sr;duration=len(y)/sr
    for pitch in sorted({n for f in frames for n in f}):
        amplitudes=np.array([f.get(pitch,0.) for f in frames])
        active=amplitudes>0
        # Bridge single-frame dropouts but not distinct phrases.
        if len(active)>2:active[1:-1]|=active[:-2]&active[2:]
        starts=np.flatnonzero(active&~np.r_[False,active[:-1]])
        ends=np.flatnonzero(active&~np.r_[active[1:],False])+1
        for a,b in zip(starts,ends):
            start=max(0.,(a-.5)*dt);end=min(duration,(b-.5)*dt)
            if end-start<.085:continue
            positive=amplitudes[a:b][amplitudes[a:b]>0]
            if len(positive):notes.append((start,end,pitch,float(np.median(positive))))
    peak=max((n[3] for n in notes),default=1.)
    return sorted([(a,b,n,int(np.clip(35+92*(v/peak)**.6,1,127)),0) for a,b,n,v in notes],key=lambda x:(x[0],x[2]))


def extrair_pulsos(y,sr):
    """Ataques de energia/espectro; não infere compassos nem uma grade fixa."""
    y=np.asarray(y,dtype=np.float32).reshape(-1)
    if not len(y) or not np.isfinite(y).all():return []
    hop=max(1,round(sr*.01));size=max(16,round(sr*.03));win=np.hanning(size)
    padded=np.pad(y,(size//2,size))
    rms=[];flux=[];prior=np.zeros(size//2+1)
    for a in range(0,len(y),hop):
        frame=padded[a:a+size];energy=float(np.sqrt(np.mean(frame*frame)))
        spec=np.abs(np.fft.rfft(frame*win))
        rms.append(energy);flux.append(float(np.maximum(spec-prior,0).sum()));prior=spec
    rms=np.asarray(rms);flux=np.asarray(flux);peak=float(rms.max())
    if peak<1e-5:return []
    floor=max(1e-5,peak*.045)
    rise=np.maximum(0,np.diff(rms,prepend=0))
    score=rise/max(float(rise.max()),1e-9)+.4*flux/max(float(flux.max()),1e-9)
    pulses=[];last=-1000
    for i in range(len(score)):
        if rms[i]<floor:continue
        active_before=i>0 and rms[i-1]>=floor
        local=score[max(0,i-2):min(len(score),i+3)]
        attack=(not active_before) or (score[i]>=.13 and score[i]>=local.max()-1e-9)
        if attack and i-last>=8:
            # The centered window sees an onset slightly early; keep error bounded.
            seconds=max(0.,i*hop/sr)
            energy=float(rms[i:min(len(rms),i+5)].max())
            pulses.append((seconds,int(np.clip(35+92*(energy/peak)**.5,1,127))))
            last=i
    return pulses


def estimar_andamento(pulsos):
    """Estimate periodic attack spacing, not musical meter or guaranteed beat."""
    times=sorted({round(float(x[0]),3) for x in pulsos})
    gaps=np.diff(times)
    gaps=gaps[(gaps>=.09)&(gaps<=2)]
    if len(gaps)<3:return {"bpm":None,"regularidade":0.,"alternativas":[]}
    # Median of nearest intervals, followed by octave folding. Subdivisions
    # and half-time are inherently ambiguous; expose alternatives explicitly.
    step=float(np.median(gaps))
    base=60/step
    while base<60:base*=2
    while base>180:base/=2
    error=np.abs(gaps/step-np.maximum(1,np.round(gaps/step)))
    regularity=float(np.mean(error<=.12))
    if regularity<.65:return {"bpm":None,"regularidade":round(regularity,3),"alternativas":[]}
    return {"bpm":round(base,1),"regularidade":round(regularity,3),
            "alternativas":[round(x,1) for x in (base/2,base*2) if 30<=x<=300]}


def alinhar_pulsos(pulsos,duration,bpm,divisao=4,swing=50,forca=100):
    """Move toward the nearest swung subdivision; never discard events."""
    if not math.isfinite(bpm) or not 30<=bpm<=300 or divisao not in (1,2,4,8):raise ValueError("Grade inválida.")
    if not math.isfinite(swing) or not 50<=swing<=75 or not math.isfinite(forca) or not 0<=forca<=100:raise ValueError("Swing ou força inválidos.")
    step=60/bpm/divisao;pair=2*step
    def position(i):
        return (i//2)*pair+(pair*swing/100 if i%2 else 0.)
    result=[]
    for x in pulsos:
        a=x[0];center=round(a/step)
        candidates=[position(i) for i in range(max(0,center-3),center+4) if position(i)<duration]
        nearest=min(candidates,key=lambda b:abs(b-a)) if candidates else a
        result.append([a+(nearest-a)*forca/100,*x[1:]])
    return result


PERCUSSAO_MIDI={"click":37,"bumbo":36,"caixa":38,"chimbal":42}


def classificar_pulsos(y,sr,pulsos):
    """Heurística espectral por ataque; não separa bateria polifônica."""
    y=np.asarray(y,dtype=np.float32).reshape(-1);result=[]
    for event in pulsos:
        at,vel=event[:2]
        lo=max(0,round((at-.005)*sr));hi=min(len(y),round((at+.085)*sr))
        frame=y[lo:hi]
        kind="click"
        if len(frame)>=32 and np.isfinite(frame).all():
            spectrum=np.abs(np.fft.rfft(frame*np.hanning(len(frame)),n=max(2048,2**math.ceil(math.log2(len(frame))))))**2
            freq=np.fft.rfftfreq((len(spectrum)-1)*2,1/sr)
            total=float(spectrum[freq>=25].sum())
            if total>1e-10:
                low=float(spectrum[(freq>=25)&(freq<180)].sum())/total
                high=float(spectrum[freq>=4000].sum())/total
                mid=float(spectrum[(freq>=180)&(freq<4000)].sum())/total
                if low>=.60:kind="bumbo"
                elif high>=.45 and low<.20:kind="chimbal"
                elif mid>=.55 and low<.35:kind="caixa"
        result.append([at,vel,kind])
    return result


def sintetizar_pulsos(pulsos,duration,sr=44100,timbre="click"):
    """Deterministic synthetic percussion, no original samples."""
    if timbre not in PERCUSSAO_MIDI:raise ValueError("Timbre percussivo inválido.")
    out=np.zeros((round(duration*sr),2),np.float32)
    default=timbre;samples={}
    for timbre in PERCUSSAO_MIDI:
        lengths={"click":.045,"bumbo":.18,"caixa":.14,"chimbal":.07}
        size=max(1,round(lengths[timbre]*sr));t=np.arange(size)/sr
        noise=np.random.default_rng(2026).uniform(-1,1,size)
        attack=np.minimum(t/.002,1.)
        if timbre=="bumbo":
            phase=2*np.pi*(48*t+70*.023*(1-np.exp(-t/.023)))
            sample=np.sin(phase)*np.exp(-t/.055)
        elif timbre=="caixa":
            sample=(.82*noise+.18*np.sin(2*np.pi*185*t))*np.exp(-t/.034)
        elif timbre=="chimbal":
            bright=np.diff(noise,prepend=noise[0])*.5
            sample=bright*np.exp(-t/.014)
        else:
            sample=(.68*noise+.32*np.sin(2*np.pi*1350*t))*np.exp(-t/.008)
        sample=sample*attack*.28
        samples[timbre]=sample
    # A 2-field legacy event uses the default instrument. An explicit 3-field
    # event overrides it. Independent instruments may strike simultaneously.
    for event in pulsos:
        at,vel=event[:2];kind=event[2] if len(event)==3 else default
        if kind not in samples:raise ValueError("Timbre de batida inválido.")
        sample=samples[kind];lo=max(0,round(at*sr));hi=min(len(out),lo+len(sample))
        if hi>lo:out[lo:hi]+=(sample[:hi-lo]*(vel/127)).astype(np.float32)[:,None]
    return out


def notas_bateria(y, sr):
    import librosa
    hop = 256
    # 01/12: uma batida bem no comeco (tempo 0) nao era achada; com 0,1 s de silencio na frente ela aparece
    pad = int(0.1 * sr)
    on = librosa.onset.onset_detect(y=np.concatenate([np.zeros(pad, dtype=y.dtype), y]), sr=sr, hop_length=hop,
                                    units="samples", backtrack=False, wait=int(0.09 * sr / hop))   # 90 ms entre batidas: a cauda do bumbo nao vira outra batida
    on = [max(0, a - pad) for a in on]
    notas = []
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=1024)
    for a in on:
        fr = min(S.shape[1] - 1, a // hop + 1)
        col = S[:, fr]
        if col.sum() <= 0:
            continue
        cent = float((col * freqs).sum() / col.sum())
        nota = 36 if cent < 900 else (38 if cent < 3500 else 42)
        vel = int(np.clip(40 + 87 * float(np.sqrt(np.mean(y[a:a + 2048] ** 2))) * 6, 1, 127))
        ini = a / sr
        notas.append((ini, ini + 0.1, nota, vel, 9))
    return notas


def exportar(cam_audio, destino, tipo="melodia", nome="ORFEU"):
    import librosa
    y, sr = librosa.load(cam_audio, sr=22050, mono=True)
    try:
        bpm = float(np.atleast_1d(librosa.beat.beat_track(y=y, sr=sr)[0])[0])
    except Exception:
        bpm = 120.0
    if not (40 <= bpm <= 240):
        bpm = 120.0
    if tipo == "bateria":
        notas = notas_bateria(y, sr)
    else:
        fmin = 35.0 if tipo == "baixo" else 65.0
        fmax = 400.0 if tipo == "baixo" else 1000.0
        notas = notas_melodia(y, sr, fmin, fmax)
    escrever_midi(destino, notas, round(bpm, 2), nome)
    return {"notas": len(notas), "bpm": round(bpm, 1), "segundos": round(len(y) / sr, 1)}
