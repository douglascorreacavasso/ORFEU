"""Production-ready opt-in operational graph. Registered contracts are not evidence.
No synthetic fixtures, media reads, auto-training, queue control or engine replacement."""
import ast,hashlib,json,math,re,sqlite3,threading,time
from pathlib import Path
from ops_ranker import ACTIONS,ContractError,need,canon,digest,metric,initial,infer,evaluate,train_weight
HEX=re.compile(r"^[0-9a-f]{64}$");ID=re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
SCOPE="orfeu.operational.production/1"
DECLARATIONS=(
 ("receipts","receipt_summary_r5.py","summary",True),
 ("rms","rms_status_r5.py","status",False),
 ("sequencer","loops_studio.py","validar",False),
 ("arranger","arranjo.py","validar",False),
 ("dj","smr_studio.py","validar_timeline",False),
 ("mix","mix_profissional.py","mixar",False),
 ("diagnostics","qualidade_diagnostico.py","curva",False),
 ("catalog","catalogo_r5.py","register",False),
 ("mining","mineracao_r5.py","register",False),
)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def hexv(x):need(type(x) is str and HEX.fullmatch(x),"digest required");return x
def idv(x):need(type(x) is str and ID.fullmatch(x),"opaque identifier required");return x
def build_catalog(programa):
 root=Path(programa).resolve();out=[]
 for motor,module,func,adapter in DECLARATIONS:
  p=root/module
  if not p.is_file() or p.is_symlink():continue
  raw=p.read_bytes();tree=ast.parse(raw.decode("utf-8-sig"))
  if not any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==func for n in tree.body):continue
  h=hashlib.sha256(raw).hexdigest();op=module[:-3]+"."+func
  out.append({"motor":motor,"operation":op,"module":module,"function":func,"source_sha":h,"revision":digest([SCOPE,op,h]),"verified_adapter":adapter,"registered_only":not adapter})
 return out
