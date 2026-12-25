"""ORFEU Acoustic Pulse candidate: numeric evidence only; no audio execution."""
from pathlib import Path
import hashlib,json,sqlite3,math,time,re,os,threading,importlib.util,sys
from contextlib import contextmanager

SCHEMA="orfeu.acoustic-review/1"
ID=re.compile(r"^[A-Za-z0-9_-]{1,64}$")
SHA=re.compile(r"^[a-f0-9]{64}$")
METRICS={
 "duration_s":(0,86400),"amostra_s":(0,86400),"rms_linear":(0,1),"peak_linear":(0,1),
 "rms_dbfs":(-160,0),"peak_dbfs":(-160,3),"true_peak_dbtp":(-160,12),"lufs":(-120,24),
 "target_lufs":(-40,-5),"clip_fraction":(0,1),"spectral_centroid_hz":(0,96000),
 "f0_hz":(15,10000),"f0_confidence":(0,1),"segment_count":(0,100000),
 "segment_coverage":(0,1),"separation_residual_ratio":(0,10),"lra_lu":(0,100),"rms_range_db":(0,160),"window_energy_span_db":(0,160),
 **{"band_energy_"+str(i):(0,1) for i in range(1,6)},
}
PULSES={
 "guard":("Autorização e preservação",1,"obrigatório: nenhuma execução de áudio"),
 "provenance":("Proveniência",1,"hash de evidência e origem, sem conteúdo"),
 "segment":("Segmentação",3,"cobertura e contagem medidas, sem recortar áudio"),
 "clipping":("Clipping",4,"fração marcada, não confundir com true peak"),
 "rms":("RMS e nível",4,"medida linear/dBFS declarada"),
 "loudness":("LUFS e pico verdadeiro",5,"somente EBU/medidas existentes; alvo explícito"),
 "spectrum":("Espectro",5,"centroide registrado; não reconstruir sinal"),
 "pitch":("F0 e confiança",5,"somente estimativa registrada, sem inferir identidade"),
 "separation":("Separação de fontes",5,"revisão de resultado autorizado; não executar motor"),
 "catalog":("Catalogação",3,"índice de observações autorizadas"),
 "verify":("Verificação",6,"consistência e ausência de métricas"),
 "memory":("Memória episódica",6,"recibo idempotente"),
 "meta":("Metacognição",7,"hipóteses e limites medidos"),
 "factories":("Quatro fábricas",7,"regra/fórmula/receita/meta consultivas"),
 "review":("Revisão e reversibilidade",8,"feedback explícito; nunca promoção neural"),
}
# Static semantic routing graph. Hard edges cannot be adjusted.
EDGES=[
 ("guard","provenance",1,1),("guard","verify",1,1),("guard","review",1,1),
 ("provenance","memory",.9,0),("provenance","catalog",.8,0),("segment","verify",.7,0),
 ("clipping","verify",.9,0),("clipping","loudness",.6,0),("rms","loudness",.7,0),
 ("loudness","verify",.8,0),("spectrum","verify",.65,0),("pitch","verify",.8,0),
 ("separation","verify",.9,0),("catalog","memory",.9,0),("verify","meta",.8,0),
 ("meta","factories",.8,0),("meta","review",.75,0),("memory","review",.7,0),
 ("factories","review",.7,0),("review","memory",.7,0)]
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def require(ok,msg):
 if not ok:raise ValueError(msg)
def check_num(k,v):
 require(type(v) in (int,float) and math.isfinite(v) and METRICS[k][0]<=v<=METRICS[k][1],"metric range: "+k)
 if k=="segment_count":require(int(v)==v,"segment count integer")
 return float(v)
