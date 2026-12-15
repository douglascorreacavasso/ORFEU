"""Local acoustic graph: explicit enrollment, experimental template matching, no ASR at inference."""
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import unicodedata
import uuid
import os
import wave
from persistencia_galeria import salvar_json

LOCK=threading.RLock()
SR=16000
def norm(text):
    return " ".join(re.findall(r"[^\W\d_]+",unicodedata.normalize("NFC",str(text)).casefold()))

def decode(ff,path,limit=40):
    import numpy as np
    cmd=[ff,"-nostdin","-v","error","-i",str(path),"-t",str(limit),"-vn","-ac","1","-ar",str(SR),"-f","f32le","-"]
    raw=subprocess.run(cmd,check=True,timeout=120,capture_output=True).stdout
    y=np.frombuffer(raw,dtype="<f4").copy()
    if not len(y) or not np.isfinite(y).all():raise ValueError("Áudio inválido.")
    return y

def features(y):
    import numpy as np
    import librosa
    if len(y)<SR*.20:raise ValueError("Amostra curta demais.")
    y,_=librosa.effects.trim(y,top_db=30)
    if len(y)<SR*.20 or float(np.sqrt(np.mean(y*y)))<1e-4:raise ValueError("Amostra sem som suficiente.")
    y=y/max(float(np.max(np.abs(y))),1e-5)
    mf=librosa.feature.mfcc(y=y,sr=SR,n_mfcc=14,n_fft=512,hop_length=160)[1:].T
    # Fixed compression/scale, independent of ASR; cap time samples.
    mf=np.clip(mf/40,-8,8).astype(np.float32)
    descriptor=np.r_[mf.mean(axis=0),mf.std(axis=0)]
    # Fixed-rate temporal interpolation for bounded direct acoustic comparisons.
    n=min(180,max(12,len(mf)//3))
    x=np.linspace(0,len(mf)-1,n)
    seq=np.stack([np.interp(x,np.arange(len(mf)),mf[:,i]) for i in range(mf.shape[1])],axis=1)
    return {"timbre":descriptor.round(5).tolist(),"sequencia":seq.round(5).tolist()}

def fingerprint(y):
    import numpy as np
    return hashlib.sha256(np.asarray(y,dtype="<f4").tobytes()).hexdigest()

def store_audio(path,y):
    import numpy as np
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,suffix=".wav");os.close(fd)
    try:
        with wave.open(tmp,"wb") as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR)
            f.writeframes(np.rint(np.clip(y,-1,1)*32767).astype("<i2").tobytes())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def distance(a,b):
    import numpy as np
    a=np.asarray(a,dtype=np.float32);b=np.asarray(b,dtype=np.float32)
    return float(np.sqrt(np.mean((a-b)**2)))

def dtw(a,b):
    import numpy as np
    a=np.asarray(a,dtype=np.float32);b=np.asarray(b,dtype=np.float32)
    costs=np.sqrt(np.mean((a[:,None,:]-b[None,:,:])**2,axis=2))
    n,m=costs.shape;dp=np.full((n+1,m+1),np.inf);dp[0,0]=0.
    for i in range(1,n+1):
        for j in range(1,m+1):
            dp[i,j]=costs[i-1,j-1]+min(dp[i-1,j],dp[i,j-1],dp[i-1,j-1])
    return float(dp[n,m]/max(n,m))

