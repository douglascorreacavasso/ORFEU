"""Editor multifaixa: análise de áudio local e edições não destrutivas."""
import math
import os
from pathlib import Path
import subprocess
import threading
import uuid

def intervalo(d, duration):
    a,b=float(d.get("inicio")),float(d.get("fim"))
    if not all(math.isfinite(x) for x in (a,b,duration)) or not 0<=a<b<=duration+0.03:
        raise ValueError("Intervalo inválido ou fora da duração.")
    return a,min(b,duration)

def duracao(ff,path):
    # Decode to mono PCM: duration measured from the actual audio, not UI metadata.
    p=subprocess.run([ff,"-v","error","-i",str(path),"-vn","-ac","1","-ar","8000","-f","s16le","pipe:1"],capture_output=True,check=True,timeout=180)
    return len(p.stdout)/16000

def ganho(ff, src, dst, a,b,db, stems=(), selected=None):
    if not math.isfinite(db) or not -30<=db<=12:
        raise ValueError("Ganho deve estar entre -30 e +12 dB.")
    cmd=[ff,"-nostdin","-y","-v","error"]
    if selected:
        if selected not in stems or len(stems)<2 or len(stems)>6:
            raise ValueError("Pistas inválidas.")
        for s in stems:cmd+=["-i",str(s)]
        filters=[]
        for i,s in enumerate(stems):
            v=f"volume={db}dB:enable='between(t,{a},{b})'" if s==selected else "anull"
            filters.append(f"[{i}:a]{v}[s{i}]")
        filters.append("".join(f"[s{i}]" for i in range(len(stems)))+f"amix=inputs={len(stems)}:normalize=0:duration=longest[out]")
        cmd+=["-filter_complex",";".join(filters),"-map","[out]"]
    else:
        cmd+=["-i",str(src),"-af",f"volume={db}dB:enable='between(t,{a},{b})'"]
    subprocess.run(cmd+["-c:a","pcm_s16le",str(dst)],check=True,capture_output=True,timeout=300)

