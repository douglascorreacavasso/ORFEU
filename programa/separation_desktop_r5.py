from mining_storage import output_root
"""Local opt-in external separation jobs; no ingestion, media scan or auto-run."""
import os,pathlib,json,re
from ops_review_desktop_r5 import flags
def register_separation(app,root,service):
    if flags(root).get("hybrid_separation") is not True:return None
    from flask import request,jsonify
    from separation_external_adapter import Adapter,register,Unavailable
    root=pathlib.Path(root).resolve();p=root/"r5_speech_runtime.json"
    try:
        if not p.is_file() or p.is_symlink() or p.stat().st_size>16384:return None
        cfg=json.loads(p.read_text(encoding="utf-8-sig"));rt=pathlib.Path(cfg["python"]).parent.parent
        legacy=root/"hybrid_separation_jobs"
        if legacy.is_symlink() or legacy.resolve().parent!=root:raise ValueError("output")
        legacy.mkdir(exist_ok=True)
        out=output_root(root,'hybrid_separation_jobs')
        worker=pathlib.Path(__file__).resolve().parent/"separation_worker_src"
        adapter=Adapter(service.registry,out,worker,rt,legacy_jobs=legacy)
        os.environ["ORFEU_HYBRID_SEPARATION"]="1"
        # Register exact sidecar handlers on a temporary Flask map to avoid generic
        # endpoint names (status/run/job) colliding with the canonical backend.
        from flask import Flask
        side=Flask("orfeu_separation_sidecar")
        register(side,adapter)
        routes=[r for r in side.url_map.iter_rules() if r.rule.startswith("/api/hybrid-separation/")]
        if {r.rule for r in routes}&{r.rule for r in app.url_map.iter_rules()}:raise ValueError("route collision")
        for r in routes:app.add_url_rule(r.rule,endpoint="orfeu_separation_"+r.endpoint,view_func=side.view_functions[r.endpoint],methods=list(r.methods-{"HEAD","OPTIONS"}))
        app.extensions["orfeu_separation_adapter"]=adapter
        jobs=set()
        @app.post("/api/r5/separation/enqueue")
        def sep_enqueue():
            if request.remote_addr!="127.0.0.1" or request.headers.get("Origin")!=request.host_url.rstrip("/"):return jsonify(error="origin"),403
            if not request.is_json or request.content_length is None or request.content_length>4096:return jsonify(error="size"),422
            try:
                b=request.get_json()
                if type(b) is not dict or set(b)!={"source_id","operation","confirmed"}:raise ValueError("schema")
                jid=adapter.submit(**b);jobs.add(jid);return jsonify(job=jid),202
            except (ValueError,TypeError,OSError,Unavailable):return jsonify(error="Fonte, autorizacao ou worker indisponivel."),422
        @app.get("/api/r5/separation/job/<job>")
        def sep_job(job):
            if request.remote_addr!="127.0.0.1" or job not in jobs or not re.fullmatch(r"[0-9a-f]{64}",job):return jsonify(error="unknown"),404
            try:
                state=adapter.state(job)
                if state["state"]=="completed":
                    d=adapter.job_dir(job);req=json.loads((d/"request.json").read_bytes());state["receipt"]=adapter.verify(d,req)
                return jsonify(state)
            except (ValueError,OSError,Unavailable,KeyError):return jsonify(error="job unavailable"),422
        return adapter
    except Exception as e:
        app.logger.warning('Separacao adapter: %s',type(e).__name__)
        os.environ["ORFEU_HYBRID_SEPARATION"]="0";app.logger.warning("Separacao opcional indisponivel.")
        return None
