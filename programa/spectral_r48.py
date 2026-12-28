"""R48 spectral/spatial internal engines. Existing, user-authorized PCM only.
No missing content generation, no semantic identification, no neural training claim."""
from pathlib import Path
import math,hashlib,json
import numpy as np
from scipy import signal as sig,fft,spatial,cluster,ndimage as ndi
# R47 extraction must be supplied as a version-pinned sibling at integration.
from extraction_r47 import checked,guard,rms,db,stft,inv,hpss,denoise,dereverb_measured_ir,canon,sha
EPS=1e-15
SCHEMA="orfeu.spectral.r48/1"
def stereo_profile(x,sr,*,max_lag_ms=15):
    x=checked(x,sr)
    if x.shape[1]!=2:return {'status':'abstain_mono','absolute_azimuth_deg':None}
    if not 1<=max_lag_ms<=30:raise ValueError('lag bound')
    l,r=x.T;m=(l+r)/2;s=(l-r)/2;a=l-l.mean();b=r-r.mean()
    ea=float(np.sum(a*a));eb=float(np.sum(b*b))
    out={'mid_rms':rms(m),'side_rms':rms(s),'mid_side_energy_ratio_db':db(rms(m)/max(rms(s),EPS)),
         'mid_side_closure_rms':rms(np.stack((m+s,m-s),axis=1)-x),
         'absolute_azimuth_deg':None,'mic_geometry_known':False,'estimated_lag_samples':None,
         'channel_correlation':None,'interchannel_level_difference_db':None,'coherence_bands':[],
         'scope':'stereo channel geometry only; no physical position'}
    if ea<EPS or eb<EPS:
        out['status']='abstain_silent_or_constant_channel';return out
    out.update(status='measured_stereo',channel_correlation=float(np.clip(np.sum(a*b)/math.sqrt(ea*eb),-1,1)),
               interchannel_level_difference_db=db(rms(l)/rms(r)))
    n=min(2048,len(l)//4)
    if n<128:return out
    f,pa=sig.welch(l,sr,nperseg=n,noverlap=n//2)
    _,pb=sig.welch(r,sr,nperseg=n,noverlap=n//2)
    _,pab=sig.csd(l,r,sr,nperseg=n,noverlap=n//2)
    co=np.clip(abs(pab)**2/np.maximum(pa*pb,EPS),0,1)
    bands=[(20,100),(100,250),(250,500),(500,1000),(1000,2000),(2000,4000),(4000,8000),(8000,16000),(16000,sr/2)]
    for lo,hi in bands:
        ok=(f>=lo)&(f<hi)&(pa>max(EPS,pa.max()*1e-5))&(pb>max(EPS,pb.max()*1e-5))
        if not np.any(ok):continue
        weight=np.sqrt(pa[ok]*pb[ok]);phase=np.sum(weight*np.exp(1j*np.angle(pab[ok])))/sum(weight)
        out['coherence_bands'].append({'low_hz':lo,'high_hz':min(hi,sr/2),'coherence_weighted':float(np.average(co[ok],weights=weight)),
            'relative_phase_mean_deg':float(np.angle(phase,deg=True)) if abs(phase)>.4 else None,'phase_concentration':float(abs(phase)),
            'active_bins':int(ok.sum())})
    # Require broadband evidence: narrow tone causes repeated ambiguous peaks.
    p=(pa+pb)/2;f_norm=p/max(p.sum(),EPS)
    if 1/max(np.sum(f_norm**2),EPS)<10:
        out['lag_status']='abstain_narrowband';return out
    ma=int(sr*max_lag_ms/1000);c=sig.correlate(b,a,method='fft');lag=sig.correlation_lags(len(b),len(a));sel=abs(lag)<=ma
    v=c[sel]/math.sqrt(ea*eb);q=lag[sel]
    i=int(np.argmax(abs(v)));best=abs(v[i]);competitors=abs(v[abs(q-q[i])>max(2,int(.00025*sr))])
    ratio=best/max(float(competitors.max()) if len(competitors) else EPS,EPS)
    if best<.35 or ratio<1.25 or abs(q[i])==ma:
        out['lag_status']='abstain_ambiguous_or_boundary';return out
    out.update(lag_status='relative_delay_estimated',estimated_lag_samples=int(q[i]),estimated_lag_ms=float(1000*q[i]/sr),
               delay_peak_abs=float(best),peak_ratio=float(ratio),relative_delay_definition='positive = R lags L')
    return out
def cepstrum_delay(x,sr,*,lag_min_ms=8,lag_max_ms=200):
    x=checked(x,sr)
    if not 4<=lag_min_ms<lag_max_ms<=250:raise ValueError('lag bounds')
    # one channel with maximum AC energy, no cancellation
    z=x[:,int(np.argmax(np.var(x,axis=0)))];z=z-z.mean()
    if len(z)<2*sr*lag_max_ms/1000 or rms(z)<1e-5:return {'status':'abstain_duration_or_silence','delay_ms':None}
    _,p=sig.welch(z,sr,nperseg=min(2048,len(z)//4));p=p/max(sum(p),EPS)
    if 1/max(np.sum(p*p),EPS)<12:return {'status':'abstain_periodic_narrowband','delay_ms':None}
    N=fft.next_fast_len(len(z));spec=np.abs(fft.rfft(z,N));c=fft.irfft(np.log(np.maximum(spec,spec.max()*1e-9)),N)
    a=int(math.ceil(lag_min_ms*sr/1000));b=int(math.floor(lag_max_ms*sr/1000))+1
    v=c[a:b];adev=np.abs(v-np.median(v));mad=max(1e-10,1.4826*np.median(adev))
    # Echo candidate must corroborate with an autocorrelation peak. Not physical distance.
    peaks,_=sig.find_peaks(adev);scores=[]
    ac=sig.correlate(z,z,method='fft')[len(z)-1:];ac=ac/max(ac[0],EPS)
    for i in peaks:
        if adev[i]/mad>=7 and abs(ac[a+i])>=.14:scores.append((adev[i]/mad,int(a+i),float(ac[a+i])))
    if not scores:return {'status':'abstain_no_corroborated_candidate','delay_ms':None,'mad':float(mad)}
    scores.sort(reverse=True);s,lag,cor=scores[0]
    # Many comparable peaks from periodicity or multiple echoes should not resolve a unique delay.
    other=[q for q in scores[1:] if abs(q[1]-lag)>int(sr*.0015)]
    if other and other[0][0]>s*.80:return {'status':'abstain_multiple_candidates','delay_ms':None,'candidate_count':len(scores)}
    return {'status':'candidate_relative_delay','delay_ms':1000*lag/sr,'lag_samples':lag,'cepstrum_robust_score':float(s),
            'autocorrelation_at_lag':cor,'model':'possible delayed replica; periodic sources and multiple reflections can confound','room_geometry_confirmed':False}
def fir16(x,sr,*,authorized=False,crossovers=None,attenuation_db=60,transition_hz=None):
    if authorized is not True:raise ValueError('authorized local edit only')
    x=checked(x,sr)
    cuts=np.geomspace(100,.8*(sr/2),15) if crossovers is None else np.asarray(crossovers,dtype=float)
    if cuts.shape!=(15,) or not np.isfinite(cuts).all() or cuts[0]<=0 or cuts[-1]>=sr/2 or np.any(np.diff(cuts)<=0):
        raise ValueError('exact 15 ascending cutoffs inside Nyquist')
    edges=np.r_[0,cuts,sr/2];gap=float(np.min(np.diff(edges)))
    width=.40*gap if transition_hz is None else float(transition_hz)
    if not 35<=attenuation_db<=80 or not .2<=width<=gap*.8:raise ValueError('transition/attenuation infeasible')
    taps,beta=sig.kaiserord(attenuation_db,width/(sr/2));taps=max(33,taps|1)
    if taps>16385 or taps>len(x) or x.size*8*16>128*2**20:raise ValueError('bounded FIR infeasible with requested rate, duration or transition')
    delay=(taps-1)//2;prev=np.zeros_like(x);parts=[]
    # Subtract adjacent lowpasses with identical odd symmetric kernels.
    for f in cuts:
        h=sig.firwin(taps,float(f),fs=sr,window=('kaiser',beta))
        upper=sig.fftconvolve(x,h[:,None],mode='same',axes=0)
        parts.append(upper-prev);prev=upper
    parts.append(x-prev);parts=np.stack(parts)
    return parts,{'crossovers_hz':cuts.tolist(),'taps':taps,'kaiser_beta':float(beta),'approx_transition_hz':width,'design_attenuation_db':attenuation_db,
                   'group_delay_samples':delay,'group_delay_ms':delay/sr*1000,'offline_compensated':True,'edge_context_samples_each_side':delay,
                   'streaming_latency_certified':False,'sum_error_rms':rms(parts.sum(0)-x),'band_rms':[rms(v) for v in parts],
                   'identity_confirmed':False}
def transient_tonal(x,sr,*,authorized=False):
    # Extend R47 HPSS with temporal spectral-flux and quality descriptors.
    x=checked(x,sr);s,m=hpss(x,sr,authorized=authorized,n=1024,kernel=17,margin=1.5)
    z=stft(x,sr,1024);power=np.mean(abs(z)**2,axis=0);norm=power/np.maximum(power.sum(0,keepdims=True),EPS)
    flux=np.sqrt(np.sum(np.maximum(0,np.diff(np.sqrt(norm),axis=1))**2,axis=0))
    med=np.median(flux);mad=1.4826*np.median(abs(flux-med))
    # Robust prominence not rhythm or onset identity; only count and summary, no timed sequence.
    p,_=sig.find_peaks(flux,height=max(.15,float(med+5*mad)),distance=max(1,int(sr*.04/256)))
    total=sum(rms(v)**2 for v in s.values())
    meta={'scope':'HPSS + aggregate transient proxy, not instrument identification or beat reconstruction',
          'candidate_transient_count':int(len(p)),'flux_median':float(med),'flux_p95':float(np.percentile(flux,95)),
          'component_mean_square_relative_partitions':{k:rms(v)**2/max(total,EPS) for k,v in s.items()},
          'closed_sum_rms':rms(sum(s.values())-x),'upstream':'R47 hpss() reused'}
    return s,meta
def spectral_region_mask(x,sr,regions,*,authorized=False,n=1024):
    """Deterministic existing-media edit by explicit time/frequency rectangles.
    No synthesis or external media; return edited signal and difference."""
    if authorized is not True:raise ValueError('authorized local edit only')
    x=checked(x,sr)
    if not isinstance(regions,list) or not 1<=len(regions)<=16:raise ValueError('region count 1..16')
    z=stft(x,sr,n);freq=np.fft.rfftfreq(n,1/sr);times=np.arange(z.shape[-1])*(n//4)/sr;mask=np.ones(z.shape[-2:])
    for r in regions:
        if not isinstance(r,dict) or set(r)!={'t0','t1','f0','f1','gain'}:raise ValueError('region schema')
        t0,t1,f0,f1,g=(float(r[k]) for k in ('t0','t1','f0','f1','gain'))
        if not np.isfinite([t0,t1,f0,f1,g]).all() or not 0<=t0<t1<=len(x)/sr or not 0<=f0<f1<=sr/2 or not 0<=g<=1:raise ValueError('region bounds, attenuation only')
        ix=(freq>=f0)&(freq<=f1);it=(times>=t0)&(times<=t1)
        if not ix.any() or not it.any():raise ValueError('unresolved mask region')
        mask[np.ix_(ix,it)]*=g
    y=inv(z*mask,n,len(x),sr)
    return y,x-y,{'masked_bin_fraction':float(np.mean(mask<1)),'minimum_gain':float(mask.min()),'n_fft':n,
                  'sum_error_rms':rms(y+x-y-x),'method':'explicit same-channel STFT attenuation; boundary leakage possible','source_retained':True}
def adaptive_noise_mask(x,sr,start_s,end_s,*,authorized=False):
    y,r,m=denoise(x,sr,start_s,end_s,authorized=authorized)
    return y,r,{**m,'upstream':'R47 stationary-noise mask (reused; adapter not a distinct algorithm)'}
def partial_tracks_summary(x,sr,*,min_hz=70,max_hz=5000,max_tracks=16,n=2048):
    """Track spectral peaks across adjacent frames and summarize observations only.
    No time-ordered frequencies or render; cannot reconstruct a melody or absent signal."""
    x=checked(x,sr)
    if type(max_tracks)is not int or not 1<=max_tracks<=24 or not 30<=min_hz<max_hz<sr/2:raise ValueError('partial params')
    z=stft(x,sr,n);p=np.sqrt(np.mean(abs(z)**2,axis=0));hz=np.fft.rfftfreq(n,1/sr)
    active=[];done=[];df=sr/n
    for frame in p.T:
        if frame.max()<1e-5:peaks=[]
        else:
            idx,_=sig.find_peaks(frame,height=frame.max()*.1,prominence=frame.max()*.045)
            idx=idx[(hz[idx]>=min_hz)&(hz[idx]<=max_hz)]
            idx=idx[np.argsort(frame[idx])[-max_tracks:]]
            peaks=[]
            for i in idx:
                if i<1 or i>=len(frame)-1:continue
                a,b,c=np.log(np.maximum(frame[i-1:i+2],EPS));den=a-2*b+c
                off=np.clip(.5*(a-c)/den,-.5,.5) if abs(den)>EPS else 0
                peaks.append((float((i+off)*df),float(frame[i])))
        used=set();next_active=[]
        for tr in sorted(active,key=lambda q:-len(q)):
            candidates=[(abs(1200*np.log2(p[0]/tr[-1][0])),i,p) for i,p in enumerate(peaks) if i not in used]
            candidates=[v for v in candidates if v[0]<=85]
            if candidates:
                _,i,k=min(candidates);used.add(i);next_active.append(tr+[k])
            elif len(tr)>=5:done.append(tr)
        for i,p0 in enumerate(peaks):
            if i not in used and len(next_active)<max_tracks:next_active.append([p0])
        active=next_active
    done.extend(tr for tr in active if len(tr)>=5)
    # Keep bounded distribution aggregates sorted by frequency, never ordered by time.
    rows=[]
    for tr in done:
        f=np.array([v[0] for v in tr]);a=np.array([v[1] for v in tr])
        rows.append({'median_hz':float(np.median(f)),'frequency_iqr_hz':float(np.percentile(f,75)-np.percentile(f,25)),
                     'frame_count':len(tr),'median_amplitude':float(np.median(a))})
    rows=sorted(sorted(rows,key=lambda r:-r['frame_count'])[:32],key=lambda r:r['median_hz'])
    return {'status':'measured_partial_candidates' if rows else 'abstain_no_persistent_peak','tracks_total':len(done),'summaries':rows,
            'hop_s':(n//4)/sr,'frequency_grid_hz':df,'time_order_returned':False,'phase_returned':False,'source_identified':False}
def _silhouette(x,l):
    d=spatial.distance.cdist(x,x);s=[]
    for i in range(len(x)):
        a=(l==l[i]);a[i]=False
        if not np.any(a):s.append(0);continue
        aa=np.mean(d[i,a]);bb=min(np.mean(d[i,l==k]) for k in np.unique(l) if k!=l[i])
        s.append((bb-aa)/max(aa,bb,EPS))
    return float(np.mean(s))
def timbre_clusters(rows,*,k=2,seed=48):
    """Unlabelled bounded clustering of aggregate non-biometric descriptors.
    No voiceprint, name, sex, age, speaker identity or persistent model."""
    x=np.asarray(rows,dtype=np.float64)
    if x.ndim!=2 or not 8<=len(x)<=256 or not 2<=x.shape[1]<=128 or not np.isfinite(x).all() or not 2<=k<=min(8,len(x)//3):
        raise ValueError('matrix bounds')
    scale=x.std(0);used=scale>1e-7
    if used.sum()<2:return {'status':'abstain_insufficient_variation','labels':None}
    y=(x[:,used]-x[:,used].mean(0))/scale[used]
    try:
        c,l=cluster.vq.kmeans2(y,k,iter=50,minit='++',missing='raise',seed=seed)
    except (ValueError,cluster.vq.ClusterError):return {'status':'abstain_empty_clusters','labels':None}
    sizes=np.bincount(l,minlength=k)
    if np.any(sizes<3):return {'status':'abstain_small_cluster','labels':None}
    score=_silhouette(y,l)
    if score<.35:return {'status':'abstain_overlap','silhouette':score,'labels':None}
    return {'status':'candidate_descriptor_clusters','labels':l.tolist(),'cluster_sizes':sizes.tolist(),'silhouette':score,'seed':seed,
            'used_dimensions':int(used.sum()),'centers_standardized':c.tolist(),'source_identity_confirmed':False,'weights_trained':False,
            'scope':'relative grouping of supplied descriptors only, arbitrary labels; validate on independent material'}
def dry_tail_known_ir(x,sr,ir,*,authorized=False,early_ms=10):
    """Reuse R47 measured-IR inverse and decompose the estimated reconvolution.
    Tail is an estimate, not an exact independently recoverable room stem."""
    if authorized is not True:raise ValueError('authorized local edit only')
    x=checked(x,sr)
    h=np.asarray(ir,dtype=np.float64)
    if h.ndim==1:h=h[:,None]
    if not 1<=early_ms<=80:raise ValueError('early cutoff')
    y,_,m=dereverb_measured_ir(x,sr,h,authorized=True)
    if h.shape[1]==1:h=np.broadcast_to(h,(len(h),x.shape[1]))
    q=max(1,int(round(sr*early_ms/1000)))
    if q>=len(h):raise ValueError('IR lacks measurable tail for requested early cutoff')
    late=h.copy();late[:q]=0
    early=h-late
    a=sig.fftconvolve(y,early,axes=0)[:len(y)]
    b=sig.fftconvolve(y,late,axes=0)[:len(y)]
    residual=x-a-b
    return {'dry_estimate':y,'early_estimate':a,'late_estimate':b,'unexplained_residual':residual},{
       'early_boundary_ms':early_ms,'early_rms':rms(a),'late_rms':rms(b),'unexplained_rms':rms(residual),
       'sum_error_rms':rms(a+b+residual-x),'known_IR_required':True,'upstream':'R47 dereverb_measured_ir','blind_dereverb':False,
       'inverse':m}
def overlap_status(*,verified_model=False):
    # No diarization/overlap checkpoint wired here: do not advertise a model or synthesize sources.
    return {'status':'abstain_missing_verified_overlap_model','overlap_detected':None,'speaker_count':None,
            'separation_performed':False,'verified_model_argument_does_not_install_model':bool(verified_model)}

def pan_partition(x,sr,*,authorized=False,sigma=.35,n=1024,include_diffuse=True):
    """Stereo ILD-based Gaussian masks, same across L/R channels, not positioning in space."""
    if authorized is not True:raise ValueError('authorized local edit only')
    x=checked(x,sr)
    if x.shape[1]!=2:raise ValueError('stereo required')
    if not .15<=sigma<=.7:raise ValueError('sigma bounds')
    z=stft(x,sr,n);a,b=np.abs(z);p=(b-a)/np.maximum(a+b,EPS)
    centers=np.asarray([-1.,0.,1.]);w=np.exp(-.5*((p[None]-centers[:,None,None])/sigma)**2)
    w/=np.maximum(w.sum(0,keepdims=True),EPS)
    names=('left_dominant','center_dominant','right_dominant')
    if type(include_diffuse)is not bool:raise ValueError('include_diffuse bool')
    # Local time-averaged magnitude-squared coherence. Anti-phase is coherent,
    # not diffuse. Only overlapping active channels can contribute diffuse proxy.
    if include_diffuse:
        pa=ndi.uniform_filter1d(a*a,size=9,axis=1);pb=ndi.uniform_filter1d(b*b,size=9,axis=1)
        cross=np.conj(z[0])*z[1]
        cross=ndi.uniform_filter1d(cross.real,size=9,axis=1)+1j*ndi.uniform_filter1d(cross.imag,size=9,axis=1)
        coh=np.clip(abs(cross)**2/np.maximum(pa*pb,EPS),0,1)
        both=(np.minimum(pa,pb)>.02*np.maximum(pa,pb))&(np.minimum(pa,pb)>EPS)
        diffuse=np.where(both,1-coh,0)
        w=np.concatenate((w*(1-diffuse[None]),diffuse[None]),axis=0)
        names+=('low_coherence_proxy',)
    parts={k:inv(z*w[i],n,len(x),sr) for i,k in enumerate(names)}
    parts['numerical_residual']=x-sum(parts.values())
    return parts,{'scope':'normalized stereo amplitude-difference partition, not absolute location or independent instrument',
                  'sigma':sigma,'mask_partition_max_error':float(np.max(abs(w.sum(0)-1))),
                  'closed_sum_rms':rms(x-sum(parts.values())),'relative_azimuth_only':True,'absolute_azimuth_deg':None}
def dbscan_timbre(rows,*,eps=.7,min_samples=3):
    """DBSCAN on standardized aggregate acoustic descriptors, not on projected 2-D display."""
    x=np.asarray(rows,dtype=np.float64)
    if x.ndim!=2 or not 8<=len(x)<=256 or not 2<=x.shape[1]<=128 or not np.isfinite(x).all() or not .1<=eps<=5 or type(min_samples)is not int or not 3<=min_samples<=16:
        raise ValueError('descriptor matrix/DBSCAN bounds')
    scale=x.std(0);keep=scale>1e-7
    if keep.sum()<2:return {'status':'abstain_insufficient_variation','labels':None}
    z=(x[:,keep]-x[:,keep].mean(0))/scale[keep]
    dist=spatial.distance.cdist(z,z);near=[np.flatnonzero(d<=eps).tolist() for d in dist]
    labels=np.full(len(z),-2,dtype=int);count=0
    for i in range(len(z)):
        if labels[i]!=-2:continue
        if len(near[i])<min_samples:labels[i]=-1;continue
        labels[i]=count;q=list(near[i]);visited=set(q);j=0
        while j<len(q):
            p=q[j];j+=1
            if labels[p]==-1:labels[p]=count
            if labels[p]!=-2:continue
            labels[p]=count
            if len(near[p])>=min_samples:
                more=[a for a in near[p] if a not in visited];q.extend(more);visited.update(more)
        count+=1
    good=labels>=0
    if count<2 or good.sum()<6 or np.mean(good)<.5:return {'status':'abstain_insufficient_clusters','labels':None,'noise_count':int((~good).sum()),'clusters':int(count)}
    score=_silhouette(z[good],labels[good])
    if score<.35:return {'status':'abstain_overlap','labels':None,'silhouette':score,'noise_count':int((~good).sum())}
    return {'status':'candidate_descriptor_clusters','labels':labels.tolist(),'cluster_sizes':[int(sum(labels==a)) for a in range(count)],
            'noise_count':int((~good).sum()),'silhouette_non_noise':score,'eps':eps,'min_samples':min_samples,
            'source_identity_confirmed':False,'weights_trained':False,'scope':'DBSCAN on standardized descriptor space; -1 means noise, not a person'}
def timbre_vectors(inputs,sr):
    """Derive R47 MFCC and spectral aggregate vectors, no lyrics, melody sequence or voiceprints.
    Caller owns authorized local material. List of independent segments, not a time series."""
    from extraction_r47 import features
    if not isinstance(inputs,list) or not 8<=len(inputs)<=256:raise ValueError('input count')
    rows=[];indices=[]
    for i,x in enumerate(inputs):
        c=features(x,sr)['channel_results']
        usable=[r for r in c if r['status']=='measured']
        if not usable:continue
        v=[np.r_[r['mfcc_mean'][1:],r['mfcc_std'][1:],r['centroid_hz']['mean'],r['rolloff85_hz']['mean'],r['flatness']['mean'],r['zcr']['mean']] for r in usable]
        rows.append(np.mean(v,axis=0));indices.append(i)
    return {'vectors':rows,'input_indices':indices,'abstained_indices':[i for i in range(len(inputs)) if i not in indices],
            'scope':'R47 aggregate MFCC without coefficient 0 and spectral metrics; descriptive only'}


