"""R50: local catalog credits and vocal reference associations, never biometric identity."""
import hashlib, json, re, secrets, sqlite3, time, unicodedata
from pathlib import Path
from contextlib import closing
from flask import request,jsonify

VERSION='r50/1'
STATES={'confirmed','rejected','excluded','suggested'}
ROLES={'artist','band','featured','lead','backing','unknown'}
HEX=re.compile(r'^[a-f0-9]{64}$')
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def file_sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def text(x):
 if not isinstance(x,str) or not 1<=len(x.strip())<=120 or any(ord(c)<32 for c in x):raise ValueError('invalid label')
 return x.strip()
def norm(x):return unicodedata.normalize('NFKC',x).casefold().strip()
def entity(kind,name,ref=None):
 name=text(name)
 if kind not in ('artist','band','featured','voice','group'):raise ValueError('kind')
 if kind=='voice' and (not isinstance(ref,str) or not HEX.fullmatch(ref)):raise ValueError('reference SHA required')
 if kind!='voice' and ref is not None:raise ValueError('unexpected reference')
 return {'id':digest([kind,norm(name),ref]),'kind':kind,'label':name,'reference_sha256':ref,'identity_certified':False}
def safe_url(u):
 return isinstance(u,str) and bool(re.fullmatch(r'/gerados/[^/\\?#]+',u))
def candidate(source,e,role,origin,evidence):
 return {'link_id':digest([source,e['id'],role]),'source_sha256':source,'entity':e,'role':role,'origin':origin,
 'evidence_sha256':digest(evidence),'state':'suggested','identity_certified':False}
def candidates(records,technical):
 by_url={x['url']:x['sha'] for x in technical if x.get('state')=='complete' and safe_url(x.get('url')) and HEX.fullmatch(str(x.get('sha','')))}
 result={}
 for x in records:
  u=x.get('url');sha=by_url.get(u);m=x.get('source_metadata') or {}
  if not sha or not isinstance(m,dict) or x.get('source_kind')!='native_biblioteca' or x.get('tipo') not in ('musica','music','faixa'):continue
  if m.get('source_sha256',sha)!=sha:continue
  k=str(m.get('source_kind','unknown')).lower()
  # Explicit synthetic candidates or clinical speech reference cannot be guessed into musical group.
  tags=[str(t).lower() for t in x.get('tags',[])]
  if any(z in k for z in ('synthetic','sintet','voice_reference')) or any('sintet' in t or 'synthetic' in t for t in tags):continue
  row=result.setdefault(sha,{'source_sha256':sha,'urls':[],'references':[],'title':x.get('original_name') or x.get('nome') or 'Sem nome','proposals':{},'source_kind':k,'voice_state':'abstain_model_unavailable','overlap_state':'unknown','identity_certified':False})
  row['urls'].append(u)
  row['references'].append({'url':u,'candidate_id':x.get('candidate_id'),'cover':x.get('capa'),'cover_origin':x.get('cover_origin'),'cover_metadata':x.get('cover_metadata'),'cover_state':x.get('cover_state'),'cover_lookup_available':x.get('cover_lookup_available')})
  suggestions=[]
  for field,kind in (('artist','artist'),('artista','artist'),('band','band'),('banda','band')):
   value=m.get(field) or x.get(field)
   if isinstance(value,str) and value.strip():suggestions.append((kind,value,'metadata',field))
  name=m.get('original_filename') or x.get('original_name') or x.get('nome') or ''
  # Filename is only a heuristic, never full identity or inferred band membership.
  if isinstance(name,str):
   match=re.match(r'^\s*(?:\d{1,3}[.\-_ ]+)?(.{2,100}?)\s+-\s+\S',name)
   if match:suggestions.append(('artist',match.group(1),'filename','original_filename'))
  # Imported group labels are generic groups, not performers.
  if isinstance(m.get('group_label'),str) and m['group_label'].strip():suggestions.append(('group',m['group_label'],'group_metadata','group_label'))
  for kind,label,origin,field in suggestions:
   try:e=entity(kind,label);p=candidate(sha,e,kind if kind!='group' else 'unknown',origin,{'url':u,'field':field,'value':label});row['proposals'].setdefault(p['link_id'],p)
   except ValueError:continue
 return result

