"""Arranjo independente, edição não destrutiva em milissegundos, render PCM float."""
import copy
import json
import math
import os
import re
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path

import numpy as np
import soundfile as sf
import efeitos_arranjo as FX
from warp_musical import validar_warp, aplicar as aplicar_warp

SR = 48000
MAX_MS = 300000
MAX_SOURCE_MS = 1800000
MAX_TRACKS = 16
MAX_CLIPS = 48
MAX_HISTORY = 20
MAX_POINTS = 256
AUTO_PARAMS = {"ganho_db": (-60,12), "balanco": (-1,1), "reverb": (0,1)}
LOCK = threading.RLock()
RENDER_LOCK = threading.Lock()
ID = re.compile(r"[a-zA-Z0-9_-]{1,64}")
AUDIO = {".wav",".flac",".mp3",".ogg",".opus",".aiff",".aif",".m4a",".aac"}


class Conflito(ValueError):
    pass


def ident(v):
    if not isinstance(v,str) or not ID.fullmatch(v):
        raise ValueError("Identificador inválido.")
    return v


def texto(v,n=120):
    if not isinstance(v,str) or len(v)>n:
        raise ValueError("Texto inválido.")
    return v.strip()


def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:
        raise ValueError("Tempo inválido.")
    return v


def numero(v,lo,hi):
    if type(v) not in (float,int) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError("Ganho ou balanço inválido.")
    return v


def flag(v):
    if type(v) is not bool:
        raise ValueError("Estado de faixa inválido.")
    return v


def validar_automacao(raw):
    """Curvas absolutas na régua do projeto; legado sem curvas é equivalente a []."""
    if not isinstance(raw,dict) or any(k not in AUTO_PARAMS for k in raw):
        raise ValueError("Parâmetro de automação inválido.")
    result={}
    for key,(lo,hi) in AUTO_PARAMS.items():
        points=raw.get(key,[])
        if not isinstance(points,list) or len(points)>MAX_POINTS:
            raise ValueError("Limite de 256 pontos por curva.")
        last=-1;curve=[]
        for pt in points:
            if not isinstance(pt,dict):raise ValueError("Ponto inválido.")
            t=integer(pt.get("ms"),0,MAX_MS)
            v=numero(pt.get("valor"),lo,hi)
            if t<=last:raise ValueError("Tempos da curva devem ser crescentes e únicos.")
            curve.append({"ms":t,"valor":v});last=t
        if curve:result[key]=curve
    return result


def aplicar_fader(x,track,clip_gain,start_frame):
    """Interpolação linear em dB e balanço, calculada em blocos no tempo absoluto."""
    curves=track.get("automacao",{})
    if not curves:
        x*=10**((clip_gain+track["ganho_db"])/20)
        x[:,0]*=min(1,1-track["balanco"]);x[:,1]*=min(1,1+track["balanco"])
        return
    keys={k:(np.asarray([pt["ms"]*48 for pt in pts],dtype=np.int64),
             np.asarray([pt["valor"] for pt in pts],dtype=np.float64)) for k,pts in curves.items() if k!="reverb"}
    for i in range(0,len(x),65536):
        block=x[i:i+65536]
        samples=np.arange(start_frame+i,start_frame+i+len(block),dtype=np.int64)
        def value(k):
            return np.interp(samples,*keys[k]) if k in keys else track[k]
        g=10**((clip_gain+value("ganho_db"))/20)
        pan=value("balanco")
        block[:,0]*=g*np.minimum(1,1-pan)
        block[:,1]*=g*np.minimum(1,1+pan)


def source_path(out,url):
    if not isinstance(url,str) or len(url)>1024 or not url.startswith("/gerados/"):
        raise ValueError("Fonte deve pertencer ao acervo local.")
    rel=url[len("/gerados/"):]
    if "\\" in rel or any(not part or part.startswith(".") or ":" in part for part in rel.split("/")):
        raise ValueError("Caminho inválido.")
    out=Path(out).resolve()
    p=(out/rel).resolve()
    if not p.is_relative_to(out) or p.suffix.lower() not in AUDIO:
        raise ValueError("Fonte de áudio inválida.")
    return p


