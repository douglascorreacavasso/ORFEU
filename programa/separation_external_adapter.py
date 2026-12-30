from mining_storage import locate_in_roots, source_root
"""Frozen-safe external runtime adapter. Host never imports torch/demucs/ONNX."""
import os,json,hashlib,threading,time,subprocess,sys,concurrent.futures,queue
from pathlib import Path
def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def atomic(p,x):
    t=p.with_suffix(".tmp");t.write_bytes(canon(x));os.replace(t,p)
WORKER_PINS={"hybrid_dsp_registry.py":"1dc5eafc72b219de687f4c38d3be49b7a0172623e298ab578625b8d7e4e5bed1","hybrid_eq3.py":"59edc9fe95658455d26909bbfe1ad8d20a0f9262fd58162e514ee230d6783826","hybrid_spectral.py":"270909e82f2d97a48d4f08c22298a939f19701c7992f6d0db1f4575e8df6db2f","hybrid_separation.py":"b9833db7d8f991a394f308821d87e2d95ee0c057b00d42e9c2641c38f61fb4d7","separation_worker.py":"d66ea38949370e84a73f5af1d3677734ed6680bf66a7e984e25af97ec434f09c","separation_server.py":"2a640701f14eb2fca47f46d89fe9f97f9c4807e0ab3d2df90a008e8a271352fa"}
RUNTIME_PINS={"Scripts/python.exe":"f0cba99a51c7a0660476fa35347be05c94389a8cb9e41476394f714e7e200064","pyvenv.cfg":"7b18ee66eb19fc17b3aa442e4176a36332f268eaba5c2a1e2b94a71ec7c66f82","Lib/site-packages/demucs/states.py":"7e4dd454714d308f3c65a855586ed688702e6a51c714b44a75955bd89f3e0310","Lib/site-packages/demucs/apply.py":"5a7a379ff5a554537ac32aa6f5af558ae137ee745ada2fbef843008b914eda8f","Lib/site-packages/faster_whisper/vad.py":"37a9c774aefdd3162d936b896c8dcf5571b2ed938d65bffecfd631770049a18d"}
DEM="34c22ccb381c6f9fdbf324f04e1e2fe21aaaf293f5ded163a162697ff9a02ddd"
VAD="4cbf549b8326f60f80f2536d9eefeb450a9abe83365a098031c89719f1be17d2"
LABELS={"vocals.wav","drums.wav","bass.wav","guitar.wav","piano.wav","other.wav"}
class Unavailable(RuntimeError):pass
class SemServidor(RuntimeError):pass
def valid(p,h):
    return p.is_file() and not p.is_symlink() and sha(p)==h
