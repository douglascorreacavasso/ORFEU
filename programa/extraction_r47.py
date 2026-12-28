"""ORFEU R47 candidate: bounded local analysis and reversible editing only.
No identity, song reconstruction, training or automatic result promotion.
"""
from pathlib import Path
import hashlib,json,math,os
# Keep numerical backends single-threaded in dedicated worker; caller sets env before importing.
import numpy as np
from scipy import signal as sig, ndimage as ndi, fft, linalg
import soundfile as sf

SCHEMA="orfeu.extraction.r47/1"
EPS=1e-15
MAX_SEC=30
def _digest(x):return hashlib.sha256(x).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def guard():
    import psutil
    if psutil.virtual_memory().available<9*2**30 or psutil.cpu_percent(.25)>=55:
        raise RuntimeError("resource wait: >=9GiB and CPU<55 required; retry later")
def checked(x,sr):
    x=np.asarray(x,dtype=np.float64)
    if x.ndim==1:x=x[:,None]
    if (type(sr) is not int or not 8000<=sr<=96000 or x.ndim!=2 or x.shape[1] not in (1,2)
        or not sr*.1<=len(x)<=sr*MAX_SEC or not np.isfinite(x).all()
        or np.max(np.abs(x))>4):raise ValueError("bounded finite PCM (0.1-30s, 1-2 channels)")
    return x
def local(root,path,expected,authorized):
    if authorized is not True:raise ValueError("authorized local material only")
    root=Path(root).resolve(strict=True);p=Path(path)
    if p.is_symlink():raise ValueError('symlink')
    p=p.resolve(strict=True)
    if not p.is_relative_to(root) or not p.is_file() or len(expected)!=64 or sha(p)!=expected:
        raise ValueError('source outside root or mismatched SHA')
    info=sf.info(p)
    if not (8000<=info.samplerate<=96000 and 1<=info.channels<=2 and .1<=info.duration<=MAX_SEC):raise ValueError('source limits')
    x,sr=sf.read(p,always_2d=True,dtype='float64')
    return checked(x,sr),sr,p