class Store:
 def __init__(self,root,provider):
  self.root=Path(root);self.db=self.root/'dados_aprendizado/artist_grouping_r50.sqlite3';self.provider=provider
  self.csrf=secrets.token_hex(32)
 def connect(self):
  self.db.parent.mkdir(parents=True,exist_ok=True)
  c=sqlite3.connect(self.db,timeout=5);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON')
  c.execute('CREATE TABLE IF NOT EXISTS grouping_event(id TEXT PRIMARY KEY,link_id TEXT NOT NULL,source_sha TEXT NOT NULL,entity_id TEXT NOT NULL,state TEXT NOT NULL,prev_event TEXT REFERENCES grouping_event(id),payload TEXT NOT NULL,recorded_ns INTEGER NOT NULL)')
  c.execute('CREATE INDEX IF NOT EXISTS grouping_source_link ON grouping_event(source_sha,link_id)')
  c.execute('CREATE TABLE IF NOT EXISTS metadata_receipt(id TEXT PRIMARY KEY,source_sha TEXT NOT NULL,url TEXT NOT NULL,payload TEXT NOT NULL)')
  c.execute('CREATE INDEX IF NOT EXISTS metadata_source ON metadata_receipt(source_sha)')
  return c
 def inventory(self):
  rows=candidates(*self.provider()[:2])
  with closing(self.connect()) as c:
   for row in rows.values():
    for r in c.execute('SELECT payload,url,id FROM metadata_receipt WHERE source_sha=? ORDER BY rowid DESC',(row['source_sha256'],)):
     z=json.loads(r['payload']);path=self.root/'gerados'/r['url'].rsplit('/',1)[1]
     try:st=path.stat()
     except OSError:continue
     if r['url'] not in row['urls'] or st.st_size!=z.get('source_size') or st.st_mtime_ns!=z.get('source_mtime_ns'):continue
     for item in z['entries']:
      e=entity(item['kind'],item['label']);p=candidate(row['source_sha256'],e,item['kind'] if item['kind']!='group' else 'unknown','embedded_metadata',{'receipt':r['id'],'field':item['field']})
      row['proposals'][p['link_id']]=p
     break
  return rows
 def observe_source(self,url,key):
  if not safe_url(url) or not HEX.fullmatch(str(key)):raise ValueError('source')
  p=self.root/'gerados'/url.rsplit('/',1)[1]
  if not p.is_file() or p.is_symlink() or p.resolve().parent!=(self.root/'gerados').resolve():raise ValueError('local original')
  st=p.stat()
  with closing(self.connect()) as c:
   for rec in c.execute('SELECT payload,id FROM metadata_receipt WHERE source_sha=? AND url=? ORDER BY rowid DESC',(key,url)):
    z=json.loads(rec['payload'])
    if (z.get('source_size'),z.get('source_mtime_ns'))==(st.st_size,st.st_mtime_ns):return z
  from artist_metadata_r50 import read
  z=read(p,key)
  if z['state'] in ('observed','absent'):
   with closing(self.connect()) as c:
    c.execute('INSERT OR IGNORE INTO metadata_receipt VALUES(?,?,?,?)',(digest(z),key,url,json.dumps(z,ensure_ascii=False)));c.commit()
  return z
 def latest(self,c):
  return {r['link_id']:json.loads(r['payload']) for r in c.execute('SELECT a.payload,a.link_id FROM grouping_event a JOIN (SELECT link_id,MAX(rowid) AS rid FROM grouping_event GROUP BY link_id) m ON a.rowid=m.rid')}
 def status(self):
  snapshot=self.provider();rows=candidates(*snapshot[:2]);extra=snapshot[2] if len(snapshot)>2 else {}
  jobs=extra.get('jobs',{});approved=extra.get('approved',set());pending=extra.get('pending',set())
  for key,row in rows.items():
   j=jobs.get(key,{})
   row['extraction_state']=j.get('state','pending')
   row['products']=[{'label':p['label'],'url':p['url'],'sha256':p['sha256'],'rms':p.get('rms'),'duration_s':p.get('duration_s'),'state':'validated' if p['url'] in approved else 'awaiting_validation' if p['url'] in pending else 'unavailable'} for p in j.get('products',[]) if safe_url(p.get('url')) and HEX.fullmatch(str(p.get('sha256','')))]
  used={u for row in rows.values() for u in row['urls']}
  unindexed=[{'url':x['url'],'title':x.get('original_name') or x.get('nome') or 'Sem nome','state':'awaiting_verified_index'} for x in snapshot[0] if safe_url(x.get('url')) and x['url'] not in used]
  with closing(self.connect()) as c:
   latest=self.latest(c)
   for row in rows.values():
    row['metadata_state']='not_scanned'
    for r in c.execute('SELECT payload,url,id FROM metadata_receipt WHERE source_sha=? ORDER BY rowid DESC',(row['source_sha256'],)):
     z=json.loads(r['payload']);path=self.root/'gerados'/r['url'].rsplit('/',1)[1]
     try:st=path.stat()
     except OSError:continue
     if r['url'] not in row['urls'] or st.st_size!=z.get('source_size') or st.st_mtime_ns!=z.get('source_mtime_ns'):continue
     row['metadata_state']=z['state'];row['metadata_receipt_sha256']=r['id']
     for item in z['entries']:
      e=entity(item['kind'],item['label']);p=candidate(row['source_sha256'],e,item['kind'] if item['kind']!='group' else 'unknown','embedded_metadata',{'receipt':r['id'],'field':item['field']})
      row['proposals'][p['link_id']]=p
     break
   history=c.execute('SELECT COUNT(*) FROM grouping_event').fetchone()[0]
  for row in rows.values():
   row['links']=list({**row.pop('proposals'),**{k:v for k,v in latest.items() if v['source_sha256']==row['source_sha256']}}.values())
   row['multiple_voice_links']=sum(x['entity']['kind']=='voice' and x['state']=='confirmed' for x in row['links'])>1
   row['warnings']=['Modelo de comparacao de identidade vocal indisponivel; a presenca ou sobreposicao de vozes nao foi determinada.']
   if row['multiple_voice_links']:row['warnings'].append('Multiplos perfis relacionados manualmente; nao confirma simultaneidade.')
  groups={}
  for row in rows.values():
   for x in row['links']:
    if x['state'] not in ('confirmed','suggested') or x['entity']['kind']=='voice':continue
    g=groups.setdefault(x['entity']['id'],{'entity':x['entity'],'confirmed':[],'suggested':[]})
    g[x['state']].append({'source_sha256':row['source_sha256'],'link_id':x['link_id']})
  voice={x['entity']['id']:x['entity'] for row in rows.values() for x in row['links'] if x['entity']['kind']=='voice' and x['state']=='confirmed'}
  return {'version':VERSION,'csrf':self.csrf,'rows':list(rows.values()),'groups':list(groups.values()),'voice_profiles':list(voice.values()),'history_count':history,'unindexed_originals':unindexed,
   'model_state':'abstain_model_unavailable','identity_certified':False,'weights_trained':False,'automatic_ranking':False,'scope':'catalog associations only'}
 def verify_source(self,row):
  # Only current registered local content is eligible; one hash per selected source.
  if not row['urls']:raise ValueError('no source')
  for u in row['urls']:
   p=self.root/'gerados'/u.rsplit('/',1)[1]
   if not p.is_symlink() and p.is_file() and p.resolve().parent==(self.root/'gerados').resolve() and file_sha(p)==row['source_sha256']:return
  raise ValueError('local source no longer matches verified SHA')
 def event(self,c,old,p,state,reason):
  if state not in STATES:raise ValueError('state')
  if old and old['state']==state:return old
  if old is None and state=='suggested':return p
  previous=(old or {}).get('event_id')
  eid=digest([p['link_id'],previous,state,reason])
  q={**p,'state':state,'event_id':eid,'previous_event_id':previous,'reason':reason,'actor':'explicit_local_user','recorded_ns':time.time_ns(),'version':VERSION,'identity_certified':False}
  c.execute('INSERT INTO grouping_event VALUES(?,?,?,?,?,?,?,?)',(eid,p['link_id'],p['source_sha256'],p['entity']['id'],state,previous,json.dumps(q,ensure_ascii=False),q['recorded_ns']))
  return q
 def command(self,d):
  if not isinstance(d,dict) or d.get('confirmed') is not True:raise ValueError('explicit confirmation required')
  act=d.get('action');rows=self.inventory()
  if act=='inspect_tags':
   if set(d)!={'action','confirmed','source_sha256'} or d['source_sha256'] not in rows:raise ValueError('tag inspection contract')
   row=rows[d['source_sha256']]
   # Actual SHA checked by bounded metadata probe; no identity or association created.
   result=self.observe_source(row['urls'][0],row['source_sha256'])
   return {**self.status(),'metadata_probe_state':result['state']}
  if act=='review':
   if set(d)!={'action','confirmed','targets','state','reason'} or d['state'] not in STATES or not isinstance(d['targets'],list) or not 1<=len(d['targets'])<=20:raise ValueError('review contract')
   targets=d['targets'];reason=text(d['reason'])
   if len({(x.get('source_sha256'),x.get('link_id')) for x in targets})!=len(targets):raise ValueError('duplicate targets')
  elif act in ('manual_credit','manual_voice','same_voice_other_band'):
   allowed={'action','confirmed','source_sha256','label','kind','role'} if act=='manual_credit' else {'action','confirmed','source_sha256','label','reference_sha256','role','reference_authorized'} if act=='manual_voice' else {'action','confirmed','source_sha256','voice_profile_id','band_label','role'}
   if set(d)!=allowed:raise ValueError('manual contract')
   targets=[{'source_sha256':d['source_sha256']}]
  else:raise ValueError('unknown action')
  for t in targets:
   if not isinstance(t,dict) or t.get('source_sha256') not in rows:raise ValueError('unknown source')
   self.verify_source(rows[t['source_sha256']])
  with closing(self.connect()) as c:
   c.execute('BEGIN IMMEDIATE')
   latest=self.latest(c)
   if act=='review':
    for t in targets:
     if set(t)!={'source_sha256','link_id'}:raise ValueError('target contract')
     row=rows[t['source_sha256']]
     p=latest.get(t['link_id']) or row['proposals'].get(t['link_id'])
     if not p or p['source_sha256']!=row['source_sha256']:raise ValueError('cross-source link')
     self.event(c,latest.get(p['link_id']),p,d['state'],reason)
   else:
    key=d['source_sha256'];role=d['role']
    if act=='manual_credit':
     if d['kind'] not in ('artist','band','featured','group') or role!=('unknown' if d['kind']=='group' else d['kind']):raise ValueError('credit role')
     es=[(entity(d['kind'],d['label']),role)]
    elif act=='manual_voice':
     if d['reference_authorized'] is not True or d['reference_sha256'] not in rows or role not in ('lead','backing','unknown'):raise ValueError('authorized local reference required')
     self.verify_source(rows[d['reference_sha256']]);es=[(entity('voice',d['label'],d['reference_sha256']),role)]
    else:
     if role not in ('lead','backing','unknown'):raise ValueError('voice role')
     refs=[v['entity'] for v in latest.values() if v['entity']['kind']=='voice' and v['entity']['id']==d['voice_profile_id'] and v['state']=='confirmed' and v['source_sha256']!=key]
     if not refs:raise ValueError('confirmed reference in another source required')
     band=entity('band',d['band_label'])
     prior_sources={v['source_sha256'] for v in latest.values() if v['entity']['kind']=='voice' and v['entity']['id']==d['voice_profile_id'] and v['state']=='confirmed' and v['source_sha256']!=key}
     if any(v['entity']['id']==band['id'] and v['state']=='confirmed' and v['source_sha256'] in prior_sources for v in latest.values()):raise ValueError('same band; use separate manual association')
     es=[(band,'band'),(refs[0],role)]
    for e,role in es:
     p=candidate(key,e,role,'manual',{'actor':'explicit_local_user','operation':act})
     self.event(c,latest.get(p['link_id']),p,'confirmed',act)
   c.commit()
  return self.status()

