"""Deterministic fixture tests; no user media, no audio products."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
os.environ["MKL_NUM_THREADS"]="1"
import sys
import time
import hashlib
import json
import platform
from pathlib import Path
import psutil
import numpy as np
import scipy
import soundfile as sf
import tempfile
PROGRAM=Path(__file__).resolve().parents[1]/"programa"
sys.path.insert(0,str(PROGRAM))
import dsp_analytics_r47 as d
p=psutil.Process()
try:
    p.cpu_affinity([p.cpu_affinity()[0]])
    if hasattr(psutil,"BELOW_NORMAL_PRIORITY_CLASS"):
        p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
except (AttributeError,psutil.Error):
    pass
# bounded wait; no other process is suspended or terminated
for _ in range(75):
    if psutil.virtual_memory().available>=9*2**30 and psutil.cpu_percent(.4)<55:
        break
    time.sleep(2)
else:
    print("GUARD: Insufficient resources for bounded run")
    sys.exit(75)
root=Path(tempfile.mkdtemp(prefix="orfeu-r47-analytics-"))
sr=48000
results=[]
def test(name,fn):
    try:
        evidence=fn()
        results.append({"test":name,"status":"passed","evidence":evidence})
        print("PASS",name,flush=True)
    except Exception as e:
        results.append({"test":name,"status":"failed","error":repr(e)})
        print("FAIL",name,repr(e),flush=True)
def expect_abstain(name,fn):
    def run():
        try:
            fn()
        except d.Abstain as e:
            return {"abstain":str(e)}
        raise AssertionError("expected abstention")
    test(name,run)
rng=np.random.default_rng(4712)
t=np.arange(sr)/sr
s=.4*np.sin(2*np.pi*440*t)
hi=.3*np.sin(2*np.pi*12500*t)
noise=.12*rng.standard_normal(sr)
def spectrum():
    res=d.stft_waterfall(hi,sr)
    assert len(res["layers"])==3
    ev=[]
    for L in res["layers"]:
        peaks=L["frequencies_hz"][np.argmax(L["psd_fs2_per_hz"].mean(axis=0)[:,0])]
        closure=float(np.median(L["power_closure_estimate"][:,0]))
        assert abs(peaks-12500)<=L["bin_hz"]
        assert abs(closure-.045)<.00005
        ev.append({"nfft":L["nfft"],"peak_hz":float(peaks),"power_fs2":closure,"frames":len(L["times_s"])})
    return {"layers":ev,"native_nyquist_hz":sr/2,"r36_nyquist_hz":8000,"scope_note":"calibration spectral peak outside R36 downsampled band"}
test("native FFT detects 12.5 kHz and calibrated PSD power",spectrum)
def spectral_stride():
    res=d.stft_waterfall(s,sr,sizes=(8192,),max_cells=30000)
    L=res["layers"][0]
    assert L["sampling_stride"]>1 and L["times_s"][-1]==(len(s)-8192/2)/sr
    return {"stride":L["sampling_stride"],"frames":len(L["times_s"]),"original_frames":L["n_frames_before_sampling"]}
test("bounded PSD waterfall output",spectral_stride)
expect_abstain("STFT short frame rejection",lambda:d.stft_waterfall(np.ones(10),sr))
def dyn():
    a=d.temporal_dynamics(np.column_stack([s,-s]),sr)
    row=a["channels"][0]["total"]
    assert abs(row["crest_db"]-10*np.log10(2))<1e-6 and abs(row["rms_dbfs"]-20*np.log10(.4/np.sqrt(2)))<1e-6
    assert a["stereo_correlation"]<-.999999
    return {"crest_db":row["crest_db"],"rms_dbfs":row["rms_dbfs"],"stereo_correlation":a["stereo_correlation"]}
test("crest and stereo polarity",dyn)
def silence():
    a=d.temporal_dynamics(np.zeros(sr),sr)
    assert a["channels"][0]["total"]["crest_db"] is None
    return a["channels"][0]["total"]
test("silence no invented dBFS",silence)
x=s+.02*np.sin(2*np.pi*880*t)+.012*np.cos(2*np.pi*1320*t)
def thd():
    a=d.harmonics_calibrated(x,sr,input_kind="calibration_tone",expected_f0_hz=440)
    exp=100*np.sqrt(.05**2+.03**2)
    assert abs(a["f0_hz"]-440)<.01 and abs(a["thd_pct"]-exp)<.01 and abs(a["thdn_relative_fundamental_pct"]-exp)<.01
    return a|{"expected_thd_pct":float(exp)}
test("known calibration THD and THD+N",thd)
expect_abstain("THD ordinary material refused",lambda:d.harmonics_calibrated(x,sr,input_kind="speech",expected_f0_hz=440))
expect_abstain("THD noise refused",lambda:d.harmonics_calibrated(noise,sr,input_kind="calibration_tone",expected_f0_hz=440))
expect_abstain("THD out-of-band harmonics refused",lambda:d.harmonics_calibrated(x,sr,input_kind="calibration_tone",expected_f0_hz=3000,max_harmonics=10))
def null():
    a=d.compare_aligned(noise,noise,sr)
    assert a["raw_null_exact"] and a["raw_null_rms_dbfs"] is None and a["lag_samples_candidate_minus_reference"]==0
    return {"lag_samples":a["lag_samples_candidate_minus_reference"],"exact":a["raw_null_exact"],"raw_null_dbfs":a["raw_null_rms_dbfs"]}
test("sample-exact null",null)
def delayed():
    y=np.r_[np.zeros(37),-0.8*noise[:-37]]
    a=d.compare_aligned(noise,y,sr)
    assert a["lag_samples_candidate_minus_reference"]==37 and a["polarity"]=="inverted" and abs(a["diagnostic_gain_candidate_to_reference"]+1.25)<1e-8
    assert a["raw_null_relative_db"]>0 and a["gain_adjusted_null_relative_db"]<-250
    assert np.any(a["residual_waterfall"]["layers"][0]["psd_fs2_per_hz"]>0)
    return {k:v for k,v in a.items() if not isinstance(v,np.ndarray) and k!="residual_waterfall"}
test("A/B 37-sample delay, polarity, gain not hidden",delayed)
expect_abstain("A/B unrelated noise refusal",lambda:d.compare_aligned(noise,.12*rng.standard_normal(sr),sr))
expect_abstain("A/B periodic alignment ambiguity",lambda:d.compare_aligned(s,s,sr))
# Ideal broadband exponential decay energy ~ exp(-6 ln(10) t/RT60), artificial analytical fixture.
rt=.55
ti=np.arange(sr*2)/sr
ir=.55*np.exp(-3*np.log(10)*ti/rt)*np.where(np.arange(len(ti))%2==0,1,-1)
def room():
    a=d.room_ir(ir,sr,input_kind="diagnostic_impulse_response",direct_sample=0)
    assert abs(a["t20"]["seconds_extrapolated_60db"]-rt)<.0002
    assert abs(a["t30"]["seconds_extrapolated_60db"]-rt)<.0002
    assert abs(a["edt"]["seconds_extrapolated_60db"]-rt)<.0002
    expected_d50=100*(1-np.exp(-6*np.log(10)*.05/rt))
    assert abs(a["definition_d50_pct"]-expected_d50)<.001
    expected_c80=10*np.log10(np.expm1(6*np.log(10)*.08/rt))
    assert abs(a["clarity_c80_db"]-expected_c80)<.001
    return a|{"expected_rt60_s":rt,"expected_d50_pct":float(expected_d50)}
test("known IR decay EDT T20 T30 and definition",room)
expect_abstain("room ordinary music refused",lambda:d.room_ir(ir,sr,input_kind="music",direct_sample=0))
expect_abstain("room stationary noise refused",lambda:d.room_ir(noise,sr,input_kind="diagnostic_impulse_response",direct_sample=0))
expect_abstain("room clipped IR refused",lambda:d.room_ir(ir*2,sr,input_kind="diagnostic_impulse_response",direct_sample=0))
fixture=root/"diagnostic_tone_440.wav"
sf.write(fixture,s,sr,subtype="FLOAT")
h=d.sha256(fixture)
def file_entry():
    a=d.analyze_file(fixture,h,authorized=True)
    assert a["source_sha256"]==h and a["training_performed"] is False and d.sha256(fixture)==h
    return {"fixture_sha":h,"native_sr":a["stft"]["analysis_sr"],"duration":a["duration_s"],"file_preserved":True}
test("hash-gated file entrypoint, original unchanged",file_entry)
expect_abstain("unapproved local input refused",lambda:d.load_pcm(fixture,h,authorized=False))
expect_abstain("hash mismatch refused",lambda:d.load_pcm(fixture,"0"*64,authorized=True))
def segment_rec():
    a=d.segment_receipt(fixture,h,parent_sha256="a"*64,segment_index=1,start_sample=0,authorized=True)
    payload=dict(a); hh=payload.pop("receipt_sha256")
    assert hh==hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    assert a["promotion_allowed"] is False and len(a["layers"])==3
    assert all(b["median_power_fs2"] is None for L in a["layers"] for b in L["bands_median_power"] if b["bin_count"]==0)
    return {"receipt_sha256":hh,"matrix_shapes":[L["matrix_shape"] for L in a["layers"]]}
test("segment receipt canonical digest and linkage",segment_rec)
expect_abstain("segment invalid lineage refused",lambda:d.segment_receipt(fixture,h,parent_sha256="xyz",segment_index=1,start_sample=0,authorized=True))
expect_abstain("file compare undeclared source refused",lambda:d.compare_files(fixture,h,fixture,h,authorized=True))
def baseline_r36():
    import importlib.util
    path=PROGRAM/"spectrum_layers_r36.py"
    spec=importlib.util.spec_from_file_location("baseline_r36",path)
    legacy=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    fixture_hi=root/"diagnostic_12500hz.wav"
    sf.write(fixture_hi,hi,sr,subtype="FLOAT")
    hash_hi=d.sha256(fixture_hi)
    a=legacy.analyze(fixture_hi,hash_hi)
    b=d.stft_waterfall(hi,sr,sizes=(8192,))
    layer=b["layers"][0]
    peak=float(layer["frequencies_hz"][np.argmax(layer["psd_fs2_per_hz"].mean(axis=0)[:,0])])
    assert a["analysis_sample_rate"]==16000 and peak>8000
    return {"r36_module_sha256":d.sha256(path),"r36_sample_rate":a["analysis_sample_rate"],
            "r36_active_frames":a["summary"]["active_frames"],"new_peak_hz":peak,"fixture_sha256":hash_hi}
test("actual R36 versus R47 high-band calibration",baseline_r36)
proof={"scope":"isolated synthetic diagnostics only, no live changes, no trained weights",
       "runtime":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,"soundfile":sf.__version__},
       "module_sha256":d.sha256(d.__file__),"test_sha256":d.sha256(Path(__file__)),
       "fixture_sha256":h,"passed":sum(t["status"]=="passed" for t in results),
       "failed":sum(t["status"]=="failed" for t in results),"results":results}
(root/"PROOF-R47-ANALYTICS.json").write_text(json.dumps(proof,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
print(proof["passed"],"/",len(results),"passed; proof:",root/"PROOF-R47-ANALYTICS.json")
sys.exit(bool(proof["failed"]))

