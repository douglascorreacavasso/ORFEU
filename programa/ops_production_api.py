"""Production consultive API; no remote execution of registered motors."""
from flask import Blueprint,jsonify,request,send_from_directory
from pathlib import Path
from ops_ranker import ContractError
def blueprint(store):
 bp=Blueprint("orfeu_ops_production",__name__,url_prefix="/api/ops-production")
 @bp.get("/panel")
 def panel():return send_from_directory(Path(__file__).parent/"web","ops_production_panel.html")
 @bp.get("/panel.js")
 def panel_js():return send_from_directory(Path(__file__).parent/"web","ops_production_panel.js")
 @bp.post("/<action>")
 def dispatch(action):
  if request.remote_addr not in ("127.0.0.1","::1") or request.host.split(":")[0] not in ("127.0.0.1","localhost") or request.headers.get("Origin")!="http://"+request.host:return jsonify(ok=False,error="loopback origin required"),403
  if request.content_length is None or request.content_length>100000:return jsonify(ok=False,error="bounded JSON required"),413
  if not request.is_json:return jsonify(ok=False,error="JSON required"),415
  try:
   b=request.get_json();spec={"status":set(),"recommend":{"metrics"},"feedback":{"event","receipt_id","label","split","confirm"},"invalidate":{"receipt_id","confirm"}}
   if action not in spec:return jsonify(ok=False,error="unknown consultive operation"),404
   if type(b) is not dict or set(b)!=spec[action]:raise ContractError("typed fields required")
   result=store.invalidate_recipe(**b) if action=="invalidate" else getattr(store,action)(**b)
   return jsonify(ok=True,**result)
  except (ContractError,ValueError,KeyError,TypeError,OSError):return jsonify(ok=False,error="contract or integrity rejected"),422
 return bp
