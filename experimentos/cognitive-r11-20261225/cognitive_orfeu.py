"""ORFEU cognitive candidate: locally admitted numeric observations; no audio generation."""
import json,hashlib,sqlite3,math,time,threading,sys,importlib.util
from pathlib import Path
import numpy as np
import acoustic_pulses as native

def digest(v):return native.digest(v)
def canon(v):return native.canonical(v)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(c,m):native.require(c,m)

class Factories:
 def __init__(self,root,db):
  self.root=Path(root);self.db=db
  self.manifest=json.loads((self.root/'manifest.json').read_text())
  require(digest(self.manifest)=='cb92224c35e9826e7e1dcfdd786a24fbf6295ef5f63b4c767818cc0446bcca75','factory manifest')
  self.verify()
  def load(name,path,aliases={}):
   prev={k:sys.modules.get(k) for k in aliases}
   try:
    sys.modules.update(aliases);spec=importlib.util.spec_from_file_location('orfeu_factory_'+name,self.root/path)
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m
   finally:
    for k,v in prev.items():
     if v is None:sys.modules.pop(k,None)
     else:sys.modules[k]=v
  mrc=load('mrc','receita/mrc.py');fab=load('fab','receita/fabrica.py',{'mrc':mrc})
  self.v31=load('v31','receita/receitas_v31.py',{'fabrica':fab})
  self.v32=load('v32','receita/receitas_v32.py',{'fabrica':fab,'receitas_v31':self.v31})
  self.r=load('r','regras/mre.py');self.f=load('f','formula/engine.py');self.m=load('m','meta/evolucao.py');self.m.setup(db)
  self.revision=digest(self.manifest)
 def verify(self):
  for row in self.manifest:
   p=self.root/row['dest'];b=p.read_bytes()
   require(sha(p)==row['sha256'] and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==row['blob'],'factory source changed')
 def rule(self,facts,action):
  R=self.r;rule=R.Regra('orfeu-cognitive-'+action,(tuple((k,True) for k in sorted(facts)),),f'permitir:{action}',1,'validado')
  motor=R.MotorRegras();motor.autorizar(rule)
  obs=[R.Observacao(k,v,'typed-local-orfeu') for k,v in facts.items()]
  state={k:R.valor_fato(obs,k).value for k in facts}
  ok=motor.decidir([rule],obs,action)=='permitido' and all(v=='verdadeiro' for v in state.values())
  require(ok,'rule denied');return {'states':state,'signature':rule.assinatura()}
 def plan(self,q,m,ops):
  meta=self.m.choose_recipe(limited=True)['escolhida'];require(meta and self.m.validate(meta['passos'])[0],'meta denied')
  rule=self.rule({'authorized':q['source']['authorized'],'review_only':q['review_only'],'typed':True,'separation_allowed':q['goal']!='separation_review' or q['source']['separation_allowed']},'review')
  formulas={}
  for key,expr,slots,expected in [('coverage','sample/total',['amostra_s','duration_s'],lambda x:x[0]/x[1]),('loudness_delta','target-measured',['target_lufs','lufs'],lambda x:x[0]-x[1]),('headroom','-1-peak',['true_peak_dbtp'],lambda x:-1-x[0])]:
   if all(k in m for k in slots) and (key!='coverage' or m['duration_s']>0):
    names={'coverage':['sample','total'],'loudness_delta':['target','measured'],'headroom':['peak']}[key]
    vals=[m[k] for k in slots];v=float(self.f.compile_expr(expr,names)([vals])[0]);require(abs(v-expected(vals))<1e-10,'formula mismatch');formulas[key]=v
  graph=self.v32.grafo_receita({'nos':ops,'arestas':[[a,b] for a,b in zip(ops,ops[1:])]})
  require(graph['ordem']==ops,'recipe order')
  return {'meta':meta,'rule':rule,'formula':formulas or {'skip':'no applicable numeric pair'},'recipe':graph,'revision':self.revision}
 def final(self,plan,trace,result):
  require(plan['revision']==self.revision,'factory revision changed')
  c=self.v31.conformidade({'variantes':[plan['recipe']['ordem']],'observado':trace});require(c['conforme'],'recipe trace mismatch')
  require(self.m.validate(plan['meta']['passos'])[0],'meta final')
  r=self.rule({'verified':result.get('verified') is True,'local_only':True},'graph')
  return {'recipe':c,'rule':r,'metacognition':'validated','result':digest(result)}

