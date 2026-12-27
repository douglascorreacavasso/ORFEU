"""Additive, local reference-conditioned speech workflow; never trains or identifies a speaker."""
import hashlib,json,os,re,secrets,subprocess,sys,threading,time,wave
from pathlib import Path
from fila import enfileirar,status as fila_status
from biblioteca import listar,add_som
from xtts_voice_worker_r27 import PINS,sha,canonical
HEX=re.compile(r'^[a-f0-9]{64}$')
URI=re.compile(r'^/gerados/[^/\\?#]+\.(wav|mp3|flac|ogg|opus|m4a|aac|aiff?|wma|mp4|m4v|mov|webm|mkv|avi|mpeg|mpg)$',re.I)
WORKER_SHA='4840321fc93b35667561608c0f50ff74294157e7a26e14bd6874ac664417cb43'
def atomic(p,d):
 tmp=p.with_name(p.name+'.tmp-'+secrets.token_hex(5))
 with tmp.open('x',encoding='utf8') as f:json.dump(d,f,ensure_ascii=False,indent=2)
 os.replace(tmp,p)
def guard():
 import psutil
 if psutil.virtual_memory().available<8*2**30 or psutil.cpu_percent(.25)>=65:raise RuntimeError('Recursos locais insuficientes.')
def verify_sequence(dest,wr,sentences=None):
 # Independent verifier: exact per-phrase PCM and gap bytes inside final WAV.
 import numpy as np
 if wr.get('schema')!='orfeu-r28-xtts-sequence/1':return False
 rows=wr.get('phrase_receipts');f=dest/'fala.wav';sr=wr['sample_rate']
 if not isinstance(rows,list) or len(rows)!=wr['phrase_count'] or not 1<=len(rows)<=60 or sr!=24000 or (sentences is not None and len(sentences)!=len(rows)):raise ValueError('Recibos de frases incompletos.')
 end=0;voice=0
 with wave.open(str(f),'rb') as out:
  if (out.getframerate(),out.getnchannels(),out.getsampwidth(),out.getnframes())!=(sr,1,2,wr['frames']):raise ValueError('Formato final divergente.')
  for i,row in enumerate(rows):
   name=f'frase-{i+1:03d}.wav';q=dest/name
   if row.get('index')!=i+1 or row.get('file')!=name or q.is_symlink() or sha(q)!=row['output_sha256']:raise ValueError('SHA de frase divergente.')
   if sentences is not None and hashlib.sha256(sentences[i].encode()).hexdigest()!=row['text_sha256']:raise ValueError('Texto de frase divergente.')
   gap=6000 if i else 0
   if row['gap_before_frames']!=gap or row['start_frame']!=end+gap or row['end_frame']!=end+gap+row['frames']:raise ValueError('Ordem ou intervalo divergente.')
   out.setpos(end)
   if out.readframes(gap)!=b'\0'*(2*gap):raise ValueError('Intervalo não silencioso.')
   with wave.open(str(q),'rb') as z:
    if (z.getframerate(),z.getnchannels(),z.getsampwidth(),z.getnframes())!=(sr,1,2,row['frames']):raise ValueError('Formato de frase divergente.')
    raw=z.readframes(row['frames'])
   if raw!=out.readframes(row['frames']) or int(np.max(np.abs(np.frombuffer(raw,dtype='<i2').astype(np.int32))))>31784:raise ValueError('Cobertura, clipping ou bytes divergentes.')
   end=row['end_frame'];voice+=row['frames']
 if end!=wr['frames'] or voice!=wr['speech_frames'] or end-voice!=wr['gap_frames'] or end>360*sr or sha(f)!=wr['output_sha256']:raise ValueError('Cobertura final divergente.')
 return True