def register(app,root,provider=None):
 def live_provider():
  flow=app.view_functions['r5_workflow']().get_json()
  tech=app.extensions.get('rms_incremental')
  pipeline=app.extensions.get('r15_pipeline')
  return flow['inputs']+flow['archived_inputs'],tech.status()['items'] if tech else [],{'jobs':pipeline.status()['jobs'] if pipeline else {},'approved':{x.get('url') for x in flow['approved']},'pending':{x.get('url') for x in flow['awaiting_validation']}}
 store=Store(root,provider or live_provider);app.extensions['r50_artist_grouping']=store
 @app.get('/api/r50/artist-groups/status')
 def r50_artist_groups_status():
  if request.remote_addr!='127.0.0.1':return jsonify(error='local only'),403
  try:return jsonify(store.status())
  except (ValueError,OSError,sqlite3.Error,TypeError,KeyError) as e:return jsonify(error=str(e)[:180]),422
 @app.post('/api/r50/artist-groups/command')
 def r50_artist_groups_command():
  if request.remote_addr!='127.0.0.1' or request.headers.get('Origin')!=request.host_url.rstrip('/') or request.headers.get('X-ORFEU-R50-CSRF')!=store.csrf:return jsonify(error='origin/token'),403
  try:return jsonify(store.command(request.get_json(silent=True)))
  except (ValueError,OSError,sqlite3.Error,TypeError,KeyError,AttributeError) as e:return jsonify(error=str(e)[:180]),422
