"""ORFEU R47 candidate: bounded analysis of authorized local PCM; no audio generation.

All numeric arrays are analytic data, not extracted musical note sequences or reconstructed works.
"""
from pathlib import Path
import hashlib
import math
import numpy as np
from scipy import signal, fft, optimize
import soundfile as sf

VERSION = "R47-analytics.1"
MAX_SECONDS = 30
EPS = 1e-15


class Abstain(ValueError):
    """The input does not establish the assumptions needed to report the metric."""


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_pcm(path, expected_sha, *, authorized=False, max_seconds=MAX_SECONDS):
    if authorized is not True:
        raise Abstain("authorized local material required")
    p = Path(path)
    if not p.is_file() or p.is_symlink() or p.suffix.lower() not in (".wav", ".flac"):
        raise Abstain("local WAV/FLAC required")
    info = sf.info(p)
    if (not 8000 <= info.samplerate <= 96000 or not 1 <= info.channels <= 2
            or not 0 < info.duration <= min(max_seconds, MAX_SECONDS)):
        raise Abstain("sample rate/channel/duration contract")
    if sha256(p) != expected_sha:
        raise Abstain("source hash mismatch")
    x, sr = sf.read(p, dtype="float64", always_2d=True)
    if not np.isfinite(x).all() or np.max(np.abs(x)) > 2:
        raise Abstain("invalid PCM")
    if sha256(p) != expected_sha:
        raise Abstain("source changed during read")
    return x, sr


def _audio(x, sr):
    if type(sr) is not int or not 8000 <= sr <= 96000:
        raise Abstain("sample rate out of range")
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    if (x.ndim != 2 or not 1 <= x.shape[1] <= 2 or not 1 <= len(x) <= MAX_SECONDS * sr
            or not np.isfinite(x).all() or np.max(np.abs(x)) > 2):
        raise Abstain("invalid array/duration")
    return x


def _db(v):
    return float(20 * np.log10(v)) if v > 0 else None


def _rms(x):
    return float(np.sqrt(np.mean(x*x)))


def _frames(x, n, h):
    if len(x) < n:
        raise Abstain("shorter than analysis window")
    starts = np.arange(0, len(x) - n + 1, h)
    if starts[-1] != len(x) - n:
        starts = np.r_[starts, len(x)-n]
    return starts


