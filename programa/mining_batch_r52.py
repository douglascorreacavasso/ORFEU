"""R52 durable explicitly-authorized batch; technical completion never waits for approval."""
from pathlib import Path
import json,hashlib,os,re,secrets,threading,time
from flask import request,jsonify
HEX=re.compile(r'^[a-f0-9]{64}$')
def scope_for(x):
 label=(x.get('source_metadata') or {}).get('group_label') or next((t[14:] for t in x.get('tags',[]) if isinstance(t,str) and t.startswith('grupo_usuario:')),'')
 return 'group:'+label if label else 'ungrouped'
def hash_file(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def verified(j):
 return isinstance(j,dict) and j.get('state') in ('awaiting_validation','archived') and HEX.fullmatch(str(j.get('receipt_sha256',''))) and bool(j.get('products')) and all(HEX.fullmatch(str(p.get('sha256',''))) for p in j['products'])
class Batch:
 def __init__(self,app,root,pipeline,provider=None,guard=None):
  self.app=app;self.root=Path(root);self.pipeline=pipeline;self.provider=provider;self.guard=guard or self.resource_guard
  self.path=self.root/'dados_aprendizado/mining_batch_r52.json';self.lock=threading.RLock();self.csrf=secrets.token_hex(32);self.worker=None;self.resume_paused=False
  self.data={'schema':'orfeu-mining-batch/1','mode':'idle','items':[],'scope':'','authorized':False}
  if self.path.is_file():
   d=json.loads(self.path.read_text(encoding='utf8'))
   if d.get('schema')==self.data['schema'] and isinstance(d.get('items'),list):self.data=d
   if self.data['mode'] in ('running','waiting_resources','pausing'):self.data['mode']='paused';self.save()
  # Explicit resume is required after app restart; navigating screens is not restart.
 def resource_guard(self):
  import psutil
  if psutil.virtual_memory().available<9*2**30 or psutil.cpu_percent(.15)>=55:raise RuntimeError('resource guard')
 def save(self):
  self.path.parent.mkdir(parents=True,exist_ok=True)
  t=self.path.with_suffix('.tmp');t.write_text(json.dumps(self.data,ensure_ascii=False,indent=2),encoding='utf8');os.replace(t,self.path)
 def status(self):
  with self.lock:
   j=json.loads(json.dumps(self.data));counts={}
   for x in j['items']:counts[x['state']]=counts.get(x['state'],0)+1
   return {'schema':j['schema'],'mode':j['mode'],'scope':j['scope'],'counts':counts,'total':len(j['items']),
   'current':next(({'url':x['url'],'sha':x.get('sha'),'state':x['state']} for x in j['items'] if x['state']=='active'),None),
   'worker_live':bool(self.worker and self.worker.is_alive()),'csrf':self.csrf,'review_optional':True,'weights_trained':False,'no_generation':True}
 def sources(self):
  if self.provider:return self.provider()
  from biblioteca import listar
  return listar()
 def completed(self,j):
  if not verified(j) or not HEX.fullmatch(str(j.get('source_sha256',''))):return False
  try:
   work=self.root/'gerados'/('.r15-'+j['source_sha256']);p=work/'pipeline-receipt.json'
   if p.is_symlink() or p.resolve().parent!=work.resolve():return False
   rec=json.loads(p.read_text(encoding='utf8'))
   digest=hashlib.sha256(json.dumps({k:v for k,v in rec.items() if k!='receipt_sha256'},sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
   if digest!=rec['receipt_sha256'] or digest!=j['receipt_sha256'] or rec['source_sha256']!=j['source_sha256'] or rec['products']!=j['products'] or rec['no_training'] is not True or rec['no_generation'] is not True:return False
   for v in rec['products']:
    u=v['url']
    if not re.fullmatch(r'/gerados/[^/\\?#]+',u):return False
    f=self.root/'gerados'/u.rsplit('/',1)[1]
    if not f.is_file() or f.is_symlink() or f.resolve().parent!=(self.root/'gerados').resolve():return False
   return True
  except (OSError,ValueError,KeyError,TypeError):return False
 def snapshot(self,scope):
  if not isinstance(scope,str) or len(scope)>160:raise ValueError('scope')
  if scope and scope_for({'source_metadata':{'group_label':scope[6:] if scope.startswith('group:') else ''}})!=scope:raise ValueError('group scope')
  if not isinstance(scope,str) or len(scope)>160:raise ValueError('scope')
  tech={x['url']:x['sha'] for x in self.pipeline.q.status()['items'] if isinstance(x.get('sha'),str) and HEX.fullmatch(x['sha'])}
  out=[];missing=[];seen=set();jobs=self.pipeline.status()['jobs']
  for x in self.sources():
   u=x.get('url')
   if 'fonte_original' not in x.get('tags',[]) or not isinstance(u,str) or not re.fullmatch(r'/gerados/[^/\\?#]+',u):continue
   g=scope_for(x)
   if scope and g!=scope:continue
   key=tech.get(u) or (x.get('source_metadata') or {}).get('source_sha256');key=key if isinstance(key,str) and HEX.fullmatch(key) else None
   if key in seen:continue
   try:p=self.pipeline.q.source(u);st=p.stat()
   except (OSError,ValueError,RuntimeError):
    missing.append({'url':u,'sha':key,'group_scope':g,'bytes':None,'mtime_ns':None,'state':'blocked','error':'Original unavailable; no processing attempted'});continue
   if key:seen.add(key)
   state='complete' if self.completed(jobs.get(key)) else 'pending'
   out.append({'url':u,'sha':key,'group_scope':g,'bytes':st.st_size,'mtime_ns':st.st_mtime_ns,'state':state})
  for item in missing:
   if item['sha'] in seen:continue
   if item['sha']:seen.add(item['sha'])
   out.append(item)
  if not out or len(out)>20000:raise ValueError('no authorized sources or queue limit')
  return out
 def start(self,scope):
  with self.lock:
   if self.worker and self.worker.is_alive():raise ValueError('batch already active')
   items=self.snapshot(scope)
   self.data={'schema':self.data['schema'],'mode':'running','items':items,'scope':scope,'authorized':True,'created_ns':time.time_ns()}
   self.resume_paused=False;self.save();self.launch()
 def launch(self):
  self.worker=threading.Thread(target=self.loop,name='orfeu-mining-batch-r52',daemon=True);self.worker.start()
 def pause(self):
  with self.lock:
   if self.data['mode'] in ('running','waiting_resources'):self.data['mode']='pausing' if self.worker and self.worker.is_alive() else 'paused';self.save()
 def resume(self):
  with self.lock:
   if not self.data['authorized'] or self.data['mode']!='paused' or self.worker and self.worker.is_alive():raise ValueError('no paused authorized batch')
   self.data['mode']='running';self.resume_paused=True;self.save();self.launch()
 def item(self,x,state,error=None):
  with self.lock:x['state']=state;x['error']=error;self.save()
 def loop(self):
  try:
   while True:
    with self.lock:
     if self.data['mode']=='pausing':
      if self.pipeline.status().get('worker_live'):wait=True
      else:self.data['mode']='paused';self.save();return
     else:wait=False
     x=next((v for v in self.data['items'] if v['state'] in ('pending','active')),None)
     if not x and not wait:self.data['mode']='complete';self.save();return
    if wait:time.sleep(.5);continue
    st=self.pipeline.status();key=x.get('sha');job=st['jobs'].get(key) if key else None
    if st.get('worker_live') or st.get('running'):
     time.sleep(.75);continue
    if self.completed(job):self.item(x,'complete');continue
    elif job and job.get('state') in ('awaiting_validation','archived'):self.item(x,'blocked','Receipt inconsistent; original preserved');continue
    lazy=self.app.extensions.get('lazy_import_r44')
    if lazy and lazy.worker and lazy.worker.is_alive():time.sleep(.75);continue
    if job and job.get('state')=='paused' and not self.resume_paused:
     with self.lock:self.data['mode']='paused';self.save();return
    if job and job.get('state')=='blocked':self.item(x,'blocked','Technical failure; original preserved');continue
    if not st.get('adapter_available'):self.item(x,'blocked','Local separator unavailable');continue
    try:self.guard()
    except Exception:
     with self.lock:
      if self.data['mode'] not in ('pausing','waiting_resources'):self.data['mode']='waiting_resources';self.save()
     time.sleep(2);continue
    with self.lock:
     if self.data['mode']=='pausing':continue
     self.data['mode']='running'
    try:
     p=self.pipeline.q.source(x['url']);s=p.stat()
     if (s.st_size,s.st_mtime_ns)!=(x['bytes'],x['mtime_ns']):raise ValueError('Original changed after authorization')
     actual=hash_file(p)
     if key and actual!=key:raise ValueError('Original SHA changed')
     x['sha']=actual;key=actual
     job=self.pipeline.status()['jobs'].get(key)
     if self.completed(job):self.item(x,'complete');continue
     if job and job.get('state') in ('awaiting_validation','archived'):self.item(x,'blocked','Receipt inconsistent; original preserved');continue
     if job and (job.get('state')=='waiting_resources' or job.get('state')=='paused' and self.resume_paused) and job.get('resume_available'):
      self.item(x,'active');self.pipeline.resume(key,True,x['group_scope']);self.resume_paused=False
     elif job and job.get('state')=='paused':
      with self.lock:self.data['mode']='paused';self.save();return
     elif job and job.get('state')=='blocked':self.item(x,'blocked','Technical failure; original preserved')
     elif job and job.get('state')=='waiting_resources':self.item(x,'blocked','No resumable checkpoint; original preserved')
     else:self.item(x,'active');self.pipeline.start(x['url'],True,key,x['group_scope'])
    except (OSError,ValueError,RuntimeError) as e:
     # Ownership race is transient, but invalid source/group is not.
     st=self.pipeline.status()
     if st.get('worker_live') or st.get('running') or (lazy and lazy.worker and lazy.worker.is_alive()):time.sleep(.75);continue
     try:self.guard()
     except Exception:
      with self.lock:
       if self.data['mode']!='pausing':self.data['mode']='waiting_resources';self.save()
      time.sleep(2);continue
     self.item(x,'blocked',str(e)[:160])
  except Exception as e:
   with self.lock:
    self.data['mode']='paused';self.data['error']=type(e).__name__+': '+str(e)[:160];self.save()
  finally:
   with self.lock:self.worker=None
def register(app,root,pipeline,provider=None,guard=None):
 b=Batch(app,root,pipeline,provider,guard);app.extensions['r52_mining_batch']=b
 @app.get('/api/r52/mining-batch/status')
 def r52_batch_status():return jsonify(b.status()) if request.remote_addr=='127.0.0.1' else (jsonify(error='local'),403)
 @app.post('/api/r52/mining-batch/command')
 def r52_batch_command():
  if request.remote_addr!='127.0.0.1' or request.headers.get('Origin')!=request.host_url.rstrip('/') or request.headers.get('X-ORFEU-BATCH-CSRF')!=b.csrf:return jsonify(error='origin/token'),403
  try:
   d=request.get_json(silent=True)
   if not isinstance(d,dict) or d.get('confirmed') is not True:raise ValueError('explicit confirmation')
   if d.get('action')=='start' and set(d)=={'action','confirmed','scope'}:b.start(d['scope'])
   elif d.get('action')=='pause' and set(d)=={'action','confirmed'}:b.pause()
   elif d.get('action')=='resume' and set(d)=={'action','confirmed'}:b.resume()
   else:raise ValueError('contract')
   return jsonify(b.status())
  except (ValueError,OSError,TypeError,KeyError,RuntimeError) as e:return jsonify(error=str(e)[:160]),422
