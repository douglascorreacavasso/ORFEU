"""Sequenciador de bateria e sampler de disparo único, loops PCM determinísticos."""
import io
import math
import os
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path

import mido
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt
from arranjo import fonte, source_path, stamp

SR=48000
NAMES=("Bumbo","Caixa","Chimbal fechado","Chimbal aberto","Tom","Palmas")
NOTES=(36,38,42,46,45,39)
LOCK=threading.Lock()

def number(v,lo,hi,integer=False):
    if type(v) not in ((int,) if integer else (int,float)) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError("Valor rítmico fora dos limites.")
    return v

def validar(out,p,*,verificar_fontes=True):
    if not isinstance(p,dict):raise ValueError("Projeto de loop inválido.")
    bpm=number(p.get("bpm",120),40,240)
    bars=number(p.get("compassos",1),1,8,True)
    swing=number(p.get("swing",0),0,.45)
    seed=number(p.get("seed",0),0,2147483647,True)
    pads=p.get("pads")
    if not isinstance(pads,list) or len(pads)!=6:raise ValueError("São necessários seis pads.")
    result=[]
    for pad in pads:
        if not isinstance(pad,dict):raise ValueError("Pad inválido.")
        steps=pad.get("passos")
        if not isinstance(steps,list) or len(steps)!=16:raise ValueError("Cada pad exige 16 passos.")
        vel=[number(v,0,127,True) for v in steps]
        source=pad.get("sample")
        sample=None
        if source is not None:
            if not isinstance(source,dict):raise ValueError("Sample inválido.")
            url=source.get("url");source_path(out,url)
            identidade=source.get("identidade")
            if not isinstance(identidade,str) or len(identidade)>80 or not all(x.isascii() and x.isdecimal() for x in identidade.split(":")) or identidade.count(":")!=1:
                raise ValueError("Identidade de sample inválida.")
            info=fonte(out,url) if verificar_fontes else None
            if info is not None and identidade!=info["identidade"]:raise ValueError("Sample alterado. Reimporte.")
            start=number(source.get("inicio_ms"),0,1800000,True)
            dur=number(source.get("duracao_ms"),20,3000,True)
            if info is not None and start+dur>info["duracao_ms"]:raise ValueError("Recorte excede sample.")
            sample={"url":url,"identidade":identidade,"inicio_ms":start,"duracao_ms":dur}
        mute=pad.get("mudo",False)
        if type(mute) is not bool:raise ValueError("Mute inválido.")
        result.append({"passos":vel,"sample":sample,"ganho_db":number(pad.get("ganho_db",0),-60,6),
                       "balanco":number(pad.get("balanco",0),-1,1),"mudo":mute})
    return {"bpm":bpm,"compassos":bars,"swing":swing,"seed":seed,"pads":result}

def drum(index,rng):
    length=(.42,.25,.09,.38,.32,.22)[index]
    t=np.arange(round(length*SR),dtype=np.float64)/SR
    noise=rng.standard_normal(len(t))
    if index==0:
        phase=2*np.pi*(48*t+4*(1-np.exp(-t*32)))
        y=np.sin(phase)*np.exp(-t*11)+.12*noise*np.exp(-t*160)
    elif index==1:
        high=sosfilt(butter(2,1300,btype="highpass",fs=SR,output="sos"),noise)
        y=.65*high*np.exp(-t*18)+.35*np.sin(2*np.pi*185*t)*np.exp(-t*24)
    elif index in (2,3):
        high=sosfilt(butter(2,6500,btype="highpass",fs=SR,output="sos"),noise)
        y=high*np.exp(-t*(55 if index==2 else 12))
    elif index==4:
        phase=2*np.pi*(98*t+2.5*(1-np.exp(-t*22)))
        y=np.sin(phase)*np.exp(-t*14)+.08*noise*np.exp(-t*80)
    else:
        high=sosfilt(butter(2,[800,6500],btype="bandpass",fs=SR,output="sos"),noise)
        env=sum(np.where(t>=a,np.exp(-np.maximum(0,t-a)*70),0) for a in (0,.012,.024))
        y=high*env
    y=y.astype(np.float32)
    y*=.65/max(float(np.max(np.abs(y))),1e-9)
    return np.column_stack((y,y))

def read_sample(ff,out,s,tmp):
    path=source_path(out,s["url"]);a=s["inicio_ms"]*48;n=s["duracao_ms"]*48
    dst=tmp/"sample.wav"
    r=subprocess.run([ff,"-nostdin","-v","error","-y","-i",str(path),"-map","0:a:0","-vn",
                      "-af",f"aresample={SR},atrim=start_sample={a}:end_sample={a+n}",
                      "-c:a","pcm_f32le",str(dst)],capture_output=True,timeout=120)
    if r.returncode:raise RuntimeError("Falha ao decodificar sample.")
    x,sr=sf.read(dst,dtype="float32",always_2d=True)
    if len(x)!=n or sr!=SR or x.shape[1] not in (1,2) or not np.isfinite(x).all():
        raise ValueError("Sample incompleto ou inválido.")
    if stamp(path)!=s["identidade"]:raise ValueError("Sample alterado durante leitura.")
    return np.repeat(x,2,axis=1) if x.shape[1]==1 else x

