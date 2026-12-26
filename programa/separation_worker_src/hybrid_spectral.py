"""R1 spectral/vectorscope: numerical aggregate only; no playback or pitch sequence."""
from __future__ import annotations
import math
import numpy as np
from scipy import signal
MAX_SECONDS=120
MAX_BYTES=128*1024*1024
def audio_matrix(samples,sr):
    if type(sr) is not int or not 8000<=sr<=192000:
        raise ValueError('sample rate fora do limite 8-192 kHz')
    a=np.asarray(samples)
    if a.ndim==1:a=a[:,None]
    if a.ndim!=2 or not 1<=a.shape[1]<=2 or not 16<=a.shape[0]<=sr*MAX_SECONDS:
        raise ValueError('somente mono/estereo, 16 amostras a 120 segundos')
    if a.shape[0]*a.shape[1]*8>MAX_BYTES:raise ValueError('limite de memoria')
    if a.dtype.kind not in 'fiu' or not np.all(np.isfinite(a)) or np.max(np.abs(a.astype(np.float64)))>8:
        raise ValueError('amostras PCM normalizadas, finitas e limitadas')
    # never mutate caller arrays
    return a.astype(np.float64,copy=True)
def db_power(x):
    return 10*math.log10(max(float(x),1e-18))
def analyze(samples,sr,points=256,bins=32):
    if type(points) is not int or not 32<=points<=512 or type(bins) is not int or not 8<=bins<=64:raise ValueError('resolucao fora do limite')
    x=audio_matrix(samples,sr);n,ch=x.shape;nseg=min(8192,n);overlap=nseg//2
    f,p=signal.welch(x,fs=sr,window='hann',nperseg=nseg,noverlap=overlap,detrend='constant',scaling='density',axis=0)
    # Integrate equal-width contiguous bins; no phase/time order retained.
    df=float(f[1]-f[0]);buckets=np.array_split(np.arange(len(f)),min(points,len(f)))
    band=[]
    for ix in buckets:
        e=np.sum(p[ix],axis=0)*df
        band.append({'low_hz':float(f[ix[0]]),'high_hz':float(f[ix[-1]]),'power_dbfs':[round(db_power(v),5) for v in e]})
    diagnostics=[]
    for i in range(ch):
        y=x[:,i];rms=float(np.sqrt(np.mean(y*y)));peak=float(np.max(np.abs(y)));ac=float(np.mean((y-y.mean())**2))
        dominant=None if ac<1e-15 else float(f[1+int(np.argmax(p[1:,i]))])
        diagnostics.append({'rms':rms,'sample_peak':peak,'dc':float(y.mean()),'dominant_aggregate_hz':dominant,'peak_over_fullscale_fraction':float(np.mean(np.abs(y)>1)),'crest_db':None if rms<1e-15 else 20*math.log10(max(peak,1e-15)/rms)})
    scope={'available':False,'reason':'mono or silent channel: correlation abstained'}
    if ch==2:
        l=x[:,0];r=x[:,1];mid=(l+r)/2;side=(l-r)/2;lm=l-l.mean();rm=r-r.mean();den=math.sqrt(float(np.sum(lm*lm)*np.sum(rm*rm)))
        corr=None if den<1e-15 else max(-1.,min(1.,float(np.dot(lm,rm)/den)))
        # density-only vectorscope coordinates mid/side; normalized common scale, no waveform ordering
        scale=max(float(np.max(np.abs(mid))),float(np.max(np.abs(side))),1e-15)
        hist,_,_=np.histogram2d(mid/scale,side/scale,bins=bins,range=[[-1,1],[-1,1]])
        scope={'available':True,'correlation':corr,'mid_rms':float(np.sqrt(np.mean(mid*mid))),'side_rms':float(np.sqrt(np.mean(side*side))),'density_grid':hist.astype(int).tolist(),'points_count':int(hist.sum()),'axes':['mid','side'],'normalization_peak':scale,'reason':None if corr is not None else 'correlation abstained: silent/constant channel'}
    return {'schema':'orfeu.hybrid.spectral/1','sample_rate':sr,'frames':n,'channels':ch,'window':'hann Welch power density','frequency_resolution_hz':df,'bands':band,'channel_metrics':diagnostics,'vectorscope':scope,'phase_or_timed_sequence_returned':False,'audio_output':False,'training':False,'engine':'numpy/scipy CPU'}
