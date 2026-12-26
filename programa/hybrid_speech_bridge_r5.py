"""Canonical queue bridge to pinned local stock speech runtime; no models bundled."""
import hashlib,json,os,pathlib,re,subprocess,sys,threading,time
from hybrid_speech import Engine,STOCK,PINS,canonical,digest,guard,register
from roteiro_draft_r5 import validate
from fila import enfileirar,status as fila_status
LOCK=threading.Lock()
HEX=re.compile(r"^[0-9a-f]{64}$")
JOB=re.compile(r"^[0-9a-f]{12}$")
class SpeechBridge:
    def __init__(self,cfg,root):
        self.root=pathlib.Path(root).resolve()
        self.python=pathlib.Path(cfg["python"]);self.models=pathlib.Path(cfg["models"])
        self.pin=cfg["python_sha256"]
        if not self.python.is_absolute() or not self.models.is_absolute() or self.python.is_symlink() or not self.python.is_file() or not HEX.fullmatch(self.pin) or digest(self.python)!=self.pin:raise ValueError("runtime")
        self.out=self.root/"hybrid_speech_results"
        if self.out.is_symlink() or self.out.resolve().parent!=self.root:raise ValueError("output")
        self.out.mkdir(exist_ok=True)
        self.engine=Engine(self.models,self.out)
        for k in STOCK:self.engine.pins(k)
        self.worker=pathlib.Path(__file__).resolve().parent/("speech_worker_src/hybrid_speech_worker.py" if getattr(sys,"frozen",False) else "hybrid_speech_worker.py")
        if not self.worker.is_file() or self.worker.is_symlink():raise ValueError("worker")
        if digest(self.worker.parent/"hybrid_speech.py")!="aac717a3b9aa291182065e630868062bc616019c24800053d6ef3afdd344c285":raise ValueError("worker pin")
        self.jobs=set()
    def validate_request(self,b):
        if type(b) is not dict or set(b)!={"draft","profiles","confirmed_original_dialogue"} or b["confirmed_original_dialogue"] is not True:raise ValueError("Confirme dialogo original falado.")
        d=validate(b["draft"]);p=b["profiles"]
        if not 1<=len(d["segments"])<=12 or sum(len(s["voices"]) for s in d["segments"])>24 or d["learn_intent"] or any(not s["text"].strip() or len(s["text"])>250 or s["end"]>90 or s["marks"] for s in d["segments"]):raise ValueError("Marcas intra-linha, aprendizado ou roteiro fora dos limites nao homologados.")
        if type(p) is not dict or set(p)!={v["id"] for v in d["voices"]}:raise ValueError("Perfil explicito por voz.")
        for x in p.values():
            if type(x) is not dict or set(x)!={"stock","length_scale","variation","gain"} or x["stock"] not in STOCK:raise ValueError("Voz stock autorizada apenas.")
            for k,lo,hi in (("length_scale",.75,1.4),("variation",.3,.8),("gain",.2,1)):
                if type(x[k]) not in (float,int) or not lo<=x[k]<=hi:raise ValueError("Parametro fora dos limites.")
        if len(canonical(b))>65536:raise ValueError("size")
        return b
    def verified_receipt(self,job):
        if not HEX.fullmatch(job):raise ValueError("job")
        dest=self.out/job;p=dest/"receipt.json"
        if dest.is_symlink() or dest.resolve().parent!=self.out or p.is_symlink() or not p.is_file() or p.stat().st_size>262144:raise ValueError("receipt")
        r=json.loads(p.read_text(encoding="utf8"))
        if r.get("job")!=job or hashlib.sha256(canonical(r["contract"])).hexdigest()!=job or r["contract"].get("speech_only") is not True:raise ValueError("receipt")
        expected={s["id"]+"-"+v+".wav" for s in r["contract"]["draft"]["segments"] for v in s["voices"]}|{"speech-only.wav"}
        if set(r["files"])!=expected:raise ValueError("files")
        for name,pin in r["files"].items():
            f=dest/name
            if not HEX.fullmatch(pin) or f.is_symlink() or not f.is_file() or f.resolve().parent!=dest or digest(f)!=pin:raise ValueError("hash")
        return r
    def _worker(self,ctx,b):
        ctx.checar_cancelamento()
        ctx.progresso(0,"Verificando perfis stock e runtime local")
        guard()
        with LOCK:
            if digest(self.python)!=self.pin:raise RuntimeError("Runtime alterado")
            for k in STOCK:self.engine.pins(k)
            env=os.environ.copy();env.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="",PYTHONNOUSERSITE="1",PYTHONUTF8="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
            ctx.checar_cancelamento();ctx.progresso(0,"Worker Piper local: gerando somente fala original confirmada; percentual individual indisponivel")
            run=subprocess.run([str(self.python),"-B",str(self.worker),str(self.models),str(self.out)],input=canonical(b),stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,cwd=self.worker.parent,timeout=300,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            if run.returncode!=0:raise RuntimeError("Worker local bloqueado; nenhum sucesso presumido")
            j=json.loads(run.stdout.decode("utf8").splitlines()[-1]);r=j["receipt"]
            own=self.verified_receipt(r["job"])
            if own["contract"]["draft"]!=b["draft"] or own["contract"]["profiles"]!=b["profiles"]:raise RuntimeError("Recibo divergente")
            ctx.checar_cancelamento()
            return {"job":r["job"],"lines":own["lines"],"files":own["files"],"overlaps":own["overlaps"],"sample_rate":own["sample_rate"],"mix_frames":own["mix_frames"],"deduplicated":r.get("deduplicated",False),"speech_only":True,"verified":True}
    def enqueue(self,b):
        self.validate_request(b);jid=enfileirar("Fala stock original (hibrido)",self._worker,b);self.jobs.add(jid);return jid
    def render(self,draft,profiles,confirmed):
        # Contract direct endpoint also uses the real existing serial queue.
        jid=self.enqueue({"draft":draft,"profiles":profiles,"confirmed_original_dialogue":confirmed})
        for _ in range(1500):
            j=fila_status(jid)
            if j.get("estado")=="ok":return {**self.verified_receipt(j["resultado"]["job"]),"deduplicated":j["resultado"]["deduplicated"]}
            if j.get("estado") in ("erro","cancelado"):raise RuntimeError("Worker bloqueado")
            time.sleep(.2)
        raise RuntimeError("Fila ainda nao concluiu; consulte estado real")
def register_speech(app,root):
    from flask import jsonify,request,send_file
    root=pathlib.Path(root).resolve();path=root/"r5_speech_runtime.json"
    bridge=None;reason="Runtime stock nao autorizado/configurado."
    try:
        if path.is_file() and not path.is_symlink() and path.stat().st_size<=16384:
            c=json.loads(path.read_text(encoding="utf-8-sig"))
            if c.get("schema")=="orfeu-hybrid-speech-local/1" and c.get("enabled") is True:
                bridge=SpeechBridge(c,root)
                os.environ["ORFEU_HYBRID_SPEECH"]="1";register(app,bridge);reason=None
    except Exception:
        bridge=None;reason="Runtime, pino ou modelos indisponiveis; nenhum fallback."
    @app.get("/api/r5/speech/capabilities")
    def speech_capabilities():
        return jsonify(available=bridge is not None,reason=reason,profiles=list(STOCK) if bridge else [],supported_marks=False,training=False,scope="Fala original stock, sem musica; pronuncia nao homologada.")
    if bridge is None:return None
    @app.post("/api/r5/speech/enqueue")
    def speech_enqueue():
        if request.remote_addr!="127.0.0.1" or request.headers.get("Origin")!=request.host_url.rstrip("/"):return jsonify(error="origin"),403
        if not request.is_json or request.content_length is None or request.content_length>65536:return jsonify(error="size"),413
        try:return jsonify(job_id=bridge.enqueue(request.get_json())),202
        except (ValueError,TypeError,KeyError):return jsonify(error="Contrato, marcas ou autorizacao recusados."),400
    @app.get("/api/r5/speech/job/<jid>")
    def speech_job(jid):
        if not JOB.fullmatch(jid) or jid not in bridge.jobs:return jsonify(error="unknown"),404
        return jsonify(fila_status(jid))
    @app.get("/api/r5/speech/export/<job>/<name>")
    def speech_export(job,name):
        if request.remote_addr!="127.0.0.1":return jsonify(error="local"),403
        try:
            r=bridge.verified_receipt(job)
            if name not in r["files"]:raise ValueError("file")
            return send_file(bridge.out/job/name,as_attachment=True,download_name=name)
        except (ValueError,KeyError,OSError,TypeError):return jsonify(error="receipt invalid"),404
    app.extensions["orfeu_speech_stock"]=bridge
    return bridge
