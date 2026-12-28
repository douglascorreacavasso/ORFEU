"""R48 QA: synthetic diagnostic signals only (tones, AM, noise, impulse), no song."""
from pathlib import Path
import os,sys,json,hashlib,math,time
os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import psutil
proc=psutil.Process()
try:proc.cpu_affinity(proc.cpu_affinity()[:1]);proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
except (psutil.Error,AttributeError):pass
import numpy as np
from scipy import fft
import soundfile as sf
import tempfile
PROGRAM=Path(__file__).resolve().parents[1]/"programa"
sys.path.insert(0,str(PROGRAM))
import analytics_r48 as a
Q=Path(tempfile.mkdtemp(prefix="orfeu-r48-analytics-"));I=Q/"authorized-diagnostic";I.mkdir();O=Q/"explicit-edit-outputs";O.mkdir()
checks={};metrics={}
def ck(k,v):checks[k]=bool(v);assert v,k
def abstain(k,fn):
 try:fn()
 except a.Abstain as ex:checks[k]=True;metrics[k]=str(ex)
 else:raise AssertionError(k+" expected abstention")
def write(name,x,sr):
 p=I/name;sf.write(p,x,sr,subtype="FLOAT");return p,a.sha256(p)
def peak(x,sr):
 f=fft.rfftfreq(len(x),1/sr);p=np.abs(fft.rfft(x*np.hanning(len(x)),workers=1));return float(f[np.argmax(p)])
def wav(p):
 return sf.read(p,dtype="float64",always_2d=True)
gate=a.guard();a.verify_r47()
sr=8000;t=np.arange(sr)/sr;x=.25*np.sin(2*np.pi*300*t)
for wave in ("morlet","mexican_hat","paul"):
 r=a.wavelet_cwt(x,sr,low_hz=180,high_hz=450,voices=48,wavelet=wave,max_cells=200000)
 p=r["coefficient_power_scale_normalized"][:,:,0];valid=r["valid_interior"]
 score=np.sum(p,axis=1)/np.sum(valid,axis=1);hz=float(r["frequencies_hz"][np.argmax(score)])
 metrics["wavelet_"+wave]={"peak_hz":hz,"n_scales":len(score),"stride":r["stride_samples"],"edge_mask_cells":int((~valid).sum())}
 ck("wavelet_"+wave+"_tone_peak",abs(hz-300)<35)
 ck("wavelet_"+wave+"_edge_mask",np.all(p[~valid]==0) and not valid[:,0].any() and valid.any())
 ck("wavelet_"+wave+"_ideal_coi_conservative_mask",np.all(~(valid & r["inside_ideal_coi"])) and np.all(np.array(r["edge_guard_s"])>=np.array(r["ideal_mother_coi_e_folding_s"])))