def stamp(p):
    s=p.stat()
    return str(s.st_size)+":"+str(s.st_mtime_ns)


def fonte(out,url):
    p=source_path(out,url)
    if not p.is_file():
        raise ValueError("Fonte ausente.")
    try:
        inf=sf.info(p)
    except (RuntimeError, OSError) as e:
        raise ValueError("Formato não inspecionável. Importe ou converta para WAV/FLAC.") from e
    dur=inf.frames*1000//inf.samplerate if inf.samplerate else 0
    if not 20<=dur<=MAX_SOURCE_MS or inf.channels not in (1,2) or not 8000<=inf.samplerate<=192000:
        raise ValueError("Fonte deve ter 20 ms a 30 min, mono/estéreo e 8–192 kHz.")
    return {"url":url,"nome":p.stem,"duracao_ms":dur,"identidade":stamp(p),"canais":inf.channels}


def validar(out,projeto):
    if not isinstance(projeto,dict):
        raise ValueError("Projeto inválido.")
    title=texto(projeto.get("titulo","Novo arranjo")) or "Novo arranjo"
    tracks,clips=projeto.get("pistas"),projeto.get("clips")
    if not isinstance(tracks,list) or not 1<=len(tracks)<=MAX_TRACKS or not isinstance(clips,list) or len(clips)>MAX_CLIPS:
        raise ValueError("Limites: 1–16 pistas e 48 clips.")
    ts=[];cs=[];ids=set();clipids=set()
    for t in tracks:
        if not isinstance(t,dict):raise ValueError("Pista inválida.")
        tid=ident(t.get("id"))
        if tid in ids:raise ValueError("Pista duplicada.")
        ids.add(tid)
        ts.append({"id":tid,"nome":texto(t.get("nome","Pista")) or "Pista","ganho_db":numero(t.get("ganho_db",0),-60,12),
                   "balanco":numero(t.get("balanco",0),-1,1),"mudo":flag(t.get("mudo",False)),"solo":flag(t.get("solo",False)),
                   "automacao":validar_automacao(t.get("automacao",{}))})
    buses=projeto.get("buses",[])
    if not isinstance(buses,list) or len(buses)>4:raise ValueError("Até quatro buses de grupo.")
    bs=[];bids=set()
    for bus in buses:
        if not isinstance(bus,dict):raise ValueError("Bus inválido.")
        bid=ident(bus.get("id"))
        if bid in bids or bid in ids:raise ValueError("Identificador de bus duplicado.")
        bids.add(bid)
        bs.append({"id":bid,"nome":texto(bus.get("nome","Bus")) or "Bus","ganho_db":numero(bus.get("ganho_db",0),-60,12),"balanco":numero(bus.get("balanco",0),-1,1),
                   "fx":FX.validar_cadeia(bus.get("fx",[]),ids)})
    for t,raw in zip(ts,tracks):
        route=raw.get("bus","")
        if not isinstance(route,str) or (route and route not in bids):raise ValueError("Bus de destino inexistente.")
        t.update(bus=route,fx=FX.validar_cadeia(raw.get("fx",[]),ids,t["id"]))
    tail=integer(projeto.get("tail_ms",0),0,5000)
    for c in clips:
        if not isinstance(c,dict):raise ValueError("Clip inválido.")
        cid=ident(c.get("id"));tid=ident(c.get("pista"))
        if cid in clipids or tid not in ids:raise ValueError("Clip duplicado ou pista inexistente.")
        clipids.add(cid)
        start=integer(c.get("inicio_ms"),0,MAX_MS-20)
        offset=integer(c.get("recorte_ms"),0,MAX_SOURCE_MS-20)
        length=integer(c.get("duracao_ms"),20,MAX_MS)
        fi=integer(c.get("fade_in_ms",0),0,length);fo=integer(c.get("fade_out_ms",0),0,length)
        warp=validar_warp(c.get("warp",[]),length)
        source_length=warp[-1]["fonte_ms"] if warp else length
        if start+length>MAX_MS or offset+source_length>MAX_SOURCE_MS or fi+fo>length:
            raise ValueError("Clip fora dos limites ou fades sobrepostos.")
        url=c.get("url");source_path(out,url)
        identity=texto(c.get("identidade",""),100)
        if not re.fullmatch(r"\d+:\d+",identity):
            raise ValueError("Identidade de fonte ausente.")
        cs.append({"id":cid,"pista":tid,"nome":texto(c.get("nome","Clip")) or "Clip","url":url,"identidade":identity,
                   "inicio_ms":start,"recorte_ms":offset,"duracao_ms":length,"fade_in_ms":fi,"fade_out_ms":fo,
                   "ganho_db":numero(c.get("ganho_db",0),-60,12),"warp":warp})
    return {"titulo":title,"pistas":ts,"clips":cs,"buses":bs,"tail_ms":tail}


