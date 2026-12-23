"""Bounded, offline scientific source-separation benchmark on generated signals only.
Demucs code MIT; weights research-only (upstream issue #327). No production model or voice cloning."""
import os,sys,time,math,hashlib,pathlib,json
from fractions import Fraction
os.environ.update(OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
import numpy as np
import torch
from demucs.htdemucs import HTDemucs
from demucs.states import load_model
from demucs.apply import apply_model
EXPECTED="34c22ccb381c6f9fdbf324f04e1e2fe21aaaf293f5ded163a162697ff9a02ddd"
SOURCES=("drums","bass","other","vocals","guitar","piano")
def author(seed,sr,n=4):
 r=np.random.default_rng(seed);t=np.arange(sr*n)/sr
 key=110*2**(r.integers(-2,3)/12)
 bass=np.sin(2*np.pi*key/2*t)*(.35+.25*np.sin(2*np.pi*2*t))+.14*np.sin(2*np.pi*key*t)
 drums=np.zeros_like(t);piano=np.zeros_like(t);guitar=np.zeros_like(t)
 for beat in np.arange(0,n,.5):
  idx=int(beat*sr);tt=t[:min(int(.28*sr),len(t)-idx)];l=len(tt)
  drums[idx:idx+l]+=.55*np.exp(-tt*20)*np.sin(2*np.pi*(55*tt+12*(1-np.exp(-tt*10))))+.2*np.exp(-tt*35)*r.normal(size=l)
  for f in (key*2,key*2**(4/12)*2,key*2**(7/12)*2):
   piano[idx:idx+l]+=.11*np.exp(-tt*8)*(np.sin(2*np.pi*f*tt)+.25*np.sin(2*np.pi*2*f*tt))
  guitar[idx:idx+l]+=.26*np.exp(-tt*13)*sum(np.sin(2*np.pi*key*1.5*h*tt)/h for h in range(1,7))/2
 phase=2*np.pi*np.cumsum(key*2*2**((.45*np.sin(2*np.pi*6*t))/12))/sr
 vocals=.10*(np.sin(phase)+.4*np.sin(2*phase)+.17*np.sin(3*phase))*np.sin(np.pi*np.minimum(t,.5))
 other=.07*(np.sin(2*np.pi*key*3*t)+np.sin(2*np.pi*key*4.02*t))*np.sin(np.pi*t/n)
 mons=[drums,bass,other,vocals,guitar,piano]
 tracks=[]
 for i,x in enumerate(mons):
  l=.7+(.1*i);q=1.2-.1*i
  tracks.append(np.stack([x*l,x*q]))
 x=np.asarray(tracks,dtype=np.float32);x*=.75/max(np.max(abs(x.sum(axis=0))),1e-9)
 return x
def sdr(ref,pred):
 return float(10*np.log10((np.sum(ref.astype(np.float64)**2)+1e-10)/(np.sum((ref-pred).astype(np.float64)**2)+1e-10)))
def run(weight):
 weight=pathlib.Path(weight);h=hashlib.sha256(weight.read_bytes()).hexdigest()
 if h!=EXPECTED:raise ValueError('cached model fingerprint not approved for benchmark')
 unsafe=set(torch.serialization.get_unsafe_globals_in_checkpoint(weight))
 if unsafe!={"fractions.Fraction","demucs.htdemucs.HTDemucs"}:raise ValueError('unexpected checkpoint globals')
 torch.set_num_threads(2);torch.set_num_interop_threads(1)
 # We never load arbitrary pickle, even for this local audited artifact.
 with torch.serialization.safe_globals([Fraction,HTDemucs]):
  package=torch.load(weight,map_location='cpu',weights_only=True)
 model=load_model(package).eval()
 assert set(model.sources)==set(SOURCES)
 report=[]
 for seed in (85413,93107):
  truth=author(seed,model.samplerate)
  truth=np.stack([truth[SOURCES.index(k)] for k in model.sources]);mix=truth.sum(axis=0)
  started=time.perf_counter()
  with torch.inference_mode():
   estimated=apply_model(model,torch.tensor(mix)[None],shifts=0,split=True,overlap=.25,device='cpu',num_workers=0,segment=4.0)[0].cpu().numpy()
  seconds=time.perf_counter()-started
  assert estimated.shape==truth.shape and np.isfinite(estimated).all()
  data={}
  for i,k in enumerate(model.sources):
   baseline=sdr(truth[i],mix/len(model.sources));score=sdr(truth[i],estimated[i])
   data[k]={"mixture_equal_share_sdr_db":round(baseline,3),"estimated_sdr_db":round(score,3),"gain_db":round(score-baseline,3),"reference_rms":round(float(np.sqrt((truth[i]**2).mean())),6),"estimate_rms":round(float(np.sqrt((estimated[i]**2).mean())),6)}
  report.append({"seed":seed,"shape":list(estimated.shape),"seconds_cpu":round(seconds,2),"mix_reconstruction_rmse":round(float(np.sqrt(np.mean((estimated.sum(axis=0)-mix)**2))),6),"sources":data})
 return {"scope":"scientific research, generated signals only; no human voice", "version":torch.__version__,"checksum_prefix_matches_vendor_filename":True,"checkpoint_safe_weights_only":True,"no_download_or_upload":True,"model_training":False,"results":report}
if __name__=='__main__':
 result=run(sys.argv[1]);pathlib.Path(sys.argv[2]).write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result))
