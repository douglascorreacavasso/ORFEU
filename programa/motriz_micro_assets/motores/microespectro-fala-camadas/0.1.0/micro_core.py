"""Internal native MOTRIZ speech microstructure. NumPy only; no network or identity approval."""
import math,base64,json
import numpy as np
from audio_core import decode,resample
from speech_patterns_r37 import detect
SR=16000
BANDS=((80,160),(160,320),(320,640),(640,1280),(1280,2560),(2560,4000),(4000,6000),(6000,8000))
def q(x):
 return None if x is None or not math.isfinite(float(x)) else round(float(x),6)
def aud(v):
 a,s,h=decode(v);return resample(a.mean(axis=1),s,SR).astype(float),s,h
def getframes(x,w,h):
 if type(w) is not int or type(h) is not int or w not in (10,20,40,80) or h not in (2,5,10,20) or h>w:raise ValueError('resolution')
 n=w*16;step=h*16
 if len(x)<n:raise ValueError('speech shorter than window')
 return np.lib.stride_tricks.sliding_window_view(x,n)[::step],n,step
def spectral(x,source,w,h):
 f,n,step=getframes(x,w,h);rms=np.sqrt(np.mean(f*f,axis=1));active=rms>=.002
 nfft=1<<(n-1).bit_length();win=np.hanning(n);p=np.abs(np.fft.rfft(f*win,n=nfft,axis=1))**2
 freq=np.fft.rfftfreq(nfft,1/SR);p/=np.maximum(p.sum(axis=1,keepdims=True),1e-20)
 bands=[];valid=[]
 for lo,hi in BANDS:
  ok=hi<=min(source,SR)/2;valid.append(ok);bands.append(p[:,(freq>=lo)&(freq<hi)].sum(axis=1) if ok else np.zeros(len(f)))
 b=np.array(bands).T
 cent=p@freq;flat=np.exp(np.mean(np.log(p+1e-20),axis=1))/np.maximum(p.mean(axis=1),1e-20)
 flux=np.r_[np.nan,np.sum(np.maximum(np.sqrt(p[1:])-np.sqrt(p[:-1]),0)**2,axis=1)]
 f0=np.full(len(f),np.nan);hnr=np.full(len(f),np.nan)
 if w>=40:
  z=f-f.mean(axis=1,keepdims=True);a=np.fft.irfft(abs(np.fft.rfft(z,n=2*n,axis=1))**2,2*n,axis=1)[:,:n]
  a/=np.maximum(a[:,:1],1e-12);lo=int(SR/650);hi=min(n-2,int(SR/70))
  for i in np.flatnonzero(active):
   z=a[i];peaks=np.flatnonzero((z[lo:hi+1]>=z[lo-1:hi])&(z[lo:hi+1]>=z[lo+1:hi+2]))+lo
   if len(peaks):
    mx=np.max(z[peaks]);possible=peaks[z[peaks]>=max(.45,mx*.90)]
    if len(possible):
     lag=possible[0];f0[i]=SR/lag;v=min(.99999,max(.00001,float(z[lag])));hnr[i]=10*math.log10(v/(1-v))
 rows=[]
 for i in range(len(f)):
  rows.append({'t_s':q((i*step+n/2)/SR),'rms_dbfs':q(20*math.log10(max(rms[i],1e-8))),'active':bool(active[i]),'f0_hz':q(f0[i]),'hnr_proxy_db':q(hnr[i]),'centroid_hz':q(cent[i]) if active[i] else None,'flatness':q(flat[i]) if active[i] else None,'flux':q(flux[i]) if active[i] else None,'band_energy':[q(v) if ok and active[i] else None for v,ok in zip(b[i],valid)]})
 def med(key):
  v=[r[key] for r in rows if r['active'] and r[key] is not None];return q(np.median(v)) if v else None
 return {'status':'measured' if active.any() else 'insufficient','window_ms':w,'hop_ms':h,'sample_rate':SR,'source_rate':source,'duration_s':q(len(x)/SR),'frames':rows,'active_frames':int(active.sum()),'n_frames':len(f),'bands_hz':[list(x) for x in BANDS],'bands_valid':valid,'band_median':[q(np.median(b[active,i])) if ok and active.any() else None for i,ok in enumerate(valid)],'rms_median_dbfs':med('rms_dbfs'),'f0_median_hz':med('f0_hz'),'hnr_median_proxy_db':med('hnr_proxy_db'),'centroid_median_hz':med('centroid_hz'),'flatness_median':med('flatness'),'flux_median':med('flux'),'identity_certified':False,'calibration':'short-time descriptors; not independent frequency resolution or biometric identity'}
def micro(e):
 x,s,sha=aud(e['audio']);layers=[spectral(x,s,w,e['hop_ms']) for w in e['windows_ms']]
 return {'status':'measured' if any(z['active_frames'] for z in layers) else 'insufficient','layers':layers,'n_layers':len(layers),'sha_pcm':sha,'identity_certified':False}
