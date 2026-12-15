"""Extensão por repaint de contexto curto; PCM original preservado no resultado."""
import math
import os
import subprocess
import tempfile
import uuid
from pathlib import Path

import numpy as np
import soundfile as sf

MAX_SOURCE_SECONDS = 600
CONTEXT_SECONDS = 24


def parametros(d):
    if not isinstance(d, dict):
        raise ValueError("Pedido inválido.")
    side = d.get("lado", "fim")
    if side not in ("inicio", "fim"):
        raise ValueError("Escolha início ou fim.")
    seconds = float(d.get("segundos", 15))
    if not math.isfinite(seconds) or not 5 <= seconds <= 60:
        raise ValueError("Extensão de 5 a 60 segundos.")
    prompt = d.get("estilo", "")
    lyrics = d.get("letra", "")
    if not isinstance(prompt, str) or not isinstance(lyrics, str) or len(prompt) > 2000 or len(lyrics) > 6000:
        raise ValueError("Texto da extensão inválido.")
    return side, seconds, prompt, lyrics


def decode(ff, src, dst, taxa=None, channels=None, limit=MAX_SOURCE_SECONDS+1):
    cmd = [ff, "-nostdin", "-y", "-v", "error", "-i", str(src), "-map", "0:a:0", "-vn",
           "-t", str(limit), "-c:a", "pcm_f32le"]
    if taxa:
        cmd += ["-ar", str(taxa)]
    if channels:
        cmd += ["-ac", str(channels)]
    r = subprocess.run(cmd+[str(dst)],capture_output=True,text=True,errors="replace",timeout=300)
    if r.returncode:
        raise RuntimeError("Falha ao decodificar: "+r.stderr[-400:])
    x,sr=sf.read(dst,dtype="float32",always_2d=True)
    if not len(x) or not np.isfinite(x).all() or x.shape[1] not in (1,2) or not 8000<=sr<=96000:
        raise ValueError("Áudio vazio, inválido ou fora do suporte mono/estéreo de 8–96 kHz.")
    return x,sr


def montar(original, novo, lado, sr):
    if not len(original) or not len(novo) or original.shape[1]!=novo.shape[1] or lado not in ("inicio","fim"):
        raise ValueError("Dimensões incompatíveis.")
    novo=novo.copy()
    # Transição só na extensão: nenhuma amostra original é editada.
    n=min(len(novo),max(2,round(sr*.015)))
    if n>1:
        w=np.linspace(0,1,n,dtype=np.float32)[:,None]
        if lado=="fim":
            novo[:n]=original[-1]*(1-w)+novo[:n]*w
        else:
            novo[-n:]=novo[-n:]*(1-w)+original[0]*w
    return np.concatenate((novo,original) if lado=="inicio" else (original,novo),axis=0)


def estender(ff, src, destino, lado, segundos, estilo, letra, gerar):
    src,dst=Path(src),Path(destino)
    if not src.is_file() or dst.suffix!=".wav" or src.resolve()==dst.resolve() or (dst.exists() and src.samefile(dst)):
        raise ValueError("Fonte ou destino inválido.")
    lado,segundos,estilo,letra=parametros({"lado":lado,"segundos":segundos,"estilo":estilo,"letra":letra})
    stamp=(src.stat().st_size,src.stat().st_mtime_ns)
    with tempfile.TemporaryDirectory(dir=dst.parent,prefix=".extend-") as tmp:
        p=Path(tmp)
        x,sr=decode(ff,src,p/"original.wav")
        if len(x)>sr*MAX_SOURCE_SECONDS or len(x)<sr*2:
            raise ValueError("Fonte deve durar de 2 segundos a 10 minutos.")
        n=round(segundos*sr)
        ctx=x[-sr*CONTEXT_SECONDS:] if lado=="fim" else x[:sr*CONTEXT_SECONDS]
        # Pad explícito: não depende de coordenada negativa da versão do motor.
        blank=np.zeros((n,x.shape[1]),dtype=np.float32)
        target=np.concatenate((ctx,blank) if lado=="fim" else (blank,ctx))
        if len(target)<sr*10:
            raise ValueError("Contexto mais extensão precisa totalizar ao menos 10 segundos.")
        sf.write(p/"contexto.wav",target,sr,subtype="FLOAT")
        a,b=(len(ctx)/sr,len(target)/sr) if lado=="fim" else (0,n/sr)
        candidate=gerar(p/"contexto.wav",a,b,estilo,letra,lado)
        y,_=decode(ff,candidate,p/"candidata.wav",sr,x.shape[1],limit=len(target)/sr+1)
        if abs(len(y)-len(target))>round(.15*sr):
            raise RuntimeError("Motor devolveu duração incompatível; nenhuma extensão publicada.")
        # Nunca preencher uma extensão ausente com silêncio artificial.
        if len(y)<(len(target) if lado=="fim" else n):
            raise RuntimeError("Motor devolveu menos amostras que a extensão solicitada.")
        novo=y[len(ctx):len(ctx)+n] if lado=="fim" else y[:n]
        if len(novo)!=n or float(np.sqrt(np.mean(novo.astype(np.float64)**2)))<1e-5:
            raise RuntimeError("Extensão vazia ou praticamente silenciosa.")
        z=montar(x,novo,lado,sr)
        result=p/"resultado.wav"
        sf.write(result,z,sr,subtype="FLOAT")
        # Comparação exata por blocos com PCM float decodificado, não bytes do contêiner.
        with sf.SoundFile(result) as f:
            f.seek(n if lado=="inicio" else 0)
            for i in range(0,len(x),65536):
                block=x[i:i+65536]
                if not np.array_equal(f.read(len(block),dtype="float32",always_2d=True),block):
                    raise RuntimeError("Falha de preservação do original.")
        if (src.stat().st_size,src.stat().st_mtime_ns)!=stamp:
            raise RuntimeError("Fonte alterada durante a geração.")
        os.replace(result,dst)
    return {"lado":lado,"taxa_hz":sr,"canais":x.shape[1],"frames_original":len(x),
            "frames_extensao":n,"duracao_s":len(z)/sr,"original_inicio_amostra":n if lado=="inicio" else 0,
            "original_pcm_preservado":True,"formato":"wav32","experimental":True}


def registrar(app,out_dir,ffmpeg,gerar,cadastrar):
    from flask import request,jsonify
    out=Path(out_dir).resolve()
    @app.post("/api/musica/estender")
    def musica_estender():
        try:
            d=request.get_json(silent=True)
            lado,segundos,estilo,letra=parametros(d)
            url=d.get("url")
            if not isinstance(url,str) or not url.startswith("/gerados/"):
                raise ValueError("Escolha áudio do acervo.")
            rel=url[len("/gerados/"):]
            if "\\" in rel or any(not part or part.startswith(".") or ":" in part for part in rel.split("/")):
                raise ValueError("Caminho inválido.")
            src=(out/rel).resolve()
            if not src.is_relative_to(out) or not src.is_file():
                raise ValueError("Fonte ausente.")
            nome="extensao_"+uuid.uuid4().hex+".wav"
            meta=estender(ffmpeg(),src,out/nome,lado,segundos,estilo,letra,gerar)
            result="/gerados/"+nome
            cadastrar("Extensão "+lado+": "+src.stem,result,tags=["musica","extensao","experimental"],tipo="musica")
            return jsonify(url=result,fonte=url,**meta)
        except (ValueError,TypeError,RuntimeError,OSError,subprocess.TimeoutExpired) as e:
            return jsonify(erro=str(e)),422
