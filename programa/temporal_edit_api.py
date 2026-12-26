from flask import Blueprint,jsonify,request
import threading
from temporal_edit import EditError,Transport,compile_plan,keys,ident,shahex,need
def blueprint(registry):
 bp=Blueprint("orfeu_temporal_edit",__name__,url_prefix="/api/temporal-edit")
 plans={};sessions={};lock=threading.RLock()
 @bp.post("/<action>")
 def dispatch(action):
  if request.remote_addr not in ("127.0.0.1","::1") or request.host.split(":")[0] not in ("127.0.0.1","localhost") or request.headers.get("Origin")!="http://"+request.host:return jsonify(ok=False,error="loopback origin required"),403
  if request.content_length is None or request.content_length>1000000:return jsonify(ok=False,error="bounded JSON required"),413
  if not request.is_json:return jsonify(ok=False,error="JSON required"),415
  try:
   spec={"compile":{"project"},"open":{"session","plan_sha"},"command":{"session","op","value"},"status":{"session"},"close":{"session"}}
   if action not in spec:return jsonify(ok=False,error="unknown action"),404
   b=request.get_json();keys(b,spec[action])
   with lock:
    if action=="compile":
     p=compile_plan(registry,b["project"]);h=p["plan_sha"];need(h in plans or len(plans)<32,"plan limit")
     plans[h]=p;result={"plan":p}
    elif action=="open":
     sid=ident(b["session"]);h=shahex(b["plan_sha"]);need(h in plans and sid not in sessions and len(sessions)<8,"session or plan unavailable")
     sessions[sid]=Transport(registry,plans[h]);result=sessions[sid].status()
    else:
     sid=ident(b["session"]);need(sid in sessions,"session unknown")
     if action=="command":result=sessions[sid].command(b["op"],b["value"])
     elif action=="status":result=sessions[sid].status()
     else:del sessions[sid];result={"closed":True}
   return jsonify(ok=True,**result)
  except (EditError,ValueError,TypeError,KeyError,OSError):return jsonify(ok=False,error="source, integrity or contract rejected; no automatic fallback"),422
 return bp