class Projetos:
    def __init__(self,out):
        self.out=Path(out).resolve()
        self.dir=self.out/".arranjos"
        self.dir.mkdir(parents=True,exist_ok=True)

    def path(self,pid):
        if not isinstance(pid,str) or not re.fullmatch(r"[0-9a-f]{32}",pid):
            raise ValueError("Projeto inválido.")
        return self.dir/(pid+".json")

    def _ler(self,pid):
        p=self.path(pid)
        if not p.is_file():raise FileNotFoundError("Projeto não encontrado.")
        with p.open(encoding="utf-8") as f:return json.load(f)

    def abrir(self,pid):
        with LOCK:return self._ler(pid)

    def listar(self):
        with LOCK:
            out=[]
            for p in self.dir.glob("*.json"):
                try:
                    d=self._ler(p.stem)
                    out.append({"id":d["id"],"rev":d["rev"],"titulo":d["projeto"]["titulo"],"atualizado":d["atualizado"]})
                except (ValueError,OSError,KeyError,TypeError):continue
            return sorted(out,key=lambda x:x["atualizado"],reverse=True)

    def salvar(self,projeto,pid=None,rev=0):
        projeto=validar(self.out,projeto)
        if type(rev) is not int or rev<0:
            raise ValueError("Revisão inválida.")
        with LOCK:
            if pid is None:
                if rev!=0:raise Conflito("Revisão inicial inválida.")
                pid=uuid.uuid4().hex
                old=None
            else:
                old=self._ler(pid)
                if old["rev"]!=rev:raise Conflito("Projeto alterado em outra sessão. Reabra ou salve como novo.")
            if old and old["projeto"]==projeto:return old
            history=copy.deepcopy(old["historico"]) if old else []
            if old:history.append({"rev":old["rev"],"projeto":old["projeto"],"atualizado":old["atualizado"]})
            d={"id":pid,"rev":rev+1,"projeto":projeto,"historico":history[-MAX_HISTORY:],"atualizado":time.time()}
            fd,tmp=tempfile.mkstemp(dir=self.dir,prefix=".save-",suffix=".tmp")
            try:
                with os.fdopen(fd,"w",encoding="utf-8") as f:
                    json.dump(d,f,ensure_ascii=False,allow_nan=False);f.flush();os.fsync(f.fileno())
                os.replace(tmp,self.path(pid))
            finally:
                if os.path.exists(tmp):os.unlink(tmp)
            return d


