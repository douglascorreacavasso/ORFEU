'''Internal residual analysis of authorized speech; not identification of a studio filter.'''
import math,hashlib
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal
from scipy.spatial.distance import cdist
BANDS=((80,160),(160,320),(320,640),(640,1280),(1280,2560),(2560,4000),(4000,6000),(6000,8000),(8000,10000),(10000,12000),(12000,16000))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p,h):
 p=Path(p)
 if not p.is_file() or p.is_symlink() or sha(p)!=h:raise ValueError('source')
 x,sr=sf.read(p,dtype='float64',always_2d=True)
 if not (0.1<=len(x)/sr<=12 and 8000<=sr<=96000 and x.shape[1]<=2 and np.isfinite(x).all()):raise ValueError('speech limits')
 return x.mean(1),sr
def resample(x,sr,target):
 g=math.gcd(sr,target);return signal.resample_poly(x,target//g,sr//g)
def feature(x,sr,bands):
 n=round(.04*sr);h=round(.01*sr);N=2**math.ceil(math.log2(n))
 f=np.fft.rfftfreq(N,1/sr);P=[];E=[];flat=[]
 for i in range(0,len(x)-n+1,h):
  q=x[i:i+n];r=float(np.sqrt(np.mean(q*q)))
  if r<.002:continue
  z=np.abs(np.fft.rfft(q*np.hanning(n),N))**2;tot=max(z.sum(),1e-20)
  P.append([10*np.log10(max(z[(f>=a)&(f<b)].sum()/tot,1e-12)) for a,b in bands])
  E.append(20*np.log10(r));flat.append(float(np.exp(np.mean(np.log(z+1e-20)))/(np.mean(z)+1e-20)))
 if len(P)<10:raise ValueError('insufficient speech')
 return np.asarray(P),np.asarray(E),np.asarray(flat)
def align(a,b):
 a=a-np.median(a,axis=0);b=b-np.median(b,axis=0);cost=cdist(a,b,'cityblock')/a.shape[1]
 n,m=cost.shape;D=np.full((n+1,m+1),np.inf);D[0,0]=0;back=np.zeros((n+1,m+1),dtype=np.uint8)
 for i in range(1,n+1):
  for j in range(1,m+1):
   v=(D[i-1,j-1],D[i-1,j]+.5,D[i,j-1]+.5);k=int(np.argmin(v));D[i,j]=cost[i-1,j-1]+v[k];back[i,j]=k
 i,j=n,m;p=[]
 while i>0 and j>0:
  p.append((i-1,j-1));k=back[i,j];i-=int(k!=2);j-=int(k!=1)
 return np.asarray(p[::-1]),float(D[n,m]/len(p))
def compare(reference,reference_sha,candidate,candidate_sha,*,authorized,speech_only):
 if authorized is not True or speech_only is not True:raise ValueError('authorized speech only')
 x,srx=load(reference,reference_sha);y,sry=load(candidate,candidate_sha);sr=min(srx,sry,48000);x=resample(x,srx,sr);y=resample(y,sry,sr)
 bands=[b for b in BANDS if b[1]<sr/2];a,e,fa=feature(x,sr,bands);b,g,fb=feature(y,sr,bands);path,cost=align(a,b);delta=a[path[:,0]]-b[path[:,1]]
 rows=[]
 for i,(lo,hi) in enumerate(bands):
  d=delta[:,i];med=float(np.median(d));iqr=float(np.percentile(d,75)-np.percentile(d,25));consistent=float(max(np.mean(d>0),np.mean(d<0)))
  rows.append({'hz':[lo,hi],'median_reference_minus_candidate_db':med,'iqr_db':iqr,'sign_consistency':consistent,'persistent_difference_candidate':abs(med)>=1 and consistent>=.7 and iqr<=6})
 return {'reference_sha':reference_sha,'candidate_sha':candidate_sha,'sample_rates':[srx,sry],'analysis_sr':sr,'paired_active_frames':len(path),'alignment_cost':cost,'bands':rows,'reference_rms_median_dbfs':float(np.median(e)),'candidate_rms_median_dbfs':float(np.median(g)),'reference_flatness_median':float(np.median(fa)),'candidate_flatness_median':float(np.median(fb)),'scope':'Relative spectrum over paired active speech, cannot isolate channel from phonation, codec or microphone. No unique filter identified.','channel_identified':False,'promotion_allowed':False,'automatic_eq':False,'automatic_pitch':False}