def validate(q,approved=None):
 require(type(q) is dict and set(q)=={"task_id","source","metrics","goal","review_only"},"request schema")
 require(type(q["task_id"]) is str and ID.fullmatch(q["task_id"]),"task id")
 require(q["review_only"] is True and q["goal"] in ("diagnosis","quality","catalog","separation_review","verify"),"review only")
 s=q["source"];require(type(s) is dict and set(s)=={"kind","sha256","authorized","separation_allowed"},"source schema")
 require(s["authorized"] is True and isinstance(s["sha256"],str) and SHA.fullmatch(s["sha256"]) and type(s["separation_allowed"]) is bool,"source authorization")
 require(s["kind"] in ("synthetic_metrics","authorized_metadata"),"numeric evidence only")
 m=q["metrics"];require(type(m) is dict and 1<=len(m)<=len(METRICS) and set(m)<=set(METRICS),"allowed metrics only")
 m={k:check_num(k,v) for k,v in m.items()}
 if s["kind"]=="authorized_metadata":
  require(approved is not None and approved.get(s["sha256"])==digest(m),"reviewed metadata pin unavailable or mismatch")
 if "amostra_s" in m and "duration_s" in m:require(m["amostra_s"]<=m["duration_s"],"coverage inconsistent")
 if "rms_linear" in m and "peak_linear" in m:require(m["rms_linear"]<=m["peak_linear"]+1e-9,"RMS exceeds peak")
 if "f0_confidence" in m:require("f0_hz" in m,"confidence without F0")
 bands=[m.get("band_energy_"+str(i)) for i in range(1,6)]
 if any(x is not None for x in bands):require(all(x is not None for x in bands) and abs(sum(bands)-1)<.01,"normalized bands missing or inconsistent")
 return m
def facts(m,s,goal):
 f={}
 def add(k,v,why):f[k]={"value":bool(v),"evidence":why}
 if "clip_fraction" in m:add("clipping_review",m["clip_fraction"]>0.001,{"clip_fraction":m["clip_fraction"],"candidate_threshold":.001})
 if "true_peak_dbtp" in m:add("true_peak_review",m["true_peak_dbtp"]>-1,{"true_peak_dbtp":m["true_peak_dbtp"],"candidate_ceiling_dbtp":-1})
 if "rms_dbfs" in m:add("low_level_review",m["rms_dbfs"]<-80,{"rms_dbfs":m["rms_dbfs"],"candidate_floor_dbfs":-80})
 elif "rms_linear" in m:add("low_level_review",m["rms_linear"]<.0001,{"rms_linear":m["rms_linear"],"candidate_floor":.0001})
 if "lufs" in m and "target_lufs" in m:add("loudness_target_review",abs(m["lufs"]-m["target_lufs"])>1,{"lufs":m["lufs"],"target_lufs":m["target_lufs"],"tolerance":1})
 if "f0_hz" in m:add("f0_review",m.get("f0_confidence",0)<.6,{"f0_hz":m["f0_hz"],"confidence":m.get("f0_confidence"),"candidate_floor":.6})
 if "segment_coverage" in m:add("coverage_review",m["segment_coverage"]<.8,{"segment_coverage":m["segment_coverage"],"candidate_floor":.8})
 if goal=="separation_review":add("separation_blocked",not s["separation_allowed"],{"explicit_grant":s["separation_allowed"]})
 return f
def route_seeds(m,goal):
 out={"guard":1.,"provenance":1.,"verify":.8,"meta":.45}
 for k,fields in {"segment":["segment_count","segment_coverage","duration_s"],"clipping":["clip_fraction"],"rms":["rms_linear","rms_dbfs","peak_linear","peak_dbfs","rms_range_db","window_energy_span_db"],"loudness":["lufs","true_peak_dbtp","target_lufs","lra_lu"],"spectrum":["spectral_centroid_hz","band_energy_1"],"pitch":["f0_hz"],"separation":["separation_residual_ratio"]}.items():
  if any(x in m for x in fields):out[k]=.9
 if goal=="catalog":out["catalog"]=1.
 if goal=="separation_review":out["separation"]=1.
 return out
