"""Editor MIDI local: SMF de tempo constante, notas por canal, síntese PCM básica."""
import io
import math
import os
import tempfile
import uuid
import threading
import struct
from pathlib import Path

import mido
import numpy as np
import soundfile as sf
import sintetizador as SYN

PPQ = 480
SR = 48000
MAX_NOTES = 2048
MAX_TICKS = 480*4*128
MAX_BYTES = 4*1024*1024
WAVES = ("seno", "triangulo", "serra")
SYNTH_LOCK = threading.Lock()
MAX_NOTE_SECONDS = 600


def integer(v, lo, hi):
    if type(v) is not int or not lo <= v <= hi:
        raise ValueError("Valor MIDI inteiro fora dos limites.")
    return v


def validar(p):
    if not isinstance(p, dict):
        raise ValueError("Projeto MIDI inválido.")
    tempo = integer(p.get("tempo", 500000), 200000, 2000000)
    compasso = p.get("compasso", [4, 4])
    if not isinstance(compasso, list) or len(compasso) != 2:
        raise ValueError("Compasso inválido.")
    num, den = integer(compasso[0], 1, 16), integer(compasso[1], 1, 16)
    if den not in (1, 2, 4, 8, 16):
        raise ValueError("Denominador inválido.")
    raw = p.get("notas", [])
    if not isinstance(raw, list) or len(raw) > MAX_NOTES:
        raise ValueError("Limite de 2048 notas.")
    notes = []
    for n in raw:
        if not isinstance(n, dict):
            raise ValueError("Nota inválida.")
        start = integer(n.get("inicio"), 0, MAX_TICKS-1)
        dur = integer(n.get("duracao"), 1, MAX_TICKS-start)
        notes.append(dict(inicio=start, duracao=dur, nota=integer(n.get("nota"), 0, 127),
                          velocidade=integer(n.get("velocidade", 100), 1, 127),
                          canal=integer(n.get("canal", 0), 0, 15)))
    notes.sort(key=lambda n:(n["inicio"], n["canal"], n["nota"], n["duracao"], n["velocidade"]))
    last = {}
    for n in notes:
        key = n["canal"], n["nota"]
        if n["inicio"] < last.get(key, 0):
            raise ValueError("Notas iguais no mesmo canal não podem se sobrepor.")
        last[key] = n["inicio"] + n["duracao"]
    if max(last.values(), default=0)*tempo/PPQ/1e6 > 300:
        raise ValueError("Duração MIDI máxima de cinco minutos.")
    return dict(tempo=tempo, compasso=[num,den], notas=notes)