abstain("cwt_duration_guard",lambda:a.wavelet_cwt(x[:120],sr,low_hz=20,high_hz=40,voices=48))
abstain("cwt_nyquist_guard",lambda:a.wavelet_cwt(x,sr,low_hz=3000,high_hz=3500,voices=12))
abstain("cwt_scale_work_guard",lambda:a.wavelet_cwt(x,sr,low_hz=5,high_hz=4000,voices=48))
sr=48000;t=np.arange(sr)/sr;m=a.micro_diagnostics(.1+.2*np.sin(2*np.pi*100*t),sr)
p=m["channels"][0];metrics["micro"]=p
ck("dc_exact",abs(p["dc_mean_fs"]-.1)<1e-10)
ck("zero_crossing_tone",abs(p["dc_removed_crossings_per_s"]-200)<=2 and abs(p["median_crossing_interval_samples_dc_removed"]-240)<=1)
t=np.arange(3*sr)/sr;x=sum(.08*np.sin(2*np.pi*f*t) for f in (10,33,50,90))
r=a.subgrave_zoom(x,sr);metrics["subgrave"]={"fs":r["analysis_sample_rate_hz"],"bin_hz":r["bin_hz"],"hann_enbw_hz":r["hann_enbw_hz"],"bands":r["bands"]}
ck("subgrave_four_native_derived_bands",len(r["bands"])==4 and all(abs(b["peak_bin_hz"][0]-hz)<=r["bin_hz"] for b,hz in zip(r["bands"],(10,33,50,90))))
ck("subgrave_antialias_decimation",r["native_sample_rate_hz"]==48000 and r["analysis_sample_rate_hz"]<2000 and r["bin_hz"]<=1.25)
abstain("subgrave_short_abstains",lambda:a.subgrave_zoom(x[:4000],sr))
sr_u=384000;t=np.arange(round(.35*sr_u))/sr_u;u=.12*np.sin(2*np.pi*35000*t)+.18*np.sin(2*np.pi*150000*t)
r=a.ultrasound_native(u,sr_u,low_hz=120000,high_hz=180000);metrics["ultrasound"]={k:r[k] for k in ("native_sample_rate_hz","native_nyquist_hz","peak_bin_hz","band_power_fs2","band_power_fraction","bin_hz")}
ck("ultrasound_native_384k_detects_150k",r["native_sample_rate_hz"]==384000 and abs(r["peak_bin_hz"][0]-150000)<=r["bin_hz"])
abstain("ultrasound_48k_abstains_40k_band",lambda:a.ultrasound_native(x,sr,low_hz=20000,high_hz=40000))
abstain("ultrasound_nyquist_abstention",lambda:a.ultrasound_native(u,sr_u,low_hz=120000,high_hz=192000))
p_u,h_u=write("native_384k_diagnostic.wav",u,sr_u)
n_u,s_u=a.load_authorized(p_u,h_u,I,authorized=True,native=True);ck("native_loader_384k_no_upsample",s_u==384000 and len(n_u)==len(u))
t=np.arange(10*sr)/sr;am=.3*(1+.4*np.sin(2*np.pi*7*t))*np.sin(2*np.pi*1000*t)
r=a.modulation_envelope(am,sr,carrier_band=(700,1300),min_hz=.5,max_hz=20);metrics["modulation"]={k:r[k] for k in ("peak_modulation_hz","relative_envelope_band_rms","window_s","independent_bin_hz")}
ck("modulation_AM_7Hz",abs(r["peak_modulation_hz"][0]-7)<.15)
ck("modulation_depth",abs(r["relative_envelope_band_rms"][0]-.4/np.sqrt(2))<.035)
abstain("modulation_4s_cannot_claim_0_05Hz",lambda:a.modulation_envelope(am[:round(4.096*sr)],sr,carrier_band=(700,1300),min_hz=.05,max_hz=20))
rng=np.random.default_rng(480);x=.1*rng.standard_normal(sr);y=np.r_[np.zeros(13),x[:-13]]*.5
r=a.gcc_phat_delay(x,y,sr,same_source=True);metrics["delay"]=r
ck("gcc_phat_13_samples",r["gcc_phat_lag_samples_candidate_minus_reference"]==13)
abstain("delay_requires_same_source",lambda:a.gcc_phat_delay(x,y,sr,same_source=False))
abstain("delay_periodic_ambiguous",lambda:a.gcc_phat_delay(.2*np.sin(2*np.pi*300*np.arange(sr)/sr),.2*np.sin(2*np.pi*300*np.arange(sr)/sr),sr,same_source=True))
r=a.coherence_transfer(x,.5*x+.001*rng.standard_normal(sr),sr,matched_reference=True,calibrated_reference=False,aligned=True)
metrics["coherence"]={k:r[k] for k in ("median_valid_coherence","median_valid_gain_db","welch_averages","calibration_declared")}
ck("coherence_transfer_known_gain",r["median_valid_coherence"]>.99 and abs(r["median_valid_gain_db"]+6.0206)<.05)
abstain("coherence_requires_matched",lambda:a.coherence_transfer(x,y,sr,matched_reference=False,aligned=True))
abstain("coherence_requires_sync",lambda:a.coherence_transfer(x,y,sr,matched_reference=True,aligned=False))
t=np.arange(sr)/sr;cl=np.clip(1.5*np.sin(2*np.pi*440*t),-1,1)
r=a.alias_clipping(cl,sr);metrics["clipping"]=r
ck("clipping_plateaus_observed",r["channels"][0]["consecutive_plateau_pairs"]>0 and r["channels"][0]["sample_fullscale_fraction"]>.1)
r=a.alias_clipping(.2*np.sin(2*np.pi*23500*t),sr);metrics["near_nyquist"]=r
ck("near_nyquist_indicator_not_alias_claim",r["channels"][0]["near_nyquist_psd_fraction"]>.95 and not r["alias_source_identified"] and not r["true_peak_standard_meter"])
w=a.stft_waterfall(.2*np.sin(2*np.pi*440*t),sr,sizes=(1024,),max_cells=100000);v=a.spectrum_view(w)
ck("3d_radar_reuses_exact_psd",np.array_equal(v["psd_z_fs2_per_hz"],w["layers"][-1]["psd_fs2_per_hz"]) and v["grid_from_r47"] is True and abs(v["radar_theta_rad"][-1]-2*np.pi)<1e-12)
p1,h1=write("tone_440_diagnostic.wav",.2*np.sin(2*np.pi*440*t),sr)
p2,h2=write("tone_880_diagnostic.wav",.2*np.sin(2*np.pi*880*t),sr)
fout=O/"diagnostic_freeze.wav"
abstain("freeze_explicit_required",lambda:a.freeze_edit(p1,h1,I,fout,O,authorized=True,confirmed_edit=False,start_sample=1000,hold_s=.5))
rec=a.freeze_edit(p1,h1,I,fout,O,authorized=True,confirmed_edit=True,start_sample=1000,hold_s=.5,nfft=1024)
fy,fr=wav(fout);metrics["freeze"]={"peak_hz":peak(fy[:,0],fr),"frames":len(fy),"receipt_sha256":rec["receipt_sha256"]}
ck("freeze_edit_derived_known_tone",len(fy)==sr//2 and abs(peak(fy[:,0],fr)-440)<=5 and rec["explicit_edit"] and rec["source_preserved"] and not rec["training_performed"])
abstain("freeze_no_overwrite",lambda:a.freeze_edit(p1,h1,I,fout,O,authorized=True,confirmed_edit=True,start_sample=1000,hold_s=.5))
for alpha in (0.,.5,1.):
 out=O/f"diagnostic_morph_{alpha}.wav";rec=a.morph_edit(p1,h1,p2,h2,I,out,O,authorized=True,confirmed_edit=True,alpha=alpha)
 y,r_sr=wav(out);metrics[f"morph_{alpha}"]={"peak_fs":float(np.max(np.abs(y))),"frames":len(y),"receipt_sha256":rec["receipt_sha256"]}
 if alpha in (0,1):
  ref,_=wav(p1 if alpha==0 else p2)
  ck(f"morph_endpoint_{alpha}",np.max(np.abs(y-ref))<2e-7)
 else:
  z=np.abs(fft.rfft(y[:,0]*np.hanning(len(y)),workers=1));f=fft.rfftfreq(len(y),1/r_sr)
  ck("morph_two_measured_bands",z[np.argmin(abs(f-440))]>100 and z[np.argmin(abs(f-880))]>100 and rec["source_preserved"])
ck("editing_originals_sha_unchanged",a.sha256(p1)==h1 and a.sha256(p2)==h2 and a.sha256(p_u)==h_u)
recipe={"schema":"orfeu.r48.recipe/1","nodes":[{"id":"sourceA","op":"source","inputs":[],"params":{"role":"input"}},{"id":"waveGrid","op":"r47_stft","inputs":["sourceA"],"params":{"sizes":[1024],"max_cells":100000},"declared_latency_samples":12},{"id":"micro","op":"micro","inputs":["sourceA"],"params":{},"declared_latency_samples":5},{"id":"view","op":"spectrum_view","inputs":["waveGrid"],"params":{},"declared_latency_samples":3},{"id":"bundle","op":"bundle_metrics","inputs":["view","micro"],"params":{},"declared_latency_samples":0}]}
plan=a.plan_recipe(recipe);metrics["recipe_plan"]=plan
ck("dag_kahn_order",plan["order"].index("sourceA")<plan["order"].index("waveGrid")<plan["order"].index("view")<plan["order"].index("bundle"))
ck("dag_pdc_arithmetic",plan["accumulated_declared_latency_samples"]["bundle"]==15 and plan["declared_pdc_samples"]["bundle"]=={"view":0,"micro":10})
cyc={"schema":"orfeu.r48.recipe/1","nodes":[{"id":"a","op":"micro","inputs":["b"],"params":{}},{"id":"b","op":"micro","inputs":["a"],"params":{}}]}
abstain("dag_cycle_rejected",lambda:a.plan_recipe(cyc))
bad={"schema":"orfeu.r48.recipe/1","nodes":[{"id":"a","op":"micro","inputs":["missing"],"params":{}}]}
abstain("dag_missing_dependency_rejected",lambda:a.plan_recipe(bad))
outputs,receipts=a.execute_analysis_recipe(recipe,{"input":{"path":p1,"sha256":h1,"root":I}},authorized=True)
ck("dag_receipts_provenance",receipts["node_receipts"]["view"]["dependency_receipt_sha256"]==[receipts["node_receipts"]["waveGrid"]["receipt_sha256"]] and "sourceA" not in outputs and not receipts["training_performed"] and not receipts["promotion_allowed"])
metrics["recipe_receipt_sha256"]=receipts["receipt_sha256"]
bad_edit={"schema":"orfeu.r48.recipe/1","nodes":[{"id":"s","op":"source","inputs":[],"params":{"role":"input"}},{"id":"e","op":"freeze_edit","inputs":["s"],"params":{}}]}
abstain("dag_does_not_auto_execute_edit",lambda:a.execute_analysis_recipe(bad_edit,{},authorized=True))
abstain("file_missing_authorization",lambda:a.load_authorized(p1,h1,I,authorized=False))
abstain("file_hash_mismatch",lambda:a.load_authorized(p1,"0"*64,I,authorized=True))
# File-wrapper gates and extra explicit edit. Synthetic fixture only.
phase_out=O/"diagnostic_phase_rotation.wav"
phase_rec=a.phase_rotation_edit(p1,h1,I,phase_out,O,authorized=True,confirmed_edit=True,angle_deg=90)
phase_x,_=wav(phase_out);orig,_=wav(p1)
corr=float(np.corrcoef(orig[:,0],phase_x[:,0])[0,1])
metrics["phase_rotation"]={"correlation_against_original":corr,"rms":float(np.sqrt(np.mean(phase_x**2))),"no_fixed_delay":phase_rec["time_shift"] is False}
ck("phase_rotation_90_degrees",abs(corr)<.001 and abs(a._rms(phase_x)-a._rms(orig))<1e-5 and phase_rec["source_preserved"])
p_noise,h_noise=write("diagnostic_broadband.wav",x,sr)
p_delay,h_delay=write("diagnostic_broadband_delayed.wav",np.r_[np.zeros(13),x[:-13]]*.5,sr)
pair,pair_rec=a.compare_authorized_files(p_noise,h_noise,p_delay,h_delay,I,"gcc_phat",authorized=True,matched_reference=True)
ck("pair_wrapper_verified_receipt",pair["gcc_phat_lag_samples_candidate_minus_reference"]==13 and pair_rec["source_sha256"]==[h_noise,h_delay] and pair_rec["result_sha256"]==a.digest(pair))
p_sub,h_sub=write("diagnostic_subgrave.wav",sum(.08*np.sin(2*np.pi*f*np.arange(3*sr)/sr) for f in (10,33,50,90)),sr)
p_am,h_am=write("diagnostic_am.wav",am,sr)
file_cases=[("cwt",p1,h1,{"low_hz":300,"high_hz":600,"voices":24}),("micro",p1,h1,{}),("subgrave",p_sub,h_sub,{}),("ultrasound",p_u,h_u,{"low_hz":120000,"high_hz":180000}),("modulation",p_am,h_am,{"carrier_band":(700,1300),"min_hz":.5,"max_hz":20}),("alias_clipping",p1,h1,{}),("r47_stft",p1,h1,{"sizes":[1024],"max_cells":100000})]
for op,path,hh,params in file_cases:
 data,rr=a.analyze_file(path,hh,I,op,authorized=True,params=params)
 ck("file_wrapper_"+op,rr["source_sha256"]==hh and rr["result_sha256"]==a.digest(data) and rr["source_preserved"] and not rr["training_performed"] and not rr["promotion_allowed"])
 metrics["file_wrapper_receipt_"+op]=rr["receipt_sha256"]
ck("all_diagnostic_sources_preserved", all(a.sha256(path)==hh for _,path,hh,_ in file_cases) and a.sha256(p_noise)==h_noise and a.sha256(p_delay)==h_delay)
proof={"schema":"orfeu.r48.qa/1","candidate_only":True,"checks":checks,"passed":all(checks.values()),"metrics":metrics,"synthetic_diagnostics_only":True,"no_user_recording_or_music":True,"no_training":True,"no_promotion":True,"originals_preserved":True,"resource_gate":gate,"cpu_affinity":proc.cpu_affinity(),"numpy":np.__version__,"r47_sha256":a.R47_SOURCE_SHA}
(Q/"PROOF-R48-ANALYTICS.json").write_text(json.dumps(proof,ensure_ascii=False,indent=2))
print(json.dumps({"checks":len(checks),"passed":proof["passed"],"metrics":metrics,"proof":str(Q/"PROOF-R48-ANALYTICS.json")},ensure_ascii=True))

