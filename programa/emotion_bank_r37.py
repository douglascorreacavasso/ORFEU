"""Private internal emotion/research bank, separate from the public music library.
Actor-split benchmarks and actual weights are retained even when rejected.
No emotion or identity is certified from waveform alone."""
from pathlib import Path
import json,hashlib,sqlite3,math
from contextlib import closing
import numpy as np
from spectrum_layers_r36 import analyze,sha
SCHEMA="""
CREATE TABLE IF NOT EXISTS datasets(id TEXT PRIMARY KEY,source_url TEXT NOT NULL,revision TEXT NOT NULL,license TEXT NOT NULL,scope TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS samples(sha TEXT PRIMARY KEY,dataset_id TEXT NOT NULL REFERENCES datasets(id),path TEXT NOT NULL,actor TEXT NOT NULL,emotion TEXT NOT NULL,intensity TEXT NOT NULL,split TEXT NOT NULL,seconds REAL NOT NULL,features TEXT NOT NULL,source_url TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY,emotion TEXT NOT NULL,intensity TEXT NOT NULL,description TEXT NOT NULL,recipe TEXT NOT NULL,features TEXT NOT NULL,scope TEXT NOT NULL,approved INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS anchors(profile_id TEXT REFERENCES profiles(id),sample_sha TEXT REFERENCES samples(sha),split TEXT NOT NULL,PRIMARY KEY(profile_id,sample_sha));
CREATE TABLE IF NOT EXISTS detectors(id TEXT PRIMARY KEY,weights_sha TEXT NOT NULL,weights_path TEXT NOT NULL,source TEXT NOT NULL,license TEXT NOT NULL,method TEXT NOT NULL,scope TEXT NOT NULL,metrics TEXT NOT NULL,production_allowed INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY,detector_id TEXT REFERENCES detectors(id),receipt_sha TEXT NOT NULL,receipt_path TEXT NOT NULL,scope TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS paired_prosody_weights(id TEXT PRIMARY KEY,emotion TEXT NOT NULL,intensity TEXT NOT NULL,weights TEXT NOT NULL,proof_sha TEXT NOT NULL,source_path TEXT NOT NULL,production_allowed INTEGER NOT NULL);
"""
def path(root):return Path(root)/'dados_aprendizado/emotion_profiles_r37.sqlite3'
def connect(root):
 p=path(root);p.parent.mkdir(parents=True,exist_ok=True);c=sqlite3.connect(p);c.execute('PRAGMA foreign_keys=ON');c.executescript(SCHEMA);return c
def status(root):
 if not path(root).is_file():return {'state':'missing','samples':0,'profiles':0,'detectors':0,'production_detectors':0}
 with closing(sqlite3.connect(path(root).resolve().as_uri()+'?mode=ro',uri=True)) as c:
  return {'state':'research_bank','samples':c.execute('SELECT count(*) FROM samples').fetchone()[0],'profiles':c.execute('SELECT count(*) FROM profiles').fetchone()[0],'actors':c.execute('SELECT count(DISTINCT actor) FROM samples').fetchone()[0],'split_counts':dict(c.execute('SELECT split,count(*) FROM samples GROUP BY split')),'emotion_counts':dict(c.execute('SELECT emotion,count(*) FROM samples GROUP BY emotion')),'detectors':c.execute('SELECT count(*) FROM detectors').fetchone()[0],'production_detectors':c.execute('SELECT count(*) FROM detectors WHERE production_allowed=1').fetchone()[0],'evidence':c.execute('SELECT count(*) FROM evidence').fetchone()[0],'integrity':c.execute('PRAGMA integrity_check').fetchone()[0]}
def fetch_features(file,h):
 a=analyze(file,h,40,10);s=a['summary'];m=s['metrics'];f={}
 for k in ('rms_dbfs','centroid_hz','flatness','f0_hz','harmonic_noise_proxy_db','spectral_flux'):
  for stat in ('median','p10','p90'):
   f[k+'_'+stat]=m[k][stat] if m[k] else None
 f['active_fraction']=s['active_frames']/s['frames'];f['voiced_fraction']=sum(q['f0_hz'] is not None for q in a['frames'])/s['frames'];f['duration_s']=a['duration_s']
 for i,v in enumerate(s['band_energy_median']):f[f'band_{i}_median']=v
 for k,v in a['modulation'].items():f['modulation_'+k]=v
 for i in range(3):
  vals=[q['formants_estimated_hz'][i] for q in a['frames'] if len(q['formants_estimated_hz'])>i];f[f'formant_{i+1}_median']=float(np.median(vals)) if vals else None
 return f