class Adapter:
    def __init__(self,registry,jobs_root,worker_dir,runtime_root,legacy_jobs=None):
        self.registry=registry;self.jobs=Path(jobs_root).resolve(strict=True);self.worker=Path(worker_dir).resolve(strict=True);self.venv=Path(runtime_root).resolve(strict=True)
        self.job_roots=tuple(dict.fromkeys([Path(legacy_jobs).resolve()] if legacy_jobs is not None else []))+(() if legacy_jobs is not None and Path(legacy_jobs).resolve()==self.jobs else (self.jobs,))
        if any(j.is_relative_to(r) or r.is_relative_to(j) for j in self.job_roots for r in getattr(registry,'roots',(registry.root,))):raise ValueError("separate output root")
        self.runpath=self.venv/"Scripts/python.exe"
        self.lock=threading.RLock();self.pool=concurrent.futures.ThreadPoolExecutor(max_workers=1,thread_name_prefix="orfeu-separation");self.futures={}
        self.servidor=None;self.sem_servidor=False
    def job_dir(self,key):
        return locate_in_roots(self.job_roots,key,required=False)
    def status(self):
        en=os.getenv("ORFEU_HYBRID_SEPARATION")=="1"
        pinned=en and all(valid(self.worker/n,h) for n,h in WORKER_PINS.items()) and all(valid(self.venv/n,h) for n,h in RUNTIME_PINS.items())
        vad=pinned and valid(self.venv/"Lib/site-packages/faster_whisper/assets/silero_vad_v6.onnx",VAD)
        dem=pinned and valid(Path.home()/".cache/torch/hub/checkpoints/5c90dfd2-34c22ccb.th",DEM)
        return {"schema":"orfeu.hybrid.separation-status/1","enabled":en,"vad_local":vad,"demucs_local":dem,"device":"cpu","external_runtime_pinned":bool(pinned),"runtime_version_checked_in_worker":True,"manual_fallback":"Selecao manual A/B/E existente, sem inventar stems.","scope":"Disponibilidade de arquivos pinados, runtime verificado na tarefa; nao certifica qualidade."}
    def state(self,job_id):
        if not isinstance(job_id,str) or len(job_id)!=64 or any(c not in "0123456789abcdef" for c in job_id):raise ValueError("job id")
        d=self.job_dir(job_id)
        if d.is_symlink():raise ValueError("job symlink")
        r=json.loads((d/"status.json").read_bytes())
        # No fake running after server restart.
        if r.get("state") in ("queued","running") and job_id not in self.futures:
            return {**r,"state":"interrupted","reason":"host restarted; no running claim"}
        return r
    def verify(self,d,request):
        if d.is_symlink() or (d/"worker-result.json").is_symlink():raise ValueError("result link")
        w=json.loads((d/"worker-result.json").read_bytes())
        r=w["result"];contract={"schema":1,"source_sha256":request["source_sha256"],"operation":request["operation"],"model_sha256":DEM if request["operation"]=="demucs" else VAD,"device":"cuda" if request["operation"]=="demucs" and w.get("actual_device")=="cuda" else "cpu"}
        key=hashlib.sha256(canon(contract)).hexdigest()
        result_dir=d/"result"/("separation-"+key)
        if result_dir.is_symlink() or r.get("contract")!=contract or r.get("id")!=key or w.get("job")!=request["id"] or w.get("actual_device")!=contract["device"] or r.get("source_preserved") is not True:raise ValueError("receipt mismatch")
        if r.get("receipt_sha256")!=hashlib.sha256(canon({k:v for k,v in r.items() if k!="receipt_sha256"})).hexdigest():raise ValueError("receipt digest")
        disk=json.loads((result_dir/"receipt.json").read_bytes())
        if disk!=r:raise ValueError("receipt readback")
        expected=LABELS if request["operation"]=="demucs" else set()
        if set(r["files"])!=expected or any(not valid(result_dir/f,h) for f,h in r["files"].items()):raise ValueError("output hash")
        return r
    def submit(self,source_id,operation,confirmed):
        if confirmed is not True or operation not in ("vad","demucs"):raise ValueError("confirmed authorized analysis")
        if not self.status()[operation+"_local"]:raise Unavailable("runtime/checkpoint unavailable")
        row=self.registry.get(source_id); key=hashlib.sha256(canon({"source_sha256":row["sha"],"operation":operation,"worker":WORKER_PINS["separation_worker.py"]})).hexdigest()
        d=self.job_dir(key)
        req={"schema":1,"id":key,"source_id":source_id,"source_root":str(source_root(self.registry,row['path'])),"source_path":str(row["path"]),"source_sha256":row["sha"],"operation":operation,"confirmed":True}
        with self.lock:
            if key in self.futures and not self.futures[key].done():return key
            if d.exists():
                if d.is_symlink():raise ValueError("job link")
                old=json.loads((d/"request.json").read_bytes())
                if old!=req:raise ValueError("job provenance conflict")
                if self.state(key)["state"]=="completed":
                    self.verify(d,req);return key
                raise Unavailable("partial/failed job quarantined; no automatic replay")
            if sum(not f.done() for f in self.futures.values())>=4:raise Unavailable("queue full")
            d.mkdir();(d/"request.json").write_bytes(canon(req))
            atomic(d/"status.json",{"job":key,"state":"queued","operation":operation,"queued_at":time.time(),"actual_worker_alive":False})
            self.futures[key]=self.pool.submit(self._execute,d,req)
            return key
    def _abrir_servidor(self):
        """Um processo para muitos trechos. Se ele não abrir, o modo antigo (um processo por trecho) continua valendo."""
        p=self.servidor
        if p is not None and p.poll() is None:return p
        env={k:v for k,v in os.environ.items() if not k.upper().startswith("PYTHON")}
        env.update(ORFEU_HYBRID_SEPARATION="1",OMP_NUM_THREADS="4",MKL_NUM_THREADS="4",OPENBLAS_NUM_THREADS="4",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
        with (self.jobs/"servidor.log").open("wb") as log:
            p=subprocess.Popen([str(self.runpath),"-I","-B","-u","-X","utf8",str(self.worker/"separation_server.py")],cwd=str(self.worker),env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,
                               text=True,encoding="utf8",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),shell=False)
        p.respostas=queue.Queue()
        def ler():
            for linha in p.stdout:p.respostas.put(linha)
            p.respostas.put(None)
        threading.Thread(target=ler,daemon=True).start()
        try:pronto=json.loads(p.respostas.get(timeout=90) or "{}").get("pronto")
        except (queue.Empty,ValueError):pronto=False
        if not pronto:
            p.kill();p.wait();self.sem_servidor=True;raise SemServidor()
        self.servidor=p;return p
    def _pelo_servidor(self,d,req,state):
        for tentativa in (0,1):
            p=self._abrir_servidor()
            try:p.stdin.write(str(d)+"\n");p.stdin.flush()
            except OSError:         # fechou por ociosidade entre um pedido e outro
                self.servidor=None;continue
            deadline=time.monotonic()+(180 if req["operation"]=="demucs" else 90)
            while True:
                state("running",actual_worker_alive=True,pid=p.pid)
                try:linha=p.respostas.get(timeout=.5)
                except queue.Empty:
                    if time.monotonic()>deadline:
                        p.kill();p.wait();self.servidor=None;(d/"worker.log").touch();return 124
                    continue
                if linha is None:       # o processo terminou no meio
                    rc=p.wait();self.servidor=None;break
                r=json.loads(linha)
                if r.get("job")==req["id"]:return r["rc"]
            if (d/"worker.log").exists():return rc or 1
        raise SemServidor()
    def _execute(self,d,req):
        started=time.time();proc=None
        def state(s,**kw):atomic(d/"status.json",{"job":req["id"],"state":s,"operation":req["operation"],"elapsed_s":round(time.time()-started,3),"heartbeat":time.time(),**kw})
        try:
            if not self.status()[req["operation"]+"_local"]:raise Unavailable("pin drift")
            self.registry.get(req["source_id"])
            rc=None
            if not self.sem_servidor:
                try:rc=self._pelo_servidor(d,req,state)
                except SemServidor:pass
            if rc is None:
                env={k:v for k,v in os.environ.items() if not k.upper().startswith("PYTHON")}
                env.update(ORFEU_HYBRID_SEPARATION="1",CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
                with (d/"worker.log").open("xb") as log:
                    proc=subprocess.Popen([str(self.runpath),"-I","-B","-u",str(self.worker/"separation_worker.py"),str(d)],cwd=str(self.worker),env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),shell=False)
                    deadline=time.monotonic()+(180 if req["operation"]=="demucs" else 90)
                    while proc.poll() is None:
                        state("running",actual_worker_alive=True,pid=proc.pid)
                        if time.monotonic()>deadline:
                            proc.terminate();proc.wait(timeout=10);state("timeout",actual_worker_alive=False,reason="worker timeout");return
                        time.sleep(.25)
                rc=proc.returncode
            if rc==124:state("timeout",actual_worker_alive=False,reason="worker watchdog");return
            if rc!=0:raise Unavailable("worker exited nonzero")
            self.registry.get(req["source_id"]);self.verify(d,req)
            state("completed",actual_worker_alive=False,receipt_verified=True)
        except Exception as ex:
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:proc.wait(10)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
            state("blocked",actual_worker_alive=False,reason=type(ex).__name__)
    def run(self,source_id,operation,confirmed):
        row=self.registry.get(source_id);key=hashlib.sha256(canon({"source_sha256":row["sha"],"operation":operation,"worker":WORKER_PINS["separation_worker.py"]})).hexdigest()
        reused=(self.job_dir(key)/"status.json").is_file() and self.state(key)["state"]=="completed"
        job=self.submit(source_id,operation,confirmed)
        f=self.futures.get(job)
        if f is not None:f.result(timeout=750)
        d=self.job_dir(job);req=json.loads((d/"request.json").read_bytes())
        if self.state(job)["state"]!="completed":raise Unavailable("worker blocked; see job status")
        return {**self.verify(d,req),"reused":reused}
