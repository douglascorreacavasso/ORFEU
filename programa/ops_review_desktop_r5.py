"""Opt-in real operational graph and metadata review; no automatic ingest or learning."""
import os,json,pathlib,sys,atexit,uuid
from flask import request,jsonify
def flags(root):
    try:
        p=pathlib.Path(root).resolve()/"r5_features.json"
        if not p.is_file() or p.is_symlink() or p.stat().st_size>4096:return {}
        j=json.loads(p.read_text(encoding="utf-8-sig"))
        return j if j.get("schema")=="orfeu-r5-features/1" else {}
    except (OSError,ValueError,TypeError,AttributeError,UnicodeError):return {}
def register_ops_review(app,root):
    root=pathlib.Path(root).resolve();f=flags(root)
    if f.get("ops_cognitive") is True:
        os.environ["ORFEU_OPS_COGNITIVE"]="1"
        try:
            from ops_production_mount import mount_production_ops
            from ops_receipt_adapter import run_receipt_summary
            catalog=pathlib.Path(__file__).resolve().parent
            if getattr(sys,"frozen",False):catalog=catalog/"ops_contract_catalog"
            graph=mount_production_ops(app,root,catalog)
            if graph is not None:
                app.extensions["orfeu_ops_production_store"]=graph
                atexit.register(graph.close)
                @app.post("/api/r5/ops/verify-receipt")
                def verify_receipt():
                    if request.remote_addr!="127.0.0.1" or request.headers.get("Origin")!=request.host_url.rstrip("/"):return jsonify(error="origin"),403
                    if request.content_length is None or request.content_length>1024 or request.get_json(silent=True)!={"confirmed":True}:return jsonify(error="Explicit confirmation required"),400
                    from rms_status_r5 import config
                    try:
                        pin=config(root)["r4"]["sha256"].lower()
                        result=run_receipt_summary(graph,"review-"+uuid.uuid4().hex,root,pin)
                        r=result["receipt"]
                        return jsonify(ok=r.get("status")=="verified",receipt=r,available=True)
                    except Exception:return jsonify(error="Recibo autorizado nao verificavel"),422
        except Exception:
            app.logger.warning("Grafo operacional opcional indisponivel; legado preservado.")
    if f.get("library_review") is True:
        os.environ["ORFEU_LIBRARY_REVIEW"]="1"
        try:
            from biblioteca_revisao import ReviewStore,registrar
            folder=root/"dados_aprendizado"/"biblioteca_revisao"
            if folder.is_symlink() or not folder.resolve().is_relative_to(root):raise ValueError("root")
            store=ReviewStore(folder,enabled=True)
            registrar(app,store);app.extensions["orfeu_library_review_store"]=store
        except Exception:
            app.logger.warning("Revisao de metadados opcional indisponivel; biblioteca original preservada.")