def linear_inference(features,weights):
 names=weights['feature_names'];x=np.array([features[n] if features[n] is not None else np.nan for n in names],dtype=float)
 x=np.where(np.isfinite(x),x,np.asarray(weights['impute_dev_median']));scale=np.asarray(weights['dev_scaler_scale']);assert np.all(scale>0);x=(x-np.asarray(weights['dev_scaler_mean']))/scale
 z=np.asarray(weights['coefficients'])@x+np.asarray(weights['intercepts']);z-=np.max(z);prob=np.exp(z);prob/=sum(prob)
 idx=int(np.argmax(prob));return {'research_estimate':weights['classes'][idx],'scores':dict(zip(weights['classes'],[float(v) for v in prob])),'production_decision':'abstain','reason':'pilot detector not approved, language/domain not validated'}
def energy_profile(file,h):
 a=analyze(file,h,40,10);rows=a['frames'];active=[r['rms_dbfs'] for r in rows if r['active']]
 if len(active)<3:return {'state':'abstain','reason':'insufficient active signal','frames':[]}
 low,high=np.percentile(active,[25,75])
 # Relative within utterance; intensity does not identify emotion or absolute loudness.
 result=[{'t_s':r['t_s'],'dbfs':r['rms_dbfs'],'state':'quiet_or_unvoiced' if not r['active'] else 'low_relative' if r['rms_dbfs']<low else 'high_relative' if r['rms_dbfs']>high else 'middle_relative'} for r in rows]
 return {'state':'measured_relative_energy','lower_quartile_dbfs':float(low),'upper_quartile_dbfs':float(high),'frames':result,'emotion_certified':False}
def register(app,root):
 from flask import request,jsonify,send_file
 @app.get('/api/r37/emotion/bank')
 def r37_emotion_bank_status():
  if request.remote_addr not in ('127.0.0.1','::1'):return jsonify(error='local only'),403
  s=status(root)
  if not path(root).is_file():return jsonify(s)
  with closing(sqlite3.connect(path(root).resolve().as_uri()+'?mode=ro',uri=True)) as c:
   c.row_factory=sqlite3.Row
   s['profile_items']=[dict(x) for x in c.execute('SELECT id,emotion,intensity,description,scope,approved FROM profiles ORDER BY emotion,intensity')]
   s['detector_items']=[{'id':x['id'],'source':x['source'],'method':x['method'],'scope':x['scope'],'metrics':json.loads(x['metrics']),'production_allowed':bool(x['production_allowed'])} for x in c.execute('SELECT * FROM detectors ORDER BY id')]
  return jsonify(s)
 @app.get('/api/r37/emotion/profile/<ident>')
 def r37_emotion_profile(ident):
  if request.remote_addr not in ('127.0.0.1','::1') or not path(root).is_file():return jsonify(error='local only or missing'),404
  with closing(sqlite3.connect(path(root).resolve().as_uri()+'?mode=ro',uri=True)) as c:
   c.row_factory=sqlite3.Row;r=c.execute('SELECT * FROM profiles WHERE id=?',(ident,)).fetchone()
   if not r:return jsonify(error='unknown profile'),404
   v=dict(r);v['features']=json.loads(v['features'])
   v['examples']=[{'sha':x['sha'],'split':x['split'],'seconds':x['seconds'],'url':'/api/r37/emotion/sample/'+x['sha']} for x in c.execute('SELECT samples.sha,samples.split,samples.seconds FROM anchors JOIN samples ON samples.sha=anchors.sample_sha WHERE profile_id=?',(ident,))]
   return jsonify(v)
 @app.get('/api/r37/emotion/sample/<digest>')
 def r37_emotion_sample(digest):
  if request.remote_addr not in ('127.0.0.1','::1') or not path(root).is_file() or len(digest)!=64:return jsonify(error='unknown'),404
  with closing(sqlite3.connect(path(root).resolve().as_uri()+'?mode=ro',uri=True)) as c:
   q=c.execute('SELECT samples.path,datasets.license FROM samples JOIN datasets ON datasets.id=samples.dataset_id WHERE samples.sha=?',(digest,)).fetchone()
  if not q:return jsonify(error='unknown sample'),404
  p=Path(q[0])
  if not p.is_file() or p.is_symlink() or sha(p)!=digest or 'DbCL-1.0' not in q[1]:return jsonify(error='sample verification failed'),422
  return send_file(p,mimetype='audio/wav',conditional=True)