class Vocal:
 def __init__(self,root):
  self.root=Path(root);self.wpath=self.root/'vocal_technique-mlp.json';self.ppath=self.root/'vocal_technique-prototype.json'
  self.verify();self.w=json.loads(self.wpath.read_bytes());self.p=json.loads(self.ppath.read_bytes())
  self.mean=np.asarray(self.w['mean']);self.scale=np.asarray(self.w['scale']);self.layers=[(np.asarray(a),np.asarray(b)) for a,b in zip(self.w['coefs'],self.w['bias'])]
 def verify(self):
  require(sha(self.wpath)=='74b42229ce8a50db2cdff14d47893244ff12871fe0c3ac3d8167b33143c17531' and sha(self.ppath)=='b7ca26e42dfd1732482221880c8d4c6981277b204a4841774330516b6aae21fe','model pin')
 def infer(self,features):
  require(type(features) is list and len(features)==43 and all(type(v) in (int,float) and math.isfinite(v) and abs(v)<=1e8 for v in features),'43 numeric descriptors')
  z=(np.asarray(features)-self.mean)/self.scale;outside=bool(np.max(np.abs(z))>8)
  for i,(a,b) in enumerate(self.layers):
   z=z@a+b
   if i+1<len(self.layers):z=np.maximum(z,0)
  z=z/self.w['temperature'];e=np.exp(z-z.max());p=e/e.sum()
  return {'label':None if outside else self.w['classes'][int(p.argmax())],'confidence':float(p.max()),'abstained':outside,'review_required':True,'model_sha':sha(self.wpath),'learned_label':False}