class ProductionOps:
 def __init__(self,db,programa):
  self.programa=Path(programa).resolve();self.catalog={r["operation"]:r for r in build_catalog(self.programa)};need(bool(self.catalog),"no registered motor contracts")
  self.db=sqlite3.connect(db,check_same_thread=False);self.db.execute("pragma journal_mode=WAL");self.db.execute("pragma synchronous=FULL");self.lock=threading.RLock()
  self.db.executescript("""CREATE TABLE IF NOT EXISTS contracts(revision TEXT PRIMARY KEY,body TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,operation TEXT NOT NULL,revision TEXT NOT NULL,params_sha TEXT NOT NULL,plan TEXT NOT NULL,result_sha TEXT,status TEXT NOT NULL,elapsed_ms REAL NOT NULL,metrics TEXT,body TEXT NOT NULL,receipt_sha TEXT NOT NULL,next_route TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS recipes(key TEXT PRIMARY KEY,revision TEXT NOT NULL,plan TEXT NOT NULL,confirmations INTEGER NOT NULL,weight REAL NOT NULL,last_receipt TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS feedback(id TEXT PRIMARY KEY,receipt_id TEXT UNIQUE NOT NULL,label TEXT NOT NULL,split TEXT NOT NULL,metrics_sha TEXT,group_sha TEXT);
 CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,kind TEXT NOT NULL,body TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS models(id INTEGER PRIMARY KEY AUTOINCREMENT,weights TEXT NOT NULL,sha TEXT NOT NULL,metrics TEXT NOT NULL,active INTEGER NOT NULL,approved INTEGER NOT NULL);
 CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);""")
  with self.db:
   for r in self.catalog.values():self.db.execute("insert or ignore into contracts values(?,?)",(r["revision"],canon(r)))
 def close(self):self.db.close()
 def _event(self,k,b):self.db.execute("insert into events(kind,body) values(?,?)",(k,canon(b)))
 def _current(self,op):
  need(op in self.catalog,"unknown registered contract");r=self.catalog[op];p=self.programa/r["module"];need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(self.programa) and sha(p)==r["source_sha"],"motor revision changed; restart registry");return r
 def execute_verified(self,op,job,params_sha,planner,verifier,cold=False):
  """Internal trusted adapter only. No HTTP endpoint for executing registered motors."""
  r=self._current(op);need(r["verified_adapter"],"operation registered, adapter not verified");idv(job);hexv(params_sha);need(type(cold) is bool,"cold flag")
  key=digest([r["revision"],params_sha]);start=time.perf_counter()
  with self.lock,self.db:
   prior=self.db.execute("select revision,params_sha,body,receipt_sha from receipts where id=?",(job,)).fetchone()
   if prior:
    need(prior[0]==r["revision"] and prior[1]==params_sha and digest(json.loads(prior[2]))==prior[3],"receipt ID conflict")
    return dict(json.loads(prior[2]),receipt_sha=prior[3],duplicate=True)
   row=self.db.execute("select plan,confirmations,weight,last_receipt from recipes where key=? and revision=?",(key,r["revision"])).fetchone()
   route="cold";plan=None
   if row and row[1]>=2 and row[2]>=.6 and not cold:
    cached=json.loads(row[0])
    proof=self.db.execute("select status,plan,revision,params_sha,body,receipt_sha from receipts where receipt_sha=?",(row[3],)).fetchone()
    if proof and proof[0]=="verified" and proof[1]==row[0] and proof[2]==r["revision"] and proof[3]==params_sha and digest(json.loads(proof[4]))==proof[5] and cached==["verify_source","call_operation","verify_result"]:plan=cached;route="exact"
   if plan is None:plan=planner();need(plan==["verify_source","call_operation","verify_result"],"unapproved recipe steps")
   # A fresh trusted verifier must actually execute the operation. Never use previous result.
   outcome=verifier(plan);need(type(outcome) is dict and set(outcome)=={"verified","result_sha","metrics"} and type(outcome["verified"]) is bool,"typed verifier result")
   hexv(outcome["result_sha"])
   if outcome["metrics"] is not None:metric(outcome["metrics"])
   status="verified" if outcome["verified"] else "failed"
   body={"id":job,"operation":op,"revision":r["revision"],"params_sha":params_sha,"plan":plan,"result_sha":outcome["result_sha"],"status":status,"elapsed_ms":(time.perf_counter()-start)*1000,"route":route,"fresh_verifier":True,"metrics_available":outcome["metrics"] is not None}
   rh=digest(body);self.db.execute("insert into receipts values(?,?,?,?,?,?,?,?,?,?,?,?)",(job,op,r["revision"],params_sha,canon(plan),outcome["result_sha"],status,body["elapsed_ms"],canon(outcome["metrics"]) if outcome["metrics"] is not None else None,canon(body),rh,route))
   if status=="verified":
    n=(row[1] if row else 0)+1;w=min(1.,(row[2] if row else .5)+.1)
    self.db.execute("insert into recipes values(?,?,?,?,?,?) on conflict(key) do update set confirmations=excluded.confirmations,weight=excluded.weight,last_receipt=excluded.last_receipt",(key,r["revision"],canon(plan),n,w,rh))
   elif row:self.db.execute("update recipes set weight=max(0,weight-.35),confirmations=0 where key=?",(key,))
   self._event("verified_receipt" if status=="verified" else "failed_receipt",{"receipt":rh,"operation":op,"route":route})
   return dict(body,receipt_sha=rh,duplicate=False)
 def feedback(self,event,receipt_id,label,split,confirm):
  idv(event);idv(receipt_id);need(confirm is True and label in ACTIONS and split in ("training","holdout"),"explicit feedback required")
  with self.lock,self.db:
   rec=self.db.execute("select revision,params_sha,metrics,status,body,receipt_sha from receipts where id=?",(receipt_id,)).fetchone()
   need(rec and digest(json.loads(rec[4]))==rec[5],"genuine receipt required")
   old=self.db.execute("select receipt_id,label,split from feedback where id=?",(event,)).fetchone()
   if old:need(old==(receipt_id,label,split),"feedback ID conflict");return {"duplicate":True}
   need(not self.db.execute("select 1 from feedback where receipt_id=?",(receipt_id,)).fetchone(),"receipt already reviewed")
   ms=digest(json.loads(rec[2])) if rec[2] is not None else None;group=digest([rec[0],rec[1]])
   need(not self.db.execute("select 1 from feedback where (metrics_sha=? or group_sha=?) and split!=?",(ms,group,split)).fetchone(),"feedback split leakage")
   if split=="holdout":need(not self.db.execute("select 1 from meta where k='holdout'").fetchone(),"holdout frozen after first training")
   self.db.execute("insert into feedback values(?,?,?,?,?,?)",(event,receipt_id,label,split,ms,group))
   # Explicit negative judgment about an operation is not inferred from label. Label is technical review class only.
   self._event("feedback",{"receipt":rec[5],"label":label,"split":split,"features_available":ms is not None})
   return {"duplicate":False,"accepted":True}
 def invalidate_recipe(self,receipt_id,confirm):
  idv(receipt_id);need(confirm is True,"explicit invalidation required")
  with self.lock,self.db:
   row=self.db.execute("select revision,params_sha,receipt_sha,body from receipts where id=?",(receipt_id,)).fetchone();need(row and digest(json.loads(row[3]))==row[2],"verified receipt required")
   key=digest([row[0],row[1]]);self.db.execute("update recipes set weight=max(0,weight-.35),confirmations=0 where key=?",(key,));self._event("recipe_invalidated",{"receipt":row[2]});return {"invalidated":True}
 def _training_rows(self,split):
  rows=self.db.execute("select f.id,r.metrics,f.label,f.metrics_sha,f.group_sha from feedback f join receipts r on r.id=f.receipt_id where split=? and r.metrics is not null order by f.id",(split,)).fetchall()
  return [{"id":i,"metrics":json.loads(m),"label":l,"metrics_sha":ms,"group_sha":g} for i,m,l,ms,g in rows]
 def train_explicit(self,confirm):
  need(confirm is True,"explicit training required")
  with self.lock,self.db:
   tr=self._training_rows("training");ho=self._training_rows("holdout");need(len(tr)>=30 and len(ho)>=15 and all(sum(x["label"]==a for x in tr)>=5 and sum(x["label"]==a for x in ho)>=3 for a in ACTIONS),"insufficient genuine labeled feedback")
   need(not ({x["metrics_sha"] for x in tr}&{x["metrics_sha"] for x in ho}) and not ({x["group_sha"] for x in tr}&{x["group_sha"] for x in ho}),"holdout leakage")
   hold=digest(ho);old=self.db.execute("select v from meta where k='holdout'").fetchone();need(not old or old[0]==hold,"holdout changed")
   self.db.execute("insert or ignore into meta values('holdout',?)",(hold,))
   prior=self.db.execute("select weights,sha from models where active=1").fetchone();w=initial() if not prior else json.loads(prior[0]);need(not prior or digest(w)==prior[1],"active model integrity")
   before=evaluate(w,ho);candidate=train_weight(w,[(x["metrics"],x["label"]) for x in tr]);after=evaluate(candidate,ho);approved=after["accuracy"]>=.85 and after["accuracy"]>=before["accuracy"] and after["coverage"]>=.65 and (after["selective_accuracy"] or 0)>=.95
   if approved:self.db.execute("update models set active=0")
   mid=self.db.execute("insert into models(weights,sha,metrics,active,approved) values(?,?,?,?,?)",(canon(candidate),digest(candidate),canon(after),int(approved),int(approved))).lastrowid
   self._event("model_review",{"id":mid,"approved":approved,"before":before,"after":after,"training_n":len(tr),"holdout_n":len(ho)})
   return {"model_id":mid,"approved":approved,"before":before,"after":after}
 def recommend(self,metrics):
  with self.lock:
   row=self.db.execute("select id,weights,sha from models where active=1 and approved=1").fetchone()
   if not row:return {"abstain":True,"action":None,"reason":"untrained: no verified feedback holdout"}
   w=json.loads(row[1]);need(digest(w)==row[2],"model integrity");return dict(infer(w,metrics),model_id=row[0],review_required=True,automated_action=False)
 def rollback_model(self,mid,confirm):
  need(type(mid) is int and confirm is True,"explicit rollback")
  with self.lock,self.db:
   row=self.db.execute("select weights,sha,approved from models where id=?",(mid,)).fetchone();need(row and row[2]==1 and digest(json.loads(row[0]))==row[1],"approved model only")
   self.db.execute("update models set active=(id=?)",(mid,));self._event("model_rollback",{"model":mid});return {"active_model":mid}
 def status(self):
  with self.lock:
   count=lambda t:self.db.execute("select count(*) from "+t).fetchone()[0]
   active=self.db.execute("select id,sha,metrics from models where active=1").fetchone()
   return {"scope":SCOPE,"registered_motors":len({x["motor"] for x in self.catalog.values()}),"registered_contracts":len(self.catalog),"contracts":list(self.catalog.values()),"verified_receipts":self.db.execute("select count(*) from receipts where status='verified'").fetchone()[0],"failed_receipts":self.db.execute("select count(*) from receipts where status='failed'").fetchone()[0],"recipes":count("recipes"),"feedback":count("feedback"),"pulses":dict(self.db.execute("select kind,count(*) from events group by kind")),"models":count("models"),"model_state":"trained_advisory" if active else "untrained","active_model":active[0] if active else None,"model_holdout":json.loads(active[2]) if active else None,"edges":[{"key":k,"revision":v,"confirmations":n,"weight":w,"receipt":rh} for k,v,n,w,rh in self.db.execute("select key,revision,confirmations,weight,last_receipt from recipes order by confirmations desc limit 100")],"media_access":False,"automated_action":False}
