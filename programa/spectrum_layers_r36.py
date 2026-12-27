"""R36 multi-resolution spectral diagnostics and bounded transformations for authorized local speech.
Not a biometric identity proof. No external media, no training, no automatic promotion."""
from pathlib import Path
import math,hashlib,json,subprocess
import numpy as np
import soundfile as sf
from scipy import signal as sig,linalg as la,ndimage as nd
SR=16000
BANDS=((80,160),(160,320),(320,640),(640,1280),(1280,2560),(2560,4000),(4000,6000),(6000,8000))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(path,expected_sha,max_seconds=12):
 p=Path(path)
 if not p.is_file() or p.is_symlink() or sha(p)!=expected_sha or sf.info(p).duration>max_seconds:raise ValueError('source, hash or duration')
 y,sr=sf.read(p,always_2d=True,dtype='float32');assert np.isfinite(y).all() and 8000<=sr<=96000 and 1<=y.shape[1]<=2
 g=math.gcd(sr,SR);return sig.resample_poly(y.mean(1),SR//g,sr//g),sr
def pitch(z):
 x=z-np.mean(z);ac=sig.correlate(x,x,method='fft')[len(x)-1:];ac/=max(ac[0],1e-12);lo,hi=int(SR/650),min(len(ac)-1,int(SR/70))
 if hi<=lo:return None,None
 peaks,_=sig.find_peaks(ac[lo:hi+1])
 if not len(peaks):return None,None
 ix=lo+peaks[np.argmax(ac[lo+peaks])];v=float(ac[ix])
 if v<.45:return None,None
 return SR/ix,10*math.log10(max(v,1e-5)/max(1-v,1e-5))
def formants(z):
 x=sig.lfilter([1,-.97],[1],z)*np.hamming(len(z));order=18
 a=sig.correlate(x,x,method='fft')[len(x)-1:len(x)+order];a[0]+=1e-10
 try:
  cc=la.solve_toeplitz((a[:-1],a[:-1]),a[1:]);roots=np.roots(np.r_[1,-cc])
  return sorted(float(np.angle(k)*SR/(2*np.pi)) for k in roots if k.imag>0 and 130<np.angle(k)*SR/(2*np.pi)<4800 and 0<-SR/np.pi*np.log(abs(k))<500)[:3]
 except Exception:return []
def frames(y,window_ms,hop_ms):
 if window_ms not in (10,20,40,80) or hop_ms not in (2,5,10,20) or hop_ms>window_ms:raise ValueError('resolution')
 n=round(window_ms*SR/1000);h=round(hop_ms*SR/1000);N=2048;freq=np.fft.rfftfreq(N,1/SR);out=[];prev=None
 if len(y)<n:return []
 for start in range(0,len(y)-n+1,h):
  z=y[start:start+n];rms=float(np.sqrt(np.mean(z*z)));p=np.abs(np.fft.rfft(z*np.hanning(n),n=N))**2;total=float(np.sum(p));norm=p/max(total,1e-20)
  active=rms>=.002;band=[float(np.sum(norm[(freq>=a)&(freq<b)])) for a,b in BANDS]
  f0,hnr=pitch(z) if window_ms>=40 and active else (None,None)
  fo=formants(z) if f0 else []
  flux=float(np.sum(np.maximum(np.sqrt(norm)-np.sqrt(prev),0)**2)) if prev is not None and active else None
  prev=norm
  out.append({'t_s':(start+n/2)/SR,'active':active,'rms_dbfs':20*math.log10(max(rms,1e-8)),'peak':float(np.max(np.abs(z))),'centroid_hz':float(freq@norm) if active else None,'flatness':float(np.exp(np.mean(np.log(p+1e-20)))/(np.mean(p)+1e-20)) if active else None,'f0_hz':f0,'harmonic_noise_proxy_db':hnr,'formants_estimated_hz':fo,'spectral_flux':flux,'band_energy':band})
 return out
def stats(rows,key):
 v=[r[key] for r in rows if r['active'] and r[key] is not None]
 return {'median':float(np.median(v)),'p10':float(np.percentile(v,10)),'p90':float(np.percentile(v,90)),'count':len(v)} if v else None
def summary(rows):
 return {'frames':len(rows),'active_frames':sum(q['active'] for q in rows),'metrics':{k:stats(rows,k) for k in ('rms_dbfs','peak','centroid_hz','flatness','f0_hz','harmonic_noise_proxy_db','spectral_flux')},'band_energy_median':[float(np.median([q['band_energy'][i] for q in rows if q['active']])) if any(q['active'] for q in rows) else None for i in range(len(BANDS))]}
def analyze(path,expected_sha,window_ms=40,hop_ms=5):
 y,sr=load(path,expected_sha)
 rows=frames(y,window_ms,hop_ms)
 if not rows:raise ValueError('audio shorter than analysis window')
 env=np.sqrt(np.maximum(1e-12,nd.uniform_filter1d(y*y,size=160)))[::80];env-=np.mean(env);freq,p=sig.welch(env,200,nperseg=min(256,len(env)))
 modulation={f'{a}-{b}Hz':float(np.sum(p[(freq>=a)&(freq<b)])/max(np.sum(p),1e-20)) for a,b in ((.5,4),(4,8),(8,16),(16,32),(32,64),(64,100))}
 return {'source_sha':expected_sha,'source_sample_rate':sr,'analysis_sample_rate':SR,'window_ms':window_ms,'hop_ms':hop_ms,'duration_s':len(y)/SR,'bands_hz':BANDS,'summary':summary(rows),'frames':rows,'modulation':modulation,'resolution_note':'5ms or 2ms hop is temporal sampling, not independent frequency resolution; F0/formants are estimated on 40/80ms windows','identity_certified':False,'weights_trained':False}
def compare(reference,reference_sha,candidate,candidate_sha,window_ms=40,hop_ms=5):
 a=analyze(reference,reference_sha,window_ms,hop_ms);b=analyze(candidate,candidate_sha,window_ms,hop_ms)
 x=a['summary']['band_energy_median'];y=b['summary']['band_energy_median']
 residual=[10*math.log10((q+1e-8)/(w+1e-8)) if q is not None and w is not None else None for q,w in zip(x,y)]
 return {'reference':a,'candidate':b,'band_median_residual_db':residual,'scope':'unmatched-frame aggregate diagnostics, not phoneme-aligned or calibrated identity; verify alignment and listen','promotion_allowed':False}
def transform(*,source,expected_sha,output,eq,pitch_semitones,authorized,speech_only,ffmpeg):
 if authorized is not True or speech_only is not True:raise ValueError('authorized speech only')
 source=Path(source).resolve();output=Path(output).resolve()
 if source==output or output.exists() or sha(source)!=expected_sha or sf.info(source).duration>12:raise ValueError('source or output')
 if type(pitch_semitones) not in (int,float) or not math.isfinite(pitch_semitones) or abs(pitch_semitones)>2 or not isinstance(eq,list) or len(eq)>12:raise ValueError('parameters')
 filters=[]
 if pitch_semitones:
  ratio=2**(pitch_semitones/12);filters.append(f'rubberband=tempo=1:pitch={ratio:.7f}:formant=preserved:window=short:transients=mixed')
 for f in eq:
  if set(f)!={'hz','q','db'} or any(type(v) not in (int,float) or not math.isfinite(v) for v in f.values()) or not 80<=f['hz']<=8000 or not .3<=f['q']<=10 or abs(f['db'])>4:raise ValueError('EQ range')
  filters.append(f"equalizer=f={f['hz']}:t=q:w={f['q']}:g={f['db']}")
 if not filters:raise ValueError('no transformation')
 filters.append('alimiter=limit=0.86:level=false')
 output.parent.mkdir(parents=True,exist_ok=True)
 p=subprocess.run([str(ffmpeg),'-v','error','-nostdin','-i',str(source),'-af',','.join(filters),'-c:a','pcm_s16le',str(output)],capture_output=True,timeout=40,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 if p.returncode!=0:raise RuntimeError('ffmpeg transform failed')
 z,sr=sf.read(output);assert np.isfinite(z).all() and np.max(np.abs(z))<.9 and sha(source)==expected_sha
 return {'source_sha':expected_sha,'output_sha':sha(output),'eq':eq,'pitch_semitones':pitch_semitones,'duration_s':len(z)/sr,'peak':float(np.max(np.abs(z))),'weights_trained':False,'identity_certified':False,'promotion_allowed':False}

def register(app,root,ffmpeg):
 from flask import request,jsonify
 from audio_banks_r32 import safe_audio
 import secrets,threading
 token=secrets.token_hex(32);lock=threading.Lock()
 @app.get('/api/r36/spectrum/status')
 def micro_status():
  if request.remote_addr not in ('127.0.0.1','::1'):return jsonify(error='local only'),403
  return jsonify(csrf=token,available=True,windows_ms=[10,20,40,80],hops_ms=[2,5,10,20],bands_hz=BANDS,layers=['intensity','spectral_energy','F0','formants','harmonic_noise_proxy','spectral_flux','modulation'],scope='authorized local speech, analysis and bounded transformations')
 @app.post('/api/r36/spectrum/import')
 def micro_import():
  if request.remote_addr not in ('127.0.0.1','::1') or request.headers.get('Origin')!=request.host_url.rstrip('/') or request.headers.get('X-ORFEU-SPECTRUM-CSRF')!=token:return jsonify(error='local authorization'),403
  if request.form.get('authorized')!='true' or request.form.get('speech_only')!='true':return jsonify(error='authorized speech only'),422
  f=request.files.get('audio')
  if f is None or Path(f.filename or '').suffix.lower()!='.wav':return jsonify(error='WAV local required'),422
  import tempfile,os
  dest=Path(root)/'gerados';dest.mkdir(parents=True,exist_ok=True)
  try:
   with tempfile.TemporaryDirectory(dir=dest) as td:
    p=Path(td)/'speech.wav';n=0
    with p.open('wb') as w:
     while block:=f.stream.read(1024*1024):
      n+=len(block)
      if n>16*1024*1024:raise ValueError('max 16 MiB')
      w.write(block)
    info=sf.info(p)
    if info.format!='WAV' or not .08<=info.duration<=12 or not 8000<=info.samplerate<=96000 or not 1<=info.channels<=2:raise ValueError('WAV 0.08-12 seconds')
    h=sha(p);out=dest/('microfonte-r36-'+secrets.token_hex(16)+'.wav');os.link(p,out);assert sha(out)==h
   return jsonify(url='/gerados/'+out.name,sha=h,seconds=info.duration,name=Path(f.filename).name,original_preserved=True),201
  except (ValueError,OSError,RuntimeError,AssertionError) as e:return jsonify(error=str(e)[:200]),422
 @app.post('/api/r36/spectrum/execute')
 def micro_execute():
  if request.remote_addr not in ('127.0.0.1','::1') or request.headers.get('Origin')!=request.host_url.rstrip('/') or request.headers.get('X-ORFEU-SPECTRUM-CSRF')!=token:return jsonify(error='local authorization'),403
  if not request.is_json or request.content_length is None or request.content_length>24000:return jsonify(error='schema'),422
  if not lock.acquire(blocking=False):return jsonify(error='motor busy'),409
  try:
   q=request.get_json()
   if q.get('authorized') is not True or q.get('speech_only') is not True:raise ValueError('authorized local speech only')
   op=q.get('op')
   src=safe_audio(root,q['source_url']);expected=q['source_sha']
   if op=='analyze':return jsonify(analyze(src,expected,q['window_ms'],q['hop_ms']))
   if op=='compare':return jsonify(compare(src,expected,safe_audio(root,q['candidate_url']),q['candidate_sha'],q['window_ms'],q['hop_ms']))
   if op=='transform':
    if src.suffix.lower()!='.wav':raise ValueError('WAV speech only')
    out=Path(root)/'gerados'/('microespectro-r36-'+secrets.token_hex(16)+'.wav')
    result=transform(source=src,expected_sha=expected,output=out,eq=q['eq'],pitch_semitones=q['pitch_semitones'],authorized=True,speech_only=True,ffmpeg=ffmpeg())
    result['result_url']='/gerados/'+out.name
    p=Path(root)/'dados_aprendizado'/'microespectro_r36';p.mkdir(parents=True,exist_ok=True);(p/(result['output_sha']+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    return jsonify(result),201
   raise ValueError('operation')
  except (ValueError,TypeError,KeyError,AttributeError,RuntimeError,OSError,AssertionError,subprocess.TimeoutExpired) as e:return jsonify(error=str(e)[:200]),422
  finally:lock.release()