def propagate(seeds,edges,steps=3,decay=.5,top=5):
 acc=dict(seeds);front=dict(seeds);trace=[]
 for step in range(steps):
  nxt={}
  for src,energy in sorted(front.items()):
   links=sorted([(dst,w,hard) for a,dst,w,hard in edges if a==src],key=lambda x:(-x[1],x[0]))[:top]
   for dst,w,hard in links:
    e=round(energy*w*decay,6)
    if e<.005:continue
    nxt[dst]=max(nxt.get(dst,0),e);acc[dst]=min(3,round(acc.get(dst,0)+e,6));trace.append({"from":src,"to":dst,"weight":w,"hard":bool(hard),"pulse":e,"iteration":step+1})
  front=nxt
 return [{"id":k,"energy":round(v,6),"label":PULSES[k][0],"mesa":PULSES[k][1]} for k,v in sorted(acc.items(),key=lambda t:(-t[1],t[0]))],trace
class FactoryPort:
 """Pinned existing factories, not a new imitation of their APIs."""
 def __init__(self,repo_root):
  root=Path(repo_root).resolve();r=next(p for p in root.iterdir() if p.name.startswith("F") and p.name.endswith("brica de Regras"))/"PROGRAMA"/"mre.py"
  c=next(p for p in root.iterdir() if p.name.startswith("F") and p.name.endswith("brica de Receitas"))/"src"/"fabrica.py"
  f=root/"FABRICA_DE_FORMULAS"/"fabrica"/"engine.py";m=root/"Fabrica_Metacognicao"/"app"/"cognicao_dados.py"
  self.paths={"regras":r,"receitas":c,"formulas":f,"metacognicao":m,"receitas_mrc":c.parent/"mrc.py"}
  self.pins={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in self.paths.items()}
  expected={"regras":"af41e90b366a33609e2e8536e8ae7780c5a873f1556284bd64ddf8d0a8d3c19a","receitas":"e308a7c86ccba3d489d02c5dca09ec651ea33c0e1c4f620bdd900c76404ff9f3","formulas":"05c8acfa32a58e23a97f1a7c42c7a74b6b998ca8bf962c05cd37088cd48b23cf","metacognicao":"d7f18c3d7c6549b6c880689b8507b171bb5ef8e75f568773ec08995760684dce","receitas_mrc":"e016ca5116dfc24a4fe328058577047995b610a55d482b01fa47a4d3c1162f82"}
  require(self.pins==expected,"factory contract pin mismatch")
  def load(k,p):
   sp=importlib.util.spec_from_file_location("orfeu_acoustic_"+k,p);o=importlib.util.module_from_spec(sp);sys.modules[sp.name]=o;sp.loader.exec_module(o);return o
  self.R=load("regras",r);self.F=load("formulas",f);self.M=load("meta",m)
  sys.path.insert(0,str(c.parent))
  try:self.C=load("receitas",c)
  finally:sys.path.remove(str(c.parent))
 def derive(self,m,f,h):
  require(all(hashlib.sha256(p.read_bytes()).hexdigest()==self.pins[k] for k,p in self.paths.items()),"factory pin changed")
  rows=[]
  obs=[self.R.Observacao(k,v["value"],h) for k,v in f.items()]
  for k,v in f.items():
   rule=self.R.Regra("acoustic_"+k,(((k,True),),),"revisar "+k,estado="candidato")
   self.R.validar_regra(rule);rows.append({"rule":rule.texto(),"signature":rule.assinatura(),"state":self.R.valor_fato(obs,k).value,"evidence":v["evidence"]})
  formulas={}
  if "lufs" in m and "target_lufs" in m:formulas["target_loudness_delta_lu"]=float(self.F.evaluate("target-measured",["target","measured"],[[m["target_lufs"],m["lufs"]]])[0])
  if "true_peak_dbtp" in m:formulas["headroom_to_minus1_dbtp"]=float(self.F.evaluate("ceiling-peak",["ceiling","peak"],[[-1,m["true_peak_dbtp"]]])[0])
  if m.get("duration_s",0)>0 and "amostra_s" in m:formulas["temporal_coverage_ratio"]=float(self.F.evaluate("sample/total",["sample","total"],[[m["amostra_s"],m["duration_s"]]])[0])
  recipe=self.C.planejar({"inicio":["numeric_observation"],"objetivo":["review_ready"],"acoes":[{"nome":"verify provenance","requer":["numeric_observation"],"acrescenta":["provenance_checked"]},{"nome":"check measured metrics","requer":["provenance_checked"],"acrescenta":["metrics_checked"]},{"nome":"record review candidate","requer":["metrics_checked"],"acrescenta":["review_ready"]}]})
  keys={"rms_linear","peak_linear","amostra_s","duration_s"};clear=keys<=m.keys()
  meta=self.M.hypotheses({"modalidade":"audio","estado":"observado" if clear else "incompleto","sha256":h,"observacoes":{"rms":m["rms_linear"],"pico":m["peak_linear"],"amostra_s":m["amostra_s"],"duracao_s":m["duration_s"]} if clear else {"available":sorted(m),"missing":sorted(keys-m.keys())}})
  return {"status":"candidate_review_only","source_pins":self.pins,"rules":rows,"formulas":{"state":"candidate" if formulas else "abstain_missing_measure","results":formulas},"recipes":recipe,"metacognition":meta,"execution":False,"promoted":False}
