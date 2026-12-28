"""Synthetic diagnostic / no music, speech or private media."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import psutil
p=psutil.Process()
try:p.cpu_affinity(p.cpu_affinity()[:1]);p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
except Exception:pass
import numpy as np, scipy, soundfile, platform,json
from pathlib import Path
import sys,tempfile
PROGRAM=Path(__file__).resolve().parents[1]/"programa"
sys.path.insert(0,str(PROGRAM))
from spectral_r48 import *
guard()
R=Path(tempfile.mkdtemp(prefix="orfeu-r48-spectral-"))
sr=16000;t=np.arange(sr*2)/sr
rng=np.random.default_rng(48)
tone=.19*np.sin(2*np.pi*337*t)
white=.09*rng.standard_normal(len(t))
tests=[]
def run(name,fn):
    try:
        val=fn();tests.append({'name':name,'passed':True,'metrics':val});print('PASS',name,val,flush=True)
    except Exception as e:
        tests.append({'name':name,'passed':False,'error':repr(e)});print('FAIL',name,repr(e),flush=True)
def stereo_test():
    lag=73
    x=np.column_stack((white,.8*np.r_[np.zeros(lag),white[:-lag]]))
    a=stereo_profile(x,sr)
    print('stereo detail',a['lag_status'],a['estimated_lag_samples'],a['delay_peak_abs'] if 'delay_peak_abs' in a else None)
    assert a['estimated_lag_samples']==lag and a['mid_side_closure_rms']<1e-12 and a['absolute_azimuth_deg'] is None
    c=stereo_profile(np.column_stack((tone,-tone)),sr)
    assert c['channel_correlation']<-.999 and c['lag_status']=='abstain_narrowband'
    incoh=stereo_profile(np.column_stack((white,rng.standard_normal(len(t))*.09)),sr)
    correlated=np.mean([b['coherence_weighted'] for b in a['coherence_bands']]);random=np.mean([b['coherence_weighted'] for b in incoh['coherence_bands']])
    assert correlated>.65 and random<.2 and incoh['estimated_lag_samples'] is None
    assert stereo_profile(tone,sr)['status']=='abstain_mono'
    return {'known_lag_samples':lag,'estimated_lag_samples':a['estimated_lag_samples'],'coherent':float(correlated),'noise_coherence':float(random),'antiphase_corr':c['channel_correlation'],'mid_side_closure':a['mid_side_closure_rms']}
def echo_test():
    lag=384;wet=white+.6*np.r_[np.zeros(lag),white[:-lag]]
    got=cepstrum_delay(wet,sr);print('echo detail',got)
    assert got['lag_samples']==lag and abs(got['delay_ms']-24)<.1
    quiet=cepstrum_delay(np.zeros_like(t),sr);tonal=cepstrum_delay(tone,sr);noise=cepstrum_delay(white,sr)
    assert quiet['status'].startswith('abstain') and tonal['status'].startswith('abstain') and noise['status'].startswith('abstain')
    return {'known_ms':24,'detected_ms':got['delay_ms'],'candidate_score':got['cepstrum_robust_score'],'noise':noise['status'],'tone':tonal['status']}
def bank_test():
    parts,meta=fir16(tone,sr,authorized=True)
    assert parts.shape==(16,len(t),1) and meta['sum_error_rms']<1e-12 and meta['group_delay_samples']==(meta['taps']-1)//2
    cuts=meta['crossovers_hz'];idx=int(np.searchsorted(cuts,337))
    # Evaluate outside boundary context; no pretending exact band isolation at crossover.
    d=meta['group_delay_samples'];band_power=np.mean(parts[:,d:-d,:]**2,axis=(1,2));dominant=int(np.argmax(band_power))
    assert dominant==idx and band_power[dominant]/band_power.sum()>.9
    impulse=np.zeros_like(t);impulse[len(t)//2]=1
    q,m=fir16(impulse,sr,authorized=True)
    assert np.max(abs(q.sum(0)[:,0]-impulse))<1e-12
    assert np.max(abs(q[:,len(t)//2-10:len(t)//2]-q[:,len(t)//2+1:len(t)//2+11][:,::-1]))<1e-12
    return {'bands':16,'dominant_expected':idx,'dominant_measured':dominant,'dominant_fraction':float(band_power[dominant]/band_power.sum()),'closure_rms':meta['sum_error_rms'],'latency_samples':d,'latency_ms':meta['group_delay_ms'],'approx_transition_hz':meta['approx_transition_hz']}
def transient_test():
    z=tone.copy()
    for start in (8000,19000):
        z[start:start+180]+=.4*rng.standard_normal(180)*np.hanning(180)
    a,ma=transient_tonal(z,sr,authorized=True);b,mb=transient_tonal(tone,sr,authorized=True)
    assert ma['closed_sum_rms']<1e-12 and ma['candidate_transient_count']>mb['candidate_transient_count']
    return {'test_transient_count':ma['candidate_transient_count'],'steady_count':mb['candidate_transient_count'],'closure':ma['closed_sum_rms']}
def mask_test():
    other=.14*np.sin(2*np.pi*1372*t);x=tone+other
    y,res,m=spectral_region_mask(x,sr,[{'t0':0.,'t1':2.,'f0':1250,'f1':1500,'gain':.05}],authorized=True)
    s=slice(sr//4,-sr//4)
    y=y[:,0];res=res[:,0]
    off=rms(y[s]-tone[s]);old=rms(x[s]-tone[s])
    assert off<old*.12 and abs(rms(y[s])/rms(tone[s])-1)<.12 and rms(y+res-x)<1e-12
    return {'error_improvement_db':db(old/off),'closed_sum_rms':rms(y+res-x),'masked_fraction':m['masked_bin_fraction']}
def adaptive_test():
    target=tone.copy();target[:sr//2]=0
    x=target+white*.35
    y,r,m=adaptive_noise_mask(x,sr,.06,.46,authorized=True)
    s=slice(sr*3//4,None);after=rms(y[:,0][s]-target[s]);before=rms(x[s]-target[s])
    assert after<before*.85 and rms(y[:,0]+r[:,0]-x)<1e-12
    return {'improvement_db':db(before/after),'module_type':'reuse adapter R47, not new DSP'}
def partial_test():
    x=tone+.15*np.sin(2*np.pi*1372*t)
    q=partial_tracks_summary(x,sr)
    f=[a['median_hz'] for a in q['summaries']]
    assert any(abs(a-337)<3 for a in f) and any(abs(a-1372)<3 for a in f) and q['time_order_returned'] is False
    assert partial_tracks_summary(np.zeros_like(t),sr)['status'].startswith('abstain')
    return {'expected_hz':[337,1372],'aggregate_estimates_hz':f,'time_order_returned':False}
def vector_test():
    # Independent filtered-noise segments; no music/voice. Two spectral categories.
    s1=sig.butter(4,[200,500],btype='bandpass',fs=sr,output='sos')
    s2=sig.butter(4,[2500,4500],btype='bandpass',fs=sr,output='sos')
    z=[sig.sosfilt(s,rng.standard_normal(sr))*.2 for s in [s1]*6+[s2]*6]
    vec=timbre_vectors(z,sr)
    a=dbscan_timbre(vec['vectors'],eps=3,min_samples=3)
    print('DBSCAN detail',a)
    # Dimension scale changes metric; a candidate must classify both spectral fixtures.
    # DBSCAN should leave ambiguous samples unassigned, not force every observation.
    assert a['labels'] is not None
    ll={q for q in a['labels'][:6] if q>=0};rr={q for q in a['labels'][6:] if q>=0}
    assert len(ll)==1 and len(rr)==1 and ll.isdisjoint(rr) and sum(q>=0 for q in a['labels'])>=6
    b=timbre_clusters(vec['vectors'])
    assert b['labels'] is not None and b['silhouette']>.35 and len(set(b['labels'][:6]))==1 and len(set(b['labels'][6:]))==1 and b['labels'][0]!=b['labels'][-1]
    const=dbscan_timbre(np.ones((8,3)))
    assert const['status'].startswith('abstain')
    return {'dbscan_silhouette':a['silhouette_non_noise'],'clusters':a['cluster_sizes'],'noise':a['noise_count'],'assigned_purity':1.0,'assigned_coverage':(12-a['noise_count'])/12,'kmeans_silhouette':b['silhouette'],'scope':'diagnostic filters only'}
def tail_test():
    dry=np.zeros_like(t);dry[4000:16000]=tone[4000:16000]*np.hanning(12000)
    h=np.zeros(1601);h[0]=1;h[560]=.45;h[1120]=.15
    x=sig.fftconvolve(dry,h)[:len(dry)]
    parts,m=dry_tail_known_ir(x,sr,h,authorized=True)
    y=parts['dry_estimate'][:,0]
    assert m['sum_error_rms']<1e-12 and rms(y-dry)<rms(x-dry)*.15 and m['late_rms']>.001
    assert overlap_status()['separation_performed'] is False
    return {'dry_error_improvement_db':db(rms(x-dry)/rms(y-dry)),'inverse':m['inverse'],'late_rms':m['late_rms'],'closure':m['sum_error_rms'],'overlap_status':overlap_status()}
def pan_test():
    x=np.column_stack((tone,.16*np.sin(2*np.pi*1372*t)))
    y,m=pan_partition(x,sr,authorized=True)
    left=y['left_dominant'];right=y['right_dominant']
    assert m['closed_sum_rms']<1e-12 and m['mask_partition_max_error']<1e-12
    assert rms(left[:,0])>rms(left[:,1])*10 and rms(right[:,1])>rms(right[:,0])*10
    q,_=pan_partition(np.column_stack((white,rng.standard_normal(len(white))*.09)),sr,authorized=True)
    anti,_=pan_partition(np.column_stack((white,-white)),sr,authorized=True)
    random_ratio=rms(q['low_coherence_proxy'])/rms(white);anti_ratio=rms(anti['low_coherence_proxy'])/rms(white)
    assert random_ratio>.45 and anti_ratio<1e-6
    return {'left_selectivity':db(rms(left[:,0])/rms(left[:,1])),'right_selectivity':db(rms(right[:,1])/rms(right[:,0])),'closure':m['closed_sum_rms'],'diffuse_proxy_independent_ratio':random_ratio,'diffuse_proxy_antiphase_ratio':anti_ratio}
def negatives():
    fs=[lambda:fir16(tone,sr),lambda:fir16(tone,sr,authorized=True,crossovers=[100]*15),
        lambda:fir16(tone,sr,authorized=True,crossovers=np.geomspace(.1,100,15)),
        lambda:spectral_region_mask(tone,sr,[{'t0':0,'t1':1,'f0':7000,'f1':9000,'gain':.5}],authorized=True),
        lambda:spectral_region_mask(tone,sr,[{'t0':0,'t1':1,'f0':1,'f1':500,'gain':2}],authorized=True),
        lambda:transient_tonal(tone,sr),lambda:pan_partition(tone,sr,authorized=True),
        lambda:dry_tail_known_ir(tone,sr,np.ones(2),authorized=True),
        lambda:partial_tracks_summary(tone,sr,max_hz=9000),lambda:dbscan_timbre(np.full((8,2),np.nan))]
    got=0
    for fn in fs:
        try:fn()
        except ValueError:got+=1
    assert got==len(fs)
    return {'rejected':got}
for name,fn in [('stereo relative phase/lag/coherence',stereo_test),('cepstrum corroborated echo',echo_test),('16 complementary FIR',bank_test),
                ('transient tonal extension',transient_test),('explicit spectral mask',mask_test),('adaptive mask reuse adapter',adaptive_test),
                ('partial summary',partial_test),('timbre vector DBSCAN and KMeans',vector_test),('dry-tail known IR and overlap abstention',tail_test),('pan partition ILD',pan_test),('negative contracts',negatives)]:run(name,fn)
proof={'schema':'orfeu-r48-spectral-qa/1','scope':'diagnostic tones, noise, filters and known IR only; no generation of music/voice or real source reconstruction',
       'passed':sum(t['passed'] for t in tests),'total':len(tests),'tests':tests,
       'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'soundfile':soundfile.__version__,
       'code_sha256':sha(PROGRAM/'spectral_r48.py'),'dependency_sha256':sha(PROGRAM/'extraction_r47.py'),'qa_sha256':sha(__file__)}
(R/'PROOF-R48-SPECTRAL.json').write_text(json.dumps(proof,allow_nan=False,ensure_ascii=False,indent=2),encoding='utf8')
print('RESULT',proof['passed'],proof['total'],'proof:',R/'PROOF-R48-SPECTRAL.json',flush=True)
raise SystemExit(0 if proof['passed']==proof['total'] else 1)



