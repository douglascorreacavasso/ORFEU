"""Pinned local-only native MOTRIZ R4 internal speech analysis."""
from pathlib import Path
import base64,hashlib,json,os,subprocess,wave
R=Path(__file__).resolve().parent
SLUGS=('microespectro-fala-camadas','comparar-microcontornos-fala','recomendar-correcao-microvoz','perfil-energia-relativa-fala','padroes-lexicais-fala')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def manifest():
 d=json.loads((R/'ADAPTER-PINS.json').read_text('utf8'))
 if d['manifest_sha']!=digest({k:v for k,v in d.items() if k!='manifest_sha'}):raise ValueError('manifest')
 return d
def checked(p,root,h):
 p=Path(p);r=Path(root).resolve()
 if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(r) or sha(p)!=h:raise ValueError('source hash/path')
 return p.resolve()
def pcm(p):
 with wave.open(str(p),'rb') as w:
  if w.getsampwidth()!=2 or not 8000<=w.getframerate()<=48000 or not 1<=w.getnchannels()<=2 or not .08<=w.getnframes()/w.getframerate()<=12:raise ValueError('PCM16 WAV, 0.08–12 sec, 8–48 kHz')
  return {'pcm16_b64':base64.b64encode(w.readframes(w.getnframes())).decode(),'sr':w.getframerate(),'channels':w.getnchannels()}
def run(slug,e):
 if slug not in SLUGS:raise ValueError('motor')
 d=manifest();exe=Path(os.environ['LOCALAPPDATA'])/'Programs/MOTRIZ/MOTRIZ.exe';motor=R/'motores'/slug/'0.1.0'
 if sha(exe)!=d['executor_sha'] or any(sha(motor/n)!=h for n,h in d['motors'][slug].items()):raise ValueError('pin mismatch')
 env=os.environ.copy();env.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
 p=subprocess.run([str(exe),'--motriz-executor',str(motor)],input=json.dumps({'lote':[{'entrada':e,'parametros':{}}]},ensure_ascii=False).encode(),capture_output=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),env=env)
 if p.returncode!=0:raise RuntimeError('executor failed')
 z=json.loads(p.stdout.decode('utf8').strip().splitlines()[-1])['resultados'][0]
 if not z['ok'] or 'erro' in z['saida']:raise ValueError(str(z.get('saida')))
 return z['saida']
def compare(*,reference,candidate,reference_root,candidate_root,reference_sha,candidate_sha,authorized,speech_only,same_text_verified,feedback='pending',windows_ms=(10,20,40,80),hop_ms=5,words=None,language='pt'):
 if authorized is not True or speech_only is not True:raise ValueError('speech authorization')
 a=checked(reference,reference_root,reference_sha);b=checked(candidate,candidate_root,candidate_sha);x=pcm(a);y=pcm(b);auth={'authorized':True,'speech_only':True}
 out={'reference':run(SLUGS[0],{'audio':x,'windows_ms':list(windows_ms),'hop_ms':hop_ms,**auth}),'candidate':run(SLUGS[0],{'audio':y,'windows_ms':list(windows_ms),'hop_ms':hop_ms,**auth})}
 pair={'reference':x,'candidate':y,'window_ms':40,'hop_ms':hop_ms,**auth}
 out['comparison']=run(SLUGS[1],pair);out['correction']=run(SLUGS[2],{**pair,'feedback':feedback,'same_text_verified':same_text_verified})
 out['energy']=run(SLUGS[3],{'audio':y,**auth})
 if words is not None:out['patterns']=run(SLUGS[4],{'words':words,'language':language,'minimum_confidence':.45,**auth})
 if sha(a)!=reference_sha or sha(b)!=candidate_sha:raise ValueError('sources changed')
 z={'schema':'motriz.speech-microstructure-receipt/4','reference_sha':reference_sha,'candidate_sha':candidate_sha,'executor_sha':manifest()['executor_sha'],'manifest_sha':manifest()['manifest_sha'],'outputs':out,'identity_certified':False,'promotion_allowed':False,'weights_changed':False}
 z['receipt_sha256']=digest(z);return z