class AcousticPulse:
 def __init__(self,db,approved=None,factories=None):
  self.path=Path(db);self.path.parent.mkdir(parents=True,exist_ok=True);self.approved=approved or {};self.factories=factories;self.lock=threading.RLock()
  with self.db() as c:
   c.executescript("""
   CREATE TABLE IF NOT EXISTS acoustic_meta(key TEXT PRIMARY KEY,value TEXT);
   CREATE TABLE IF NOT EXISTS acoustic_nodes(id TEXT PRIMARY KEY,label TEXT,mesa INTEGER,scope TEXT);
   CREATE TABLE IF NOT EXISTS acoustic_edges(src TEXT,dst TEXT,weight REAL CHECK(weight>=0.1 AND weight<=1),hard INTEGER,PRIMARY KEY(src,dst));
   CREATE TABLE IF NOT EXISTS acoustic_jobs(id TEXT PRIMARY KEY,digest TEXT,stage TEXT,partial TEXT,receipt TEXT,updated REAL);
   CREATE TABLE IF NOT EXISTS acoustic_reviews(id TEXT PRIMARY KEY,task TEXT,receipt_sha TEXT,outcome TEXT,updated REAL);
   CREATE TABLE IF NOT EXISTS acoustic_audit(id INTEGER PRIMARY KEY,task TEXT,action TEXT,detail TEXT,updated REAL);
   CREATE TRIGGER IF NOT EXISTS acoustic_hard_weight BEFORE UPDATE ON acoustic_edges WHEN OLD.hard=1 BEGIN SELECT RAISE(ABORT,'immutable hard edge');END;
   CREATE TRIGGER IF NOT EXISTS acoustic_hard_delete BEFORE DELETE ON acoustic_edges WHEN OLD.hard=1 BEGIN SELECT RAISE(ABORT,'immutable hard edge');END;
   """)
   c.execute("insert or ignore into acoustic_meta values('schema',?)",(SCHEMA,))
   require(c.execute("select value from acoustic_meta where key='schema'").fetchone()[0]==SCHEMA,"schema mismatch")
   c.executemany("insert or ignore into acoustic_nodes values(?,?,?,?)",[(k,*v) for k,v in PULSES.items()])
   c.executemany("insert or ignore into acoustic_edges values(?,?,?,?)",EDGES)
 @contextmanager
 def db(self):
  c=sqlite3.connect(self.path,timeout=10);c.execute("pragma synchronous=FULL")
  try:
   yield c;c.commit()
  except BaseException:c.rollback();raise
  finally:c.close()
 def plan(self,q):
  m=validate(q,self.approved);tid=q["task_id"];h=digest(q)
  with self.lock:
   with self.db() as c:
    row=c.execute("select digest,stage,partial,receipt from acoustic_jobs where id=?",(tid,)).fetchone()
    if row:
     require(row[0]==h,"task ID conflict")
     if row[3]:
      out=json.loads(row[3]);require(out["receipt_sha"]==digest({k:v for k,v in out.items() if k!="receipt_sha"}),"receipt mismatch");return out|{"idempotent":True}
     partial=json.loads(row[2]);stage=row[1]
    else:
     partial={};stage="queued";c.execute("insert into acoustic_jobs values(?,?,?, ?,null,?)",(tid,h,stage,"{}",time.time()))
   if stage=="queued":
    f=facts(m,q["source"],q["goal"]);partial={"facts":f,"missing":sorted(set(METRICS)-set(m))}
    with self.db() as c:c.execute("update acoustic_jobs set stage='guarded',partial=?,updated=? where id=?",(canonical(partial),time.time(),tid))
    stage="guarded"
   if stage=="guarded":
    with self.db() as c:edges=c.execute("select src,dst,weight,hard from acoustic_edges").fetchall()
    pulses,trace=propagate(route_seeds(m,q["goal"]),edges);partial.update({"pulses":pulses,"trace":trace})
    with self.db() as c:c.execute("update acoustic_jobs set stage='routed',partial=?,updated=? where id=?",(canonical(partial),time.time(),tid))
    stage="routed"
   if stage=="routed":
    if self.factories:
     try:contrib=self.factories.derive(m,partial["facts"],q["source"]["sha256"])
     except Exception as e:contrib={"status":"abstain_factory_error","error_type":type(e).__name__,"execution":False,"promoted":False}
    else:contrib={"status":"abstain_factory_dependency","execution":False,"promoted":False}
    partial["factories"]=contrib
    with self.db() as c:c.execute("update acoustic_jobs set stage='derived',partial=?,updated=? where id=?",(canonical(partial),time.time(),tid))
   out={"schema":SCHEMA,"id":tid,"request_sha":h,"source":q["source"],"state":"candidate_review_only","metrics":m,**partial,"decisions":[k for k,v in partial["facts"].items() if v["value"]],"neural_state":"not_trained_or_promoted","external_actions":False,"audio_generated":False,"training":False,"preserve_source":True}
   out["receipt_sha"]=digest(out)
   with self.db() as c:
    c.execute("update acoustic_jobs set stage='done',receipt=?,updated=? where id=?",(canonical(out),time.time(),tid))
    c.execute("insert into acoustic_audit(task,action,detail,updated) values(?,?,?,?)",(tid,"candidate_receipt",out["receipt_sha"],time.time()))
   return out|{"idempotent":False}
 def review(self,q):
  require(type(q) is dict and set(q)=={"review_id","task_id","receipt_sha","outcome"} and isinstance(q["review_id"],str) and ID.fullmatch(q["review_id"]) and q["outcome"] in ("confirmed","rejected","reopen"),"review schema")
  with self.lock,self.db() as c:
   row=c.execute("select receipt from acoustic_jobs where id=? and stage='done'",(q["task_id"],)).fetchone();require(row and json.loads(row[0])["receipt_sha"]==q["receipt_sha"],"receipt pin")
   old=c.execute("select task,receipt_sha,outcome from acoustic_reviews where id=?",(q["review_id"],)).fetchone()
   if old:require(old==(q["task_id"],q["receipt_sha"],q["outcome"]),"review conflict")
   else:c.execute("insert into acoustic_reviews values(?,?,?,?,?)",(q["review_id"],q["task_id"],q["receipt_sha"],q["outcome"],time.time()))
  return {"state":q["outcome"],"weights_changed":False,"training":False,"promoted":False,"reversible":True}
 def status(self):
  with self.db() as c:
   counts={k:c.execute("select count(*) from "+t).fetchone()[0] for k,t in [("nodes","acoustic_nodes"),("edges","acoustic_edges"),("jobs","acoustic_jobs"),("reviews","acoustic_reviews")]}
   return {"schema":SCHEMA,"counts":counts,"stages":dict(c.execute("select stage,count(*) from acoustic_jobs group by stage")),"hard_edges":c.execute("select count(*) from acoustic_edges where hard=1").fetchone()[0],"neural_state":"consultive_numeric_rules_no_new_training","GEP":"existing ORFEU GEP and Cortex remain unchanged; integration is a bounded decision layer; no duplicate audio embeddings","factories_available":self.factories is not None,"approved_metadata":len(self.approved),"nodes":[dict(zip(("id","label","mesa","scope"),r)) for r in c.execute("select * from acoustic_nodes order by mesa,id")],"weights":[dict(zip(("from","to","weight","hard"),r)) for r in c.execute("select * from acoustic_edges order by src,dst")],"external_actions":False}