def importar(data):
    if not data or len(data)>MAX_BYTES:
        raise ValueError("Arquivo MIDI vazio ou maior que 4 MiB.")
    try:
        f = mido.MidiFile(file=io.BytesIO(data), clip=False)
    except (OSError, EOFError, ValueError, TypeError, KeyError, IndexError, struct.error) as e:
        raise ValueError("Arquivo MIDI inválido.") from e
    if f.type not in (0,1) or not 1<=f.ticks_per_beat<=32767:
        raise ValueError("Somente SMF tipo 0/1 com resolução PPQ.")
    if len(f.tracks)>64:
        raise ValueError("Máximo de 64 trilhas de origem.")
    tempo, meter = 500000, [4,4]
    tempos, meters, events, ignored = [], [], [], set()
    for track in f.tracks:
        tick=0
        for msg in track:
            tick+=msg.time
            if msg.type=="set_tempo":
                tempos.append((tick,msg.tempo))
            elif msg.type=="time_signature":
                meters.append((tick,[msg.numerator,msg.denominator]))
            elif msg.type in ("note_on","note_off"):
                events.append((tick,msg))
            elif msg.type not in ("end_of_track","track_name","copyright","text"):
                ignored.add(msg.type)
            if len(events)>MAX_NOTES*2:
                raise ValueError("MIDI excede limite de eventos de nota.")
    for rows, default, label in ((tempos,tempo,"tempo"),(meters,meter,"compasso")):
        initial=[v for t,v in rows if t==0]
        val=initial[0] if initial else default
        if any(v!=val for t,v in rows):
            raise ValueError("Mudanças de "+label+" não são suportadas neste editor.")
        if label=="tempo":tempo=val
        else:meter=val
    pending,notes={},[]
    def convert(t):return (t*PPQ+f.ticks_per_beat//2)//f.ticks_per_beat
    for tick,msg in sorted(events,key=lambda x:(x[0],0 if x[1].type=="note_off" or x[1].velocity==0 else 1)):
        key=(msg.channel,msg.note)
        if msg.type=="note_on" and msg.velocity>0:
            if key in pending:raise ValueError("Sobreposição de notas iguais na origem.")
            pending[key]=(tick,msg.velocity)
        else:
            if key not in pending:raise ValueError("Note-off sem note-on correspondente.")
            start,vel=pending.pop(key)
            a,b=convert(start),convert(tick)
            notes.append(dict(inicio=a,duracao=max(1,b-a),nota=msg.note,canal=msg.channel,velocidade=vel))
    if pending:raise ValueError("Arquivo contém notas sem final.")
    return validar(dict(tempo=tempo,compasso=meter,notas=notes)),sorted(ignored)


def exportar(project):
    p=validar(project);f=mido.MidiFile(type=0,ticks_per_beat=PPQ)
    t=mido.MidiTrack();f.tracks.append(t)
    t.append(mido.MetaMessage("set_tempo",tempo=p["tempo"],time=0))
    t.append(mido.MetaMessage("time_signature",numerator=p["compasso"][0],denominator=p["compasso"][1],time=0))
    events=[]
    for n in p["notas"]:
        events.append((n["inicio"],1,n));events.append((n["inicio"]+n["duracao"],0,n))
    last=0
    for tick,on,n in sorted(events,key=lambda e:(e[0],e[1])):
        t.append(mido.Message("note_on" if on else "note_off",note=n["nota"],channel=n["canal"],
                              velocity=n["velocidade"] if on else 0,time=tick-last))
        last=tick
    t.append(mido.MetaMessage("end_of_track",time=0))
    b=io.BytesIO();f.save(file=b);return b.getvalue()


def sintetizar(project, onda="seno"):
    p=validar(project)
    if onda not in WAVES:raise ValueError("Oscilador inválido.")
    if not p["notas"]:raise ValueError("Adicione notas.")
    if any(n["canal"]==9 for n in p["notas"]):
        raise ValueError("Canal 10 é percussão MIDI; exporte o MIDI para instrumento de bateria. Síntese tonal não se aplica.")
    scale=p["tempo"]*SR/(PPQ*1e6)
    if sum(n["duracao"] for n in p["notas"])*scale/SR > MAX_NOTE_SECONDS:
        raise ValueError("Síntese excede 600 segundos somados de notas; divida o projeto ou exporte MIDI.")
    end=max(round((n["inicio"]+n["duracao"])*scale) for n in p["notas"])
    out=np.zeros(end,dtype=np.float32)
    for n in p["notas"]:
        a,b=round(n["inicio"]*scale),round((n["inicio"]+n["duracao"])*scale)
        if b<=a:continue
        freq=440*2**((n["nota"]-69)/12)
        phase=2*np.pi*freq*np.arange(b-a,dtype=np.float64)/SR
        y=np.sin(phase)
        if onda!="seno":
            limit=min(24,int((SR*.45)/freq))
            y=np.zeros_like(phase)
            for k in range(1,limit+1):
                if onda=="triangulo":
                    if k%2:y+=(-1)**((k-1)//2)*np.sin(k*phase)/(k*k)
                else:y+=(-1)**(k+1)*np.sin(k*phase)/k
            y*=8/np.pi**2 if onda=="triangulo" else 2/np.pi
        # Ataque e release curtos, dentro da duração da nota.
        fade=min(len(y)//2,round(.005*SR))
        if fade:
            ramp=np.linspace(0,1,fade);y[:fade]*=ramp;y[-fade:]*=ramp[::-1]
        out[a:b]+=np.asarray(y*(n["velocidade"]/127)*.15,dtype=np.float32)
    peak=float(np.max(np.abs(out)))
    # Ganho global explícito para evitar clipping em acordes densos.
    gain=min(1.,.95/max(peak,1e-12));out*=gain
    return out,dict(taxa_hz=SR,frames=len(out),pico_antes=peak,ganho_global=gain,onda=onda)


def registrar(app,out_dir,cadastrar):
    from flask import request,jsonify,send_file
    out=Path(out_dir).resolve()
    @app.get("/api/midi_studio/patches")
    def midi_patches():return jsonify(presets=SYN.PRESETS,default=SYN.DEFAULT)

    @app.post("/api/midi_studio/importar")
    def midi_import():
        try:
            f=request.files.get("arquivo")
            if not f:raise ValueError("Selecione .mid/.midi.")
            p,ignored=importar(f.stream.read(MAX_BYTES+1))
            return jsonify(projeto=p,eventos_nao_preservados=ignored)
        except (ValueError,OSError,OverflowError) as e:return jsonify(erro=str(e)),422

    @app.post("/api/midi_studio/exportar")
    def midi_export():
        try:
            data=exportar(request.get_json(silent=True))
            return send_file(io.BytesIO(data),mimetype="audio/midi",as_attachment=True,download_name="ORFEU.mid")
        except (ValueError,TypeError,OverflowError) as e:return jsonify(erro=str(e)),422

    @app.post("/api/midi_studio/sintetizar")
    def midi_synth():
        if not SYNTH_LOCK.acquire(blocking=False):
            return jsonify(erro="Já existe uma síntese em andamento."),409
        try:
            d=request.get_json(silent=True)
            if not isinstance(d,dict):raise ValueError("Pedido inválido.")
            if "patches" in d:
                y,meta=SYN.sintetizar(validar(d.get("projeto")),d["patches"])
            else:
                y,meta=sintetizar(d.get("projeto"),d.get("onda","seno"))
            nome="midi_"+uuid.uuid4().hex+".wav"
            with tempfile.TemporaryDirectory(dir=out,prefix=".midi-") as tmp:
                path=Path(tmp)/"render.wav";sf.write(path,y,SR,subtype="FLOAT")
                os.replace(path,out/nome)
            url="/gerados/"+nome
            if d.get("biblioteca") is True:cadastrar("MIDI · "+meta["onda"],url,tags=["musica","midi","sintese"],tipo="musica")
            return jsonify(url=url,**meta)
        except (ValueError,TypeError,RuntimeError,OSError) as e:return jsonify(erro=str(e)),422
        finally:SYNTH_LOCK.release()