class Graph:
    def __init__(self,root):
        self.root=Path(root);self.path=self.root/"grafo.json"
    def load(self):
        if not self.path.is_file():return {"vozes":{},"amostras":{},"nos_palavras":{},"arestas":[]}
        return json.loads(self.path.read_text(encoding="utf-8"))
    def summary(self):
        with LOCK:g=self.load()
        result=[]
        for ident,profile in g["vozes"].items():
            samples=[s for s in g["amostras"].values() if s["voz"]==ident]
            speech=sum(s["tipo"]=="fala" for s in samples);songs=sum(s["tipo"]=="canto" for s in samples)
            trials=[v for v in g.get("avaliacoes",{}).values() if v["esperada"]==ident]
            correct=sum(v["acertou"] for v in trials)
            result.append({"id":ident,"nome":profile["nome"],"fala":speech,"canto":songs,"amostras":len(samples),
                           "comandos":sum(bool(s.get("comando")) for s in samples),"confianca":"não calibrada",
                           "avaliacoes":len(trials),"acertos":correct,
                           "acerto_observado":round(correct/len(trials),3) if trials else None,
                           "audios":[{"url":"/api/treino/vozes/audio/"+k+".wav","tipo":s["tipo"],"frase":s.get("frase","")} for k,s in g["amostras"].items() if s["voz"]==ident and (self.root/"audio"/(k+".wav")).is_file()][-10:]})
        return {"vozes":result,"palavras":len(g["nos_palavras"]),"arestas":len(g["arestas"]),"tipo":"grafo acústico local experimental"}
    def add(self,nome,y,tipo="fala",phrase="",command="",source="",palavras=()):
        import numpy as np
        if tipo not in ("fala","canto"):raise ValueError("Tipo inválido.")
        nome=str(nome).strip()[:120]
        if not nome:raise ValueError("Informe a identidade confirmada da voz.")
        phrase=norm(phrase)[:200];command=norm(command)[:100]
        if command and (tipo!="fala" or not phrase):raise ValueError("Comandos exigem uma frase falada rotulada.")
        feat=features(y);finger=fingerprint(y)
        ident=hashlib.sha256(nome.casefold().encode()).hexdigest()[:24]
        # Store acoustic evidence for actual time-aligned words, not fabricated text timing.
        word_data=[]
        for w in list(palavras)[:250]:
            try:
                word=norm(w["texto"]);a=float(w["inicio"]);b=float(w["fim"])
                if not word or not 0<=a<b<=len(y)/SR+.01:continue
                clip=y[round(a*SR):round(b*SR)]
                if len(clip)<SR*.20:continue
                word_data.append((word,features(clip)["sequencia"]))
            except (ValueError,TypeError,KeyError):continue
        with LOCK:
            g=self.load()
            # The same decoded audio is never counted twice, even under another name.
            if finger in g.get("avaliacoes",{}):raise ValueError("Amostra de avaliação não pode entrar no treino.")
            if finger in g["amostras"]:
                prior=g["amostras"][finger]
                if prior["voz"]!=ident:raise ValueError("A amostra já pertence a outra voz; revise a identidade.")
                if not (self.root/"audio"/(finger+".wav")).is_file():store_audio(self.root/"audio"/(finger+".wav"),y)
                return {"id":ident,"duplicada":True}
            self.root.mkdir(parents=True,exist_ok=True)
            store_audio(self.root/"audio"/(finger+".wav"),y)
            g["vozes"].setdefault(ident,{"nome":nome})
            g["amostras"][finger]={"voz":ident,"tipo":tipo,"frase":phrase,"comando":command,"origem":str(source)[:250],**feat}
            g["arestas"].append({"de":ident,"relacao":"possui_amostra","para":finger})
            if phrase:
                key="frase:"+phrase;g["nos_palavras"].setdefault(key,{"texto":phrase,"tipo":"frase","exemplos":[]})
                g["nos_palavras"][key]["exemplos"].append(finger)
                g["arestas"].append({"de":finger,"relacao":"som_da_frase","para":key})
            if command:g["arestas"].append({"de":finger,"relacao":"exemplo_de_comando","para":"comando:"+command})
            for i,(word,seq) in enumerate(word_data):
                key="palavra:"+word;node=g["nos_palavras"].setdefault(key,{"texto":word,"tipo":"palavra","exemplos":[]})
                if len(node["exemplos"])>=30:continue
                clipid=f"{finger}:{i}"
                node["exemplos"].append({"id":clipid,"sequencia":seq,"voz":ident})
                g["arestas"].append({"de":finger,"relacao":"contém_som_de","para":key,"amostra":clipid})
            salvar_json(self.path,g)
        return {"id":ident,"duplicada":False}
    def evaluate(self,y,expected,tipo="fala"):
        finger=fingerprint(y)
        with LOCK:
            g=self.load()
            if expected not in g["vozes"]:raise ValueError("Selecione a voz verdadeira da amostra inédita.")
            if finger in g["amostras"] or finger in g.get("avaliacoes",{}):raise ValueError("A avaliação exige uma gravação inédita, diferente do treino e dos testes anteriores.")
            known={s["voz"] for s in g["amostras"].values() if s["tipo"]==tipo}
            if expected not in known or len(known)<2:raise ValueError("Cadastre exemplos de pelo menos duas vozes do mesmo tipo antes de avaliar.")
            result=self.recognize(y,expected,tipo)
            predicted=result["vozes_candidatas"][0]["id"] if result["vozes_candidatas"] else None
            record={"esperada":expected,"prevista":predicted,"acertou":predicted==expected,"tipo":tipo}
            g.setdefault("avaliacoes",{})[finger]=record;salvar_json(self.path,g)
            return {**result,"avaliacao":record,"aviso":"Acerto observado em amostra inédita; não é probabilidade de identidade nem autenticação."}
    def recognize(self,y,voice=None,tipo="fala"):
        f=features(y)
        with LOCK:g=self.load()
        ranked=[];commands={}
        for ident,profile in g["vozes"].items():
            samples=[s for s in g["amostras"].values() if s["voz"]==ident and s["tipo"]==tipo]
            if samples:
                distances=sorted(distance(f["timbre"],s["timbre"]) for s in samples)
                ranked.append({"id":ident,"nome":profile["nome"],"distancia":round(sum(distances[:3])/min(3,len(distances)),5),"amostras":len(samples)})
            if voice==ident:
                for s in samples:
                    if s.get("comando"):
                        v=dtw(f["sequencia"],s["sequencia"]);key=s["comando"]
                        commands[key]=min(v,commands.get(key,float("inf")))
        ranked.sort(key=lambda x:x["distancia"])
        candidates=sorted(({"comando":k,"distancia":round(v,5)} for k,v in commands.items()),key=lambda x:x["distancia"])
        return {"vozes_candidatas":ranked[:5],"comandos_candidatos":candidates[:5],"confianca":"não calibrada",
                "executado":False,"aviso":"Comparação acústica direta, sem ASR. Distância menor indica maior semelhança nesta régua experimental; não comprova identidade nem autoriza comandos."}