def stft_waterfall(x, sr, *, sizes=(512, 2048, 8192), max_cells=2_000_000):
    """Native sample-rate PSD, no downmix, no time or frequency interpolation.
    Returns full FFT grids and a time-compressed waterfall if needed."""
    x = _audio(x, sr)
    if not sizes or len(sizes)>4 or any(n not in (256,512,1024,2048,4096,8192,16384) for n in sizes):
        raise Abstain("unsupported FFT sizes")
    layers = []
    usable = [n for n in sizes if len(x)>=n]
    if not usable:
        raise Abstain("no supported frame fits")
    for n in usable:
        hop = n//4
        starts = _frames(x, n, hop)
        budget = max_cells//(len(usable)*(n//2+1)*x.shape[1])
        if budget < 2:
            raise Abstain("spectrogram output budget too small")
        stride = max(1, int(np.ceil((len(starts)-1)/(budget-1))))
        sampled = starts[::stride]
        if sampled[-1] != starts[-1]:
            sampled = np.r_[sampled,starts[-1]]
        w = signal.windows.hann(n,sym=False)
        out = np.empty((len(sampled),n//2+1,x.shape[1]),dtype=np.float32)
        for i,j in enumerate(sampled):
            z = fft.rfft(x[j:j+n]*w[:,None],axis=0,workers=1)
            p = np.abs(z)**2/(sr*np.sum(w*w))
            p[1:-1]*=2
            out[i] = p
        f = fft.rfftfreq(n,1/sr)
        layers.append({"nfft":n,"window":"hann_periodic","bin_hz":sr/n,
                       "window_s":n/sr,"native_hop_s":hop/sr,
                       "sampling_stride":stride,"n_frames_before_sampling":len(starts),
                       "times_s":(sampled+n/2)/sr,"frequencies_hz":f,
                       "psd_fs2_per_hz":out,
                       "power_closure_estimate":np.sum(out,axis=1)*sr/n})
    return {"analysis_sr":sr,"channels":x.shape[1],"layers":layers,
            "scope":"sampled PSD time-frequency magnitude, not inverse transform; no independent frequency resolution from zero-padding"}


def temporal_dynamics(x, sr, *, frame_ms=50, hop_ms=25):
    x = _audio(x,sr)
    if type(frame_ms) is not int or type(hop_ms) is not int or not 10<=hop_ms<=frame_ms<=1000:
        raise Abstain("invalid time windows")
    n,h = round(sr*frame_ms/1000),round(sr*hop_ms/1000)
    starts = _frames(x,n,h)
    def stats(arr):
        rms,peak = _rms(arr),float(np.max(np.abs(arr)))
        return {"rms_dbfs":_db(rms),"sample_peak_dbfs":_db(peak),
                "crest_db":_db(peak/rms) if rms>0 else None,
                "sample_clip_fraction":float(np.mean(np.abs(arr)>=1))}
    results = []
    for c in range(x.shape[1]):
        rows=[stats(x[i:i+n,c])|{"start_s":float(i/sr),"end_s":float((i+n)/sr)} for i in starts]
        active = [r["rms_dbfs"] for r in rows if r["rms_dbfs"] is not None and r["rms_dbfs"]>-80]
        results.append({"channel":c,"total":stats(x[:,c]),"frames":rows,
                        "active_rms_p95_p05_db":float(np.percentile(active,95)-np.percentile(active,5)) if active else None})
    phase = None
    if x.shape[1]==2:
        l,r=x[:,0],x[:,1]
        l,r=l-np.mean(l),r-np.mean(r)
        denom=float(np.linalg.norm(l)*np.linalg.norm(r))
        phase=float(np.clip(np.dot(l,r)/denom,-1,1)) if denom>EPS else None
    return {"channels":results,"stereo_correlation":phase,
            "scope":"sample peak (not true peak), RMS dBFS (not LUFS), crest=peak/RMS. Existing FFmpeg loudnorm remains source of LUFS/true peak/LRA."}


def harmonics_calibrated(x,sr,*,input_kind,expected_f0_hz,max_harmonics=10):
    """Single stationary known calibration tone; no THD estimate for song/speech."""
    x=_audio(x,sr)
    if input_kind!="calibration_tone" or x.shape[1]!=1:
        raise Abstain("single-channel calibration tone explicitly required")
    if (not isinstance(expected_f0_hz,(int,float)) or not np.isfinite(expected_f0_hz)
            or not 40<=expected_f0_hz<=min(3000,sr/10) or type(max_harmonics) is not int or not 2<=max_harmonics<=24
            or max_harmonics*expected_f0_hz*1.03>=sr/2):
        raise Abstain("invalid fundamental or requested harmonics outside Nyquist")
    if not 0.3<=len(x)/sr<=3:
        raise Abstain("calibration duration 0.3 to 3 seconds")
    y=x[:,0]-np.mean(x[:,0])
    if _rms(y)<1e-4 or np.max(np.abs(x))>=0.999:
        raise Abstain("silence or possible clipping")
    # Objective: maximum sinusoid magnitude within a narrow sweep around known stimulus.
    t=np.arange(len(y))/sr
    w=signal.windows.hann(len(y),sym=False)
    z=np.abs(fft.rfft(y*w,workers=1))
    f=fft.rfftfreq(len(y),1/sr)
    inside=np.flatnonzero((f>=.97*expected_f0_hz)&(f<=1.03*expected_f0_hz))
    if len(inside)<2:
        raise Abstain("insufficient frequency resolution")
    k=int(inside[np.argmax(z[inside])])
    if k<=0 or k>=len(z)-1:
        raise Abstain("invalid peak position")
    lo=max(.97*expected_f0_hz,f[k]-sr/len(y))
    hi=min(1.03*expected_f0_hz,f[k]+sr/len(y))
    q=optimize.minimize_scalar(lambda hz:-abs(np.dot(w*y,np.exp(-2j*np.pi*hz*t))),
                               bounds=(lo,hi),method="bounded",options={"xatol":1e-7})
    f0=float(q.x)
    # Validate stationarity in three equal partitions using local least-squares sinusoid amplitudes.
    def design(tt,nh):
        return np.column_stack([fn(2*np.pi*h*f0*tt) for h in range(1,nh+1) for fn in (np.sin,np.cos)])
    amplitudes=[]
    for inds in np.array_split(np.arange(len(y)),3):
        coeff=np.linalg.lstsq(design(t[inds],1),y[inds],rcond=None)[0]
        amplitudes.append(float(np.linalg.norm(coeff)))
    if min(amplitudes)<.85*max(amplitudes):
        raise Abstain("nonstationary fundamental amplitude")
    A=design(t,max_harmonics)
    coeff=np.linalg.lstsq(A,y,rcond=None)[0]
    amps=np.sqrt(np.sum(coeff.reshape(-1,2)**2,axis=1))
    residual=y-A@coeff
    fund=float(amps[0])
    if fund<.0001 or fund/np.sqrt(2)<.8*_rms(y) or _rms(residual)>.12*fund/np.sqrt(2):
        raise Abstain("calibration tone dominance/model fit insufficient")
    thd=float(np.linalg.norm(amps[1:])/fund)
    thdn=float(_rms(y-A[:,:2]@coeff[:2])/(fund/np.sqrt(2)))
    return {"f0_hz":f0,"fundamental_peak_fs":fund,"harmonic_peak_fs":amps.tolist(),
            "thd_pct":thd*100,"thd_db":_db(thd),
            "thdn_relative_fundamental_pct":thdn*100,"thdn_relative_fundamental_db":_db(thdn),
            "fit_residual_rms_dbfs":_db(_rms(residual)),
            "calibration_band_hz":[0,sr/2],"harmonics_counted":max_harmonics,
            "scope":"known stationary calibration only; THD sums declared harmonics; THD+N full digital bandwidth relative to fundamental, not a certified instrument"}


def compare_aligned(x,y,sr,*,max_delay_ms=100,min_correlation=.85):
    """Same source A/B at same sample rate, bounded integer delay, raw and adjusted avoid hidden gain."""
    x,y=_audio(x,sr),_audio(y,sr)
    if x.shape[1]!=y.shape[1] or not 0<=max_delay_ms<=250 or not .75<=min_correlation<=1:
        raise Abstain("incompatible channels or invalid alignment contract")
    if min(len(x),len(y))<sr//4 or max(len(x),len(y))>1.15*min(len(x),len(y)):
        raise Abstain("lengths inappropriate for fixed-delay comparison")
    if _rms(x)<1e-5 or _rms(y)<1e-5:
        raise Abstain("silence cannot establish alignment")
    c=int(np.argmax(np.sum(x*x,axis=0)))
    a,b=x[:,c]-np.mean(x[:,c]),y[:,c]-np.mean(y[:,c])
    corr=signal.correlate(b,a,mode="full",method="fft")
    lags=signal.correlation_lags(len(b),len(a))
    legal=np.flatnonzero(np.abs(lags)<=round(sr*max_delay_ms/1000))
    i=int(legal[np.argmax(np.abs(corr[legal]))])
    delay=int(lags[i])
    # For periodic signals, alternate similarly strong peaks imply ambiguous alignment.
    exclusion=max(1,round(.001*sr))
    alt=legal[np.abs(lags[legal]-delay)>exclusion]
    if len(alt) and np.max(np.abs(corr[alt]))>=.995*abs(corr[i]):
        raise Abstain("ambiguous delay; use a broadband or synchronized fixture")
    sx,sy=max(0,-delay),max(0,delay)
    count=min(len(x)-sx,len(y)-sy)
    if count<.8*min(len(x),len(y)):
        raise Abstain("insufficient aligned overlap")
    aa,bb=x[sx:sx+count],y[sy:sy+count]
    ac,bc=aa-np.mean(aa,axis=0),bb-np.mean(bb,axis=0)
    norm=float(np.linalg.norm(ac)*np.linalg.norm(bc))
    correlation=float(np.clip(np.sum(ac*bc)/norm,-1,1)) if norm>EPS else 0.
    if abs(correlation)<min_correlation:
        raise Abstain("alignment confidence too low")
    raw=aa-bb
    gain=float(np.sum(aa*bb)/np.sum(bb*bb))
    adjusted=aa-gain*bb
    n=min(2048,2**int(np.floor(np.log2(count))))
    f,p=signal.welch(raw,fs=sr,nperseg=n,axis=0,detrend=False)
    return {"lag_samples_candidate_minus_reference":delay,"lag_ms":delay*1000/sr,
            "overlap_samples":count,"overlap_fraction":count/min(len(x),len(y)),
            "discarded_reference_samples":len(x)-count,"discarded_candidate_samples":len(y)-count,
            "polarity":"same" if correlation>=0 else "inverted","correlation":correlation,
            "raw_null_rms_dbfs":_db(_rms(raw)),
            "raw_null_relative_db":_db(_rms(raw)/_rms(aa)),
            "raw_null_exact":bool(np.array_equal(aa,bb)),
            "diagnostic_gain_candidate_to_reference":gain,
            "gain_adjusted_null_relative_db":_db(_rms(adjusted)/_rms(aa)),
            "residual_frequency_hz":f,"residual_psd_fs2_per_hz":p,
            "residual_waterfall":stft_waterfall(raw,sr,sizes=(1024,),max_cells=400_000),
            "scope":"same-rate comparison of declared same source, integer delay only; null residual includes all differences, no claim of codec or identity inference"}


def room_ir(x,sr,*,input_kind,direct_sample):
    """Broadband measured/deconvolved impulse response only, direct arrival supplied."""
    x=_audio(x,sr)
    if input_kind not in ("measured_impulse_response","diagnostic_impulse_response") or x.shape[1]!=1:
        raise Abstain("explicit mono impulse response required; not ordinary speech/music")
    if type(direct_sample) is not int or not 0<=direct_sample<len(x)-sr//4:
        raise Abstain("direct-arrival index or duration invalid")
    y=x[direct_sample:,0]
    if _rms(y)<1e-8 or np.max(np.abs(y))>=.999:
        raise Abstain("silent/clipped impulse response")
    # Require noise tail average at least 45 dB below first 50 ms and small total residual.
    e=y*y
    early=e[:max(1,round(sr*.05))]
    tail=e[-max(1,len(e)//10):]
    tail_rel=float(np.mean(tail)/max(np.mean(early),EPS))
    if tail_rel>10**(-4.5):
        raise Abstain("insufficient decay/noise floor")
    cumulative=np.cumsum(e[::-1])[::-1]
    total=float(cumulative[0])
    if total<=EPS:
        raise Abstain("no measurable IR energy")
    # Integration is truncated at recording end; require very small tail contribution.
    if float(np.sum(tail))/total>1e-3:
        raise Abstain("truncated/noisy decay")
    edc=10*np.log10(np.maximum(cumulative/total,1e-30))
    t=np.arange(len(y))/sr
    def fit(a,b):
        ii=np.flatnonzero((edc<=a)&(edc>=b))
        if len(ii)<max(20,round(.015*sr)) or t[ii[-1]] > .85*t[-1]:
            return None
        slope,intercept=np.polyfit(t[ii],edc[ii],1)
        error=edc[ii]-(slope*t[ii]+intercept)
        r2=1-float(np.sum(error**2))/max(float(np.sum((edc[ii]-np.mean(edc[ii]))**2)),EPS)
        if slope>=0 or r2<.97:
            return None
        return {"seconds_extrapolated_60db":float(-60/slope),"r2":r2,"range_db":[a,b],"observed_s":float(t[ii[-1]]-t[ii[0]])}
    edt,t20,t30=fit(0,-10),fit(-5,-25),fit(-5,-35)
    if t20 is None:
        raise Abstain("adequate T20 linear decay not established")
    e50=float(np.sum(e[:round(.05*sr)])); e80=float(np.sum(e[:round(.08*sr)]))
    late=float(np.sum(e[round(.08*sr):]))
    return {"edt":edt,"t20":t20,"t30":t30,"definition_d50_pct":100*e50/total,
            "clarity_c80_db":float(10*np.log10(e80/late)) if late>0 and e80>0 else None,
            "tail_power_relative_first50ms_db":float(10*np.log10(max(tail_rel,1e-30))),
            "direct_sample":direct_sample,"scope":"broadband IR estimate; no octave-band, calibrated SPL, dereverberation or certified ISO compliance"}


def analyze_file(path, expected_sha, *, authorized=False):
    """File entrypoint: read/hash once, calculate descriptors. Arrays remain internal."""
    x,sr=load_pcm(path,expected_sha,authorized=authorized)
    return {"version":VERSION,"source_sha256":expected_sha,"duration_s":len(x)/sr,
            "stft":stft_waterfall(x,sr),"dynamics":temporal_dynamics(x,sr),
            "training_performed":False,"promotion_allowed":False}

def compare_files(reference, reference_sha, candidate, candidate_sha, *, authorized=False, same_source=False, **options):
    if same_source is not True:
        raise Abstain("declare two versions of the same authorized source")
    x,sr=load_pcm(reference,reference_sha,authorized=authorized)
    y,sr2=load_pcm(candidate,candidate_sha,authorized=authorized)
    if sr != sr2:
        raise Abstain("sample rates differ; no implicit resampling for null test")
    out=compare_aligned(x,y,sr,**options)
    out.update(reference_sha256=reference_sha,candidate_sha256=candidate_sha,analysis_sr=sr)
    return out


def calibration_file(path,expected_sha,*,authorized=False,input_kind,expected_f0_hz,max_harmonics=10):
    x,sr=load_pcm(path,expected_sha,authorized=authorized,max_seconds=3)
    return harmonics_calibrated(x,sr,input_kind=input_kind,expected_f0_hz=expected_f0_hz,max_harmonics=max_harmonics)|{"source_sha256":expected_sha,"analysis_sr":sr}


def impulse_file(path,expected_sha,*,authorized=False,input_kind,direct_sample):
    x,sr=load_pcm(path,expected_sha,authorized=authorized)
    return room_ir(x,sr,input_kind=input_kind,direct_sample=direct_sample)|{"source_sha256":expected_sha,"analysis_sr":sr}


def segment_receipt(path,expected_sha,*,parent_sha256,segment_index,start_sample,authorized=False):
    """Compact graph-compatible evidence; parent linkage from verified native miner.

    Only analytic summary and array content digests persist. No timed notes,
    speech identities, training, approved labels, or reconstructed audio.
    Caller must prove actual parent/segment linkage from its native receipt.
    """
    import json
    if (not isinstance(parent_sha256,str) or len(parent_sha256)!=64
            or any(c not in '0123456789abcdef' for c in parent_sha256)
            or type(segment_index) is not int or segment_index<0
            or type(start_sample) is not int or start_sample<0):
        raise Abstain("invalid linkage metadata")
    out=analyze_file(path,expected_sha,authorized=authorized)
    layers=[]
    for L in out["stft"]["layers"]:
        psd=L["psd_fs2_per_hz"]
        limits=(0,80,160,320,640,1280,2560,5120,10240,20480,out["stft"]["analysis_sr"]/2)
        bands=[]
        ff=L["frequencies_hz"]
        edges=sorted(set(v for v in limits if 0<=v<=ff[-1]))
        for a,b in zip(edges,edges[1:]):
            mask=(ff>=a)&(ff<(b if b<ff[-1] else (b+L["bin_hz"])))
            vals=np.sum(psd[:,mask,:],axis=1)*L["bin_hz"]
            bands.append({"frequency_hz":[a,b],"bin_count":int(mask.sum()),"median_power_fs2":np.median(vals,axis=0).tolist() if mask.any() else None})
        layers.append({"nfft":L["nfft"],"bin_hz":L["bin_hz"],"window_s":L["window_s"],
                       "sampled_frames":len(L["times_s"]),"original_frames":L["n_frames_before_sampling"],
                       "matrix_shape":list(psd.shape),"matrix_sha256":hashlib.sha256(psd.astype("<f4",copy=False).tobytes()).hexdigest(),
                       "bands_median_power":bands})
    d=out["dynamics"]
    receipt={"schema":"orfeu.r47.segment.analytic.v1","version":VERSION,"source_sha256":expected_sha,
             "parent_sha256":parent_sha256,"segment_index":segment_index,"start_sample":start_sample,
             "duration_s":out["duration_s"],"native_sample_rate":out["stft"]["analysis_sr"],
             "layers":layers,"dynamics_total":[{"channel":q["channel"],"total":q["total"],"active_rms_p95_p05_db":q["active_rms_p95_p05_db"]} for q in d["channels"]],
             "stereo_correlation":d["stereo_correlation"],
             "scope":"analytical observation only; parent linkage must be verified by miner",
             "loudness_source":"existing qualidade_sonora.medir (separate receipt)",
             "training_performed":False,"promotion_allowed":False}
    payload=json.dumps(receipt,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
    receipt["receipt_sha256"]=hashlib.sha256(payload).hexdigest()
    return receipt