def rms(x):return float(np.sqrt(np.mean(np.asarray(x,dtype=np.float64)**2)))
def db(x):return float(20*np.log10(max(EPS,float(x))))
def stft(x,sr,n=1024):
    if len(x)<n or n<128 or n>4096:raise ValueError('STFT frame outside bounds')
    _,_,z=sig.stft(np.asarray(x).T,fs=sr,nperseg=n,noverlap=3*n//4,window='hann',boundary='zeros',padded=True)
    return z
def inv(z,n,frames,sr):
    _,x=sig.istft(z,fs=sr,nperseg=n,noverlap=3*n//4,window='hann',boundary=True)
    return np.ascontiguousarray(x.T[:frames])
def stem_audit(x,stems,sr,references=None):
    """Exact mixture residual; cross-stem correlation is leakage proxy only.
    SI-SDR attaches only to separately supplied, aligned diagnostic/reference targets."""
    x=checked(x,sr)
    if not isinstance(stems,dict) or not 2<=len(stems)<=8:raise ValueError('stem count')
    if any(not isinstance(k,str) or not k or len(k)>64 for k in stems):raise ValueError('stem keys')
    v={k:checked(a,sr) for k,a in stems.items()}
    if any(a.shape!=x.shape for a in v.values()):raise ValueError('exact alignment required')
    rem=x-sum(v.values())
    corr={}
    for i,(k,a) in enumerate(v.items()):
        for l,b in list(v.items())[i+1:]:
            aa=a-a.mean(axis=0);bb=b-b.mean(axis=0)
            den=np.linalg.norm(aa)*np.linalg.norm(bb)
            corr[k+'|'+l]=None if den<EPS else float(np.clip(np.sum(aa*bb)/den,-1,1))
    sdr=None
    if references is not None:
        if set(references)!=set(v):raise ValueError('provided reference names mismatch')
        sdr={}
        for k in v:
            target=checked(references[k],sr)
            if target.shape!=x.shape:raise ValueError('reference alignment')
            s=target-target.mean(axis=0);hat=v[k]-v[k].mean(axis=0);e=np.sum(s*s)
            if e<EPS:sdr[k]=None;continue
            scale=np.sum(s*hat)/e
            proj=scale*s;err=hat-proj
            sdr[k]=None if np.sum(hat*hat)<EPS or np.sum(proj*proj)<EPS else float(10*np.log10(np.sum(proj*proj)/max(EPS,np.sum(err*err))))
    return {'mixture_relative_residual_db':db(rms(rem)/max(rms(x),EPS)),
            'residual_rms':rms(rem),'active_mixture':rms(x)>1e-5,
            'stems_rms':{k:rms(a) for k,a in v.items()},'cross_correlation_proxy':corr,
            'si_sdr_db_reference_only':sdr,'source_identity_confirmed':False,'separation_quality_certified':False}
def hpss(x,sr,*,authorized=False,n=1024,kernel=17,margin=1.5):
    if authorized is not True:raise ValueError('authorized edit required')
    x=checked(x,sr)
    if type(kernel)is not int or kernel not in (9,17,31) or not 1<=margin<=4:raise ValueError('HPSS params')
    z=stft(x,sr,n)
    a=np.sqrt(np.mean(np.abs(z)**2,axis=0))
    h=ndi.median_filter(a,size=(1,kernel));p=ndi.median_filter(a,size=(kernel,1))
    # Soft Wiener-type masks, same across channels to avoid artificial image shifts.
    hh=h*h;pp=p*p
    mh=hh/(hh+(margin**2)*pp+EPS);mp=pp/(pp+(margin**2)*hh+EPS)
    harmonic=inv(z*mh,n,len(x),sr);percussive=inv(z*mp,n,len(x),sr)
    residual=x-harmonic-percussive
    return {'harmonic_estimate':harmonic,'percussive_estimate':percussive,'unassigned_residual':residual}, {
      'kind':'HPSS estimate, not named stems','n_fft':n,'kernel':kernel,'margin':margin,
      'mask_partition_max_error':float(np.max(np.abs(mh+mp+np.maximum(0,1-mh-mp)-1))),
      'reconstruction_is_existing_signal_partition_only':True}
def _frame_features(x,sr,window=1024,hop=256,n_mfcc=13):
    # Aggregate descriptions only; no frame sequence, melody, chord progression stored.
    if len(x)<window:raise ValueError('too short for feature window')
    z=np.lib.stride_tricks.sliding_window_view(x,window)[::hop]
    w=np.hanning(window)
    spec=np.abs(np.fft.rfft(z*w,axis=-1))**2
    f=np.fft.rfftfreq(window,1/sr);s=spec.sum(1)
    active=(np.sqrt(np.mean(z*z,axis=1))>=1e-4)&(s>EPS)
    mel=lambda hz:2595*np.log10(1+hz/700)
    hz=lambda m:700*(10**(m/2595)-1)
    edges=hz(np.linspace(mel(20),mel(sr/2),42))
    fb=np.maximum(0,np.minimum((f[None,:]-edges[:-2,None])/(edges[1:-1,None]-edges[:-2,None]),(edges[2:,None]-f[None,:])/(edges[2:,None]-edges[1:-1,None])))
    m=10*np.log10(np.maximum(spec @ fb.T,EPS))
    mf=fft.dct(m,type=2,norm='ortho',axis=1)[:,:n_mfcc]
    norm=spec/np.maximum(s[:,None],EPS)
    cen=norm@f
    roll=f[np.minimum(np.argmax(np.cumsum(norm,axis=1)>=.85,axis=1),len(f)-1)]
    flat=np.exp(np.mean(np.log(np.maximum(spec,EPS)),axis=1))/np.maximum(spec.mean(1),EPS)
    zcr=np.mean(np.signbit(z[:,1:])!=np.signbit(z[:,:-1]),axis=1)
    flux=np.sqrt(np.sum(np.maximum(0,np.diff(np.sqrt(norm),axis=0))**2,axis=1))
    # Circular chroma histogram aggregated, no sequence. Omit DC/below 40 Hz.
    sel=f>=40;pc=(np.rint(69+12*np.log2(f[sel]/440)).astype(int)%12)
    chroma=np.stack([norm[:,sel][:,pc==j].sum(1) for j in range(12)],axis=1)
    stat=lambda a:None if not len(a) else {'mean':float(np.mean(a)),'std':float(np.std(a)),'p10':float(np.percentile(a,10)),'p90':float(np.percentile(a,90))}
    return {'frames':len(z),'active_frames':int(active.sum()),'status':'measured' if np.any(active) else 'abstain_silence',
      'rms':stat(np.sqrt(np.mean(z[active]**2,axis=1))),
      'centroid_hz':stat(cen[active]),'rolloff85_hz':stat(roll[active]),'flatness':stat(flat[active]),'zcr':stat(zcr[active]),
      'positive_flux':stat(flux[active[1:]&active[:-1]]),
      'mfcc_mean':mf[active].mean(0).tolist() if np.any(active) else None,
      'mfcc_std':mf[active].std(0).tolist() if np.any(active) else None,
      'chroma_energy_distribution':chroma[active].mean(0).tolist() if np.any(active) else None}
def features(x,sr):
    x=checked(x,sr); size=2**round(math.log2(sr*.04));size=min(4096,max(512,size))
    # Channel-specific; averaging stereo would hide antiphase content.
    return {'window_samples':size,'hop_samples':size//4,'mfcc':{'filterbank':'40 HTK triangle','dct':'II ortho, 13 coefficients'},
            'channel_results':[_frame_features(x[:,i],sr,size,size//4) for i in range(x.shape[1])],
            'classification':'aggregate only, no note sequence or identity'}
def pitch_frame(z,sr,fmin=70,fmax=650):
    """Overlap-normalised correlation over lag; select earliest near-high peak.
    Explicit abstention if insufficient overlap or non-periodic."""
    q=np.asarray(z)-np.mean(z)
    if rms(q)<1e-4:return None
    a=sig.correlate(q,q,method='fft')[len(q)-1:]
    cum=np.r_[0,np.cumsum(q*q)];lags=np.arange(int(np.ceil(sr/fmax)),min(int(sr/fmin),len(q)//3)+1)
    if len(lags)<5:return None
    norm=a[lags]/np.sqrt(np.maximum(cum[len(q)-lags]*(cum[-1]-cum[lags]),EPS));norm=np.clip(norm,-1,1)
    peaks,_=sig.find_peaks(norm)
    if not len(peaks):return None
    best=np.max(norm[peaks]);choices=peaks[norm[peaks]>=max(.65,best*.94)]
    if not len(choices):return None
    i=int(choices[0]);d=norm[i-1]-2*norm[i]+norm[i+1]
    off=float(np.clip(.5*(norm[i-1]-norm[i+1])/d,-.5,.5)) if abs(d)>EPS else 0.
    r=float(norm[i]);f0=sr/(lags[i]+off)
    hnr=10*math.log10(max(EPS,r)/max(1e-6,1-r))
    return f0,r,hnr
def _lpc_candidates(x,sr,order,ceiling):
    q=sig.lfilter([1,-.97],[1],x)*np.hamming(len(x));a=sig.correlate(q,q,method='fft')[len(q)-1:len(q)+order]
    a[0]+=max(EPS,abs(a[0])*1e-7)
    try:
        k=linalg.solve_toeplitz(a[:-1],a[1:]);r=np.roots(np.r_[1,-k])
    except (ValueError,np.linalg.LinAlgError):return []
    return sorted((float(np.angle(v)*sr/(2*np.pi)),float(-sr/np.pi*np.log(max(abs(v),EPS)))) for v in r
                  if v.imag>0 and 0<abs(v)<1 and 180<np.angle(v)*sr/(2*np.pi)<ceiling-100
                  and 20<-sr/np.pi*np.log(abs(v))<500)
def voice_profile(x,sr,*,speech_only=False):
    if speech_only is not True:raise ValueError('speech scope explicitly required')
    x=checked(x,sr);g=math.gcd(sr,16000);z=sig.resample_poly(x,16000//g,sr//g,axis=0)
    # Do not infer identity/sex/emotion from the acoustics.
    # Choose channel with highest RMS rather than cancel anti-phase.
    y=z[:,int(np.argmax(np.mean(z*z,axis=0)))];win=1280;hop=320
    if len(y)<win:raise ValueError('voice window 80ms')
    rows=[];fs=[];f_count=0;active=0
    for i in range(0,len(y)-win+1,hop):
        q=y[i:i+win];r=rms(q)
        if r<1e-4:continue
        active+=1
        est=pitch_frame(q,16000)
        if est is None:continue
        rows.append(est)
        # Cross-order consensus reduces arbitrary poles. Not a calibrated formant measurement.
        a=_lpc_candidates(q,16000,14,5000);b=_lpc_candidates(q,16000,18,5000)
        candidates=[]
        for f,bw in a:
            if any(abs(f-h)<max(60,.08*f) for h,_ in b):
                candidates.append(f)
        if len(candidates)>=2:
            f_count+=1;fs.append(candidates[:3])
    valid=len(rows)>=3 and len(rows)>=.35*max(active,1)
    dur=len(y)/16000
    res={'duration_s':dur,'active_frames':active,'periodic_frames':len(rows),
         'periodic_fraction':len(rows)/max(active,1),'status':'measured_periodicity_proxy' if valid else 'abstain_insufficient_periodicity',
         'formant_status':'abstain_unconfirmed','f0_median_hz':None,'f0_iqr_hz':None,'harmonic_noise_proxy_db_median':None,
         'formant_candidates_median_hz':None,'formant_consensus_frames':f_count,'identity_inferred':False,'sex_inferred':False,'emotion_inferred':False}
    if valid:
        f0=[a[0] for a in rows];res.update(f0_median_hz=float(np.median(f0)),f0_iqr_hz=float(np.percentile(f0,75)-np.percentile(f0,25)),harmonic_noise_proxy_db_median=float(np.median([q[2] for q in rows])))
        if f_count>=max(3,len(rows)*.4):
            counts=min(map(len,fs))
            res['formant_candidates_median_hz']=np.median(np.array([a[:counts] for a in fs]),axis=0).tolist()
            res['formant_status']='estimated_cross_order_consensus_not_identity'
    return res
def denoise(x,sr,noise_start_s,noise_end_s,*,authorized=False,n=1024,floor=.1):
    """Select an explicitly noise-only sample, estimate stationary PSD, bounded subtraction.
    Output residual is existing input minus estimate; no missing content synthesized."""
    if authorized is not True:raise ValueError('authorized edit only')
    x=checked(x,sr)
    if not 0<=noise_start_s<noise_end_s<=len(x)/sr or not .25<=noise_end_s-noise_start_s<=4 or not 0.03<=floor<=.5:
        raise ValueError('noise profile limits')
    a=int(round(noise_start_s*sr));b=int(round(noise_end_s*sr))
    z=stft(x,sr,n);nz=stft(x[a:b],sr,n)
    # Median periodogram per frequency, scaled by 1/ln(2) for exponential noise.
    p=np.median(np.abs(nz)**2,axis=-1,keepdims=True)/math.log(2)
    power=np.abs(z)**2
    mask=np.sqrt(np.maximum(floor**2,1-p/np.maximum(power,EPS)))
    mask=ndi.median_filter(mask,size=(1,3,3))
    y=inv(z*mask,n,len(x),sr)
    return y,x-y,{'noise_range_s':[noise_start_s,noise_end_s],'minimum_gain':floor,'noise_rms_before':rms(x[a:b]),'noise_rms_after':rms(y[a:b]),'difference_rms':rms(x-y),'quality_certified':False}
def dehum(x,sr,*,authorized=False,hz=60,harmonics=3,q=35):
    if authorized is not True:raise ValueError('authorized edit only')
    x=checked(x,sr)
    if hz not in (50,60) or type(harmonics)is not int or not 1<=harmonics<=5 or not 20<=q<=80:raise ValueError('hum params')
    y=x.copy()
    for i in range(1,harmonics+1):
        b,a=sig.iirnotch(hz*i,q,sr);y=sig.filtfilt(b,a,y,axis=0)
    return y,x-y,{'harmonics':[hz*i for i in range(1,harmonics+1)],'Q':q,'method':'zero-phase notch, user-selected mains fundamental','quality_certified':False}
def declick(x,sr,*,authorized=False,threshold=12):
    """Sparse single-sample impulse repair, no dereverb/declip reconstruction."""
    if authorized is not True:raise ValueError('authorized edit only')
    x=checked(x,sr)
    if not 8<=threshold<=30:raise ValueError('threshold')
    y=x.copy();counts=[]
    for ch in range(x.shape[1]):
        z=x[:,ch]
        # Require sharp reversal and two large consecutive derivatives.
        left=z[1:-1]-z[:-2];right=z[2:]-z[1:-1]
        d=np.diff(z);scale=1.4826*np.median(abs(d-np.median(d)))
        res=z[1:-1]-.5*(z[:-2]+z[2:])
        cutoff=max(.02,threshold*scale)
        is_spike=(left*right<0)&(np.abs(left)>cutoff)&(np.abs(right)>cutoff)&(np.abs(z[:-2]-z[2:])<.25*np.abs(res))
        idx=np.flatnonzero(is_spike)+1
        if len(idx)>len(z)*.002:raise ValueError('dense transients; not safe to repair as isolated clicks')
        y[idx,ch]=.5*(z[idx-1]+z[idx+1]);counts.append(int(len(idx)))
    return y,x-y,{'repaired_isolated_samples':counts,'method':'isolated impulse interpolation only','quality_certified':False}
def dereverb_measured_ir(x,sr,ir,*,authorized=False,regularization=.003,max_gain_db=18):
    """Candidate inverse only when a measured, time-aligned mono or channel-matched IR is provided.
    Not blind dereverb; never restores absent intervals or extends source duration.
    """
    if authorized is not True:raise ValueError('authorized edit only')
    x=checked(x,sr);h=np.asarray(ir,dtype=np.float64)
    if h.ndim==1:h=h[:,None]
    if (h.ndim!=2 or h.shape[1] not in (1,x.shape[1]) or not 2<=len(h)<=sr*2 or
        not np.isfinite(h).all() or not .0001<=regularization<=.05 or not 6<=max_gain_db<=24):
        raise ValueError('known aligned IR and bounded inverse required')
    if np.any(np.abs(h[0])<.1*np.max(np.abs(h),axis=0)) or np.any(np.linalg.norm(h,axis=0)<1e-5):
        raise ValueError('IR onset at sample zero required; cannot resolve unknown delay')
    if h.shape[1]==1:h=np.broadcast_to(h,(len(h),x.shape[1]))
    N=fft.next_fast_len(len(x)+len(h)-1)
    H=fft.rfft(h,N,axis=0);X=fft.rfft(x,N,axis=0)
    scale=np.max(abs(H)**2,axis=0)
    W=np.conj(H)/(abs(H)**2+regularization*scale+EPS)
    cap=10**(max_gain_db/20)
    W*=np.minimum(1,cap/np.maximum(abs(W),EPS))
    y=fft.irfft(X*W,N,axis=0)[:len(x)]
    if not np.isfinite(y).all() or np.max(abs(y))>4:raise ValueError('unstable inverse; abstain')
    estimated=sig.fftconvolve(y,h,axes=0,mode='full')[:len(x)]
    return y,x-y,{'method':'bounded regularized inverse with user-supplied aligned IR','ir_frames':len(h),
                   'regularization':regularization,'gain_cap_db':max_gain_db,'maximum_inverse_gain_db':db(float(abs(W).max())),
                   'reconvolved_error_rms':rms(x-estimated),'quality_certified':False,'blind_dereverb':False}

def receipt_file(root,path,expected,*,authorized=False,operation='features',speech_only=False):
    guard();x,sr,p=local(root,path,expected,authorized)
    if operation=='features':data=features(x,sr)
    elif operation=='voice':data=voice_profile(x,sr,speech_only=speech_only)
    else:raise ValueError('receipt supports bounded analysis only')
    if sha(p)!=expected:raise ValueError('source changed during processing')
    result={'schema':SCHEMA,'operation':operation,'source_sha256':expected,'source_preserved':True,
            'sample_rate':sr,'frames':len(x),'channels':x.shape[1],'result':data,
            'implementation_sha256':sha(__file__),'identity_confirmed':False,'weights_trained':False,'promotion_allowed':False}
    result['receipt_sha256']=_digest(canon(result));return result
def batch(root,items,*,authorized=False):
    """Serial bounded batch. Per-item receipt or explicit abstention; no fake success."""
    if authorized is not True or not isinstance(items,list) or not 1<=len(items)<=64:raise ValueError('batch authorization/count')
    out=[]
    for item in items:
        try:
            if set(item)!={'path','sha256'}:raise ValueError('item schema')
            rec=receipt_file(root,item['path'],item['sha256'],authorized=True)
            valid=any(row['status']=='measured' for row in rec['result']['channel_results'])
            out.append({'status':'measured' if valid else 'abstention','receipt':rec})
        except RuntimeError as e:
            # Resource shortage is resumable, not a completed abstention.
            if str(e).startswith('resource wait'):raise
            out.append({'status':'abstention','reason':type(e).__name__})
        except (ValueError,OSError,TypeError,KeyError) as e:
            out.append({'status':'abstention','reason':str(e)[:100]})
    return out




def audit_segment_files(source_root, source_path, source_sha, stem_root, stem_items,
                        *, authorized=False):
    """Sidecar receipt to call AFTER R46 independently verified Demucs receipt.
    stem_items = name:{path,sha256}. No writes to original or estimates.
    Only exact PCM alignment is accepted; no automatic resampling or shifting.
    """
    guard()
    x,sr,p=local(source_root,source_path,source_sha,authorized)
    if not isinstance(stem_items,dict) or not 2<=len(stem_items)<=8:raise ValueError('stem item count')
    v={};paths={};descriptors={}
    for name,item in stem_items.items():
        if set(item)!={'path','sha256'}:raise ValueError('stem item contract')
        a,rate,s=local(stem_root,item['path'],item['sha256'],authorized)
        if rate!=sr or a.shape!=x.shape:raise ValueError('stem alignment mismatch; no silent correction')
        v[name]=a;paths[name]=(s,item['sha256']);descriptors[name]=features(a,sr)
    data=stem_audit(x,v,sr)
    if sha(p)!=source_sha or any(sha(s)!=h for s,h in paths.values()):raise ValueError('input/stem changed during measurement')
    rec={'schema':SCHEMA,'operation':'verified_segment_stem_audit','source_sha256':source_sha,
         'stem_sha256':{k:h for k,(s,h) in paths.items()},'sample_rate':sr,'frames':len(x),'channels':x.shape[1],
         'measurements':data,'aggregate_descriptors':descriptors,
         'implementation_sha256':sha(__file__),'source_preserved':True,
         'assumption':'R46 input and estimated stem PCM exact alignment; caller must validate upstream receipt signature',
         'identity_confirmed':False,'weights_trained':False,'promotion_allowed':False}
    rec['receipt_sha256']=_digest(canon(rec));return rec

def commit_receipt(output_root,rec):
    """Append-only immutable receipt, keyed by content. Caller owns isolated writable output_root."""
    p=Path(output_root)
    if p.is_symlink():raise ValueError('receipt dir symlink')
    p=p.resolve(strict=True)
    if not p.is_dir():raise ValueError('receipt dir')
    h=rec.get('receipt_sha256')
    if h!=_digest(canon({k:v for k,v in rec.items() if k!='receipt_sha256'})):raise ValueError('receipt hash invalid')
    dest=p/(h+'.json')
    payload=canon(rec)
    try:
        with dest.open('xb') as f:f.write(payload);f.flush();os.fsync(f.fileno())
    except FileExistsError:
        if dest.is_symlink() or dest.read_bytes()!=payload:raise ValueError('receipt collision or partial')
        return {'receipt_sha256':h,'reused':True}
    return {'receipt_sha256':h,'reused':False}