def pair(e):
 a,sa,ha=aud(e['reference']);b,sb,hb=aud(e['candidate']);w=e['window_ms'];h=e['hop_ms'];ra=spectral(a,sa,w,h);rb=spectral(b,sb,w,h)
 rows=[]
 for i in range(max(ra['n_frames'],rb['n_frames'])):
  x=ra['frames'][i] if i<ra['n_frames'] else None;y=rb['frames'][i] if i<rb['n_frames'] else None
  both=bool(x and y and x['active'] and y['active']);delta=q(y['rms_dbfs']-x['rms_dbfs']) if both else None
  pitch=q(12*math.log2(y['f0_hz']/x['f0_hz'])) if both and x['f0_hz'] and y['f0_hz'] else None
  rows.append({'t_s':(x or y)['t_s'],'reference_active':bool(x and x['active']),'candidate_active':bool(y and y['active']),'energy_delta_db':delta,'f0_delta_st':pitch,'paired':both})
 residual=[q(10*math.log10((x+1e-8)/(y+1e-8))) if x is not None and y is not None and max(x,y)>1e-5 else None for x,y in zip(ra['band_median'],rb['band_median'])]
 z=[r['energy_delta_db'] for r in rows if r['energy_delta_db'] is not None];p=[r['f0_delta_st'] for r in rows if r['f0_delta_st'] is not None]
 good=sum(r['paired'] for r in rows)
 return {'status':'compared' if good else 'insufficient','reference_sha_pcm':ha,'candidate_sha_pcm':hb,'window_ms':w,'hop_ms':h,'contour':rows,'paired_frames':good,'total_frames':len(rows),'energy_abs_median_db':q(np.median(np.abs(z))) if z else None,'f0_abs_median_st':q(np.median(np.abs(p))) if p else None,'duration_ratio':q(len(b)/len(a)),'band_residual_db':residual,'bands_hz':[list(x) for x in BANDS],'candidate_clip_fraction':q(np.mean(np.abs(b)>=.999)),'scope':'absolute time, not phoneme aligned; spectra are nonaligned medians','identity_certified':False}
def recommendation(e):
 c=pair(e);f=e['feedback'];same=e['same_text_verified'];corrections=[];motives=[]
 if f not in ('pending','eq_partially_accepted','global_pitch_rejected','candidate_rejected') or type(same) is not bool:raise ValueError('feedback and same-text contract')
 if f=='candidate_rejected':motives.append('human_veto')
 if not same:motives.append('same_text_unverified')
 if c['status']!='compared' or c['paired_frames']<3:motives.append('insufficient_paired_frames')
 if c['candidate_clip_fraction']>.005:motives.append('candidate_clipping')
 if not .8<=c['duration_ratio']<=1.25:motives.append('duration_requires_alignment')
 if not motives:
  for band,d in zip(BANDS,c['band_residual_db']):
   if d is not None and abs(d)>.75:
    corrections.append({'hz':q(math.sqrt(band[0]*band[1])),'q':1.0,'db':q(np.clip(.25*d,-2,2))})
 # only a timing diagnostic: never automatic stretching, pitch shift or promotion.
 return {'status':'abstain' if motives else ('candidate_parameters' if corrections else 'no_change'),'eq':corrections,'tempo_ratio_diagnostic':c['duration_ratio'],'automatic_tempo':False,'pitch_semitones':0,'automatic_pitch':False,'human_feedback':f,'reasons':motives,'reference_sha_pcm':c['reference_sha_pcm'],'candidate_sha_pcm':c['candidate_sha_pcm'],'promotion_allowed':False,'identity_certified':False,'requires_retest':True}
def energy(e):
 x,s,sha=aud(e['audio']);rows=spectral(x,s,40,10)['frames'];a=[r['rms_dbfs'] for r in rows if r['active']]
 if len(a)<3:return {'status':'insufficient','frames':[],'emotion_certified':False,'sha_pcm':sha}
 lo,hi=np.percentile(a,[25,75])
 ret=[{'t_s':r['t_s'],'rms_dbfs':r['rms_dbfs'],'relative':'quiet' if not r['active'] else 'low' if r['rms_dbfs']<lo else 'high' if r['rms_dbfs']>hi else 'middle'} for r in rows]
 return {'status':'measured','q25_dbfs':q(lo),'q75_dbfs':q(hi),'frames':ret,'emotion_certified':False,'sha_pcm':sha,'scope':'relative energy, not emotion label'}
def execute(mode,e):
 try:
  keys={'micro':{'audio','windows_ms','hop_ms','authorized','speech_only'},'pair':{'reference','candidate','window_ms','hop_ms','authorized','speech_only'},'recommend':{'reference','candidate','window_ms','hop_ms','authorized','speech_only','feedback','same_text_verified'},'energy':{'audio','authorized','speech_only'},'patterns':{'words','language','minimum_confidence','authorized','speech_only'}}[mode]
  if type(e) is not dict or set(e)!=keys or e['authorized'] is not True or e['speech_only'] is not True:raise ValueError('authorized local speech only')
  if mode=='micro':
   if not isinstance(e['windows_ms'],list) or not 1<=len(e['windows_ms'])<=4 or len(set(e['windows_ms']))!=len(e['windows_ms']):raise ValueError('windows')
   return micro(e)
  if mode=='pair':return pair(e)
  if mode=='recommend':return recommendation(e)
  if mode=='energy':return energy(e)
  if mode=='patterns':
   a=detect(e['words'],e['language'],e['minimum_confidence']);a['status']='candidates';a['identity_certified']=False;return a
 except (ValueError,TypeError,OverflowError,KeyError,IndexError) as ex:return {'erro':str(ex),'identity_certified':False}