def renderizar(ff,out,projeto,destino):
    p=validar(out,projeto);out=Path(out).resolve();dst=Path(destino)
    if not p["clips"]:raise ValueError("Arranjo sem clips.")
    if dst.suffix.lower()!=".wav" or dst.exists():raise ValueError("Use um novo destino WAV.")
    tracks={t["id"]:t for t in p["pistas"]}
    solo=any(t["solo"] for t in tracks.values())
    active=[c for c in p["clips"] if not tracks[c["pista"]]["mudo"] and (not solo or tracks[c["pista"]]["solo"])]
    if not active:raise ValueError("Nenhum clip audível (mudo/solo).")
    # Posição em milissegundos => exatamente 48 amostras por ms.
    length=(max(c["inicio_ms"]+c["duracao_ms"] for c in p["clips"])+p["tail_ms"])*48
    routed=any(t["bus"] or any(e["ativo"] for e in t["fx"]) for t in tracks.values())
    sources={}
    for c in p["clips"]:
        if c["url"] not in sources:sources[c["url"]]=fonte(out,c["url"])
        info=sources[c["url"]]
        if info["identidade"]!=c["identidade"]:
            raise ValueError("Fonte alterada: "+c["nome"]+". Reimporte o clip.")
        source_length=c["warp"][-1]["fonte_ms"] if c["warp"] else c["duracao_ms"]
        if c["recorte_ms"]+source_length>info["duracao_ms"]:
            raise ValueError("Recorte excede a fonte: "+c["nome"])
    with tempfile.TemporaryDirectory(dir=dst.parent,prefix=".arranjo-") as tmp:
        tmp=Path(tmp);mix=np.zeros((length,2),dtype=np.float32)
        segment=tmp/"clip.wav"
        groups=[(tid,[c for c in active if c["pista"]==tid]) for tid in tracks] if routed else [("",active)]
        dry_files={};keys={}
        for tid,clips_group in groups:
            if not clips_group:continue
            dry=np.zeros_like(mix) if routed else mix
            for c in clips_group:
                src=source_path(out,c["url"]);t=tracks[c["pista"]]
                n=c["duracao_ms"]*48;offset=c["recorte_ms"]*48
                source_n=(c["warp"][-1]["fonte_ms"]*48) if c["warp"] else n
                r=subprocess.run([ff,"-nostdin","-v","error","-y","-i",str(src),"-map","0:a:0","-vn",
                                  "-af",f"aresample={SR},atrim=start_sample={offset}:end_sample={offset+source_n}",
                                  "-c:a","pcm_f32le",str(segment)],capture_output=True,text=True,errors="replace",timeout=300)
                if r.returncode:raise RuntimeError("Falha de decodificação: "+r.stderr[-300:])
                x,sr=sf.read(segment,dtype="float32",always_2d=True)
                if sr!=SR or len(x)!=source_n or x.shape[1] not in (1,2) or not np.isfinite(x).all():
                    raise RuntimeError("Recorte não corresponde às amostras solicitadas: "+c["nome"])
                x=aplicar_warp(ff,x,c["warp"],c["duracao_ms"])
                if x.shape[1]==1:x=np.repeat(x,2,axis=1)
                fi=c["fade_in_ms"]*48;fo=c["fade_out_ms"]*48
                if fi:x[:fi]*=np.linspace(0,1,fi,dtype=np.float32)[:,None]
                if fo:x[-fo:]*=np.linspace(1,0,fo,dtype=np.float32)[:,None]
                start=c["inicio_ms"]*48
                if routed:
                    x*=10**(c["ganho_db"]/20)
                else:
                    aplicar_fader(x,t,c["ganho_db"],start)
                dry[start:start+n]+=x
            if routed:
                path=tmp/(tid+".npy")
                np.save(path,dry,allow_pickle=False)
                dry_files[tid]=path
                keys[tid]=FX.detector(dry)
                del dry
        if routed:
            # Each track is rendered once. Buses have no recursive routing.
            for route in [""]+[b["id"] for b in p["buses"]]:
                members=[tid for tid in dry_files if tracks[tid]["bus"]==route]
                if not members:continue
                dest=np.zeros_like(mix) if route else mix
                for tid in members:
                    dry=np.load(dry_files[tid],allow_pickle=False)
                    FX.cadeia(dry,tracks[tid]["fx"],keys,tracks[tid]["automacao"].get("reverb"))
                    aplicar_fader(dry,tracks[tid],0,0)
                    dest+=dry
                    del dry
                if route:
                    bus=next(b for b in p["buses"] if b["id"]==route)
                    FX.cadeia(dest,bus["fx"],keys)
                    dest*=10**(bus["ganho_db"]/20)
                    dest[:,0]*=min(1,1-bus["balanco"]);dest[:,1]*=min(1,1+bus["balanco"])
                    mix+=dest
                    del dest
        for url,info in sources.items():
            if stamp(source_path(out,url))!=info["identidade"]:raise RuntimeError("Fonte alterada durante render.")
        if not np.isfinite(mix).all():raise RuntimeError("Mix contém amostras não finitas.")
        peak=float(np.max(np.abs(mix)))
        result=tmp/"resultado.wav";sf.write(result,mix,SR,subtype="FLOAT")
        if sf.info(result).frames!=length:raise RuntimeError("Duração de render incorreta.")
        os.replace(result,dst)
    return {"frames":length,"taxa_hz":SR,"duracao_s":length/SR,"pico_amostra":peak,
            "acima_0_dbfs":peak>1,"clips_renderizados":len(active),"clips_warp":sum(bool(c["warp"]) for c in active),"formato":"wav32"}