def register(app,adapter):
    if os.getenv("ORFEU_HYBRID_SEPARATION")!="1":return False
    from flask import request,jsonify
    paths={"/api/hybrid-separation/status","/api/hybrid-separation/run","/api/hybrid-separation/jobs/<job>"}
    if paths&{r.rule for r in app.url_map.iter_rules()}:raise ValueError("collision")
    def local():return request.remote_addr=="127.0.0.1" and request.host.split(":")[0]=="127.0.0.1"
    @app.get("/api/hybrid-separation/status")
    def status():return jsonify(adapter.status()) if local() else (jsonify(error="origin"),403)
    @app.get("/api/hybrid-separation/jobs/<job>")
    def job(job):
        if not local():return jsonify(error="origin"),403
        try:return jsonify(adapter.state(job))
        except (ValueError,OSError):return jsonify(error="unknown job"),404
    @app.post("/api/hybrid-separation/run")
    def run():
        if not local() or request.headers.get("Origin")!=request.host_url.rstrip("/"):return jsonify(error="origin"),403
        if not request.is_json or request.content_length is None or request.content_length>4096:return jsonify(error="size"),422
        try:
            b=request.get_json()
            if type(b) is not dict or set(b)!={"source_id","operation","confirmed"}:raise ValueError("schema")
            return jsonify(adapter.run(**b))
        except Unavailable:return jsonify(error="worker blocked; manual fallback"),503
        except (ValueError,TypeError,OSError):return jsonify(error="source/contract refused"),422
    return True