class Cognitive:
 def __init__(self,root,db,approved=None):
  self.root=Path(root);self.lock=threading.RLock();self.approved=approved or {}
  self.db=sqlite3.connect(db,check_same_thread=False);self.db.execute('pragma journal_mode=WAL');self.db.execute('pragma synchronous=FULL')
  self.f=Factories(self.root/'factory-sources',self.db);self.v=Vocal(self.root)
  self.source_pins={__file__:sha(__file__),native.__file__:sha(native.__file__)}
  self.revision=digest([self.f.revision,*self.source_pins.values(),sha(self.v.wpath)])
  self.db.executescript("""CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,request TEXT NOT NULL,key TEXT NOT NULL,state TEXT NOT NULL,receipt TEXT);
  CREATE TABLE IF NOT EXISTS learned(key TEXT PRIMARY KEY,receipt TEXT NOT NULL,receipt_sha TEXT NOT NULL,revision TEXT NOT NULL,x REAL,y REAL,z REAL,weight REAL,mask TEXT,goal TEXT);
  CREATE TABLE IF NOT EXISTS links(src TEXT,dst TEXT,revision TEXT,kind TEXT,PRIMARY KEY(src,dst,revision,kind));
  CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,task TEXT,stage TEXT,at REAL,detail TEXT);
  CREATE INDEX IF NOT EXISTS local_xyz ON learned(revision,goal,mask,x);
  """)
  # Recovered jobs were either not started or rolled back at transaction boundary.
 def status(self):
  with self.lock:
   return {'revision':self.revision,'jobs':dict(self.db.execute('select state,count(*) from jobs group by state')),'graph_nodes':self.db.execute('select count(*) from learned').fetchone()[0],'graph_edges':self.db.execute('select count(*) from links').fetchone()[0],'events':self.db.execute('select count(*) from events').fetchone()[0],'factory_revision':self.f.revision,'neural':{'actual_model':sha(self.v.wpath),'voice_technique_only':True,'automatic_labels':False},'xyz':True,'historical_graph':'not modified'}
 def current(self):
  require(all(sha(p)==v for p,v in self.source_pins.items()),'runtime source changed');self.f.verify();self.v.verify()
 def event(self,t,s,detail=''):
  self.db.execute('insert into events(task,stage,at,detail) values(?,?,?,?)',(t,s,time.time(),detail))
 def validate(self,q):
  m=native.validate(q,self.approved)
  require(q['goal']!='separation_review' or q['source']['separation_allowed'],'separation permission missing')
  return m
 def key(self,q):return digest([self.revision,{k:v for k,v in q.items() if k!='task_id'}])
 def enqueue(self,q):
  with self.lock,self.db:
   m=self.validate(q);k=self.key(q);t=q['task_id'];old=self.db.execute('select request,key,state from jobs where id=?',(t,)).fetchone()
   if old:require(old[:2]==(canon(q),k),'job conflict');return {'id':t,'state':old[2]}
   self.db.execute('insert into jobs values(?,?,?,\'queued\',null)',(t,canon(q),k));self.event(t,'queued');return {'id':t,'state':'queued'}
 def coords(self,m):
  # Domain coordinates: normalized energy level, brightness, temporal evidence.
  x=(m.get('rms_dbfs',20*math.log10(max(1e-8,m.get('rms_linear',1e-8))))+160)/160
  y=m.get('spectral_centroid_hz',0)/96000
  z=m.get('segment_coverage',m.get('amostra_s',0)/max(1e-9,m.get('duration_s',1)))
  mask=','.join(sorted(m));weight=max(.1,min(1,z if 'segment_coverage' in m or 'amostra_s' in m else .1))
  return x,y,z,weight,mask
 def nearest(self,m,goal):
  x,y,z,w,mask=self.coords(m)
  # SQL indexed local x range, then weighted squared distance of same metric schema.
  rows=self.db.execute('select key,x,y,z,weight from learned where revision=? and goal=? and mask=? and x between ? and ?',(self.revision,goal,mask,x-.2,x+.2)).fetchall()
  ranks=sorted(((a-x)**2+(b-y)**2+(c-z)**2+(1-v)*.05,k) for k,a,b,c,v in rows)
  return {'consultative':True,'visited':len(rows),'nearest':ranks[0][1] if ranks else None}
 def operations(self,m,goal):
  # Compose new metric-dependent task, no learned labels, no arbitrary execution.
  ops=['verify-source','measure-facts','route-pulses']
  if 'lufs' in m or 'true_peak_dbtp' in m:ops+=['loudness-review']
  if 'segment_coverage' in m or 'amostra_s' in m:ops+=['coverage-review']
  if 'spectral_centroid_hz' in m:ops+=['spectrum-review']
  return ops+['verify-result']
 def fast_repeat(self,q):
  with self.lock,self.db:
   self.current();self.validate(q);key=self.key(q);t=q['task_id'];raw=canon(q)
   prior=self.db.execute('select request,key,state,receipt from jobs where id=?',(t,)).fetchone()
   if prior:
    require(prior[:2]==(raw,key),'job conflict')
    require(prior[2]=='verified' and prior[3], 'existing job incomplete');return json.loads(prior[3])|{'idempotent':True}
   old=self.db.execute('select receipt,receipt_sha,revision from learned where key=?',(key,)).fetchone()
   if not old:return {'state':'miss','key':key}
   result=json.loads(old[0]);require(old[2]==self.revision and digest(result)==old[1],'cached proof corrupt')
   out={'state':'verified','id':t,'key':key,'result':result,'reused':True}
   self.db.execute('insert into jobs values(?,?,?,?,?)',(t,raw,key,'verified',canon(out)));self.event(t,'verified_shortcut',old[1]);return out
 def pulse(self):
  with self.lock,self.db:
   row=self.db.execute("select id,request,key from jobs where state='queued' order by rowid limit 1").fetchone()
   if not row:return {'state':'idle'}
   t,raw,k=row;q=json.loads(raw)
   self.db.execute('SAVEPOINT pulse_work')
   try:
    self.current();require(k==self.key(q),'stale queued request')
    m=self.validate(q)
    old=self.db.execute('select receipt,receipt_sha,revision from learned where key=?',(k,)).fetchone()
    if old:
     require(old[2]==self.revision and digest(json.loads(old[0]))==old[1],'cached proof corrupt')
     result=json.loads(old[0]);self.event(t,'verified_shortcut',old[1]);reuse=True
    else:
     ops=self.operations(m,q['goal']);plan=self.f.plan(q,m,ops);self.event(t,'factory_preflight',digest(plan))
     f=native.facts(m,q['source'],q['goal']);p,trace=native.propagate(native.route_seeds(m,q['goal']),native.EDGES)
     # Trace records the actually called native metric operations and output checks.
     actual=['verify-source','measure-facts','route-pulses']
     for op in ops[3:-1]:
      target={'loudness-review':'loudness','coverage-review':'segment','spectrum-review':'spectrum'}[op]
      require(target in {x['id'] for x in p},'native route missing operation');actual.append(op)
     require(bool(p) and 'guard' in {x['id'] for x in p},'native guard absent');actual.append('verify-result')
     result={'verified':True,'scope':'numeric_review_only','facts':f,'pulses':p,'trace':trace,'formulas':plan['formula'],'operations':actual,'source':q['source'],'goal':q['goal']}
     final=self.f.final(plan,actual,result);result['factory_final']=final;result['factory_preflight']=plan
     h=digest(result);x,y,z,w,mask=self.coords(m);near=self.nearest(m,q['goal'])
     self.db.execute('insert into learned values(?,?,?,?,?,?,?,?,?,?)',(k,canon(result),h,self.revision,x,y,z,w,mask,q['goal']))
     self.db.execute('insert into links values(?,?,?,?)',(digest(q['source']),k,self.revision,'verified_direct'))
     if near['nearest']:self.db.execute('insert into links values(?,?,?,?)',(near['nearest'],k,self.revision,'similar_review_advisory'))
     self.f.m.assertion(self.db,k,'verified_numeric_review',True,time.time(),None,h);self.event(t,'factory_final',h);reuse=False
    out={'state':'verified','id':t,'key':k,'result':result,'reused':reuse}
    self.db.execute("update jobs set state='verified',receipt=? where id=?",(canon(out),t));self.db.execute('RELEASE pulse_work');return out
   except (ValueError,KeyError,TypeError) as e:
    self.db.execute('ROLLBACK TO pulse_work');self.db.execute('RELEASE pulse_work')
    self.event(t,'negative',str(e)[:100]);self.f.m.reflect(self.db,'receita','orfeu-cognitive',{'key':k,'reason':str(e)[:100]})
    self.db.execute("update jobs set state='rejected' where id=?",(t,));return {'state':'rejected','id':t,'reason':str(e)[:100]}