def registrar(app,out_dir,ffmpeg,cadastrar):
    from flask import request,jsonify
    out=Path(out_dir).resolve();store=Projetos(out)
    def payload():
        d=request.get_json(silent=True)
        if not isinstance(d,dict):raise ValueError("Pedido inválido.")
        return d
    def error(e):
        return jsonify(erro=str(e)),409 if isinstance(e,Conflito) else 404 if isinstance(e,FileNotFoundError) else 422

    @app.get("/api/arranjo/fx_catalogo")
    def arranjo_fx_catalogo():return jsonify(efeitos=FX.CATALOGO,max_fx=FX.MAX_FX)

    @app.get("/api/arranjo/projetos")
    def arranjo_listar():return jsonify(projetos=store.listar())

    @app.get("/api/arranjo/projetos/<pid>")
    def arranjo_abrir(pid):
        try:return jsonify(store.abrir(pid))
        except (ValueError,OSError) as e:return error(e)

    @app.post("/api/arranjo/salvar")
    def arranjo_salvar():
        try:
            d=payload();return jsonify(store.salvar(d.get("projeto"),d.get("id"),d.get("rev",0)))
        except (ValueError,OSError,TypeError) as e:return error(e)

    @app.post("/api/arranjo/fonte")
    def arranjo_fonte():
        try:return jsonify(fonte(out,payload().get("url")))
        except (ValueError,OSError,RuntimeError) as e:return error(e)

    @app.post("/api/arranjo/render")
    def arranjo_render():
        if not RENDER_LOCK.acquire(blocking=False):return jsonify(erro="Já existe um render de arranjo em andamento."),409
        try:
            d=payload();p=validar(out,d.get("projeto"));nome="arranjo_"+uuid.uuid4().hex+".wav"
            meta=renderizar(ffmpeg(),out,p,out/nome)
            url="/gerados/"+nome
            if d.get("biblioteca",False) is True:
                title=re.sub(r'[<>&"\x27]',"",p["titulo"])[:100]
                cadastrar("Arranjo: "+title,url,tags=["musica","arranjo"],tipo="musica")
            return jsonify(url=url,**meta)
        except (ValueError,OSError,RuntimeError,subprocess.TimeoutExpired,TypeError) as e:return error(e)
        finally:RENDER_LOCK.release()
