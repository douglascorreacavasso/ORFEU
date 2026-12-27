"""Offline reference-conditioned spoken sentences, verified PCM assembly. No music."""
import os,sys,json,time,hashlib,re,math,wave
from pathlib import Path
PINS={'model.pth':'c7ea20001c6a0a841c77e252d8409f6a74fb423e79b3206a0771ba5989776187','speakers_xtts.pth':'f0f6137c19a4eab0cbbe4c99b5babacf68b1746e50da90807708c10e645b943b','config.json':'ef262b1454dd2a77e1461b0b2cd53e19b8a7624cc131b837d36df67356bc75e8','vocab.json':'928260878a59da8a72a2a5b7687fea29d5106137669d90945430fe17e415304a'}
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')
def progress(dest,d):
 tmp=dest/'progress.tmp';tmp.write_text(json.dumps(d),encoding='utf8');os.replace(tmp,dest/'progress.json')
def main():
 os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TORCH_FORCE_WEIGHTS_ONLY_LOAD='1',PYTHONNOUSERSITE='1')
 import psutil
 p=psutil.Process();p.cpu_affinity(p.cpu_affinity()[:1]);p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
 if psutil.virtual_memory().available<8*2**30 or psutil.cpu_percent(.4)>=65:raise RuntimeError('resource guard')
 b=sys.stdin.buffer.read(65537)
 if len(b)>65536 or len(sys.argv)!=3:raise ValueError('contract')
 obj=json.loads(b);model_dir=Path(sys.argv[1]).resolve(strict=True);dest=Path(sys.argv[2]).resolve(strict=True)
 os.environ['TTS_HOME']=str(model_dir.parent.parent)
 sentences=obj.get('sentences') or [obj.get('text')]
 if obj.get('speech_only') is not True or obj.get('confirmed_original_dialogue') is not True or not isinstance(sentences,list) or not 1<=len(sentences)<=60 or any(not isinstance(t,str) or not 1<=len(t.strip())<=180 for t in sentences) or sum(map(len,sentences))>9500 or obj.get('text')!='\n'.join(sentences):raise ValueError('original dialogue')
 refs=obj.get('reference_clips');assert isinstance(refs,list) and 1<=len(refs)<=3
 paths=[]
 for x in refs:
  f=Path(x['path']).resolve(strict=True)
  if not f.is_file() or f.is_symlink() or sha(f)!=x['sha256'] or x.get('approved') is not True:raise ValueError('reference receipt')
  paths.append(str(f))
 if not all(sha(model_dir/k)==v for k,v in PINS.items()) or not (model_dir/'tos_agreed.txt').is_file():raise RuntimeError('model pins')
 cfg=json.loads((model_dir/'config.json').read_text(encoding='utf8'));assert cfg['model']=='xtts' and 'pt' in cfg['languages'] and cfg['audio']['output_sample_rate']==24000
 progress(dest,{'stage':'loading','completed':0,'total':len(sentences),'frames':0})
 import torch,torchaudio
 torch.set_num_threads(1);torch.set_num_interop_threads(1)
 from trainer.io import _WEIGHTS_ONLY
 if not _WEIGHTS_ONLY:raise RuntimeError('weights-only loader')
 from TTS.api import TTS
 import numpy as np,soundfile as sf
 device='cpu';free=None
 if obj.get('device')!='cpu' and torch.cuda.is_available():
  free,total=torch.cuda.mem_get_info(0)
  if free>=5*2**30:device='cuda:0'
 if device=='cpu' and psutil.virtual_memory().available<8*2**30:raise RuntimeError('insufficient RAM')
 start=time.monotonic();tts=TTS(model_path=str(model_dir),config_path=str(model_dir/'config.json'),progress_bar=False).to(device)
 model=tts.synthesizer.tts_model;sr=int(model.config.audio.output_sample_rate);assert sr==24000
 load_s=time.monotonic()-start
 rows=[];offset=0;gap=6000;pcm_sum=0.;speech_frames=0;peak=0.
 progress(dest,{'stage':'conditioning','completed':0,'total':len(sentences),'frames':0})
 with torch.inference_mode():
  c,e=model.get_conditioning_latents(audio_path=paths)
  for i,text in enumerate(sentences):
   if psutil.virtual_memory().available<5*2**30 or psutil.cpu_percent(.25)>=65:raise RuntimeError('resource guard during sequence')
   seed=20261227+i;torch.manual_seed(seed)
   if device.startswith('cuda'):torch.cuda.manual_seed_all(seed)
   pred=model.inference(text,'pt',c,e,temperature=.65,length_penalty=1.,repetition_penalty=5.,top_k=50,top_p=.85,enable_text_splitting=True)
   x=np.asarray(pred['wav'],dtype=np.float32).reshape(-1)
   if not np.isfinite(x).all() or not 0<len(x)<=sr*30 or float(np.sqrt(np.mean(x*x)))<.001:raise RuntimeError('invalid speech phrase')
   g=min(1.,.97/max(1e-12,float(np.max(np.abs(x)))));x=x*g
   pcm=np.rint(x*32767).astype('<i2');assert int(np.max(np.abs(pcm.astype(np.int32))))<=31784
   gap_before=gap if i else 0;start_frame=offset+gap_before;end_frame=start_frame+len(pcm)
   if end_frame>sr*360:raise RuntimeError('sequence exceeds 360 s; no successful truncation')
   file=f'frase-{i+1:03d}.wav';f=dest/file
   if f.exists():raise RuntimeError('no overwrite')
   with wave.open(str(f),'wb') as z:z.setnchannels(1);z.setsampwidth(2);z.setframerate(sr);z.writeframes(pcm.tobytes())
   _,e2=model.get_conditioning_latents(audio_path=[str(f)])
   similarity=float(torch.nn.functional.cosine_similarity(e.reshape(1,-1),e2.reshape(1,-1)).item())
   if not math.isfinite(similarity):raise RuntimeError('embedding metric')
   norm=pcm.astype(np.float64)/32768;pk=float(np.max(np.abs(norm)));rms=float(np.sqrt(np.mean(norm*norm)))
   rows.append({'index':i+1,'file':file,'text_sha256':hashlib.sha256(text.encode()).hexdigest(),'output_sha256':sha(f),'frames':len(pcm),'start_frame':start_frame,'end_frame':end_frame,'gap_before_frames':gap_before,'duration_s':len(pcm)/sr,'rms':rms,'peak':pk,'gain':g,'internal_embedding_cosine':similarity})
   offset=end_frame;speech_frames+=len(pcm);pcm_sum+=float(np.sum(norm*norm));peak=max(peak,pk)
   progress(dest,{'stage':'phrases','completed':i+1,'total':len(sentences),'frames':offset})
   (dest/'partial_phrase_receipts.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
 progress(dest,{'stage':'assembly','completed':len(rows),'total':len(sentences),'frames':offset})
 f=dest/'fala.wav'
 if f.exists():raise RuntimeError('no overwrite')
 with wave.open(str(f),'wb') as z:
  z.setnchannels(1);z.setsampwidth(2);z.setframerate(sr)
  for r in rows:
   q=dest/r['file'];assert sha(q)==r['output_sha256']
   with wave.open(str(q),'rb') as a:
    assert a.getnframes()==r['frames'] and a.getframerate()==sr and a.getnchannels()==1 and a.getsampwidth()==2
    x=a.readframes(r['frames'])
   if r['gap_before_frames']:z.writeframesraw(b'\0'*(2*r['gap_before_frames']))
   z.writeframesraw(x)
 with wave.open(str(f),'rb') as z:assert z.getnframes()==offset and z.getframerate()==sr
 receipt={'schema':'orfeu-r28-xtts-sequence/1','contract_sha256':hashlib.sha256(canonical(obj)).hexdigest(),'model_pins':PINS,'device':device,'cuda_free_before_bytes':free,'load_seconds':round(load_s,3),'elapsed_seconds':round(time.monotonic()-start,3),'sample_rate':sr,'duration_s':offset/sr,'frames':offset,'speech_frames':speech_frames,'gap_frames':offset-speech_frames,'phrase_count':len(rows),'phrase_receipts':rows,'rms':math.sqrt(pcm_sum/max(1,offset)),'peak':peak,'output_sha256':sha(f),'internal_embedding_cosine':sum(r['internal_embedding_cosine'] for r in rows)/len(rows),'identity_certified':False,'speech_only':True,'training':False,'no_music_generation':True,'references_verified':True,'text_sha256':hashlib.sha256(obj['text'].encode()).hexdigest()}
 (dest/'worker_receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
 progress(dest,{'stage':'complete','completed':len(rows),'total':len(sentences),'frames':offset})
 print(json.dumps({'ok':True,'receipt':receipt}),flush=True)
if __name__=='__main__':
 try:main()
 except Exception as e:
  print(json.dumps({'ok':False,'error_type':type(e).__name__,'error':str(e)[:300]}),flush=True);sys.exit(3)

