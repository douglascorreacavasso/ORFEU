"""R47 reproducible diagnostic fixture QA; never generates music or speech."""
import os
for env in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[env]='1'
import psutil,hashlib,json,time,sys,importlib.util,platform,math
from pathlib import Path
import numpy as np,scipy,soundfile as sf
from scipy import signal as sig
import tempfile
PROGRAM=Path(__file__).resolve().parents[1]/"programa"
sys.path.insert(0,str(PROGRAM))
from extraction_r47 import *
ROOT=Path(tempfile.mkdtemp(prefix='orfeu-r47-extraction-'))
OLD=PROGRAM
def load_old(p):
    spec=importlib.util.spec_from_file_location('old_'+p.stem,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def safe_guard():
    guard()
    try:
        proc=psutil.Process();allowed=proc.cpu_affinity()
        if allowed:proc.cpu_affinity([allowed[0]])
        proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    except Exception:pass
safe_guard()
sr=16000;t=np.arange(2*sr)/sr
# One steady non-musical calibration frequency, pulses and noise.
tone=.18*np.sin(2*np.pi*337*t);rng=np.random.default_rng(4701);pulse=np.zeros(len(t))
for onset in (.45,1.15,1.7):
    a=int(sr*onset);n=320;pulse[a:a+n]=.28*rng.standard_normal(n)*np.hanning(n)
clean=np.column_stack((tone,tone*.8))
mix=clean+np.column_stack((pulse,pulse*.8))
noise=.045*rng.standard_normal(len(t))
tests=[]
def test(name,f):
    try:
        metrics=f();tests.append({'name':name,'passed':True,'metrics':metrics});print('PASS',name,metrics,flush=True)
    except Exception as e:
        tests.append({'name':name,'passed':False,'failure':repr(e)});print('FAIL',name,repr(e),flush=True)
def sep():
    s,m=hpss(mix,sr,authorized=True)
    a=stem_audit(mix,s,sr)
    ideal=stem_audit(mix,{'tone':clean,'pulse':mix-clean},sr,{'tone':clean,'pulse':mix-clean})
    # compare component RMS against distinct known constituents; not a perfect HPSS score.
    h=s['harmonic_estimate'];p=s['percussive_estimate']
    sig_ref=np.linalg.norm(clean)
    h_error=float(np.linalg.norm(h-clean)/sig_ref)
    mixture_error=float(np.linalg.norm(mix-clean)/sig_ref)
    # Improvement with stationary source and transient, not arbitrary instrument separation.
    assert a['residual_rms']<1e-12 and h_error<mixture_error*1.3 and rms(p)>1e-3
    assert ideal['si_sdr_db_reference_only']['tone']>100
    return {'mixture_consistency_rms':a['residual_rms'],'harmonic_error_ratio':h_error,'original_mix_error_ratio':mixture_error,
            'percussive_rms':rms(p),'ideal_reference_si_sdr':ideal['si_sdr_db_reference_only'],'no_instrument_identity':not a['source_identity_confirmed']}
def sep_negative():
    try:stem_audit(mix,{'harmonic':clean,'transient':mix[:-1]},sr)
    except ValueError:pass
    else:raise AssertionError("accepted misalignment")
    a=stem_audit(mix,{'a':clean,'b':clean},sr)
    assert a['cross_correlation_proxy']['a|b']>.99 and a['residual_rms']>.05 and a['si_sdr_db_reference_only'] is None
    return {'misalignment_rejected':True,'leakage_proxy':a['cross_correlation_proxy'],'residual_rms':a['residual_rms']}
def descriptors_test():
    a=features(np.column_stack((tone,-tone)),sr)
    d=a['channel_results']
    assert len(d)==2 and len(d[0]['mfcc_mean'])==13 and d[0]['active_frames']>0 and abs(d[0]['centroid_hz']['mean']-337)<10
    assert np.allclose(d[0]['mfcc_mean'],d[1]['mfcc_mean']) and d[0]['flatness']['mean']<.1
    nul=features(np.zeros(sr),sr)['channel_results'][0]
    white=features(noise,sr)['channel_results'][0]
    assert nul['status']=='abstain_silence' and nul['mfcc_mean'] is None
    assert white['flatness']['mean']>d[0]['flatness']['mean']+.15
    return {'centroid_hz':d[0]['centroid_hz']['mean'],'tone_flatness':d[0]['flatness']['mean'],'noise_flatness':white['flatness']['mean'],
            'mfcc_count':len(d[0]['mfcc_mean']),'antiphase_retained':True,'silence_status':nul['status']}
def voice_test():
    a=voice_profile(tone,sr,speech_only=True)
    b=voice_profile(noise,sr,speech_only=True)
    c=voice_profile(np.zeros(sr),sr,speech_only=True)
    assert abs(a['f0_median_hz']-337)<2
    assert b['status'].startswith('abstain') and b['f0_median_hz'] is None
    assert c['status'].startswith('abstain')
    assert not any(a[k] for k in ('identity_inferred','sex_inferred','emotion_inferred'))
    return {'tone_f0_hz':a['f0_median_hz'],'noise_status':b['status'],'silence_status':c['status'],'tone_hnr_proxy_db':a['harmonic_noise_proxy_db_median'],'formant_proxy_status':a['formant_status']}
def formant_consensus():
    # Known all-pole resonator, not speech, no word or speaker.
    exc=np.zeros(sr*2);exc[::100]=1;v=exc
    expected=[600,1600,2700]
    for f,bw in zip(expected,[90,120,160]):
        rad=np.exp(-np.pi*bw/sr)
        v=sig.lfilter([1],[1,-2*rad*np.cos(2*np.pi*f/sr),rad*rad],v)
    v=.3*v/max(abs(v))
    result=voice_profile(v,sr,speech_only=True)
    actual=result['formant_candidates_median_hz']
    assert abs(result['f0_median_hz']-160)<1 and result['formant_consensus_frames']>80 and len(actual)==3
    err=[abs(a-b) for a,b in zip(actual,expected)]
    assert max(err)<90
    return {'resonant_poles_expected_hz':expected,'estimated_hz':actual,'absolute_error_hz':err,'f0_hz':result['f0_median_hz'],'scope':'known diagnostic resonator, not proof on human voice'}
def denoise_test():
    # first 0.5s contains known stationary noise only.
    target=tone.copy();target[:sr//2]=0
    x=target+noise
    y,r,info=denoise(x,sr,.06,.46,authorized=True)
    y=y[:,0];r=r[:,0]
    s=slice(sr*3//4,None)
    before=rms(x[s]-target[s]);after=rms(y[s]-target[s])
    assert after<before*.85 and rms(y+r-x)<1e-12
    assert abs(rms(y[s])/rms(target[s])-1)<.2
    return {'error_db_improvement':db(before/after),'noise_profile_rms_before':info['noise_rms_before'],'noise_profile_rms_after':info['noise_rms_after'],'mix_residual':rms(y+r-x)}
def hum_test():
    h=.09*np.sin(2*np.pi*60*t)+.04*np.sin(2*np.pi*120*t)
    x=tone+h;y,r,_=dehum(x,sr,authorized=True,hz=60)
    y=y[:,0];r=r[:,0]
    s=slice(sr//2,-sr//2)
    before=rms(x[s]-tone[s]);after=rms(y[s]-tone[s])
    assert after<before*.15 and rms(y+r-x)<1e-12
    return {'error_db_improvement':db(before/after),'mix_residual':rms(y+r-x)}
def click_test():
    x=tone.copy();indices=np.array([1123,12019,18321]);x[indices]+=.75
    y,r,info=declick(x,sr,authorized=True)
    y=y[:,0];r=r[:,0]
    assert info['repaired_isolated_samples']==[3] and rms(y-tone)<rms(x-tone)/30
    assert rms(y+r-x)<1e-12
    return {**info,'error_db_improvement':db(rms(x-tone)/rms(y-tone))}
def ir_test():
    # Known IR: two diagnostic echoes over a finite, tapered calibration sine burst.
    dry=np.zeros(sr*2);a=sr//4;b=sr;dry[a:b]=tone[a:b]*np.hanning(b-a)
    ir=np.zeros(1601);ir[0]=1;ir[560]=.45;ir[1120]=.15
    wet=sig.fftconvolve(dry,ir)[:len(dry)]
    y,res,info=dereverb_measured_ir(wet,sr,ir,authorized=True)
    y=y[:,0];res=res[:,0]
    before=rms(wet-dry);after=rms(y-dry)
    assert after<before*.15 and rms(y+res-wet)<1e-12
    try:dereverb_measured_ir(wet,sr,np.r_[0,ir],authorized=True)
    except ValueError:pass
    else:raise AssertionError('misaligned measured IR accepted')
    return {'error_db_improvement':db(before/after),'reconvolved_error_rms':info['reconvolved_error_rms'],'misaligned_IR_rejected':True,'scope':'known fixture IR only'}

def files_test():
    d=ROOT/'qa';d.mkdir(exist_ok=True);p=d/'diagnostic_337hz.wav'
    if not p.exists():sf.write(p,np.column_stack((tone,-tone)),sr,subtype='FLOAT')
    h=sha(p)
    rec=receipt_file(d,p,h,authorized=True)
    assert rec['source_sha256']==h and rec['receipt_sha256']==hashlib.sha256(canon({k:v for k,v in rec.items() if k!='receipt_sha256'})).hexdigest()
    results=batch(d,[{'path':str(p),'sha256':h},{'path':str(p),'sha256':'a'*64}],authorized=True)
    assert [a['status'] for a in results]==['measured','abstention']
    assert rec['receipt_sha256']==results[0]['receipt']['receipt_sha256'] and sha(p)==h
    silence=d/'diagnostic_zero.wav'
    if not silence.exists():sf.write(silence,np.zeros(sr),sr,subtype='FLOAT')
    silent=batch(d,[{'path':str(silence),'sha256':sha(silence)}],authorized=True)
    assert silent[0]['status']=='abstention' and silent[0]['receipt']['result']['channel_results'][0]['status']=='abstain_silence'
    # Actual existing aggregate R32 on stereo antiphase demonstrates channel averaging limitation.
    old=load_old(OLD/'audio_bank_descriptors_r32.py');previous=old.descriptors(p)
    assert previous['rms_dbfs']<-100 and rec['result']['channel_results'][0]['rms']['mean']>.1
    (d/'receipt.json').write_bytes(canon(rec))
    return {'receipt_sha256':rec['receipt_sha256'],'source_sha256':h,'old_downmix_rms_dbfs':previous['rms_dbfs'],
            'r47_channel_rms':rec['result']['channel_results'][0]['rms']['mean'],'batch_status':[a['status'] for a in results]}
def verified_segment_files():
    d=ROOT/'qa';d.mkdir(exist_ok=True);p=d/'mixed_diagnostic.wav'
    files={'tone':d/'stationary_diagnostic.wav','pulse':d/'transient_diagnostic.wav'}
    for dest,a in ((p,mix),(files['tone'],clean),(files['pulse'],mix-clean)):
        if not dest.exists():sf.write(dest,a,sr,subtype='FLOAT')
    items={k:{'path':str(v),'sha256':sha(v)} for k,v in files.items()}
    rec=audit_segment_files(d,p,sha(p),d,items,authorized=True)
    assert rec['measurements']['residual_rms']<1e-7
    assert rec['aggregate_descriptors']['tone']['channel_results'][0]['centroid_hz']['mean']>330
    out=d/'receipt_sidecars';out.mkdir(exist_ok=True)
    a=commit_receipt(out,rec);b=commit_receipt(out,rec)
    assert b['reused'] and a['receipt_sha256']==b['receipt_sha256']
    try:commit_receipt(out,{**rec,'frames':1})
    except ValueError:pass
    else:raise AssertionError('tampered receipt accepted')
    return {'receipt_sha256':rec['receipt_sha256'],'stem_count':len(items),'residual_rms':rec['measurements']['residual_rms'],
            'immutable_reuse':True,'tampered_receipt_rejected':True,'scope':'verified synthetic fixtures, no R46 live touch'}

def negatives():
    trials=[lambda:hpss(tone,sr),lambda:denoise(tone,sr,0,.3),lambda:dehum(tone,sr),lambda:declick(tone,sr),
            lambda:voice_profile(tone,sr),lambda:features(np.full(sr,np.nan),sr),lambda:features(np.zeros(sr),190000),
            lambda:denoise(tone,sr,-1,1,authorized=True),lambda:dehum(tone,sr,hz=18,authorized=True),
            lambda:local(ROOT/'qa',__file__,'a'*64,True)]
    n=0
    for fn in trials:
        try:fn()
        except (ValueError,OSError):n+=1
    assert n==len(trials)
    return {'refused':n}
def midi_baseline():
    # Exercise existing MIDI detector on ONE atypical calibration frequency; no melody or music.
    m=load_old(OLD/'midi_orfeu.py')
    q=m.notas_polifonicas(tone,sr)
    # calibration pitch approximately 64 (337Hz). Assert only diagnostic detection.
    expected=round(69+12*math.log2(337/440))
    assert any(a[2]==expected for a in q)
    return {'existing_detector_single_diagnostic_tone':True,'expected_midi_index':expected,'event_count':len(q),'rendered_or_exported':False}
for name,fn in [('HPSS partition+ground truth',sep),('misalignment and leakage',sep_negative),('batch descriptors polarity',descriptors_test),('voice periodicity and abstention',voice_test),('LPC cross-order on known resonator',formant_consensus),('noise profile restoration',denoise_test),('mains hum restoration',hum_test),('sparse click restoration',click_test),('Known-IR regularised inverse',ir_test),('SHA receipts and R32 antiphase baseline',files_test),('Verified segment immutable sidecar',verified_segment_files),('negative contracts',negatives),('existing R46 MIDI diagnostic tone',midi_baseline)]:
    test(name,fn)
proof={'schema':'orfeu-r47-extraction-qa/1','scope':'synthetic stationary tone, noise, isolated pulses only; no music, voice or private material; no production edit',
       'passed':sum(t['passed'] for t in tests),'total':len(tests),'tests':tests,
       'source_sha256':sha(PROGRAM/'extraction_r47.py'),'qa_sha256':sha(__file__),'python':platform.python_version(),
       'numpy':np.__version__,'scipy':scipy.__version__,'soundfile':sf.__version__,
       'r46_source_pins':{n:sha(OLD/n) for n in ('audio_bank_descriptors_r32.py','diarizacao.py','midi_orfeu.py','spectrum_layers_r36.py','audio_prosody_r35.py','motor_limpa.py','separation_worker_src/hybrid_separation.py','mining_pipeline_r15.py')},
       'available_gib_end':psutil.virtual_memory().available/2**30,'no_weights_trained':True}
(ROOT/'PROOF-R47-EXTRACTION.json').write_text(json.dumps(proof,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
print('RESULT',proof['passed'],proof['total'],'proof:',ROOT/'PROOF-R47-EXTRACTION.json',flush=True)
raise SystemExit(0 if proof['passed']==proof['total'] else 1)