def colar_regiao(ff, src, candidate, dst, a, b, sr=44100):
    import numpy as np
    def pcm(path):
        p=subprocess.run([ff,"-nostdin","-v","error","-i",str(path),"-vn","-ar",str(sr),"-ac","2","-f","f32le","pipe:1"],capture_output=True,check=True,timeout=180)
        return np.frombuffer(p.stdout,dtype="<f4").reshape(-1,2)
    original=pcm(src)
    generated=pcm(candidate)
    lo=max(0,round(a*sr)); hi=min(len(original),round(b*sr)); n=hi-lo
    if n<=0:raise ValueError("Região de áudio vazia.")
    tolerance=int(.15*sr)
    # ACE-Step repaint normally returns a full song. A segment-only result is
    # accepted only when its duration matches the selection, never stretched silently.
    if abs(len(generated)-len(original))<=tolerance:
        region=generated[lo:min(hi,len(generated))]
    elif abs(len(generated)-n)<=tolerance:
        region=generated[:n]
    else:raise ValueError("A duração da versão IA é incompatível com a seleção.")
    if len(region)<n:
        region=np.concatenate([region,original[lo+len(region):hi]],axis=0)
    region=region.copy()
    fade=min(round(.03*sr),n//2)
    if fade:
        weight=np.linspace(0,1,fade,dtype=np.float32)[:,None]
        region[:fade]=original[lo:lo+fade]*(1-weight)+region[:fade]*weight
        region[-fade:]=original[hi-fade:hi]*weight+region[-fade:]*(1-weight)
    result=original.copy();result[lo:hi]=region
    subprocess.run([ff,"-nostdin","-y","-v","error","-f","f32le","-ar",str(sr),"-ac","2","-i","pipe:0","-c:a","pcm_f32le",str(dst)],input=result.astype("<f4").tobytes(),capture_output=True,check=True,timeout=180)


# Local effects use an allowlist, not arbitrary FFmpeg expressions.
def _effect_filter(op, value, seconds):
    bounds={"gain":(-30,12),"lowpass":(200,18000),"highpass":(30,3000),
            "eq_low":(-12,12),"eq_high":(-12,12),"compress":(-45,-5),
            "denoise":(3,24),"pan":(-1,1),"normalize":(-18,-1),"pitch":(-3,3)}
    if op in bounds:
        value=float(value);lo,hi=bounds[op]
        if not math.isfinite(value) or not lo<=value<=hi:raise ValueError("Parâmetro do efeito inválido.")
    filters={"gain":lambda:f"volume={value}dB","mute":lambda:"volume=0",
             "fade_in":lambda:f"afade=t=in:st=0:d={seconds}",
             "fade_out":lambda:f"afade=t=out:st=0:d={seconds}",
             "lowpass":lambda:f"lowpass=f={value}","highpass":lambda:f"highpass=f={value}",
             "eq_low":lambda:f"bass=g={value}:f=120","eq_high":lambda:f"treble=g={value}:f=4000",
             "compress":lambda:f"acompressor=threshold={10**(value/20)}:ratio=4:attack=10:release=150",
             "denoise":lambda:f"afftdn=nr={value}","deesser":lambda:"deesser=i=0.5:m=0.5:f=0.5",
             "reverse":lambda:"areverse","pitch":lambda:f"rubberband=tempo=1:pitch={2**(value/12):.9f}:formant=preserved:window=long:transients=smooth:detector=soft:channels=together",
             "pan":lambda:f"pan=stereo|c0={min(1,1-value)}*c0|c1={min(1,1+value)}*c1"}
    if op not in filters:raise ValueError("Efeito desconhecido.")
    return filters[op]()

def _pcm(ff,path,sr):
    import numpy as np
    buf=subprocess.run([ff,"-nostdin","-v","error","-i",str(path),"-vn","-ac","2","-ar",str(sr),"-f","f32le","pipe:1"],capture_output=True,check=True,timeout=180).stdout
    return np.frombuffer(buf,dtype="<f4").reshape(-1,2)

def _write_pcm(ff,dst,data,sr):
    subprocess.run([ff,"-nostdin","-y","-v","error","-f","f32le","-ar",str(sr),"-ac","2","-i","pipe:0","-c:a","pcm_f32le",str(dst)],input=data.astype("<f4").tobytes(),capture_output=True,check=True,timeout=180)

def _bounds(original,a,b,sr):
    lo=max(0,round(a*sr));hi=min(len(original),round(b*sr))
    if hi<=lo:raise ValueError("Seleção vazia.")
    return lo,hi

def _fade_delta(delta,sr):
    import numpy as np
    n=min(round(.012*sr),len(delta)//2)
    if n:
        ramp=np.linspace(0,1,n,dtype=np.float32)[:,None]
        delta[:n]*=ramp;delta[-n:]*=ramp[::-1]
    return delta

def efeito_regiao(ff,src,dst,a,b,op,value,stem=None,sr=44100):
    import numpy as np
    original=_pcm(ff,src,sr);lo,hi=_bounds(original,a,b,sr)
    target=_pcm(ff,stem,sr) if stem else original
    if len(target)<hi:raise ValueError("Pista não cobre a seleção.")
    region=target[lo:hi].copy()
    if op=="export":
        _write_pcm(ff,dst,region,sr);return
    if op=="normalize":
        value=float(value)
        if not math.isfinite(value) or not -18<=value<=-1:raise ValueError("Pico inválido.")
        peak=float(np.max(np.abs(region)));changed=region*(10**(value/20)/peak) if peak else region
    else:
        af=_effect_filter(op,value,len(region)/sr)
        proc=subprocess.run([ff,"-nostdin","-v","error","-f","f32le","-ar",str(sr),"-ac","2","-i","pipe:0","-af",af,"-f","f32le","pipe:1"],input=region.astype("<f4").tobytes(),capture_output=True,check=True,timeout=180)
        changed=np.frombuffer(proc.stdout,dtype="<f4").reshape(-1,2)
        # Some filters buffer or truncate frames; preserve duration exactly.
        if len(changed)<len(region):
            changed=np.concatenate((changed,region[len(changed):]),axis=0)
        changed=changed[:len(region)]
    result=original.copy()
    result[lo:hi]+=_fade_delta((changed-region).copy(),sr)
    if not np.isfinite(result).all():raise ValueError("Efeito produziu amostras inválidas.")
    _write_pcm(ff,dst,result,sr)

def retime_regiao(ff,src,dst,a,b,new_seconds,sr=44100):
    # Non-destructive edit of an explicitly selected interval of a local user audio.
    # No new melody or waveform is sourced, and all decoded frames outside the interval are preserved.
    import numpy as np
    original=_pcm(ff,src,sr);lo,hi=_bounds(original,a,b,sr)
    old=(hi-lo)/sr;new_seconds=float(new_seconds)
    if not math.isfinite(new_seconds) or not .2<=old<=60 or not .7<=new_seconds/old<=1.5:
        raise ValueError("Duração deve ficar entre 70% e 150% de um intervalo de 0,2 a 60 s.")
    region=original[lo:hi].copy();tempo=old/new_seconds
    if abs(tempo-1)<1e-8:changed=region
    else:
        af=f"rubberband=tempo={tempo:.9f}:pitch=1:formant=preserved:window=short:transients=mixed"
        proc=subprocess.run([ff,"-nostdin","-v","error","-f","f32le","-ar",str(sr),"-ac","2","-i","pipe:0","-af",af,"-f","f32le","pipe:1"],input=region.astype("<f4").tobytes(),capture_output=True,check=True,timeout=180)
        changed=np.frombuffer(proc.stdout,dtype="<f4").reshape(-1,2).copy()
    if not np.isfinite(changed).all() or abs(len(changed)/sr-new_seconds)>max(.035,new_seconds*.025):
        raise ValueError("O motor não alcançou a duração dentro da tolerância.")
    # Short fade only inside the chosen region, preserving all outside decoded samples.
    edge=min(round(.010*sr),len(region)//3,len(changed)//3)
    if edge:
        ramp=np.linspace(0,1,edge,dtype=np.float32)[:,None]
        changed[:edge]=region[:edge]*(1-ramp)+changed[:edge]*ramp
        changed[-edge:]=changed[-edge:]*(1-ramp)+region[-edge:]*ramp
    result=np.concatenate([original[:lo],changed,original[hi:]],axis=0)
    if not np.isfinite(result).all():raise ValueError("Amostras inválidas.")
    assert np.array_equal(result[:lo],original[:lo]) and np.array_equal(result[lo+len(changed):],original[hi:])
    _write_pcm(ff,dst,result,sr)
    return {"old_interval_s":old,"new_interval_s":len(changed)/sr,"final_duration_s":len(result)/sr,"preserved_prefix_frames":lo,"preserved_suffix_frames":len(original)-hi,"sample_rate":sr}

def substituir_pista(ff,src,stem,candidate,dst,a,b,sr=44100):
    # Preserve original mix and change only the estimated stem by its delta.
    import numpy as np
    original=_pcm(ff,src,sr);old=_pcm(ff,stem,sr);new=_pcm(ff,candidate,sr)
    lo,hi=_bounds(original,a,b,sr);n=hi-lo;tolerance=round(.15*sr)
    if len(old)<hi:raise ValueError("Pista original incompleta.")
    if abs(len(new)-len(original))<=tolerance:region=new[lo:hi]
    elif abs(len(new)-n)<=tolerance:region=new[:n]
    else:raise ValueError("Pista regenerada com duração incompatível.")
    if len(region)<n:region=np.concatenate((region,old[lo+len(region):hi]),axis=0)
    result=original.copy();result[lo:hi]+=_fade_delta((region-old[lo:hi]).copy(),sr)
    _write_pcm(ff,dst,result,sr)


def recortar(ff,path,a,b,sr=44100):
    import numpy as np
    raw=subprocess.run([ff,"-nostdin","-v","error","-ss",str(a),"-i",str(path),"-t",str(b-a),"-vn","-ac","2","-ar",str(sr),"-f","f32le","pipe:1"],capture_output=True,check=True,timeout=120).stdout
    x=np.frombuffer(raw,dtype="<f4").reshape(-1,2)
    n=round(b*sr)-round(a*sr)
    if len(x)<n-2:raise ValueError("Áudio não cobre o trecho.")
    if len(x)<n:x=np.pad(x,((0,n-len(x)),(0,0)))
    return x[:n].copy()

def cadeia_efeitos(ff,region,ops,sr=44100):
    import numpy as np
    if not isinstance(ops,list) or len(ops)>12:raise ValueError("Use até 12 efeitos por marcação.")
    changed=region.copy()
    for item in ops:
        op=item.get("op");value=item.get("valor",0)
        if op=="normalize":
            value=float(value)
            if not math.isfinite(value) or not -18<=value<=-1:raise ValueError("Pico inválido.")
            peak=float(np.max(np.abs(changed)))
            if peak:changed*=10**(value/20)/peak
        else:
            af=_effect_filter(op,value,len(changed)/sr)
            x=np.frombuffer(subprocess.run([ff,"-nostdin","-v","error","-f","f32le","-ar",str(sr),"-ac","2","-i","pipe:0","-af",af,"-f","f32le","pipe:1"],input=changed.astype("<f4").tobytes(),capture_output=True,check=True,timeout=120).stdout,dtype="<f4").reshape(-1,2)
            if len(x)<len(changed):x=np.concatenate((x,changed[len(x):]),axis=0)
            changed=x[:len(changed)].copy()
    if not np.isfinite(changed).all():raise ValueError("Amostras inválidas.")
    return changed

def montar_deltas(original,items):
    import numpy as np
    for i,a in enumerate(items):
        for b in items[i+1:]:
            if a["lo"]<b["hi"] and b["lo"]<a["hi"] and (a["alvo"]==b["alvo"] or "mix" in (a["alvo"],b["alvo"])):
                raise ValueError("Marcações sobrepostas na mesma pista ou no mix: una os ajustes em uma marcação.")
    out=original.copy()
    for item in items:
        lo,hi=item["lo"],item["hi"];delta=item["delta"]
        if not 0<=lo<hi<=len(out) or delta.shape!=out[lo:hi].shape:raise ValueError("Patch incompatível.")
        out[lo:hi]+=delta
    if not np.isfinite(out).all():raise ValueError("Mix inválido.")
    return out


def validar_notas(notas,duration):
    if not math.isfinite(duration) or not .1<=duration<=60:raise ValueError("Duração da guia inválida.")
    if not isinstance(notas,list) or not 1<=len(notas)<=2000:raise ValueError("Use de 1 a 2000 notas.")
    clean=[]
    for item in notas:
        if not isinstance(item,(list,tuple)) or len(item)!=5:raise ValueError("Nota inválida.")
        a,b,n,v,ch=item
        a,b=float(a),float(b)
        if not all(math.isfinite(x) for x in (a,b)) or not 0<=a<b<=duration+.0001 or b-a<.015:raise ValueError("Tempo de nota inválido.")
        if type(n)!=int or type(v)!=int or not 0<=n<=127 or not 1<=v<=127 or ch!=0:raise ValueError("Altura ou intensidade inválida.")
        clean.append([a,min(b,duration),n,v,0])
    clean.sort(key=lambda x:(x[0],x[2],x[1]))
    ends={}
    for a,b,n,v,ch in clean:
        if a<ends.get(n,0)-1e-7:raise ValueError("Notas de mesma altura sobrepostas: ajuste seus intervalos.")
        ends[n]=b
    return clean

def sintetizar_notas(notas,duration,sr=44100):
    import numpy as np
    out=np.zeros((round(duration*sr),2),dtype=np.float32)
    for a,b,n,vel,*_ in notas:
        lo=max(0,round(a*sr));hi=min(len(out),round(b*sr))
        if hi<=lo:continue
        t=np.arange(hi-lo)/sr;f=440*2**((int(n)-69)/12)
        env=np.minimum(1,t/.012)*np.minimum(1,(hi-lo-1-np.arange(hi-lo))/(.025*sr))
        tone=(np.sin(2*np.pi*f*t)+.18*np.sin(4*np.pi*f*t))*env*.20*(vel/127)
        out[lo:hi]+=tone[:,None]
    return out

def destino_referencia(ref,duration,source_seconds):
    mode=ref.get("destino")
    if mode=="toda":return 0.,duration
    if mode=="inicio":return 0.,min(duration,source_seconds)
    if mode=="final":return max(0.,duration-source_seconds),duration
    if mode=="intervalo":return intervalo({"inicio":ref.get("de"),"fim":ref.get("ate")},duration)
    raise ValueError("Destino inválido.")

def preparar_guia(guide,notes,source_duration,target_duration,encaixe="repetir",ganho_db=0,sr=44100):
    import numpy as np
    if not math.isfinite(target_duration) or not 0<target_duration<=600:raise ValueError("Duração de destino inválida.")
    if not math.isfinite(ganho_db) or not -30<=ganho_db<=6:raise ValueError("Ganho da guia inválido.")
    count=round(target_duration*sr)
    if encaixe=="repetir":
        if not len(guide):raise ValueError("Guia vazia.")
        result=np.tile(guide,(math.ceil(count/len(guide)),1))[:count].copy()
    elif encaixe=="uma":
        result=np.zeros((count,2),np.float32)
        n=min(len(guide),count);result[:n]=guide[:n]
        if n and n<count:
            fade=min(round(.012*sr),n)
            if fade:result[n-fade:n]*=np.linspace(1,0,fade,dtype=np.float32)[:,None]
    elif encaixe=="adaptar":
        if not notes:raise ValueError("Guia antiga sem notas editáveis: abra o Piano Roll e salve uma nova versão.")
        notes=validar_notas(notes,source_duration)
        ratio=target_duration/source_duration
        if not .125<=ratio<=8:raise ValueError("Adaptação deve ficar entre 1/8 e 8 vezes a duração original; use repetição para intervalos maiores.")
        # Re-synthesize with scaled note times rather than resampling PCM:
        # the MIDI pitches remain unchanged.
        result=sintetizar_notas([(a*ratio,b*ratio,n,v,ch) for a,b,n,v,ch in notes],target_duration,sr)
    else:raise ValueError("Encaixe inválido.")
    return result*10**(ganho_db/20)

def camada_guia(original,guide,a,b,sr=44100):
    import numpy as np
    lo,hi=_bounds(original,a,b,sr)
    if not len(guide):raise ValueError("Guia vazia.")
    phrase=np.tile(guide,(math.ceil((hi-lo)/len(guide)),1))[:hi-lo]
    out=original.copy();out[lo:hi]+=_fade_delta(phrase.copy(),sr)
    return out

def registrar(app, resolver, out, ffmpeg, separar, repaint, biblioteca, transcrever=None):
    from flask import request,jsonify
    lock=threading.Lock()
    cache={}
    whisper=[None]
    def fonte(d):
        p=resolver(d.get("url",""))
        if not p or not os.path.isfile(p):
            raise ValueError("Áudio não encontrado.")
        return p
    def pista_validada(src,url):
        if not url:return None,None
        st=os.stat(src);key=(src,st.st_size,st.st_mtime_ns)
        result=analise_salva(src)
        match=next((f for f in (result or {}).get("faixas",[]) if f["url"]==url),None)
        if not match:raise ValueError("Reanalise a música para selecionar uma pista válida.")
        path=resolver(url)
        if not path or not os.path.isfile(path):raise ValueError("Pista não encontrada.")
        return match["nome"],path

    import json
    import re
    patchdir=Path(out)/"editor_patches"
    def fingerprint(src):
        s=os.stat(src)
        return [os.path.realpath(src),s.st_size,s.st_mtime_ns]


    import hashlib
    workspace=Path(out)/"editor_projetos"
    state_lock=threading.RLock()
    def keypath(src,suffix):
        key=hashlib.sha256(os.path.realpath(src).encode("utf-8")).hexdigest()
        return workspace/(key+suffix+".json")
    def atomic_json(path,data):
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_name(path.name+"."+uuid.uuid4().hex+".tmp")
        try:
            with tmp.open("w",encoding="utf-8") as f:
                json.dump(data,f,ensure_ascii=False,allow_nan=False)
                f.flush();os.fsync(f.fileno())
            os.replace(tmp,path)
        finally:tmp.unlink(missing_ok=True)
    def analise_salva(src):
        path=keypath(src,"_analise")
        try:
            record=json.loads(path.read_text(encoding="utf-8"))
            if record["fonte"]!=fingerprint(src):return None
            result=record["resultado"]
            if any(not resolver(f["url"]) or fingerprint(resolver(f["url"]))!=record["pistas"][f["url"]] for f in result["faixas"]):return None
            return result
        except (OSError,ValueError,KeyError,TypeError):return None
    def guardar_analise(src,result):
        atomic_json(keypath(src,"_analise"),{"fonte":fingerprint(src),"resultado":result,
                    "pistas":{f["url"]:fingerprint(resolver(f["url"])) for f in result["faixas"]}})
    def payload_hash(d,a,b,alvo):
        info={"inicio":round(a*44100),"fim":round(b*44100),"alvo":alvo,
              "faixa":str(d.get("faixa") or ""),"instrucao":str(d.get("instrucao") or "").strip(),
              "letra":str(d.get("letra") or "").strip(),"estilo":str(d.get("estilo") or ""),
              "efeitos":d.get("efeitos") or []}
        return hashlib.sha256(json.dumps(info,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    def read_patch(ident,src,require_audio=False,metadata_only=False):
        import numpy as np
        if not isinstance(ident,str) or not re.fullmatch(r"[0-9a-f]{32}",ident):raise ValueError("ID de prévia inválido.")
        path=patchdir/(ident+".npz")
        if not path.is_file():raise ValueError("Prévia não encontrada.")
        import zipfile
        try:
            with np.load(path,allow_pickle=False) as z:
                meta=json.loads(str(z["meta"]))
                if not metadata_only:meta["delta"]=z["delta"]
        except (OSError,ValueError,EOFError,KeyError,zipfile.BadZipFile) as e:raise ValueError("Arquivo de prévia inválido.") from e
        if meta["fonte"]!=fingerprint(src):raise ValueError("Prévia pertence a outra versão da música.")
        if require_audio and not all((patchdir/(ident+suffix)).is_file() for suffix in (".wav","_antes.wav")):raise ValueError("Áudio de prévia ausente.")
        if not metadata_only and (meta["delta"].shape!=(meta["hi"]-meta["lo"],2) or not np.isfinite(meta["delta"]).all()):raise ValueError("Prévia danificada.")
        return meta
    def valid_marks(src,marks):
        if not isinstance(marks,list) or len(marks)>100:raise ValueError("Máximo de 100 marcações.")
        clean=[];seen=set()
        for m in marks:
            ident=m["id"];d=m["payload"]
            if not isinstance(ident,int) or ident<1 or ident in seen:raise ValueError("Marcação inválida.")
            seen.add(ident)
            if resolver(d.get("url"))!=src:raise ValueError("Marcação pertence a outra música.")
            a,b=float(d["inicio"]),float(d["fim"])
            if not math.isfinite(a) or not math.isfinite(b) or not 0<=a<b or b-a>600:raise ValueError("Intervalo inválido.")
            alvo=d.get("alvo")
            if alvo not in ("mix","vocals","drums","bass","guitar","piano","other"):raise ValueError("Pista inválida.")
            ops=d.get("efeitos") or []
            if not isinstance(ops,list) or len(ops)>12:raise ValueError("Cadeia inválida.")
            for op in ops:
                if op.get("op")=="normalize":
                    val=float(op.get("valor"))
                    if not math.isfinite(val) or not -18<=val<=-1:raise ValueError("Pico inválido.")
                else:_effect_filter(op.get("op"),op.get("valor"),b-a)
            if len(str(d.get("instrucao","")))>3000 or len(str(d.get("letra","")))>10000:raise ValueError("Texto muito longo.")
            preview=m.get("preview")
            if preview:
                try:
                    pid=preview["id"];meta=read_patch(pid,src,True,metadata_only=True)
                    if meta["alvo"]!=alvo or meta["lo"]!=round(a*44100) or meta["hi"]!=round(b*44100) or meta.get("config")!=payload_hash(d,a,b,alvo):raise ValueError("Configuração alterada.")
                    preview={"id":pid,"url":"/gerados/editor_patches/"+pid+".wav","antes":"/gerados/editor_patches/"+pid+"_antes.wav","duracao":b-a,"aviso":str(preview.get("aviso",""))[:300]}
                except (ValueError,KeyError,TypeError,OSError):preview=None
            clean.append({"id":ident,"color":str(m.get("color",""))[:16],"payload":d,"preview":preview,"approved":bool(preview and m.get("approved"))})
        return clean

    @app.post("/api/editor_musical/projeto", endpoint="editor_musical_projeto")
    def projeto():
        d=request.get_json(silent=True) or {}
        try:
            src=fonte(d);path=keypath(src,"_projeto")
            with state_lock:
                if d.get("acao")=="salvar":
                    marks=valid_marks(src,d.get("marcacoes"))
                    atomic_json(path,{"fonte":fingerprint(src),"marcacoes":marks})
                    return jsonify(ok=True,marcacoes=marks)
                if not path.is_file():return jsonify(marcacoes=[])
                record=json.loads(path.read_text(encoding="utf-8"))
                if record["fonte"]!=fingerprint(src):return jsonify(marcacoes=[],aviso="Arquivo de origem mudou; projeto anterior não foi restaurado.")
                return jsonify(marcacoes=valid_marks(src,record["marcacoes"]))
        except (ValueError,TypeError,KeyError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500

    @app.post("/api/editor_musical/escutar_conjunto", endpoint="editor_musical_escutar_conjunto")
    def escutar_conjunto():
        d=request.get_json(silent=True) or {}
        try:
            src=fonte(d);ff=ffmpeg();sr=44100;a,b=intervalo(d,duracao(ff,src));ids=d.get("patches")
            if not .02<=b-a<=60 or not isinstance(ids,list) or not 1<=len(ids)<=100 or len(set(ids))!=len(ids):raise ValueError("Seleção ou prévias inválidas.")
            original=recortar(ff,src,a,b,sr);lo=round(a*sr);hi=round(b*sr);items=[]
            for ident in ids:
                m=read_patch(ident,src);start=max(lo,m["lo"]);end=min(hi,m["hi"])
                if start<end:items.append({"lo":start-lo,"hi":end-lo,"alvo":m["alvo"],"delta":m["delta"][start-m["lo"]:end-m["lo"]]})
            if not items:raise ValueError("Nenhuma prévia aprovada neste intervalo.")
            result=montar_deltas(original,items)
            patchdir.mkdir(parents=True,exist_ok=True)
            name="conjunto_"+uuid.uuid4().hex+".wav";_write_pcm(ff,patchdir/name,result,sr)
            return jsonify(url="/gerados/editor_patches/"+name,duracao=b-a,aplicados=len(items))
        except (ValueError,TypeError,KeyError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500

    @app.post("/api/editor_musical/preescuta", endpoint="editor_musical_preescuta")
    def preescuta():
        d=request.get_json(silent=True) or {};sr=44100;temporary=[]
        try:
            import numpy as np
            src=fonte(d);ff=ffmpeg();length=duracao(ff,src);a,b=intervalo(d,length)
            if not .02<=b-a<=60:raise ValueError("Pré-escuta de 0,02 até 60 segundos.")
            target,stem=pista_validada(src,d.get("faixa"));alvo=target or "mix"
            if d.get("alvo",alvo)!=alvo:raise ValueError("Pista inválida; reanalise.")
            source_id=fingerprint(src);original=recortar(ff,src,a,b,sr)
            region=recortar(ff,stem or src,a,b,sr);changed=region.copy()
            instr=str(d.get("instrucao") or "").strip();letra=str(d.get("letra") or "").strip();ops=d.get("efeitos") or []
            if not instr and not letra and not ops:raise ValueError("Adicione instrução, letra ou efeito.")
            if len(instr)>3000 or len(letra)>10000:raise ValueError("Texto muito longo.")
            if instr or letra:
                # Local crop with up to 4s context on either side. Never send full
                # track as source unless it fits this short context window.
                start=max(0,a-4);end=min(length,b+4)
                crop="preview_src_"+uuid.uuid4().hex+".wav";cp=Path(out)/crop;temporary.append(cp)
                _write_pcm(ff,cp,recortar(ff,src,start,end,sr),sr)
                response=app.make_response(repaint({"url":"/gerados/"+crop,"inicio":a-start,"fim":b-start,"estilo":str(d.get("estilo") or "")+", preserve melody and tempo; change "+alvo+": "+instr,"letra":letra,"versoes":1,"preescuta":True}))
                if response.status_code>=400:return response
                result=response.get_json() or {};u=result.get("url") or next(iter(result.get("urls") or []),None)
                if not u:raise ValueError("Motor não retornou pré-escuta.")
                candidate=resolver(u)
                if stem:
                    separated=separar(u)
                    track=next((f for f in separated.get("faixas",[]) if f["nome"]==target),None)
                    if not track:raise ValueError("Não foi possível separar a pista gerada.")
                    candidate=resolver(track["url"])
                if not candidate:raise ValueError("Pré-escuta ausente.")
                clen=duracao(ff,candidate)
                if abs(clen-(end-start))<=.15:
                    changed=recortar(ff,candidate,a-start,b-start,sr)
                elif abs(clen-(b-a))<=.15:
                    changed=recortar(ff,candidate,0,b-a,sr)
                else:raise ValueError("Motor retornou duração incompatível; ajuste não aplicado.")
            changed=cadeia_efeitos(ff,changed,ops,sr)
            delta=_fade_delta((changed-region).copy(),sr)
            if not np.isfinite(delta).all():raise ValueError("Patch inválido.")
            if fingerprint(src)!=source_id:raise ValueError("Fonte alterada durante a pré-escuta.")
            patchdir.mkdir(parents=True,exist_ok=True)
            ident=uuid.uuid4().hex
            meta={"fonte":source_id,"alvo":alvo,"lo":round(a*sr),"hi":round(b*sr),"config":payload_hash(d,a,b,alvo)}
            np.savez_compressed(patchdir/(ident+".npz"),delta=delta,meta=json.dumps(meta))
            _write_pcm(ff,patchdir/(ident+".wav"),original+delta,sr)
            _write_pcm(ff,patchdir/(ident+"_antes.wav"),original,sr)
            return jsonify(id=ident,url="/gerados/editor_patches/"+ident+".wav",antes="/gerados/editor_patches/"+ident+"_antes.wav",duracao=b-a,aviso="Separação de instrumentos é aproximada." if stem else "")
        except (ValueError,TypeError,KeyError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500
        finally:
            for f in temporary:f.unlink(missing_ok=True)

    @app.post("/api/editor_musical/montar", endpoint="editor_musical_montar")
    def montar():
        d=request.get_json(silent=True) or {};dst=None
        try:
            import numpy as np
            src=fonte(d);ff=ffmpeg();ids=d.get("patches")
            if not isinstance(ids,list) or not 1<=len(ids)<=100 or len(set(ids))!=len(ids):raise ValueError("Lista de prévias aprovadas inválida.")
            source_id=fingerprint(src);items=[]
            for ident in ids:items.append(read_patch(ident,src))
            result=montar_deltas(_pcm(ff,src,44100),items)
            if fingerprint(src)!=source_id:raise ValueError("Fonte alterada.")
            name="montagem_"+uuid.uuid4().hex+".wav";dst=Path(out)/name
            _write_pcm(ff,dst,result,44100);url="/gerados/"+name
            biblioteca("Montagem de "+str(len(ids))+" ajustes",url,tags=["musica","edicao","montagem"],tipo="musica")
            return jsonify(url=url,urls=[url],aplicados=len(ids),pico=float(np.max(np.abs(result))))
        except (ValueError,TypeError,KeyError) as e:
            if dst:dst.unlink(missing_ok=True)
            return jsonify(erro=str(e)),400
        except Exception as e:
            if dst:dst.unlink(missing_ok=True)
            return jsonify(erro=str(e)[:500]),500

    refdir=Path(out)/"editor_referencias"
    def validar_pulsos(pulses,duration,timbre="click"):
        from midi_orfeu import PERCUSSAO_MIDI
        if timbre not in PERCUSSAO_MIDI:raise ValueError("Timbre percussivo inválido.")
        if not isinstance(pulses,list) or not 1<=len(pulses)<=2000:raise ValueError("Use de 1 a 2000 batidas.")
        clean=[]
        for item in pulses:
            if not isinstance(item,(list,tuple)) or len(item) not in (2,3):raise ValueError("Batida inválida.")
            a,v=item[:2];a=float(a)
            if len(item)==3 and item[2] not in PERCUSSAO_MIDI:raise ValueError("Timbre de batida inválido.")
            if not math.isfinite(a) or not 0<=a<duration or type(v)!=int or not 1<=v<=127:raise ValueError("Posição ou intensidade inválida.")
            clean.append([a,v]+([item[2]] if len(item)==3 else []))
        clean.sort(key=lambda x:(x[0],x[2] if len(x)==3 else timbre))
        last={}
        for event in clean:
            at=event[0];kind=event[2] if len(event)==3 else timbre
            if at-last.get(kind,-1)<.045-1e-8:raise ValueError("Batidas do mesmo instrumento precisam de 45 ms de distância.")
            last[kind]=at
        return clean

    def guia_ritmica(ident,meta,eventos=None):
        from midi_orfeu import extrair_pulsos,sintetizar_pulsos,escrever_midi,PERCUSSAO_MIDI
        ff=ffmpeg()
        pulses=extrair_pulsos(_pcm(ff,refdir/meta["audio"],22050).mean(axis=1),22050) if eventos is None else eventos
        if not pulses:raise ValueError("Nenhum ataque rítmico detectado. Selecione outro trecho ou a bateria isolada.")
        duration=meta["duracao"]
        timbre=meta.get("timbre","click")
        pulses=validar_pulsos([event for event in pulses if event[0]<duration],duration,timbre)
        if not pulses:raise ValueError("Nenhum ataque dentro do recorte.")
        guide=ident+"_ritmo.wav";midi=ident+".mid"
        timbre=meta.get("timbre","click");bpm=float(meta.get("bpm",120))
        if not math.isfinite(bpm) or not 30<=bpm<=300:raise ValueError("BPM entre 30 e 300.")
        if timbre not in PERCUSSAO_MIDI:raise ValueError("Timbre percussivo inválido.")
        _write_pcm(ff,refdir/guide,sintetizar_pulsos(pulses,duration,44100,timbre),44100)
        escrever_midi(str(refdir/midi),[(e[0],min(duration,e[0]+.045),PERCUSSAO_MIDI[e[2] if len(e)==3 else timbre],e[1],9) for e in pulses],bpm,"ORFEU - ataques ritmicos")
        return {**meta,"guia":guide,"pulsos":len(pulses),"eventos_pulsos":pulses,"notas":0,"timbre":timbre,"bpm":bpm,"instrumentos_ritmo":sorted({e[2] if len(e)==3 else timbre for e in pulses})}
    def ref_meta(ident):
        if not isinstance(ident,str) or not re.fullmatch(r"[0-9a-f]{32}",ident):raise ValueError("ID de referência inválido.")
        meta=json.loads((refdir/(ident+".json")).read_text(encoding="utf-8"))
        if not (refdir/meta["audio"]).is_file():raise ValueError("Recorte não encontrado.")
        if meta["tipo"]=="ritmo" and not meta.get("guia"):
            # Migrate legacy rhythm references from their immutable crop, never the whole song.
            with state_lock:
                meta=json.loads((refdir/(ident+".json")).read_text(encoding="utf-8"))
                if not meta.get("guia"):
                    meta=guia_ritmica(ident,meta);atomic_json(refdir/(ident+".json"),meta)
        if meta["tipo"] in ("melodia","ritmo") and (not meta.get("guia") or not (refdir/meta["guia"]).is_file() or not (refdir/(ident+".mid")).is_file()):raise ValueError("Guia de referência ausente.")
        return meta
    def plan_item(ref):
        ident=ref.get("id");meta=ref_meta(ident)
        mode=ref.get("destino")
        if mode not in ("inicio","final","toda","intervalo"):raise ValueError("Destino inválido.")
        a,b=float(ref.get("de",0)),float(ref.get("ate",0))
        if not all(math.isfinite(x) and 0<=x<=600 for x in (a,b)) or (mode=="intervalo" and b<=a):raise ValueError("Intervalo de destino inválido.")
        encaixe=ref.get("encaixe","repetir");ganho_db=float(ref.get("ganho_db",0))
        if encaixe not in ("repetir","uma","adaptar") or not math.isfinite(ganho_db) or not -30<=ganho_db<=6:raise ValueError("Encaixe ou ganho inválido.")
        if meta["modo"]!="notas" and (encaixe!="repetir" or ganho_db!=0):raise ValueError("Encaixe e ganho se aplicam somente a notas fixas.")
        prefix="/gerados/editor_referencias/"
        return {"id":ident,"destino":mode,"de":a,"ate":b,"encaixe":encaixe,"ganho_db":ganho_db,"nome":str(ref.get("nome") or "Referência")[:200],
                "sourceUrl":meta.get("sourceUrl",ref.get("sourceUrl","")),"trackUrl":meta.get("trackUrl",ref.get("trackUrl","")),
                "url":prefix+meta["audio"],"guia":prefix+meta["guia"] if meta.get("guia") else None,
                "midi":prefix+ident+".mid" if meta.get("guia") else None,
                "metodo":meta.get("metodo","mono") if meta["tipo"]=="melodia" else None,"pulsos":meta.get("pulsos",0),"timbre":meta.get("timbre","click") if meta["tipo"]=="ritmo" else None,"instrumentos_ritmo":meta.get("instrumentos_ritmo",[]),"bpm":meta.get("bpm",120) if meta["tipo"]=="ritmo" else None,
                **{k:meta[k] for k in ("tipo","modo","duracao","pista","inicio","fim","notas")}}
    def validar_plano(refs,length=None):
        if not isinstance(refs,list) or len(refs)>12:raise ValueError("Máximo de 12 referências.")
        plans=[plan_item(ref) for ref in refs]
        if length is not None:
            length=float(length)
            if not math.isfinite(length) or not 0<length<=600:raise ValueError("Duração de destino inválida.")
            bounds=[destino_referencia(x,length,x["duracao"]) for x in plans]
            for tipo in ("melodia","ritmo"):
                whole=[x for x in plans if x["modo"]=="notas" and x["destino"]=="toda" and x["tipo"]==tipo]
                if len(whole)>1 and any(x["encaixe"]!="repetir" for x in whole):raise ValueError("Sequência de várias guias do mesmo tipo na música inteira exige encaixe Repetir.")
            for x,(a,b) in zip(plans,bounds):
                if x["encaixe"]=="adaptar" and not .125<=(b-a)/x["duracao"]<=8:raise ValueError("Adaptação fora do limite de 1/8 a 8 vezes a duração do recorte.")
            for i,x in enumerate(plans):
                a,b=bounds[i]
                for k,y in enumerate(plans[:i]):
                    c,e=bounds[k]
                    if a<e and c<b and x["modo"]==y["modo"]:
                        if x["modo"]=="notas" and (x["tipo"]!=y["tipo"] or x["destino"]==y["destino"]=="toda"):continue
                        raise ValueError(f"Referências R{k+1} e R{i+1} têm destinos sobrepostos. Ajuste o plano antes de gerar.")
        return plans

    @app.post("/api/editor_musical/plano_referencias", endpoint="editor_musical_plano_referencias")
    def plano_referencias():
        d=request.get_json(silent=True) or {};path=workspace/"referencias_ativas.json"
        try:
            action=d.get("acao")
            if action=="validar":
                plans=validar_plano(d.get("referencias"),d.get("duracao"))
                return jsonify(ok=True,total=len(plans))
            with state_lock:
                if action=="salvar":
                    plans=validar_plano(d.get("referencias"))
                    record={"referencias":plans,"contexto":bool(d.get("contexto",True))}
                    atomic_json(path,record);return jsonify(ok=True,**record)
                if action!="abrir":raise ValueError("Ação inválida.")
                if not path.is_file():return jsonify(referencias=[],contexto=True,avisos=[])
                record=json.loads(path.read_text(encoding="utf-8"))
                plans=[];warnings=[]
                for ref in record.get("referencias",[]):
                    try:plans.append(plan_item(ref))
                    except (ValueError,OSError,KeyError,TypeError) as e:warnings.append(str(e))
                return jsonify(referencias=plans,contexto=record.get("contexto",True),avisos=warnings)
        except (ValueError,TypeError,KeyError,FileNotFoundError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500
    @app.post("/api/editor_musical/referencia", endpoint="editor_musical_referencia")
    def referencia():
        d=request.get_json(silent=True) or {}
        try:
            import numpy as np
            src=fonte(d);ff=ffmpeg();a,b=intervalo(d,duracao(ff,src))
            if not .1<=b-a<=60:raise ValueError("Selecione 0,1 a 60 segundos por referência.")
            label,stem=pista_validada(src,d.get("faixa"))
            tipo=d.get("tipo");modo=d.get("modo","inspirar");metodo=d.get("metodo","mono")
            if metodo not in ("mono","poli"):raise ValueError("Método de extração inválido.")
            if tipo not in ("melodia","ritmo","instrumentos","clima") or modo not in ("inspirar","notas"):raise ValueError("Tipo inválido.")
            if modo=="notas" and tipo not in ("melodia","ritmo"):raise ValueError("Guia fixa só para melodia ou ritmo.")
            if tipo=="melodia" and label=="drums":raise ValueError("Bateria não é uma fonte melódica.")
            sr=44100;clip=recortar(ff,stem or src,a,b,sr);ident=uuid.uuid4().hex
            refdir.mkdir(parents=True,exist_ok=True)
            path=refdir/(ident+".wav");_write_pcm(ff,path,clip,sr)
            notes=[];guide=None;midi=None
            if tipo=="melodia":
                from midi_orfeu import notas_melodia,notas_polifonicas,escrever_midi
                # Local DSP only; no new downloaded model.
                mono=recortar(ff,stem or src,a,b,22050).mean(axis=1)
                notes=notas_polifonicas(mono,22050) if metodo=="poli" else notas_melodia(mono,22050,35. if label=="bass" else 65.,400. if label=="bass" else 1000.)
                notes=[list(n) for n in notes if n[0]<b-a and min(n[1],b-a)-n[0]>=.015]
                for n in notes:n[1]=min(n[1],b-a)
                if not notes:raise ValueError("Nenhuma nota estável detectada; tente uma faixa melódica isolada.")
                notes=validar_notas(notes,b-a)
                guide=ident+"_guia.wav";_write_pcm(ff,refdir/guide,sintetizar_notas(notes,b-a,sr),sr)
                midi=ident+".mid";escrever_midi(str(refdir/midi),notes,120,"Guia ORFEU")
            meta={"tipo":tipo,"modo":modo,"duracao":b-a,"pista":label or "mix","inicio":a,"fim":b,"notas":len(notes),"audio":path.name,"guia":guide}
            meta.update({"sourceUrl":d["url"],"trackUrl":d.get("faixa") or d["url"],"eventos_notas":notes,"metodo":metodo if tipo=="melodia" else None})
            if tipo=="ritmo":
                meta=guia_ritmica(ident,meta);guide=meta["guia"];midi=ident+".mid"
            atomic_json(refdir/(ident+".json"),meta)
            prefix="/gerados/editor_referencias/"
            return jsonify(id=ident,url=prefix+path.name,guia=prefix+guide if guide else None,midi=prefix+midi if midi else None,**{k:v for k,v in meta.items() if k not in ("audio","guia")})
        except (ValueError,TypeError,KeyError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500

    @app.post("/api/editor_musical/notas_referencia", endpoint="editor_musical_notas_referencia")
    def notas_referencia():
        d=request.get_json(silent=True) or {};created=[]
        try:
            ident=d.get("id");meta=ref_meta(ident)
            if meta["tipo"]!="melodia":raise ValueError("A referência não contém guia melódica.")
            action=d.get("acao","abrir")
            notes=meta.get("eventos_notas")
            if action=="abrir":
                # Older guides have MIDI/WAV but no editable note events. Re-extract
                # the immutable recorded crop, not the original full music.
                if not notes:
                    from midi_orfeu import notas_melodia
                    mono=_pcm(ffmpeg(),refdir/meta["audio"],22050).mean(axis=1)
                    notes=notas_melodia(mono,22050,35. if meta["pista"]=="bass" else 65.,400. if meta["pista"]=="bass" else 1000.)
                    notes=[list(n) for n in notes if n[0]<meta["duracao"] and min(n[1],meta["duracao"])-n[0]>=.015]
                    for n in notes:n[1]=min(n[1],meta["duracao"])
                return jsonify(notas=validar_notas(notes,meta["duracao"]),duracao=meta["duracao"],metodo=meta.get("metodo","mono"),legado=not bool(meta.get("eventos_notas")))
            notes=validar_notas(d.get("notas"),meta["duracao"])
            new=uuid.uuid4().hex;guide=new+"_guia.wav"
            path=refdir/guide;created.append(path)
            _write_pcm(ffmpeg(),path,sintetizar_notas(notes,meta["duracao"]),44100)
            prefix="/gerados/editor_referencias/"
            if action=="preescutar":
                return jsonify(url=prefix+guide,notas=len(notes))
            if action!="salvar":raise ValueError("Ação inválida.")
            from midi_orfeu import escrever_midi
            midi=refdir/(new+".mid");created.append(midi);escrever_midi(str(midi),notes,120,"Guia ORFEU editada")
            updated={**meta,"guia":guide,"notas":len(notes),"eventos_notas":notes,"origem_guia":ident}
            metadata=refdir/(new+".json");created.append(metadata);atomic_json(metadata,updated)
            return jsonify(plan_item({"id":new,"destino":d.get("destino","inicio"),"de":d.get("de",0),"ate":d.get("ate",0),"encaixe":d.get("encaixe","repetir"),"ganho_db":d.get("ganho_db",0),"nome":d.get("nome","Referência editada")}))
        except (ValueError,TypeError,KeyError,FileNotFoundError) as e:
            for path in created:path.unlink(missing_ok=True)
            return jsonify(erro=str(e)),400
        except Exception as e:
            for path in created:path.unlink(missing_ok=True)
            return jsonify(erro=str(e)[:500]),500

    @app.post("/api/editor_musical/pulsos_referencia", endpoint="editor_musical_pulsos_referencia")
    def pulsos_referencia():
        d=request.get_json(silent=True) or {};created=[]
        try:
            from midi_orfeu import sintetizar_pulsos,PERCUSSAO_MIDI,classificar_pulsos,extrair_pulsos,estimar_andamento,alinhar_pulsos
            ident=d.get("id");meta=ref_meta(ident)
            if meta["tipo"]!="ritmo":raise ValueError("Referência sem ritmo.")
            action=d.get("acao","abrir");duration=meta["duracao"]
            if action=="abrir":return jsonify(pulsos=validar_pulsos(meta["eventos_pulsos"],duration,meta.get("timbre","click")),duracao=duration,timbre=meta.get("timbre","click"),bpm=meta.get("bpm",120))
            if action=="classificar":
                ff=ffmpeg();mono=_pcm(ff,refdir/meta["audio"],22050).mean(axis=1)
                original=extrair_pulsos(mono,22050)
                classified=classificar_pulsos(mono,22050,[e for e in original if e[0]<duration])
                return jsonify(pulsos=validar_pulsos(classified,duration),duracao=duration,aviso="Classificação espectral aproximada; revise manualmente.")
            timbre=d.get("timbre",meta.get("timbre","click"))
            if timbre not in PERCUSSAO_MIDI:raise ValueError("Timbre percussivo inválido.")
            pulses=validar_pulsos(d.get("pulsos"),duration,timbre)
            if action=="andamento":return jsonify(estimar_andamento(pulses))
            bpm=float(d.get("bpm",meta.get("bpm",120)))
            if not math.isfinite(bpm) or not 30<=bpm<=300:raise ValueError("BPM entre 30 e 300.")
            if action=="alinhar":
                adjusted=alinhar_pulsos(pulses,duration,bpm,d.get("divisao",4),float(d.get("swing",50)),float(d.get("forca",100)))
                return jsonify(pulsos=validar_pulsos(adjusted,duration,timbre))
            new=uuid.uuid4().hex;prefix="/gerados/editor_referencias/"
            if action=="pistas":
                import zipfile
                ff=ffmpeg();tracks=[]
                archive=refdir/(new+"_kit.zip");created.append(archive)
                with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                    for kind in PERCUSSAO_MIDI:
                        events=[e for e in pulses if (e[2] if len(e)==3 else timbre)==kind]
                        if not events:continue
                        name=new+"_"+kind+".wav";path=refdir/name;created.append(path)
                        _write_pcm(ff,path,sintetizar_pulsos(events,duration,44100,timbre),44100)
                        z.write(path,kind+".wav");tracks.append({"instrumento":kind,"url":prefix+name,"batidas":len(events)})
                return jsonify(pistas=tracks,zip=prefix+archive.name,duracao=duration)
            if action=="preescutar":
                name=new+"_ritmo.wav";path=refdir/name;created.append(path)
                only=d.get("instrumento")
                if only is not None:
                    if only not in PERCUSSAO_MIDI:raise ValueError("Instrumento inválido.")
                    pulses=[e for e in pulses if (e[2] if len(e)==3 else timbre)==only]
                _write_pcm(ffmpeg(),path,sintetizar_pulsos(pulses,duration,44100,timbre),44100)
                return jsonify(url=prefix+name,pulsos=len(pulses),timbre=timbre,instrumento=only)
            if action!="salvar":raise ValueError("Ação inválida.")
            created.extend([refdir/(new+"_ritmo.wav"),refdir/(new+".mid"),refdir/(new+".json")])
            updated=guia_ritmica(new,{**meta,"origem_guia":ident,"timbre":timbre,"bpm":bpm},pulses)
            atomic_json(refdir/(new+".json"),updated)
            return jsonify(plan_item({**d,"id":new}))
        except (ValueError,TypeError,KeyError,FileNotFoundError) as e:
            for path in created:path.unlink(missing_ok=True)
            return jsonify(erro=str(e)),400
        except Exception as e:
            for path in created:path.unlink(missing_ok=True)
            return jsonify(erro=str(e)[:500]),500

    def encaixar_referencia(meta,ref,duration,ff,sr):
        guide=_pcm(ff,refdir/meta["guia"],sr)
        if meta["tipo"]=="ritmo" and ref["encaixe"]=="adaptar":
            from midi_orfeu import sintetizar_pulsos
            ratio=duration/meta["duracao"]
            if not .125<=ratio<=8:raise ValueError("Adaptação fora do limite de 1/8 a 8 vezes.")
            return sintetizar_pulsos([[e[0]*ratio,*e[1:]] for e in meta["eventos_pulsos"]],duration,sr,meta.get("timbre","click"))*10**(ref["ganho_db"]/20)
        return preparar_guia(guide,meta.get("eventos_notas"),meta["duracao"],duration,ref["encaixe"],ref["ganho_db"],sr)

    @app.post("/api/editor_musical/preescuta_referencia", endpoint="editor_musical_preescuta_referencia")
    def preescuta_referencia():
        d=request.get_json(silent=True) or {}
        try:
            ref=plan_item(d);meta=ref_meta(ref["id"])
            if ref["modo"]!="notas":raise ValueError("Pré-escuta de encaixe disponível apenas para notas fixas.")
            duration=float(d.get("duracao"))
            if not math.isfinite(duration) or not .1<=duration<=60:raise ValueError("Pré-escuta entre 0,1 e 60 segundos.")
            ff=ffmpeg();sr=44100
            data=encaixar_referencia(meta,ref,duration,ff,sr)
            name="encaixe_"+uuid.uuid4().hex+".wav"
            _write_pcm(ff,refdir/name,data,sr)
            return jsonify(url="/gerados/editor_referencias/"+name,duracao=duration)
        except (ValueError,TypeError,KeyError,FileNotFoundError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500

    @app.post("/api/editor_musical/contexto_referencias", endpoint="editor_musical_contexto_referencias")
    def contexto_referencias():
        d=request.get_json(silent=True) or {}
        try:
            import numpy as np
            ff=ffmpeg();sr=44100;parts=[]
            refs=d.get("referencias")
            if not isinstance(refs,list) or not 1<=len(refs)<=12:raise ValueError("Referências inválidas.")
            for ref in refs:
                ident=ref.get("id","")
                if not re.fullmatch(r"[0-9a-f]{32}",ident):raise ValueError("ID inválido.")
                meta=ref_meta(ident)
                # Melody and rhythm use only their derived guides, not the recording.
                name=meta["guia"] if meta["tipo"] in ("melodia","ritmo") else meta["audio"]
                parts.extend([_pcm(ff,refdir/name,sr),np.zeros((sr//4,2),np.float32)])
            mix=np.concatenate(parts[:-1],axis=0)
            # Don't quietly omit a selected fragment. Require manageable reference length.
            if len(mix)>sr*120:raise ValueError("Contexto acima de 120 s: reduza os recortes ou desative a inspiração global.")
            name="contexto_"+uuid.uuid4().hex+".wav";_write_pcm(ff,refdir/name,mix,sr)
            return jsonify(url="/gerados/editor_referencias/"+name,duracao=len(mix)/sr)
        except (ValueError,TypeError,KeyError,FileNotFoundError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500

    def aplicar_guias_fixas(mix,plans,validated,ff,sr,length):
        import numpy as np
        fixed=[(m,a,b,ref) for (m,a,b),ref in zip(plans,validated) if m["modo"]=="notas"]
        # Separate layers: a melody can coexist with a rhythmic guide.
        for tipo in ("melodia","ritmo"):
            group=[x for x in fixed if x[0]["tipo"]==tipo]
            whole=[x for x in group if x[3]["destino"]=="toda"]
            others=[x for x in group if x[3]["destino"]!="toda"]
            if whole:
                if len(whole)==1:
                    m,a,b,ref=whole[0];guide=encaixar_referencia(m,ref,b-a,ff,sr)
                else:guide=np.concatenate([_pcm(ff,refdir/m["guia"],sr)*10**(ref["ganho_db"]/20) for m,_,_,ref in whole],axis=0)
                mix=camada_guia(mix,guide,0,length,sr)
            for m,a,b,ref in others:
                mix=camada_guia(mix,encaixar_referencia(m,ref,b-a,ff,sr),a,b,sr)
        return mix

    @app.post("/api/editor_musical/arranjo_referencias", endpoint="editor_musical_arranjo_referencias")
    def arranjo_referencias():
        d=request.get_json(silent=True) or {}
        try:
            import numpy as np
            length=float(d.get("duracao"))
            if not math.isfinite(length) or not 1<=length<=120:raise ValueError("Prévia de arranjo: 1 a 120 segundos.")
            refs=d.get("referencias")
            if not isinstance(refs,list) or not refs:raise ValueError("Adicione referências primeiro.")
            validated=validar_plano(refs,length);plans=[];regions=[]
            for i,ref in enumerate(validated):
                meta=ref_meta(ref["id"]);a,b=destino_referencia(ref,length,meta["duracao"])
                plans.append((meta,a,b));regions.append({"ordem":i+1,"inicio":a,"fim":b,"modo":ref["modo"],"nome":ref["nome"],"tipo":ref["tipo"],"encaixe":ref["encaixe"]})
            sr=44100;count=round(length*sr);base=np.zeros((count,2),np.float32)
            # Optional real backing audio, never infer or regenerate a new track.
            url=d.get("url")
            if url:
                audio=_pcm(ffmpeg(),fonte({"url":url}),sr)
                n=min(len(audio),count);base[:n]=audio[:n]
            mixed=aplicar_guias_fixas(base,plans,validated,ffmpeg(),sr,length)
            fixed=sum(r["modo"]=="notas" for r in regions)
            name="arranjo_"+uuid.uuid4().hex+".wav"
            _write_pcm(ffmpeg(),refdir/name,mixed,sr)
            return jsonify(url="/gerados/editor_referencias/"+name,duracao=length,regioes=regions,guias=fixed,
                           pico=float(np.max(np.abs(mixed))),aviso="As referências IA aparecem no mapa, mas não são ouvidas nesta prévia; exigem geração.")
        except (ValueError,TypeError,KeyError,FileNotFoundError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500

    @app.post("/api/editor_musical/aplicar_referencias", endpoint="editor_musical_aplicar_referencias")
    def aplicar_referencias():
        d=request.get_json(silent=True) or {};temporary=[]
        try:
            src=fonte(d);ff=ffmpeg();sr=44100;original=_pcm(ff,src,sr);length=len(original)/sr
            refs=d.get("referencias")
            if not isinstance(refs,list) or not 1<=len(refs)<=12:raise ValueError("Use de 1 a 12 referências.")
            validated=validar_plano(refs,length)
            plans=[]
            for ref in validated:
                meta=ref_meta(ref["id"])
                a,b=destino_referencia(ref,length,meta["duracao"])
                plans.append((meta,a,b))
            # Two AI full-mix replacements must not silently overwrite one another.
            ai=[{"lo":round(a*sr),"hi":round(b*sr),"alvo":"mix","delta":None} for m,a,b in plans if m["modo"]=="inspirar"]
            for i,a in enumerate(ai):
                for b in ai[i+1:]:
                    if a["lo"]<b["hi"] and b["lo"]<a["hi"]:raise ValueError("Referências IA sobrepostas: use destinos distintos.")
            current=src
            # AI first, fixed-note layers afterwards, so repaint cannot erase them.
            for meta,a,b in plans:
                if meta["modo"]!="inspirar":continue
                filename=meta["guia"] if meta["tipo"] in ("melodia","ritmo") else meta["audio"]
                refurl="/gerados/editor_referencias/"+filename
                prompt=str(d.get("estilo") or "")+", use only the reference "+meta["tipo"]+" in the selected destination, preserve the surrounding arrangement"
                resp=app.make_response(repaint({"url":d["url"] if current==src else "/gerados/"+Path(current).name,"inicio":a,"fim":b,"estilo":prompt,"letra":str(d.get("letra") or ""),"versoes":1,"referencia":refurl,"preescuta":True}))
                if resp.status_code>=400:return resp
                result=resp.get_json() or {};candidate=resolver(result.get("url") or next(iter(result.get("urls") or []),""))
                if not candidate:raise ValueError("Motor não retornou referência aplicada.")
                path=Path(out)/("ref_tmp_"+uuid.uuid4().hex+".wav");temporary.append(path)
                colar_regiao(ff,current,candidate,path,a,b,sr);current=str(path)
            mix=_pcm(ff,current,sr) if current!=src else original
            mix=aplicar_guias_fixas(mix,plans,validated,ff,sr,length)
            name="musica_referencias_"+uuid.uuid4().hex+".wav";path=Path(out)/name
            _write_pcm(ff,path,mix,sr);url="/gerados/"+name
            biblioteca("Música com referências dirigidas",url,tags=["musica","referencias"],tipo="musica")
            return jsonify(url=url,urls=[url],aplicadas=len(plans),aviso="Guias fixas são camadas sintetizadas de melodia ou ritmo; IA não garante reprodução idêntica.")
        except (ValueError,TypeError,KeyError,FileNotFoundError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500
        finally:
            for path in temporary:path.unlink(missing_ok=True)

    @app.post("/api/editor_musical/efeito", endpoint="editor_musical_efeito")
    def efeito():
        d=request.get_json(silent=True) or {}
        dst=None
        try:
            src=fonte(d);ff=ffmpeg();a,b=intervalo(d,duracao(ff,src))
            label,stem=pista_validada(src,d.get("faixa"))
            op=str(d.get("op") or "")
            name=("trecho_" if op=="export" else "edicao_")+uuid.uuid4().hex+".wav";dst=Path(out)/name
            efeito_regiao(ff,src,dst,a,b,op,d.get("valor",0),stem)
            url="/gerados/"+name
            biblioteca("Edição: "+op+" · "+(label or "mix"),url,tags=["edicao",op],tipo="camada" if op=="export" else "musica")
            return jsonify(url=url,urls=[url],aviso="Saída em WAV float; picos acima de 0 dBFS podem exigir redução de ganho." if op in ("gain","eq_low","eq_high","normalize") else "")
        except (ValueError,TypeError) as e:
            if dst:dst.unlink(missing_ok=True)
            return jsonify(erro=str(e)),400
        except Exception as e:
            if dst:dst.unlink(missing_ok=True)
            return jsonify(erro=str(e)[:500]),500

    @app.post("/api/editor_musical/retime", endpoint="editor_musical_retime")
    def retime():
        d=request.get_json(silent=True) or {};dst=None
        try:
            import hashlib
            if request.remote_addr not in ("127.0.0.1","::1"):return jsonify(erro="Somente local."),403
            if d.get("authorized") is not True or d.get("faixa"):raise ValueError("Confirme áudio local autorizado e selecione o mix.")
            src=fonte(d);ff=ffmpeg();a,b=intervalo(d,duracao(ff,src))
            def digest(path):
                h=hashlib.sha256()
                with open(path,"rb") as f:
                    for block in iter(lambda:f.read(1048576),b""):h.update(block)
                return h.hexdigest()
            before=digest(src);name="retime_"+uuid.uuid4().hex+".wav";dst=Path(out)/name
            proof=retime_regiao(ff,src,dst,a,b,d["seconds"])
            if digest(src)!=before:raise ValueError("A fonte foi alterada inesperadamente.")
            url="/gerados/"+name; biblioteca("Edição: duração do intervalo",url,tags=["edicao","retime"],tipo="musica")
            return jsonify(url=url,urls=[url],source_sha256=before,output_sha256=digest(dst),**proof)
        except (ValueError,TypeError,KeyError) as e:
            if dst:dst.unlink(missing_ok=True)
            return jsonify(erro=str(e)),400
        except Exception as e:
            if dst:dst.unlink(missing_ok=True)
            return jsonify(erro=str(e)[:500]),500

    @app.post("/api/editor_musical/analisar", endpoint="editor_musical_analisar")
    def analisar():
        d=request.get_json(silent=True) or {}
        try:src=fonte(d)
        except ValueError as e:return jsonify(erro=str(e)),400
        if not lock.acquire(False):return jsonify(erro="Outra análise musical está em execução."),409
        try:
            st=os.stat(src);key=(src,st.st_size,st.st_mtime_ns)
            saved=analise_salva(src)
            if saved and not saved.get("aviso"):
                cache[key]=saved
                return jsonify(saved)
            result=saved or separar(d["url"])
            if not result.get("faixas"):
                return jsonify(erro=result.get("erro","Nenhuma faixa separada.")),503
            tracks=[{"nome":f["nome"],"url":f["url"]} for f in result["faixas"]]
            vocal=next((resolver(f["url"]) for f in tracks if f["nome"]=="vocals"),None)
            lyrics=[];notice=""
            if vocal:
                try:
                    if transcrever is not None:
                        lyrics=transcrever(vocal)
                    else:
                        from faster_whisper import WhisperModel
                        if whisper[0] is None:whisper[0]=WhisperModel("small",device="cpu",compute_type="int8")
                        segs,info=whisper[0].transcribe(vocal,beam_size=3,vad_filter=True,word_timestamps=True)
                        for s in segs:
                            if s.text.strip() and s.no_speech_prob<.6:
                                lyrics.append({"start":float(s.start),"end":float(s.end),"text":s.text.strip()})
                except Exception as e:notice="Falha no reconhecimento vocal: "+str(e)[:300]
            else:notice="Sem faixa vocal separada."
            result={"faixas":tracks,"letra":lyrics,"aviso":notice}
            if len(cache)>=8:cache.pop(next(iter(cache)))
            cache[key]=result
            guardar_analise(src,result)
            return jsonify(result)
        except Exception as e:return jsonify(erro=str(e)[:500]),500
        finally:lock.release()
    @app.post("/api/editor_musical/regerar", endpoint="editor_musical_regerar")
    def regerar():
        d=request.get_json(silent=True) or {}
        try:
            src=fonte(d);a,b=intervalo(d,duracao(ffmpeg(),src))
            instr=str(d.get("instrucao") or "").strip();text=str(d.get("letra") or "").strip()
            if not instr and not text:raise ValueError("Informe uma instrução ou letra.")
            if len(instr)>3000 or len(text)>10000:raise ValueError("Instrução ou letra muito longa.")
            target,stem=pista_validada(src,d.get("faixa"))
            alvo=str(d.get("alvo") or "mix")
            hint="preserve original melody, tempo and arrangement; requested change in "+alvo
            prompt=", ".join(v for v in [str(d.get("estilo") or ""),hint,instr] if v)
            resp=app.make_response(repaint({"url":d["url"],"inicio":a,"fim":b,"estilo":prompt,"letra":text,"versoes":2}))
            if resp.status_code>=400:return resp
            result=resp.get_json() or {}
            urls=result.get("urls") or ([result["url"]] if result.get("url") else [])
            final=[];errors=[]
            for u in urls:
                p=resolver(u)
                if not p:continue
                name="regiao_"+uuid.uuid4().hex+".wav";dst=Path(out)/name
                try:
                    if stem:
                        separated=separar(u)
                        item=next((f for f in separated.get("faixas",[]) if f["nome"]==target),None)
                        if not item:raise ValueError("Não foi possível isolar a pista da versão IA.")
                        candidate=resolver(item["url"])
                        if not candidate:raise ValueError("Pista gerada ausente.")
                        substituir_pista(ffmpeg(),src,stem,candidate,dst,a,b)
                    else:colar_regiao(ffmpeg(),src,p,dst,a,b)
                    url="/gerados/"+name
                    biblioteca("Trecho recriado",url,tags=["musica","repaint","regiao"],tipo="musica")
                    final.append(url)
                except Exception as exc:
                    dst.unlink(missing_ok=True);errors.append(str(exc)[:200])
            if not final:return jsonify(erro="Nenhuma versão compatível com a região. "+"; ".join(errors)),502
            return jsonify(url=final[0],urls=final,aviso="; ".join((["Pista estimada por separação; pode haver vazamento de outros instrumentos."] if stem else [])+errors))
        except (ValueError,TypeError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500
    @app.post("/api/editor_musical/ganho", endpoint="editor_musical_ganho")
    def aplicar_ganho():
        d=request.get_json(silent=True) or {}
        try:
            src=fonte(d);ff=ffmpeg();a,b=intervalo(d,duracao(ff,src))
            selected=d.get("faixa");stems=[]
            if selected:
                saved=analise_salva(src)
                matches=[saved] if saved and any(f["url"]==selected for f in saved["faixas"]) else []
                if not matches:raise ValueError("Reanalise as pistas antes de editá-las.")
                expected={f["url"] for f in matches[-1]["faixas"]}
                if set(d.get("faixas") or [])!=expected:raise ValueError("Conjunto de pistas inválido.")
                stems=[resolver(u) for u in sorted(expected)]
                selected=resolver(selected)
                if not selected or not all(stems):raise ValueError("Pista não encontrada.")
            name="edicao_"+uuid.uuid4().hex+".wav";dst=Path(out)/name
            try:ganho(ff,src,dst,a,b,float(d.get("db")),stems,selected)
            except Exception:
                dst.unlink(missing_ok=True);raise
            url="/gerados/"+name
            biblioteca("Edição de ganho",url,tags=["musica","edicao"],tipo="musica")
            return jsonify(url=url,urls=[url])
        except (ValueError,TypeError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500