def frame(p,step):
    # Positions are computed from the absolute step, never by accumulating rounded intervals.
    return round((step+(p["swing"] if step%2 else 0))*SR*60/p["bpm"]/4)

def renderizar(ff,out,project):
    p=validar(out,project)
    length=frame(p,16*p["compassos"])
    mix=np.zeros((length,2),dtype=np.float32);hits=0
    rng=np.random.default_rng(p["seed"])
    # Circular folding preserves tails at the seam, including samples longer than one loop.
    with tempfile.TemporaryDirectory(dir=out,prefix=".loop-") as tmp:
        tmp=Path(tmp)
        for i,pad in enumerate(p["pads"]):
            x=read_sample(ff,out,pad["sample"],tmp) if pad["sample"] else drum(i,rng)
            if pad["mudo"]:continue
            k=min(144,len(x)//2)
            if k>1:
                w=np.linspace(0,1,k,dtype=np.float32)[:,None];x[:k]*=w;x[-k:]*=w[::-1]
            x*=10**(pad["ganho_db"]/20)
            x[:,0]*=min(1,1-pad["balanco"]);x[:,1]*=min(1,1+pad["balanco"])
            for step in range(p["compassos"]*16):
                v=pad["passos"][step%16]
                if not v:continue
                hits+=1;pos=frame(p,step)%length;off=0
                while off<len(x):
                    count=min(length-pos,len(x)-off)
                    mix[pos:pos+count]+=x[off:off+count]*(v/127)
                    off+=count;pos=0
    if not hits:raise ValueError("Ative ao menos um passo audível.")
    if not np.isfinite(mix).all():raise RuntimeError("Loop não finito.")
    peak=float(np.max(np.abs(mix)));gain=min(1.,.95/max(peak,1e-12));mix*=gain
    return mix,{"frames":length,"taxa_hz":SR,"bpm":p["bpm"],"compassos":p["compassos"],
                "hits":hits,"pico_antes":peak,"ganho_global":gain,"seed":p["seed"]}

def midi_bytes(out,project):
    p=validar(out,project);m=mido.MidiFile(type=0,ticks_per_beat=480)
    track=m.add_track("ORFEU Percussao")
    track.append(mido.MetaMessage("set_tempo",tempo=round(60e6/p["bpm"]),time=0))
    track.append(mido.MetaMessage("time_signature",numerator=4,denominator=4,time=0))
    events=[]
    for i,pad in enumerate(p["pads"]):
        if pad["mudo"]:continue
        for step in range(p["compassos"]*16):
            v=pad["passos"][step%16]
            if v:
                a=round((step+(p["swing"] if step%2 else 0))*120)
                events.extend([(a,1,NOTES[i],v),(a+48,0,NOTES[i],0)])
    if not events:raise ValueError("Ative ao menos um passo.")
    last=0
    for tick,on,note,vel in sorted(events,key=lambda e:(e[0],e[1])):
        track.append(mido.Message("note_on" if on else "note_off",channel=9,note=note,velocity=vel,time=tick-last));last=tick
    track.append(mido.MetaMessage("end_of_track",time=p["compassos"]*1920-last))
    buf=io.BytesIO();m.save(file=buf);return buf.getvalue()

def registrar(app,out_dir,ffmpeg,cadastrar):
    from flask import request,jsonify,send_file
    out=Path(out_dir).resolve()
    @app.get("/api/loops/catalogo")
    def loops_catalogo():return jsonify(pads=[{"nome":n,"nota":m} for n,m in zip(NAMES,NOTES)])
    @app.post("/api/loops/render")
    def loops_render():
        if not LOCK.acquire(blocking=False):return jsonify(erro="Render de loop em andamento."),409
        try:
            d=request.get_json(silent=True)
            if not isinstance(d,dict):raise ValueError("Pedido inválido.")
            x,meta=renderizar(ffmpeg(),out,d.get("projeto"))
            nome="loop_"+uuid.uuid4().hex+".wav"
            with tempfile.TemporaryDirectory(dir=out,prefix=".loop-export-") as tmp:
                path=Path(tmp)/"loop.wav";sf.write(path,x,SR,subtype="FLOAT")
                os.replace(path,out/nome)
            url="/gerados/"+nome
            if d.get("biblioteca") is True:cadastrar("Loop · "+str(meta["bpm"])+" BPM",url,tags=["musica","loop","percussao"],tipo="musica")
            return jsonify(url=url,**meta)
        except (ValueError,OSError,RuntimeError,TypeError,subprocess.TimeoutExpired) as e:return jsonify(erro=str(e)),422
        finally:LOCK.release()
    @app.post("/api/loops/midi")
    def loops_midi():
        try:return send_file(io.BytesIO(midi_bytes(out,request.get_json(silent=True))),mimetype="audio/midi",as_attachment=True,download_name="ORFEU-loop.mid")
        except (ValueError,OSError,TypeError) as e:return jsonify(erro=str(e)),422

