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

def registrar(app, resolver, out, ffmpeg, separar, repaint, biblioteca):
    from flask import request,jsonify
    lock=threading.Lock()
    cache={}
    whisper=[None]
    def fonte(d):
        p=resolver(d.get("url",""))
        if not p or not os.path.isfile(p):
            raise ValueError("Áudio não encontrado.")
        return p
    @app.post("/api/editor_musical/analisar", endpoint="editor_musical_analisar")
    def analisar():
        d=request.get_json(silent=True) or {}
        try:src=fonte(d)
        except ValueError as e:return jsonify(erro=str(e)),400
        if not lock.acquire(False):return jsonify(erro="Outra análise musical está em execução."),409
        try:
            st=os.stat(src);key=(src,st.st_size,st.st_mtime_ns)
            if key in cache and not cache[key].get("aviso") and all(resolver(f["url"]) for f in cache[key]["faixas"]):
                return jsonify(cache[key])
            result=separar(d["url"])
            if not result.get("faixas"):
                return jsonify(erro=result.get("erro","Nenhuma faixa separada.")),503
            tracks=[{"nome":f["nome"],"url":f["url"]} for f in result["faixas"]]
            vocal=next((resolver(f["url"]) for f in tracks if f["nome"]=="vocals"),None)
            lyrics=[];notice=""
            if vocal:
                try:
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
            prompt=", ".join(v for v in [str(d.get("estilo") or ""),instr] if v)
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
                    colar_regiao(ffmpeg(),src,p,dst,a,b)
                    url="/gerados/"+name
                    biblioteca("Trecho recriado",url,tags=["musica","repaint","regiao"],tipo="musica")
                    final.append(url)
                except Exception as exc:
                    dst.unlink(missing_ok=True);errors.append(str(exc)[:200])
            if not final:return jsonify(erro="Nenhuma versão compatível com a região. "+"; ".join(errors)),502
            return jsonify(url=final[0],urls=final,aviso="; ".join(errors))
        except (ValueError,TypeError) as e:return jsonify(erro=str(e)),400
        except Exception as e:return jsonify(erro=str(e)[:500]),500
    @app.post("/api/editor_musical/ganho", endpoint="editor_musical_ganho")
    def aplicar_ganho():
        d=request.get_json(silent=True) or {}
        try:
            src=fonte(d);ff=ffmpeg();a,b=intervalo(d,duracao(ff,src))
            selected=d.get("faixa");stems=[]
            if selected:
                matches=[v for k,v in cache.items() if k[0]==src and any(f["url"]==selected for f in v["faixas"])]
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
