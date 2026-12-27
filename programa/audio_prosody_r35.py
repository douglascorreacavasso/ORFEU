"""Speech-only prosody transforms with independently controlled tempo and gain.
No source/waveform mixing, pitch alteration, or identity certification."""
from pathlib import Path
import math,hashlib,json,subprocess,shutil
import numpy as np
import soundfile as sf
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dbfs(y):return 20*math.log10(max(1e-9,float(np.sqrt(np.mean(np.asarray(y,dtype=np.float64)**2)))))
def stretch(y,sr,tempo,method,ffmpeg):
 if not .7<=tempo<=2.0:raise ValueError('tempo range')
 if method=='atempo':f=f'atempo={tempo}'
 elif method=='rubberband':f=f'rubberband=tempo={tempo}:pitch=1:formant=preserved:transients=mixed:detector=soft:window=short'
 else:raise ValueError('algorithm')
 if abs(tempo-1)<1e-6:return y.copy()
 r=subprocess.run([str(ffmpeg),'-v','error','-nostdin','-f','f32le','-ar',str(sr),'-ac','1','-i','pipe:0','-af',f,'-f','f32le','pipe:1'],input=np.asarray(y,dtype='<f4').tobytes(),capture_output=True,timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 if r.returncode!=0:raise RuntimeError('stretch failed')
 z=np.frombuffer(r.stdout,dtype='<f4').copy()
 if len(z)<max(.02*sr,len(y)/tempo*.65) or not np.isfinite(z).all():raise ValueError('short or invalid stretch')
 return z
def render(*,candidate,expected_sha,output,segments,authorized,speech_only,method='atempo',ffmpeg=None):
 if authorized is not True or speech_only is not True:raise ValueError('authorized speech only')
 candidate=Path(candidate).resolve();output=Path(output).resolve()
 if candidate==output or output.exists() or sha(candidate)!=expected_sha:raise ValueError('immutable source/output')
 y,sr=sf.read(candidate,dtype='float32');assert y.ndim==1 and 8000<=sr<=48000 and np.isfinite(y).all() and len(y)/sr<=30
 if not segments or len(segments)>100:raise ValueError('segments')
 ffmpeg=ffmpeg or shutil.which('ffmpeg')
 if not ffmpeg:raise RuntimeError('ffmpeg unavailable')
 rows=[];parts=[];prior=0;last_gain=0
 for i,s in enumerate(segments):
  a,b,tempo,gain,gap=map(float,[s['start'],s['end'],s['tempo'],s['gain_db'],s.get('gap_after_s',0)])
  if not 0<=a<b<=len(y)/sr or a<prior-1e-6 or not -8<=gain<=8 or not 0<=gap<=.5:raise ValueError('invalid boundaries/gain/gap')
  prior=b;u=y[round(a*sr):round(b*sr)];z=stretch(u,sr,tempo,method,ffmpeg)
  # Smooth gains over the first and last 12ms; the input waveform is never mixed with reference.
  edge=min(round(.012*sr),len(z)//3);curve=np.full(len(z),gain,dtype=np.float32)
  if edge>0:curve[:edge]=np.linspace((last_gain+gain)/2,gain,edge);curve[-edge:]=np.linspace(gain,gain if i+1==len(segments) else (gain+float(segments[i+1]['gain_db']))/2,edge)
  z*=10**(curve/20);last_gain=gain
  pk=float(np.max(np.abs(z)))
  if pk>.88:z*=.88/pk
  f=max(1,min(round(.003*sr),len(z)//4));r=np.linspace(0,1,f);z[:f]*=r;z[-f:]*=r[::-1]
  parts.append(z);parts.append(np.zeros(round(gap*sr),np.float32))
  rows.append({'name':str(s.get('name','')),'start':a,'end':b,'tempo':tempo,'gain_db':gain,'output_seconds':len(z)/sr,'rms_dbfs':dbfs(z),'gap_after_s':gap})
 z=np.concatenate(parts);assert np.isfinite(z).all() and np.max(np.abs(z))<.9
 output.parent.mkdir(parents=True,exist_ok=True);sf.write(output,z,sr,subtype='PCM_16')
 assert sha(candidate)==expected_sha
 return {'scope':'audio post-processing of authorized speech','source_sha':expected_sha,'output_sha':sha(output),'algorithm':method,'segments':rows,'duration_s':len(z)/sr,'rms_dbfs':dbfs(z),'peak':float(np.max(np.abs(z))),'weights_trained':False,'identity_certified':False,'promotion_allowed':False}

# Explicit local API; no automatic training or promotion.
def register(app,root,ffmpeg):
 from flask import request,jsonify
 import secrets,re,threading
 token=secrets.token_hex(32);lock=threading.Lock()
 @app.get('/api/r35/prosody/status')
 def prosody_status():
  if request.remote_addr not in ('127.0.0.1','::1'):return jsonify(error='local only'),403
  return jsonify(available=True,csrf=token,methods=['atempo','rubberband'],scope='authorized speech only',weights_trained=False)
 @app.post('/api/r35/prosody/render')
 def prosody_render():
  if request.remote_addr not in ('127.0.0.1','::1') or request.headers.get('Origin')!=request.host_url.rstrip('/') or request.headers.get('X-ORFEU-PROSODY-CSRF')!=token:return jsonify(error='local authorization'),403
  if not request.is_json or request.content_length is None or request.content_length>24000:return jsonify(error='schema'),422
  if not lock.acquire(blocking=False):return jsonify(error='motor busy'),409
  try:
   q=request.get_json()
   if set(q)!={'candidate_url','source_sha','segments','method','authorized','speech_only'} or q['authorized'] is not True or q['speech_only'] is not True:raise ValueError('explicit authorisation and speech only')
   from audio_banks_r32 import safe_audio
   src=safe_audio(root,q['candidate_url'])
   if src.suffix.lower()!='.wav':raise ValueError('WAV authorized speech only')
   out=Path(root)/'gerados'/('prosodia-r35-'+secrets.token_hex(16)+'.wav')
   result=render(candidate=src,expected_sha=q['source_sha'],output=out,segments=q['segments'],method=q['method'],authorized=True,speech_only=True,ffmpeg=ffmpeg())
   result['result_url']='/gerados/'+out.name
   p=Path(root)/'dados_aprendizado'/'prosodia_r35';p.mkdir(parents=True,exist_ok=True)
   receipt=p/(result['output_sha']+'.json');receipt.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
   return jsonify(result),201
  except (ValueError,TypeError,KeyError,AttributeError,RuntimeError,OSError,AssertionError,subprocess.TimeoutExpired) as e:return jsonify(error=str(e)[:200]),422
  finally:lock.release()