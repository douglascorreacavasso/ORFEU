"""Local server-side install gate. Default disabled, never launches automatically."""
import pathlib,json
def register_rms_desktop(app,root):
    root=pathlib.Path(root).resolve();p=root/"r5_rms_control.json"
    try:
        if not p.is_file() or p.is_symlink() or p.stat().st_size>16384:return None
        c=json.loads(p.read_text(encoding="utf-8-sig"))
        fields={"schema","directory","plan_sha","worker_sha","python","python_sha","gate","gate_sha","version","installation_sha","enabled"}
        if set(c) not in (fields,fields|{'quarantine_sha'}) or c["schema"]!="orfeu-rms-control-local/1" or type(c["enabled"]) is not bool:raise ValueError("config")
        from rms_controle_r10 import Controller,registrar
        from rms_status_r5 import config
        ref=config(root).get("rms",{})
        if pathlib.Path(c["directory"]).resolve()!=pathlib.Path(ref["checkpoint"]).resolve().parent or c["plan_sha"]!=ref["plan_sha256"]:raise ValueError("queue pin")
        ctl=Controller(**{k:v for k,v in c.items() if k!="schema"})
        registrar(app,ctl);app.extensions["orfeu_rms_controller"]=ctl
        return ctl
    except Exception:
        app.logger.warning("Controlador RMS indisponivel; ponte somente leitura preservada.")
        return None