def load_numeric_manifest(path,pin):
 raw=Path(path).read_bytes()
 require(len(raw)<=500000 and hashlib.sha256(raw).hexdigest()==pin,"numeric manifest pin mismatch")
 d=json.loads(raw);require(d.get("schema")=="orfeu.approved-metric-review/1" and isinstance(d.get("rows"),list) and 0<len(d["rows"])<=100,"numeric manifest schema")
 approved={};examples=[]
 for row in d["rows"]:
  require(type(row) is dict and set(row)=={"sha256","metrics"} and SHA.fullmatch(row["sha256"]),"manifest row")
  m={k:check_num(k,v) for k,v in row["metrics"].items() if k in METRICS}
  require(len(m)==len(row["metrics"]) and row["sha256"] not in approved,"invalid or duplicate manifest")
  approved[row["sha256"]]=digest(m);examples.append({"sha256":row["sha256"],"metrics":m})
 return approved,examples[:3]
def register(app,db=None,approved=None,factories=None):
 from flask import request,jsonify
 if db is None:
  from data_root import data_path
  db=data_path(str(Path(__file__).resolve().parent),"dados_aprendizado","acoustic-pulses-candidate.sqlite")
 if factories is None and os.environ.get("ORFEU_FACTORY_REPOS_ROOT"):
  try:factories=FactoryPort(os.environ["ORFEU_FACTORY_REPOS_ROOT"])
  except Exception:factories=None
 examples=[];manifest_state="not_configured"
 if approved is None and os.environ.get("ORFEU_ACOUSTIC_REVIEW_MANIFEST"):
  try:
   approved,examples=load_numeric_manifest(os.environ["ORFEU_ACOUSTIC_REVIEW_MANIFEST"],os.environ["ORFEU_ACOUSTIC_REVIEW_MANIFEST_SHA"])
   manifest_state="reviewed_numeric_manifest_pinned"
  except Exception:approved={};examples=[];manifest_state="refused"
 # Lazy construction: never creates or migrates anything on startup or health probes.
 service=None;service_lock=threading.RLock()
 def get():
  nonlocal service
  with service_lock:
   if service is None:service=AcousticPulse(db,approved,factories)
   return service
 def exact_local():
  return request.remote_addr in ("127.0.0.1","::1") and request.host.split(":")[0] in ("127.0.0.1","localhost") and (request.method=="GET" or request.headers.get("Origin")==request.host_url.rstrip("/"))
 @app.get("/api/acoustic-pulses/status")
 def ap_status():
  if not exact_local():return jsonify({"error":"local only"}),403
  try:return jsonify({**get().status(),"metadata_examples":examples,"manifest_state":manifest_state})
  except Exception:return jsonify({"error":"acoustic review unavailable"}),503
 @app.post("/api/acoustic-pulses/plan")
 def ap_plan():
  if not exact_local():return jsonify({"error":"local origin"}),403
  if request.content_length is None or request.content_length>12000 or not request.is_json:return jsonify({"error":"bounded JSON only"}),422
  try:return jsonify(get().plan(request.get_json()))
  except ValueError as e:return jsonify({"error":str(e)[:120]}),422
  except Exception:return jsonify({"error":"candidate review failed"}),503
 @app.post("/api/acoustic-pulses/review")
 def ap_review():
  if not exact_local():return jsonify({"error":"local origin"}),403
  if request.content_length is None or request.content_length>2000 or not request.is_json:return jsonify({"error":"bounded JSON only"}),422
  try:return jsonify(get().review(request.get_json()))
  except ValueError as e:return jsonify({"error":str(e)[:120]}),422
  except Exception:return jsonify({"error":"review unavailable"}),503
 return get