def registrar(app,root,ffmpeg):
    from flask import request,jsonify,send_from_directory
    graph=Graph(root)
    @app.get("/api/treino/vozes/audio/<name>")
    def audio(name):
        if not re.fullmatch(r"[0-9a-f]{64}\.wav",name):return jsonify(erro="Arquivo inválido."),404
        return send_from_directory(graph.root/"audio",name)
    @app.get("/api/treino/vozes")
    def listar():return jsonify(graph.summary())
    @app.post("/api/treino/vozes/amostra")
    def amostra():
        if request.form.get("autorizado")!="true":return jsonify(erro="Confirme autorização para a amostra."),400
        try:
            f=request.files.get("audio")
            if not f:raise ValueError("Selecione uma gravação.")
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/"audio";f.save(path)
                if path.stat().st_size>20*1024*1024:raise ValueError("Use um arquivo de até 20 MB.")
                y=decode(ffmpeg(),path)
                if request.form.get("acao")=="avaliar":
                    return jsonify(graph.evaluate(y,request.form.get("voz"),request.form.get("tipo","fala")))
                if request.form.get("acao")=="reconhecer":
                    return jsonify(graph.recognize(y,request.form.get("voz"),request.form.get("tipo","fala")))
                result=graph.add(request.form.get("nome",""),y,request.form.get("tipo","fala"),request.form.get("frase",""),request.form.get("comando",""),f.filename)
                return jsonify(**result,**graph.summary())
        except Exception as exc:return jsonify(erro=str(exc)[:400]),400
    return graph