class Bridge:
 def __init__(self,root,ff,app):
  self.root=Path(root).resolve();self.ff=ff;self.app=app;self.lock=threading.RLock();self.out=self.root/'voice_reference_r27'
  if self.out.is_symlink():raise ValueError('root')
  self.out.mkdir(exist_ok=True)
  self.refs=self.out/'references';self.results=self.out/'results'
  for p in (self.refs,self.results):
   if p.is_symlink():raise ValueError('path')
   p.mkdir(exist_ok=True)
  self.db=self.out/'registry.json';self.csrf=secrets.token_hex(32);self.jobs=set();self.active=None
  self.worker=Path(__file__).resolve().parent/('speech_worker_src/xtts_voice_worker_r27.py' if getattr(sys,'frozen',False) else 'xtts_voice_worker_r27.py')
  self.reason=None;self.configured=False
  try:
   cfgpath=self.root/'r27_voice_runtime.json'
   if cfgpath.is_symlink() or cfgpath.stat().st_size>16384:raise ValueError('runtime')
   cfg=json.loads(cfgpath.read_text(encoding='utf-8-sig'))
   if cfg.get('schema')!='orfeu-local-xtts/1' or cfg.get('enabled') is not True:raise ValueError('runtime')
   self.python=Path(cfg['python']);self.model=Path(cfg['model']);self.python_sha=cfg['python_sha256']
   if not self.python.is_absolute() or not self.python.is_file() or self.python.is_symlink() or sha(self.python)!=self.python_sha:raise ValueError('python pin')
   if not self.model.is_absolute() or not self.model.is_dir() or self.model.is_symlink() or not (self.model/'tos_agreed.txt').is_file():raise ValueError('model')
   if any(not (self.model/k).is_file() or (self.model/k).is_symlink() for k in PINS):raise ValueError('model incomplete')
   if sha(self.worker)!=WORKER_SHA:raise ValueError('worker pin')
   self.configured=True
  except Exception:self.reason='Runtime XTTS local não configurado, pesos incompletos ou pinos divergentes.'
 def load(self):
  if not self.db.exists():return {'references':{},'results':{}}
  if self.db.is_symlink() or self.db.stat().st_size>8*1024*1024:raise RuntimeError('registro inválido')
  v=json.loads(self.db.read_text(encoding='utf8'))
  if not isinstance(v.get('references'),dict) or not isinstance(v.get('results'),dict):raise RuntimeError('registro inválido')
  return v
 def source(self,url):
  if not isinstance(url,str) or not URI.fullmatch(url):raise ValueError('Fonte inválida.')
  row=next((x for x in listar() if x.get('url')==url and 'fonte_original' in x.get('tags',[])),None)
  if not row:raise ValueError('Somente original local importado.')
  f=self.root/'gerados'/Path(url).name
  if not f.is_file() or f.is_symlink() or f.resolve().parent!=(self.root/'gerados').resolve():raise ValueError('Fonte indisponível.')
  return row,f
 def sources(self):
  res=[]
  for x in listar():
   if 'fonte_original' not in x.get('tags',[]) or not URI.fullmatch(str(x.get('url',''))):continue
   try:row,f=self.source(x['url'])
   except ValueError:continue
   meta=row.get('source_metadata') or {};res.append({'url':row['url'],'name':row.get('nome'),'group':meta.get('group_label'),'duration':meta.get('duration_s'),'source_sha256':meta.get('source_sha256')})
  return res
 def clip_path(self,id):
  if not isinstance(id,str) or not HEX.fullmatch(id):raise ValueError('recorte')
  f=self.refs/(id+'.wav')
  if f.is_symlink() or not f.is_file() or f.resolve().parent!=self.refs.resolve():raise ValueError('recorte')
  return f
 def prepare(self,b):
  if set(b)!={'url','group','start','end'}:raise ValueError('Contrato de recorte inválido.')
  group=b['group']
  if not isinstance(group,str) or not 1<=len(group.strip())<=80 or any(ord(c)<32 for c in group):raise ValueError('Nome do grupo inválido.')
  if type(b['start']) not in (int,float) or type(b['end']) not in (int,float):raise ValueError('Tempos inválidos.')
  a,z=float(b['start']),float(b['end'])
  if not 0<=a<z<=14400 or not 3<=z-a<=18:raise ValueError('Selecione 3 a 18 segundos de fala exclusiva.')
  row,f=self.source(b['url']);meta=row.get('source_metadata') or {}
  if meta.get('group_label') and meta['group_label']!=group.strip():raise ValueError('Grupo informado diverge do grupo original.')
  guard();source_sha=sha(f)
  key=hashlib.sha256(canonical({'sha':source_sha,'group':group.strip(),'start':a,'end':z,'url':b['url']})).hexdigest()
  with self.lock:
   reg=self.load();old=reg['references'].get(key)
   if old:
    if sha(self.clip_path(key))!=old['clip_sha256']:raise RuntimeError('Recorte alterado.')
    return old
   path=self.refs/(key+'.wav');tmp=self.refs/(key+'.tmp.wav')
   if path.exists() or tmp.exists():raise RuntimeError('Recorte já existe sem recibo; não sobrescrever.')
   cp=subprocess.run([self.ff(),'-nostdin','-hide_banner','-loglevel','error','-ss',str(a),'-i',str(f),'-t',str(z-a),'-map','0:a:0','-vn','-sn','-dn','-ac','1','-ar','24000','-c:a','pcm_s16le','-n',str(tmp)],capture_output=True,timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   if cp.returncode or not tmp.is_file():raise ValueError('Não foi possível extrair a trilha.')
   import numpy as np
   with wave.open(str(tmp),'rb') as w:
    sr=w.getframerate();count=w.getnframes();x=np.frombuffer(w.readframes(count),dtype='<i2').astype(np.float32)/32768
    if sr!=24000 or w.getnchannels()!=1 or w.getsampwidth()!=2 or abs(count/sr-(z-a))>.16 or float(np.sqrt(np.mean(x*x)))<.001:raise ValueError('Recorte incompleto ou silencioso.')
   if sha(f)!=source_sha:raise RuntimeError('Original alterado.')
   os.replace(tmp,path)
   r={'id':key,'group':group.strip(),'source_url':b['url'],'source_name':row.get('nome'),'source_sha256':source_sha,'clip_sha256':sha(path),'start':a,'end':z,'duration_s':count/sr,'rms':float(np.sqrt(np.mean(x*x))),'approved':False,'identity_certified':False,'clean_speech_user_confirmed':False}
   reg['references'][key]=r;atomic(self.db,reg);return r
 def approve(self,b):
  if set(b)!={'id','confirmed_clean_exclusive','authorized'} or b['confirmed_clean_exclusive'] is not True or b['authorized'] is not True:raise ValueError('Confirme fala exclusiva, sem música ou outras vozes, e autorização.')
  with self.lock:
   reg=self.load();r=reg['references'].get(b['id'])
   if not r or sha(self.clip_path(r['id']))!=r['clip_sha256']:raise ValueError('Recorte indisponível.')
   _,f=self.source(r['source_url'])
   if sha(f)!=r['source_sha256']:raise ValueError('Original alterado.')
   r.update(approved=True,clean_speech_user_confirmed=True,authorized=True,approved_at=time.time())
   try:
    from speech_mining_recipe_r31 import queue_reference
    r['mining_recipe']=queue_reference(self.root/'dados_aprendizado'/'grafo_vozes',r)
   except Exception as exc:
    r['mining_recipe_error']=type(exc).__name__
   atomic(self.db,reg);return r
 def validate_synthesis(self,b):
  common={'group','ids','confirmed_original_dialogue','device'}
  if set(b) not in (common|{'text'},common|{'sentences'}) or b['confirmed_original_dialogue'] is not True or b['device'] not in ('auto','cpu'):raise ValueError('Confirme apenas fala original, sem música ou canto.')
  group=b['group'];ids=b['ids'];sentences=b.get('sentences',[b.get('text')])
  if not isinstance(sentences,list) or not 1<=len(sentences)<=60 or any(not isinstance(t,str) or not 1<=len(t.strip())<=180 for t in sentences) or sum(map(len,sentences))>9500 or not isinstance(ids,list) or not 1<=len(ids)<=3 or len(set(ids))!=len(ids) or not isinstance(group,str):raise ValueError('Escolha 1–3 recortes e 1–60 frases de até 180 caracteres (9500 total).')
  sentences=[t.strip() for t in sentences];text='\n'.join(sentences)
  reg=self.load();clips=[]
  for id in ids:
   r=reg['references'].get(id)
   if not r or r['group']!=group or r.get('approved') is not True or r.get('clean_speech_user_confirmed') is not True or r.get('authorized') is not True:raise ValueError('Somente recortes aprovados do mesmo grupo.')
   f=self.clip_path(id);_,src=self.source(r['source_url'])
   if sha(f)!=r['clip_sha256'] or sha(src)!=r['source_sha256']:raise ValueError('Fonte ou recorte alterado.')
   clips.append({'path':str(f),'sha256':r['clip_sha256'],'source_sha256':r['source_sha256'],'start':r['start'],'end':r['end'],'duration_s':r['duration_s'],'approved':True,'id':id})
  if sum(x['duration_s'] for x in clips)>30:raise ValueError('Limite de 30 s de referências.')
  return {'group':group,'reference_clips':clips,'text':text,'sentences':sentences,'speech_only':True,'confirmed_original_dialogue':True,'device':b['device']}
 def check_result(self,id):
  if not isinstance(id,str) or not HEX.fullmatch(id):raise ValueError('resultado')
  reg=self.load();r=reg['results'].get(id);f=self.results/id/'fala.wav'
  if not r or f.is_symlink() or not f.is_file() or f.resolve().parent!=(self.results/id).resolve() or sha(f)!=r['receipt']['output_sha256']:raise ValueError('Recibo ou saída inválida.')
  if r['receipt'].get('schema')=='orfeu-r28-xtts-sequence/1':verify_sequence(self.results/id,r['receipt'],r.get('sentences'))
  return r,f
 def worker_job(self,ctx,b):
  # Revalidate clean-reference receipt when the queued operation starts.
  ctx.checar_cancelamento();guard()
  obj=self.validate_synthesis(b);key=hashlib.sha256(canonical(obj)).hexdigest()
  with self.lock:
   reg=self.load()
   if key in reg['results']:
    r,f=self.check_result(key);return r
   dest=self.results/key
   if dest.exists():raise RuntimeError('Tentativa anterior sem recibo íntegro; nenhuma sobrescrita.')
   dest.mkdir()
  if sha(self.python)!=self.python_sha or sha(self.worker)!=WORKER_SHA:raise RuntimeError('Runtime alterado.')
  ctx.progresso(0,'XTTS local: carregando modelo e condicionando referência (percentual interno não publicado).')
  env=os.environ.copy();env.update(PYTHONUTF8='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
  with (dest/'worker.stdout').open('xb') as stdout,(dest/'worker.stderr').open('xb') as stderr:
   proc=subprocess.Popen([str(self.python),'-B',str(self.worker),str(self.model),str(dest)],stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,env=env,cwd=self.worker.parent,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   try:
    proc.stdin.write(canonical(obj));proc.stdin.close()
    deadline=time.monotonic()+1800;last=None
    while proc.poll() is None:
     ctx.checar_cancelamento()
     if time.monotonic()>deadline:raise RuntimeError('Tempo máximo da sequência excedido; resultados parciais preservados sem publicar.')
     try:
      pr=json.loads((dest/'progress.json').read_text(encoding='utf8'))
      c=int(pr['completed']);tot=int(pr['total']);sig=(pr['stage'],c,tot)
      if sig!=last and 0<=c<=tot==len(obj['sentences']):
       ctx.progresso(min(95,int(95*c/max(1,tot))),f"Frases com recibos: {c}/{tot} • {pr['stage']} • {int(pr['frames'])/24000:.1f} s produzidos (não ETA)")
       last=sig
     except (OSError,ValueError,KeyError,TypeError):pass
     time.sleep(.45)
   finally:
    if proc.poll() is None:
     proc.terminate()
     try:proc.wait(timeout=20)
     except subprocess.TimeoutExpired:raise RuntimeError('Worker próprio ainda encerrando; nenhum produto publicado.')
  if proc.returncode!=0:raise RuntimeError('XTTS local não concluiu; recibos parciais preservados; nenhum resultado anunciado.')
  wr=json.loads((dest/'worker_receipt.json').read_text(encoding='utf8'));f=dest/'fala.wav'
  if wr['contract_sha256']!=hashlib.sha256(canonical(obj)).hexdigest() or wr['model_pins']!=PINS or wr['output_sha256']!=sha(f) or wr['identity_certified'] is not False or wr['speech_only'] is not True:raise RuntimeError('Recibo divergente.')
  verify_sequence(dest,wr,obj['sentences'])
  ctx.checar_cancelamento()
  r={'id':key,'group':obj['group'],'text':obj['text'],'sentences':obj['sentences'],'reference_ids':[x['id'] for x in obj['reference_clips']],'reference_provenance':[{k:v for k,v in x.items() if k!='path'} for x in obj['reference_clips']],'receipt':wr,'state':'awaiting_validation','approved_output':False,'preview_url':'/api/r27/voice/result/'+key+'/audio'}
  with self.lock:
   reg=self.load();reg['results'][key]=r;atomic(self.db,reg)
  try:
   from clone_learning_r31 import record_operation
   r['learning_operation']=record_operation(self.root/'dados_aprendizado'/'grafo_vozes','clonagem','XTTS',f,[x['path'] for x in obj['reference_clips']],wr['output_sha256'])
  except Exception as exc:
   r['learning_error']=type(exc).__name__
  with self.lock:
   reg=self.load();reg['results'][key]=r;atomic(self.db,reg)
  return r
 def enqueue(self,b):
  if not self.configured:raise RuntimeError(self.reason)
  self.validate_synthesis(b)
  with self.lock:
   if self.active and fila_status(self.active).get('estado') in ('fila','rodando'):raise ValueError('Já existe fala em processamento.')
   jid=enfileirar('XTTS — fala original com referência aprovada',self.worker_job,b);self.jobs.add(jid);self.active=jid;return jid
 def publish(self,b):
  if set(b)!={'id','confirmed'} or b['confirmed'] is not True:raise ValueError('Confirme o resultado ouvido antes de publicar.')
  import shutil
  with self.lock:
   r,f=self.check_result(b['id'])
   if r.get('approved_output'):return r
   target=self.root/'gerados'/('voz-r27-'+r['id'][:32]+'.wav')
   if target.exists():raise RuntimeError('Arquivo de destino já existe; sem sobrescrita.')
   with f.open('rb') as a,target.open('xb') as z:shutil.copyfileobj(a,z)
   if sha(target)!=r['receipt']['output_sha256']:raise RuntimeError('Cópia divergente.')
   url='/gerados/'+target.name
   add_som(r['group']+' — fala de teste',url,tags=['voz','r27-voice-reference','fala-estimada','grupo_usuario:'+r['group']],tipo='voz',source_metadata={'group_label':r['group'],'identity_confirmed':False,'result_receipt_sha256':hashlib.sha256(canonical(r['receipt'])).hexdigest(),'output_sha256':r['receipt']['output_sha256'],'reference_ids':r['reference_ids']})
   self.app.extensions['r14_approve_products']([{'url':url,'sha256':r['receipt']['output_sha256']}])
   reg=self.load();r=reg['results'][b['id']];r.update(approved_output=True,state='approved',library_url=url,approved_at=time.time());atomic(self.db,reg);return r
def register(app,root,ff):
 from flask import jsonify,request,send_file
 b=Bridge(root,ff,app)
 app.extensions['orfeu_voice_reference']=b
 def valid():
  return request.remote_addr=='127.0.0.1' and request.headers.get('Origin')==request.host_url.rstrip('/') and request.headers.get('X-ORFEU-VOICE-CSRF')==b.csrf and request.is_json and request.content_length is not None and request.content_length<=16384
 def post(fn):
  if not valid():return jsonify(error='Origem/token/contrato'),403
  try:return jsonify(fn(request.get_json()))
  except (ValueError,KeyError,TypeError,RuntimeError,OSError) as e:return jsonify(error=str(e)[:180]),422
 @app.get('/api/r27/voice/status',endpoint="r27_voice_status")
 def status():
  if request.remote_addr!='127.0.0.1':return jsonify(error='local'),403
  reg=b.load();return jsonify(configured=b.configured,reason=b.reason,csrf=b.csrf,sources=b.sources(),references=list(reg['references'].values()),results=list(reg['results'].values()),active_job=b.active,scope='Fala original com referência limpa aprovada; não certifica identidade.')
 @app.post('/api/r27/voice/prepare',endpoint="r27_voice_prepare")
 def prepare():return post(b.prepare)
 @app.post('/api/r27/voice/approve',endpoint="r27_voice_approve")
 def approve():return post(b.approve)
 @app.post('/api/r27/voice/synthesize',endpoint="r27_voice_synthesis")
 def synthesis():return post(lambda x:{'job_id':b.enqueue(x)})
 @app.post('/api/r27/voice/publish',endpoint="r27_voice_publish")
 def publish():return post(b.publish)
 @app.get('/api/r27/voice/reference/<id>/audio',endpoint="r27_voice_ref_audio")
 def ref_audio(id):
  if request.remote_addr!='127.0.0.1':return jsonify(error='local'),403
  try:
   r=b.load()['references'][id];f=b.clip_path(id)
   if sha(f)!=r['clip_sha256']:raise ValueError('hash')
   return send_file(f,mimetype='audio/wav',conditional=True)
  except (ValueError,KeyError,OSError):return jsonify(error='recorte inválido'),404
 @app.get('/api/r27/voice/result/<id>/audio',endpoint="r27_voice_result_audio")
 def result_audio(id):
  if request.remote_addr!='127.0.0.1':return jsonify(error='local'),403
  try:r,f=b.check_result(id);return send_file(f,mimetype='audio/wav',conditional=True)
  except (ValueError,KeyError,OSError):return jsonify(error='resultado inválido'),404
 @app.get('/api/r27/voice/job/<id>',endpoint="r27_voice_job")
 def job(id):
  if request.remote_addr!='127.0.0.1' or id not in b.jobs:return jsonify(error='local/job'),404
  return jsonify(fila_status(id))
 return b


