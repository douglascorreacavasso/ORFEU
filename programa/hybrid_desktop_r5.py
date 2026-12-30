from mining_storage import roots as artifact_roots
"""Canonical desktop adapter for the opt-in DSP sidecar; no HTTP source grants."""
import json
import os
import pathlib
import secrets
import threading

SERVICE = None
LOCK = threading.Lock()

def configure(root):
    # Explicit environment or local owner-approved feature manifest. Default off.
    path=pathlib.Path(root).resolve()/"r5_features.json"
    if not path.is_file() or path.is_symlink():
        return
    try:
        if path.stat().st_size>4096:raise ValueError("size")
        d=json.loads(path.read_text(encoding="utf-8-sig"))
        if d.get("schema")!="orfeu-r5-features/1" or type(d.get("hybrid_dsp")) is not bool:
            raise ValueError("schema")
        os.environ["ORFEU_HYBRID_DSP"]="1" if d["hybrid_dsp"] else "0"
    except (OSError,ValueError,TypeError,AttributeError,UnicodeError):
        os.environ["ORFEU_HYBRID_DSP"]="0"

def guard():
    import psutil
    from hybrid_dsp_registry import Unavailable
    if psutil.virtual_memory().available<8*2**30 or psutil.cpu_percent(interval=.15)>=65:
        raise Unavailable("Recursos ocupados: tente novamente quando CPU/RAM permitirem.")

def register_desktop(app,root):
    global SERVICE
    from hybrid_dsp_registry import Router,SourceRegistry,Service,register,enabled
    configure(root)
    if not enabled():
        return {"registered":False,"reason":"feature_disabled"}
    root=pathlib.Path(root).resolve()
    source=root/"gerados";out=root/"hybrid_dsp_results"
    if not source.is_dir() or source.is_symlink() or source.resolve().parent!=root:
        return {"registered":False,"reason":"authorized_source_root_unavailable"}
    if out.is_symlink() or out.resolve().parent!=root:
        return {"registered":False,"reason":"output_root_invalid"}
    class GuardedService(Service):
        def spectral(self,*args,**kwargs):
            from threadpoolctl import threadpool_limits
            guard()
            with threadpool_limits(limits=1):
                return super().spectral(*args,**kwargs)
        def eq(self,*args,**kwargs):
            from threadpoolctl import threadpool_limits
            guard()
            with threadpool_limits(limits=1):
                return super().eq(*args,**kwargs)
    # Preserve exact canonical callables; no route replacement.
    legacy={r.rule:app.view_functions[r.endpoint] for r in app.url_map.iter_rules()
            if r.rule in ("/api/qualidade/analisar","/api/qualidade/importar","/api/arranjo/fx_catalogo")}
    try:
        import threadpoolctl
        with LOCK:
            if app.extensions.get("orfeu_hybrid_dsp"):return {"registered":True,"idempotent":True}
            service=GuardedService(SourceRegistry(source,additional_roots=artifact_roots(root,'gerados')[1:]),out,Router(legacy))
            result=register(app,service)
            if result.get("registered"):
                SERVICE=service
                from ops_review_desktop_r5 import flags
                if flags(root).get("hybrid_multiband") is True:
                    try:
                        os.environ["ORFEU_HYBRID_MULTIBAND"]="1"
                        from hybrid_multiband import Service as MultiService,register as register_multi
                        class GuardedMulti(MultiService):
                            def render(self,*args,**kwargs):
                                from threadpoolctl import threadpool_limits
                                guard()
                                with threadpool_limits(limits=1):
                                    return super().render(*args,**kwargs)
                        register_multi(app,GuardedMulti(service))
                    except Exception:
                        os.environ["ORFEU_HYBRID_MULTIBAND"]="0"
                        app.logger.warning("Compressor multibanda opcional indisponivel.")
                from separation_desktop_r5 import register_separation
                register_separation(app,root,service)
                from flask import jsonify
                @app.get("/api/r5/dsp-capabilities")
                def dsp_caps():
                    return jsonify(multiband=app.extensions.get("orfeu_multiband") is True and os.getenv("ORFEU_HYBRID_MULTIBAND")=="1")

        return result
    except Exception:
        app.logger.warning("DSP opcional indisponivel; rotas legadas mantidas.")
        return {"registered":False,"reason":"optional_driver_unavailable"}

class NativeDSPApi:
    """Only owner interaction in a native dialog can authorize a source."""
    def select_temporal_source(self):
        from temporal_desktop_r5 import select_temporal_source
        return select_temporal_source()
    def select_hybrid_source(self):
        from hybrid_dsp_registry import enabled,sha
        import webview
        service=SERVICE
        if not enabled() or service is None or not webview.windows:
            return {"ok":False,"reason":"Motor opcional indisponivel."}
        try:
            window=webview.windows[0]
            selected=window.create_file_dialog(webview.FileDialog.OPEN,directory=str(service.registry.root),
                 allow_multiple=False,file_types=("Audio WAV/FLAC (*.wav;*.flac)",))
            if not selected or len(selected)!=1:return {"ok":False,"reason":"Selecao cancelada."}
            path=pathlib.Path(selected[0]);p=path.resolve()
            if path.is_symlink() or not p.is_relative_to(service.registry.root) or p.suffix.lower() not in (".wav",".flac") or not p.is_file() or p.stat().st_size>160*1024*1024:
                return {"ok":False,"reason":"Escolha WAV/FLAC previamente importado na biblioteca local (Gerados); outros caminhos nao sao autorizados."}
            if not window.create_confirmation_dialog("Autorizar fonte DSP",f"Autoriza analisar e, somente apos outra confirmacao, editar uma copia de {p.name}? O original permanece intacto."):
                return {"ok":False,"reason":"Autorizacao cancelada."}
            guard()
            digest=sha(p)
            # Stable ID for identical session source, no file path exposed to HTTP.
            import hashlib
            source_id="local-"+hashlib.sha256((digest+str(p.relative_to(service.registry.root))).encode("utf8")).hexdigest()[:40]
            with service.lock:
                service.registry.register(source_id,p,digest,authorized=True)
            return {"ok":True,"source_id":source_id,"name":p.name,"sha256":digest}
        except Exception:
            return {"ok":False,"reason":"Fonte nao autorizada ou recurso indisponivel."}
