"""R48 spectral analysis candidate. Authorized local PCM only. No model training.
Freeze/morph are explicit edits of supplied local material, never music completion.
"""
from __future__ import annotations
import hashlib, json, math, os, re, tempfile, time
from pathlib import Path
from collections import deque
import numpy as np
from scipy import signal, fft
import soundfile as sf
from dsp_analytics_r47 import Abstain, sha256, load_pcm, _audio, stft_waterfall, compare_aligned
VERSION="R48-analytics.1"
EPS=1e-15
R47_SOURCE_SHA="4d37f38e6b7f52dcc0e8bfd7433a4c4b67ec479771dc73769a2ed7ea1e513eac"
MAX_CWT_WORK=24_000_000
MAX_NATIVE_FRAMES=2_000_000
OPS={"cwt","micro","subgrave","ultrasound","modulation","coherence_transfer","alias_clipping","r47_stft","spectrum_view","freeze_edit","morph_edit","phase_rotation_edit","bundle_metrics"}
FILE_OPS={"cwt","micro","subgrave","ultrasound","modulation","alias_clipping","r47_stft"}
ASSET=Path(__file__).resolve().parent
def guard(timeout=90,progress=None):
    """Bounded stable resource window. No assertion of realtime or zero-copy."""
    import psutil
    deadline=time.monotonic()+timeout;streak=0
    while time.monotonic()<deadline:
        ram=psutil.virtual_memory().available/2**30;cpu=psutil.cpu_percent(.35)
        if progress:progress({"state":"waiting_resources","ram_gib":ram,"cpu_pct":cpu})
        streak=streak+1 if ram>=9 and cpu<55 else 0
        if streak>=3:return {"ram_gib":ram,"cpu_pct":cpu,"stable_samples":streak}
        time.sleep(.15)
    raise Abstain("resource window not stable, no work started")
def _finite_num(v,lo,hi):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi:raise Abstain("parameter bounds")
    return float(v)
def _native_audio(x,sr):
    if type(sr) is not int or not 8000<=sr<=384000:raise Abstain("native sample rate out of scope")
    x=np.asarray(x,dtype=np.float64)
    if x.ndim==1:x=x[:,None]
    if x.ndim!=2 or x.shape[1] not in (1,2) or not 1<=len(x)<=min(30*sr,MAX_NATIVE_FRAMES) or not np.isfinite(x).all() or np.max(np.abs(x))>2:raise Abstain("native PCM frame/channel limit")
    return x
def _local(path,expected_sha,root):
    p=Path(path);root=Path(root)
    if not root.is_absolute() or root.is_symlink() or getattr(root,"is_junction",lambda:False)() or not root.is_dir() or root.resolve()!=root.absolute():raise Abstain("authorized root required")
    resolved=root.resolve()
    if not p.is_absolute() or p.is_symlink() or not p.is_file() or p.resolve()!=p.absolute() or not p.resolve().is_relative_to(resolved) or p.suffix.lower() not in (".wav",".flac"):raise Abstain("authorized root/path required")
    current=p
    while current!=root and current!=current.parent:
        if current.is_symlink() or getattr(current,"is_junction",lambda:False)():raise Abstain("linked path")
        current=current.parent
    if not isinstance(expected_sha,str) or not re.fullmatch(r"[0-9a-f]{64}",expected_sha) or sha256(p)!=expected_sha:raise Abstain("source hash mismatch")
    return p
def load_authorized(path,expected_sha,root,*,authorized=False,native=False):
    if authorized is not True:raise Abstain("authorization absent")
    p=_local(path,expected_sha,root)
    if native:
        info=sf.info(p)
        if not 8000<=info.samplerate<=384000 or not 1<=info.frames<=min(30*info.samplerate,MAX_NATIVE_FRAMES) or info.channels not in (1,2):raise Abstain("native PCM duration/sample-rate limit")
        x,sr=sf.read(p,dtype="float64",always_2d=True);x=_native_audio(x,sr)
    else:x,sr=load_pcm(p,expected_sha,authorized=True)
    if sha256(p)!=expected_sha:raise Abstain("source changed during read")
    return x,sr
def _peak(v):
    return float(np.max(np.abs(v)))
def _rms(v):
    return float(np.sqrt(np.mean(v*v)))
def _db20(v):return float(20*np.log10(v)) if v>0 else None
def _band(f,p,lo,hi,df,include_high=False):
    q=(f>=lo)&(f<=hi if include_high else f<hi)
    if not np.any(q):raise Abstain("insufficient FFT bins in band")
    return np.sum(p[q],axis=0)*df
def frequency_grid(low,high,voices=48):
    low=_finite_num(low,1,100000);high=_finite_num(high,low,150000)
    if type(voices) is not int or not 4<=voices<=48 or not high>low:raise Abstain("wavelet grid bounds")
    n=int(math.floor(math.log2(high/low)*voices+1e-10))+1
    if n<2 or n>192:raise Abstain("wavelet grid exceeds 192 scales; choose a narrower octave band")
    return low*2**(np.arange(n)/voices)
def wavelet_cwt(x,sr,*,low_hz,high_hz,voices=48,wavelet="morlet",max_cells=300000):
    x=_audio(x,sr)
    if len(x)>262144 or type(max_cells) is not int or not 100<=max_cells<=500000:raise Abstain("bounded CWT segment/output")
    f=frequency_grid(low_hz,high_hz,voices)
    if len(f)*len(x)*x.shape[1]>MAX_CWT_WORK:raise Abstain("CWT work budget; narrow frequency or duration")
    if wavelet not in ("morlet","mexican_hat","paul"):raise Abstain("wavelet unsupported")
    # Characteristic frequency is spectral peak of the chosen mother wavelet.
    center,support={"morlet":(6/(2*np.pi),5.),"mexican_hat":(np.sqrt(2)/(2*np.pi),5.),"paul":(4/(2*np.pi),12.)}[wavelet]
    # Guard central frequency and effective band from Nyquist; no interpolation/up-sample claim.
    if f[-1]>={"morlet":.65,"mexican_hat":.45,"paul":.40}[wavelet]*(sr/2):raise Abstain("wavelet center too near Nyquist for its effective band")
    stride=max(1,math.ceil(len(x)*len(f)*x.shape[1]/max_cells))
    ix=np.arange(0,len(x),stride,dtype=int)
    power=np.zeros((len(f),len(ix),x.shape[1]),np.float32);valid=np.zeros((len(f),len(ix)),bool)
    scal=np.zeros(len(f));edges=[];coi=[];inside_coi=np.zeros((len(f),len(ix)),bool)
    for k,hz in enumerate(f):
        scale=center*sr/hz;scal[k]=scale
        if scale<2:raise Abstain("undersampled mother wavelet")
        half=int(math.ceil(support*scale));edges.append(half/sr)
        # Torrence & Compo (1998) Table 1 ideal-mother power e-folding times; conservative finite kernel mask is stricter.
        tau=scale*(1/np.sqrt(2) if wavelet=="paul" else np.sqrt(2));coi.append(tau/sr)
        inside_coi[k]=(ix<tau)|(ix>=len(x)-tau)
        if 2*half+1>=len(x):raise Abstain("duration insufficient for requested lowest wavelet support")
        t=np.arange(-half,half+1,dtype=float)/scale
        if wavelet=="morlet":w=(np.exp(6j*t)-np.exp(-18))*np.exp(-t*t/2)
        elif wavelet=="mexican_hat":w=(1-t*t)*np.exp(-t*t/2)
        else:w=(1-1j*t)**(-5)
        w=w-np.mean(w);w=w/np.sqrt(np.sum(np.abs(w)**2))
        # Correlation with the mother wavelet. Power normalized by scale (tone proxy, not PSD).
        z=signal.fftconvolve(x,np.conj(w[::-1])[:,None],mode="same",axes=0)
        mask=(ix>=half)&(ix<len(x)-half);valid[k]=mask
        power[k,mask,:]=(np.abs(z[ix[mask],:])**2/scale).astype(np.float32)
    if not np.any(valid):raise Abstain("no trustworthy interior CWT cells")
    return {"wavelet":wavelet,"voices_per_octave":voices,"scale_samples":scal,"frequencies_hz":f,"times_s":ix/sr,"coefficient_power_scale_normalized":power,
            "valid_interior":valid,"edge_guard_s":edges,"ideal_mother_coi_e_folding_s":coi,"inside_ideal_coi":inside_coi,"stride_samples":stride,
            "scope":"complex/real wavelet analysis with ideal-mother COI e-folding reference plus stricter finite-support edge exclusion; scale-normalized coefficient power proxy, not calibrated PSD or statistical significance. Invalid cells masked; no inverse/audio reconstruction"}
def micro_diagnostics(x,sr):
    x=_audio(x,sr);out=[]
    for c in range(x.shape[1]):
        a=x[:,c];dc=float(np.mean(a));z=a-dc
        def crosses(y):
            nonzero=np.flatnonzero(y!=0)
            if len(nonzero)<2:return 0,None
            crossing=nonzero[1:][np.signbit(y[nonzero[1:]])!=np.signbit(y[nonzero[:-1]])]
            return int(len(crossing)),float(np.median(np.diff(crossing))) if len(crossing)>1 else None
        raw,med=crosses(a);corrected,med2=crosses(z)
        out.append({"channel":c,"dc_mean_fs":dc,"dc_removed_rms_fs":_rms(z),"raw_zero_crossings":raw,"dc_removed_zero_crossings":corrected,
                    "raw_crossings_per_s":raw*sr/len(a),"dc_removed_crossings_per_s":corrected*sr/len(a),
                    "median_crossing_interval_samples_raw":med,"median_crossing_interval_samples_dc_removed":med2})
    return {"sample_rate_hz":sr,"sample_period_us":1e6/sr,"channels":out,"scope":"zero-crossing statistic; exact zeros skipped without double-counting; not pitch/notes nor delay/phase identity"}
def subgrave_zoom(x,sr,*,low_hz=5,high_hz=120):
    x=_audio(x,sr)
    lo=_finite_num(low_hz,5,20);hi=_finite_num(high_hz,60,120)
    if len(x)/sr<max(1.,5/lo):raise Abstain("duration insufficient for subgrave cycles/resolution")
    dc=np.mean(x,axis=0);down=max(1,sr//1200);fs=sr/down
    # Anti-alias rational downsampling; passband below 120 Hz, simulated display no ultrasonic information.
    y=signal.resample_poly(x-dc,1,down,axis=0,window=("kaiser",8.6),padtype="line")
    n=min(len(y),round(2*fs))
    if fs/n>lo/4:raise Abstain("independent subgrave frequency resolution insufficient")
    f,p=signal.welch(y,fs=fs,window="hann",nperseg=n,noverlap=n//2,nfft=n,detrend=False,axis=0,scaling="density")
    df=fs/n;bands=[]
    for l,h in ((5,20),(20,40),(40,60),(60,120)):
        l=max(l,lo);h=min(h,hi)
        if l>=h:continue
        valid=(f>=l)&(f<h)
        if not np.any(valid):continue
        q=np.flatnonzero(valid)
        peak_hz=[float(f[q[np.argmax(p[q,c])]]) if np.max(p[q,c])>EPS else None for c in range(x.shape[1])]
        bands.append({"low_hz":l,"high_hz":h,"power_fs2":_band(f,p,l,h,df).tolist(),"peak_bin_hz":peak_hz})
    sel=(f>=lo)&(f<=hi)
    return {"native_sample_rate_hz":sr,"analysis_sample_rate_hz":fs,"decimation_factor":down,"window_s":n/fs,"bin_hz":df,"hann_enbw_hz":1.5*df,"duration_s":len(x)/sr,"dc_mean_fs":dc.tolist(),"bands":bands,"frequencies_hz":f[sel],"psd_fs2_per_hz":p[sel],
            "scope":"5–120 Hz native-derived anti-aliased zoom Welch PSD; digital FS², not calibrated SPL; no zero-padding resolution claim"}
def ultrasound_native(x,sr,*,low_hz=20000,high_hz=40000):
    x=_native_audio(x,sr);low=_finite_num(low_hz,20000,190000);high=_finite_num(high_hz,low,192000)
    nyquist=sr/2
    if high<=low or high>=.98*nyquist:raise Abstain(f"requested ultrasonic band not trustworthy at native Nyquist {nyquist:g} Hz; no upsampling")
    n=min(len(x),max(2048,round(.085*sr)))
    if n<2048 or len(x)<2*n:raise Abstain("insufficient ultrasonic duration/FFT windows")
    f,p=signal.welch(x,fs=sr,window="hann",nperseg=n,noverlap=n//2,nfft=n,detrend="constant",axis=0,scaling="density")
    df=sr/n;q=np.flatnonzero((f>=low)&(f<=high))
    if not len(q):raise Abstain("no bins")
    band=_band(f,p,low,high,df,True);total=np.sum(p,axis=0)*df
    return {"native_sample_rate_hz":sr,"native_nyquist_hz":nyquist,"requested_low_hz":low,"requested_high_hz":high,
            "bin_hz":df,"band_power_fs2":band.tolist(),"band_power_fraction":[float(b/t) if t>EPS else None for b,t in zip(band,total)],
            "peak_bin_hz":[float(f[q[np.argmax(p[q,c])]]) if band[c]>EPS else None for c in range(x.shape[1])],
            "frequencies_hz":f[q],"psd_fs2_per_hz":p[q],"scope":"native-rate digital band analysis only; no claim microphone response, physical ultrasonic origin, alias origin, or missing frequencies"}
def modulation_envelope(x,sr,*,carrier_band=(200,3000),min_hz=.5,max_hz=40):
    x=_audio(x,sr);lo=_finite_num(min_hz,.05,10);hi=_finite_num(max_hz,10,80)
    f1,f2=(_finite_num(carrier_band[0],20,sr/2-10),_finite_num(carrier_band[1],20,sr/2-10))
    if f2<=f1 or hi>=f1*.5 or len(x)/sr<max(2,4/lo):raise Abstain("duration/carrier inappropriate for envelope modulation")
    sos=signal.butter(4,(f1,f2),btype="bandpass",fs=sr,output="sos")
    band=signal.sosfiltfilt(sos,x,axis=0)
    envelope=np.abs(signal.hilbert(band,axis=0))
    down=max(1,sr//400);fs=sr/down
    y=signal.resample_poly(envelope,1,down,axis=0,window=("kaiser",8.6),padtype="line")
    # Trim 100ms filter/Hilbert boundary; do not zero-pad to claim added independent resolution.
    trim=round(.1*fs);y=y[trim:len(y)-trim]
    means=np.mean(y,axis=0)
    if np.any(means<1e-6):raise Abstain("silent carrier envelope")
    y=y/means-1
    n=min(len(y),round(20*fs))
    df=fs/n
    if df>lo/2:raise Abstain("insufficient independent modulation resolution")
    f,p=signal.welch(y,fs=fs,window="hann",nperseg=n,noverlap=n//2,nfft=n,detrend="constant",axis=0,scaling="density")
    q=np.flatnonzero((f>=lo)&(f<=hi))
    if not len(q):raise Abstain("no modulation bins")
    power=_band(f,p,lo,hi,df,True)
    return {"envelope_fs_hz":fs,"native_sr_hz":sr,"analysis_duration_s":len(y)/fs,"window_s":n/fs,"independent_bin_hz":df,"carrier_band_hz":[f1,f2],
            "peak_modulation_hz":[float(f[q[np.argmax(p[q,c])]]) if power[c]>1e-10 else None for c in range(x.shape[1])],
            "relative_envelope_band_rms":np.sqrt(power).tolist(),"modulation_frequencies_hz":f[q],"modulation_psd_relative2_per_hz":p[q],
            "scope":"amplitude envelope Hilbert then second FFT/Welch; not note rhythm, FM or voice identity. A 4.096 s window gives ~0.244 Hz independent bin; 0.05 Hz needs 20 s measured window"}
def gcc_phat_delay(a,b,sr,*,same_source=False,max_delay_ms=50):
    if same_source is not True:raise Abstain("declared same-source pair required")
    a,b=_audio(a,sr),_audio(b,sr)
    if a.shape!=b.shape or len(a)<sr/4:raise Abstain("same-length synchronized pair required")
    max_delay_ms=_finite_num(max_delay_ms,0,100)
    # Use R47 validated broadband alignment, then independent GCC-PHAT corroboration.
    aligned=compare_aligned(a,b,sr,max_delay_ms=max_delay_ms)
    x=a[:,0]-np.mean(a[:,0]);y=b[:,0]-np.mean(b[:,0]);n=fft.next_fast_len(len(x)+len(y)-1)
    c=fft.rfft(y,n,workers=1)*np.conj(fft.rfft(x,n,workers=1));w=np.abs(c)
    q=w>max(w.max()*1e-9,EPS)
    if q.mean()<.1:raise Abstain("insufficient broadband excited FFT bins for PHAT")
    c=np.divide(c,w,out=np.zeros_like(c),where=q)
    z=fft.irfft(c,n,workers=1);lags=np.arange(-round(sr*max_delay_ms/1000),round(sr*max_delay_ms/1000)+1)
    vals=np.abs(z[lags%n]);i=int(np.argmax(vals));lag=int(lags[i])
    alt=vals[np.abs(lags-lag)>1]
    if (len(alt) and vals[i]<1.15*np.max(alt)) or lag!=aligned["lag_samples_candidate_minus_reference"]:raise Abstain("GCC-PHAT peak ambiguous or disagrees with independent alignment")
    return {"gcc_phat_lag_samples_candidate_minus_reference":lag,"delay_ms":lag*1000/sr,"r47_correlation":aligned["correlation"],"polarity":aligned["polarity"],"phat_peak_ratio":float(vals[i]/max(np.max(alt),EPS)) if len(alt) else None,
            "scope":"integer delay on matched broadband material, not phase equivalence at every frequency"}
def coherence_transfer(a,b,sr,*,matched_reference=False,calibrated_reference=False,aligned=False):
    if matched_reference is not True or aligned is not True:raise Abstain("matched, explicitly synchronized same-reference pair required")
    a,b=_audio(a,sr),_audio(b,sr)
    if a.shape!=b.shape or len(a)<sr/2 or _rms(a)<1e-6 or _rms(b)<1e-6:raise Abstain("incompatible/quiet matched pair")
    n=min(4096,2**int(np.floor(np.log2(len(a)//4))))
    if n<512:raise Abstain("insufficient Welch averages")
    kwargs=dict(fs=sr,window="hann",nperseg=n,noverlap=n//2,nfft=n,detrend="constant",axis=0,scaling="density")
    f,pa=signal.welch(a,**kwargs);_,pb=signal.welch(b,**kwargs);_,pab=signal.csd(a,b,**kwargs)
    denom=pa*pb;coh=np.divide(np.abs(pab)**2,denom,out=np.zeros_like(pa),where=denom>EPS**2);coh=np.clip(coh,0,1)
    # Transfer estimate only where the input is excited and reference/output coherence is strong.
    valid=(pa>np.max(pa,axis=0)*1e-6)&(pb>np.max(pb,axis=0)*1e-6)&(coh>=.8)&(pa>EPS)
    h=np.divide(pab,pa,out=np.zeros_like(pab),where=valid)
    if not np.any(valid):raise Abstain("no coherent excited bins")
    mag=np.zeros_like(pa);phase=np.zeros_like(pa)
    mag[valid]=20*np.log10(np.maximum(np.abs(h[valid]),EPS));phase[valid]=np.angle(h[valid])
    return {"frequencies_hz":f,"bin_hz":sr/n,"welch_averages":1+(len(a)-n)//(n//2),"coherence":coh,"transfer_magnitude_db":mag,"transfer_phase_rad":phase,"valid_transfer":valid,
            "median_valid_coherence":float(np.median(coh[valid])),"median_valid_gain_db":float(np.median(mag[valid])),
            "calibration_declared":calibrated_reference is True,"scope":"H1 = Pxy/Pxx, Pxy=conj(X)Y; relative linear estimate only on synchronized matched reference, not causality/device certification. Phase includes any residual delay. Invalid transfer bins masked."}
def alias_clipping(x,sr):
    x=_native_audio(x,sr);n=min(len(x),4096)
    if n<256:raise Abstain("signal too short")
    f,p=signal.welch(x,fs=sr,window="hann",nperseg=n,noverlap=n//2,nfft=n,detrend="constant",axis=0,scaling="density")
    total=np.sum(p,axis=0);near=np.sum(p[f>=.9*(sr/2)],axis=0)
    ch=[]
    for c in range(x.shape[1]):
        a=x[:,c];mask=np.abs(a)>=.9999
        repeated=np.r_[False,mask[1:]&mask[:-1]&(np.abs(a[1:]-a[:-1])<1e-8)]
        # Oversampling proxy, not BS.1770 true-peak meter; no ultrasound recovery.
        if sr<=96000 and len(a)<=480000:
            v=signal.resample_poly(a,4,1,window=("kaiser",8.6),padtype="line");over=_peak(v)
        else:over=None
        ch.append({"channel":c,"sample_peak_fs":_peak(a),"sample_fullscale_fraction":float(np.mean(np.abs(a)>=1)),
                   "near_fullscale_fraction":float(np.mean(mask)),"consecutive_plateau_pairs":int(np.sum(repeated)),"oversampled_4x_peak_proxy_fs":over,
                   "near_nyquist_psd_fraction":float(near[c]/total[c]) if total[c]>EPS else None})
    return {"native_sr_hz":sr,"nyquist_hz":sr/2,"channels":ch,"alias_source_identified":False,"true_peak_standard_meter":False,
            "scope":"sample plateau/peak and near-Nyquist energy indicators. Cannot distinguish true alias from legitimate content or document prior clipping. Oversampled peak proxy is not certified dBTP"}
def spectrum_view(r47):
    """Reuse measured R47 PSD arrays. Radar angle is a frequency axis, not direction."""
    if not isinstance(r47,dict) or "layers" not in r47 or not r47["layers"]:raise Abstain("R47 PSD receipt required")
    layer=r47["layers"][-1];f=np.asarray(layer["frequencies_hz"]);t=np.asarray(layer["times_s"]);p=np.asarray(layer["psd_fs2_per_hz"],dtype=np.float32)
    if p.ndim!=3 or p.shape[:2]!=(len(t),len(f)) or f[-1]<=0 or not np.isfinite(p).all() or np.any(p<0) or p.size>2_000_000:raise Abstain("invalid PSD view contract")
    return {"time_s":t,"frequency_hz":f,"psd_z_fs2_per_hz":p,"radar_theta_rad":f/f[-1]*(2*np.pi),
            "radar_radius_mean_psd_fs2_per_hz":np.mean(p,axis=0),"grid_from_r47":True,"nfft":layer["nfft"],"scope":"3D and polar views of the exact sampled PSD grid; angle maps frequency, not spatial source location. No independent interpolated measurements"}


def _stft(x,sr,n,hop):
    if not signal.check_NOLA("hann",n,n-hop):raise Abstain("NOLA failed")
    _,_,z=signal.stft(x.T,fs=sr,window="hann",nperseg=n,noverlap=n-hop,nfft=n,boundary="zeros",padded=True,axis=-1,scaling="spectrum")
    return z
def _istft(z,sr,n,hop,count):
    _,y=signal.istft(z,fs=sr,window="hann",nperseg=n,noverlap=n-hop,nfft=n,boundary=True,time_axis=-1,freq_axis=-2,scaling="spectrum")
    y=np.asarray(y.T[:count],dtype=np.float64)
    if y.shape[0]!=count or not np.isfinite(y).all() or _peak(y)>2:raise Abstain("edit output invalid/headroom")
    return y
def _freeze_existing(x,sr,*,start_sample,hold_s,nfft=1024):
    x=_audio(x,sr)
    duration=_finite_num(hold_s,.05,2.0)
    if type(nfft) is not int or nfft not in (256,512,1024,2048,4096) or type(start_sample) is not int:raise Abstain("freeze frame contract")
    n=nfft;hop=n//4
    if start_sample<0 or start_sample+n+hop>len(x):raise Abstain("two measured frames required; no missing-sample reconstruction")
    # Two adjacent actual source windows; fixed measured magnitude with measured instantaneous phase increment.
    w=signal.windows.hann(n,sym=False);scale=w.sum()
    a=fft.rfft(x[start_sample:start_sample+n]*w[:,None],axis=0,workers=1).T/scale
    b=fft.rfft(x[start_sample+hop:start_sample+hop+n]*w[:,None],axis=0,workers=1).T/scale
    if np.max(np.abs(b))<1e-8:raise Abstain("freeze frame lacks signal")
    expected=(2*np.pi*np.arange(n//2+1)*hop/n)[None,:]
    step=expected+np.angle(np.exp(1j*(np.angle(b)-np.angle(a)-expected)))
    count=round(duration*sr);frames=1+math.ceil(count/hop)
    phase=np.angle(b)[:,:,None]+step[:,:,None]*np.arange(frames)
    z=np.abs(b)[:,:,None]*np.exp(1j*phase)
    # Real spectrum endpoints required for real iSTFT.
    z[:,0,:]=b[:,0,None].real
    z[:,-1,:]=z[:,-1,:].real
    return _istft(z,sr,n,hop,count),{"effect":"spectral_hold_from_two_measured_frames","selected_start_sample":start_sample,"source_window_samples":n+hop,"nfft":n,"hop":hop,"output_samples":count,"phase_policy":"measured adjacent-frame phase advance; this is an intentional hold effect, not reconstruction or missing song completion"}
def _morph_existing(a,b,sr,*,alpha,nfft=1024):
    a,b=_audio(a,sr),_audio(b,sr);alpha=_finite_num(alpha,0,1)
    if a.shape!=b.shape or len(a)>5*sr or type(nfft) is not int or nfft not in (256,512,1024,2048,4096) or len(a)<nfft:raise Abstain("morph requires same sample length/channels/rate, <=5 s")
    n=nfft;hop=n//4;z1=_stft(a,sr,n,hop);z2=_stft(b,sr,n,hop)
    if z1.shape!=z2.shape:raise Abstain("STFT grid mismatch")
    mag=(1-alpha)*np.abs(z1)+alpha*np.abs(z2)
    phase=np.angle(z1)+alpha*np.angle(np.exp(1j*(np.angle(z2)-np.angle(z1))))
    z=mag*np.exp(1j*phase)
    z[:,0,:]=(1-alpha)*z1[:,0,:].real+alpha*z2[:,0,:].real
    z[:,-1,:]=(1-alpha)*z1[:,-1,:].real+alpha*z2[:,-1,:].real
    return _istft(z,sr,n,hop,len(a)),{"effect":"two-supplied-source magnitude and circular phase interpolation","alpha":alpha,"nfft":n,"hop":hop,"output_samples":len(a),"phase_policy":"shortest circular interpolation per measured bin; artifacts possible, no source identity or missing material inferred"}
def _write_edit(y,sr,output,output_root,inputs,details):
    out=Path(output);root=Path(output_root)
    if not root.is_absolute() or root.is_symlink() or getattr(root,"is_junction",lambda:False)() or not root.is_dir() or root.resolve()!=root.absolute() or not out.is_absolute() or out.parent.absolute()!=root.absolute() or out.parent.resolve()!=root.resolve() or out.suffix.lower()!=".wav" or out.exists() or out.is_symlink():raise Abstain("separate authorized output path required; no overwrite")
    for source,h in inputs:
        if sha256(source)!=h or source.resolve()==out.resolve():raise Abstain("source changed or output conflicts")
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(prefix=".r48-owned-",suffix=".wav",dir=root,delete=False) as f:tmp=Path(f.name)
        sf.write(tmp,y,sr,format="WAV",subtype="FLOAT")
        info=sf.info(tmp)
        if info.frames!=len(y) or info.samplerate!=sr or info.channels!=y.shape[1]:raise Abstain("edit readback mismatch")
        output_sha=sha256(tmp)
        for source,h in inputs:
            if sha256(source)!=h:raise Abstain("source changed before output commit")
        os.link(tmp,out) # exclusive commit; fails rather than replacing an existing output
        if sha256(out)!=output_sha:raise Abstain("edit output changed")
        for source,h in inputs:
            if sha256(source)!=h:raise Abstain("source changed during output commit; no approval")
    finally:
        if tmp is not None and tmp.is_file() and not tmp.is_symlink() and tmp.resolve().parent==root.resolve():tmp.unlink()
    rec={"schema":"orfeu.r48.explicit-edit-receipt/1","version":VERSION,"source_sha256":[h for p,h in inputs],"output_sha256":output_sha,"output_frames":len(y),"sample_rate_hz":sr,"channels":y.shape[1],"output_peak_fs":_peak(y),"above_fullscale_warning":_peak(y)>1,
         "source_preserved":True,"explicit_edit":True,"generation_of_missing_material":False,"training_performed":False,"promotion_allowed":False,**details}
    rec["receipt_sha256"]=digest(rec);return rec
def freeze_edit(path,expected_sha,source_root,output,output_root,*,authorized=False,confirmed_edit=False,start_sample,hold_s,nfft=1024):
    if authorized is not True or confirmed_edit is not True:raise Abstain("explicit edit authorization required")
    guard()
    p=_local(path,expected_sha,source_root);x,sr=load_authorized(p,expected_sha,source_root,authorized=True)
    y,details=_freeze_existing(x,sr,start_sample=start_sample,hold_s=hold_s,nfft=nfft)
    return _write_edit(y,sr,output,output_root,[(p,expected_sha)],details)
def morph_edit(path_a,sha_a,path_b,sha_b,source_root,output,output_root,*,authorized=False,confirmed_edit=False,alpha,nfft=1024):
    if authorized is not True or confirmed_edit is not True:raise Abstain("explicit edit authorization required")
    guard()
    a=_local(path_a,sha_a,source_root);b=_local(path_b,sha_b,source_root)
    x,sa=load_authorized(a,sha_a,source_root,authorized=True);y,sb=load_authorized(b,sha_b,source_root,authorized=True)
    if sa!=sb:raise Abstain("no resampling for morph")
    v,details=_morph_existing(x,y,sa,alpha=alpha,nfft=nfft)
    return _write_edit(v,sa,output,output_root,[(a,sha_a),(b,sha_b)],details)
def _digestable(v):
    if isinstance(v,np.ndarray):
        if not np.isfinite(v).all():raise Abstain("nonfinite evidence")
        # Explicit shape/dtype plus bytes, never expose raw audio in receipt.
        a=np.ascontiguousarray(v)
        return {"array_sha256":hashlib.sha256(a.tobytes(order="C")).hexdigest(),"dtype":a.dtype.str,"shape":list(a.shape)}
    if isinstance(v,np.generic):return _digestable(v.item())
    if isinstance(v,dict):return {str(k):_digestable(x) for k,x in sorted(v.items())}
    if isinstance(v,(list,tuple)):return [_digestable(x) for x in v]
    if v is None or isinstance(v,(str,bool,int)):return v
    if isinstance(v,float) and math.isfinite(v):return v
    raise Abstain("unsupported receipt value")
def digest(v):return hashlib.sha256(json.dumps(_digestable(v),sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def verify_r47():
    if sha256(ASSET/"dsp_analytics_r47.py")!=R47_SOURCE_SHA:raise Abstain("R47 source pin mismatch")
def analyze_file(path,expected_sha,source_root,operation,*,authorized=False,params=None):
    if authorized is not True:raise Abstain("authorization absent")
    if operation not in FILE_OPS:raise Abstain("unsupported file analysis node")
    verify_r47();resource=guard()
    params={} if params is None else params
    if not isinstance(params,dict):raise Abstain("invalid params")
    x,sr=load_authorized(path,expected_sha,source_root,authorized=authorized,native=operation in ("ultrasound","alias_clipping"))
    fn={"cwt":wavelet_cwt,"micro":micro_diagnostics,"subgrave":subgrave_zoom,"ultrasound":ultrasound_native,"modulation":modulation_envelope,"alias_clipping":alias_clipping,"r47_stft":stft_waterfall}[operation]
    try:result=fn(x,sr,**params)
    except TypeError as exc:raise Abstain("invalid analysis parameter contract") from exc
    if sha256(path)!=expected_sha:raise Abstain("source changed during analysis")
    rec={"schema":"orfeu.r48.analysis-receipt/1","version":VERSION,"operation":operation,"source_sha256":expected_sha,"native_sr_hz":sr,"frames":len(x),"channels":x.shape[1],"params":params,
         "result_sha256":digest(result),"resource_gate":resource,"source_preserved":True,"training_performed":False,"promotion_allowed":False}
    rec["receipt_sha256"]=digest(rec)
    return result,rec
def plan_recipe(recipe):
    if not isinstance(recipe,dict) or set(recipe)!={"schema","nodes"} or recipe["schema"]!="orfeu.r48.recipe/1" or not isinstance(recipe["nodes"],list) or not 1<=len(recipe["nodes"])<=24:raise Abstain("recipe schema")
    nodes={}
    for n in recipe["nodes"]:
        if not isinstance(n,dict) or not {"id","op","inputs","params"}<=set(n)<={"id","op","inputs","params","declared_latency_samples"}:raise Abstain("node schema")
        key=n["id"];op=n["op"]
        if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,39}",key) or key in nodes or op not in OPS|{"source"} or not isinstance(n["inputs"],list) or any(not isinstance(k,str) for k in n["inputs"]) or len(set(n["inputs"]))!=len(n["inputs"]) or not isinstance(n["params"],dict):raise Abstain("duplicate/invalid node")
        lat=n.get("declared_latency_samples")
        if lat is not None and (type(lat) is not int or not 0<=lat<=3840000):raise Abstain("latency bounds")
        if op=="source" and lat not in (None,0):raise Abstain("source latency is zero in offline graph")
        nodes[key]=n
    degree={k:len(n["inputs"]) for k,n in nodes.items()};children={k:[] for k in nodes}
    for k,n in nodes.items():
        if any(i not in nodes for i in n["inputs"]):raise Abstain("missing dependency")
        if len(n["inputs"])!=(0 if n["op"]=="source" else 2 if n["op"] in ("coherence_transfer","morph_edit","bundle_metrics") else 1):raise Abstain("dependency arity")
        if n["op"]=="source" and (set(n["params"])!={"role"} or not isinstance(n["params"]["role"],str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,39}",n["params"]["role"])):raise Abstain("source role schema")
        for i in n["inputs"]:children[i].append(k)
    ready=deque(sorted(k for k,v in degree.items() if v==0));order=[]
    while ready:
        k=ready.popleft();order.append(k)
        for c in sorted(children[k]):
            degree[c]-=1
            if degree[c]==0:ready.append(c)
    if len(order)!=len(nodes):raise Abstain("cycle")
    for k,n in nodes.items():
        parent_ops=[nodes[i]["op"] for i in n["inputs"]]
        if n["op"]=="spectrum_view":
            if parent_ops!=["r47_stft"]:raise Abstain("view requires R47 STFT data node")
        elif n["op"]=="bundle_metrics":
            if any(o in ("source","freeze_edit","morph_edit","phase_rotation_edit") for o in parent_ops) or n["params"]:raise Abstain("bundle accepts analytic results only")
        elif n["op"]!="source" and any(o!="source" for o in parent_ops):raise Abstain("this candidate only accepts direct verified PCM source for analysis/edit")
    latency={};pdc={}
    for k in order:
        n=nodes[k];parents=n["inputs"];prior=[latency[i] for i in parents]
        lat=0 if n["op"]=="source" else n.get("declared_latency_samples")
        if lat is None or any(v is None for v in prior):latency[k]=None;pdc[k]=None
        else:
            longest=max(prior,default=0);latency[k]=longest+lat;pdc[k]={i:longest-latency[i] for i in parents}
    return {"schema":"orfeu.r48.recipe-plan/1","order":order,"accumulated_declared_latency_samples":latency,"declared_pdc_samples":pdc,"recipe_sha256":digest(recipe),"may_write_audio":any(n["op"] in ("freeze_edit","morph_edit","phase_rotation_edit") for n in nodes.values()),
            "scope":"Kahn topological ordering, declared latency/PDC arithmetic only; no physical or realtime latency claim; edit nodes require separate explicit authorized edit invocation"}
def execute_analysis_recipe(recipe,sources,*,authorized=False):
    if authorized is not True:raise Abstain("authorized source recipe required")
    verify_r47();plan=plan_recipe(recipe)
    if plan["may_write_audio"]:raise Abstain("recipe editing not auto-executed; call explicit freeze/morph edit")
    nodes={n["id"]:n for n in recipe["nodes"]};outputs={};receipts={}
    for k in plan["order"]:
        n=nodes[k];op=n["op"];params=n["params"];parents=n["inputs"]
        resource=guard()
        if op=="source":
            role=params["role"];v=sources.get(role)
            if not isinstance(v,dict) or set(v)!={"path","sha256","root"}:raise Abstain("source role binding missing")
            # Native PCM cap permits ultrasound; standard methods guard their smaller rate scope.
            x,sr=load_authorized(v["path"],v["sha256"],v["root"],authorized=True,native=True);outputs[k]={"x":x,"sr":sr,"sha":v["sha256"],"path":v["path"]}
            summary={"native_sr_hz":sr,"frames":len(x),"channels":x.shape[1]};source_shas=[v["sha256"]]
        elif op=="coherence_transfer":
            a,b=(outputs[i] for i in parents)
            if a["sr"]!=b["sr"]:raise Abstain("sample-rate mismatch")
            summary=coherence_transfer(a["x"],b["x"],a["sr"],**params);outputs[k]=summary;source_shas=[a["sha"],b["sha"]]
        elif op=="bundle_metrics":
            summary={"analytic_dependency_output_sha256":[receipts[i]["output_sha256"] for i in parents],"scope":"metadata bundle only, no audio mix or generation"};outputs[k]=summary;source_shas=sorted(set(h for i in parents for h in receipts[i]["source_sha256"]))
        elif op=="spectrum_view":
            if params:raise Abstain("view parameters not supported")
            summary=spectrum_view(outputs[parents[0]]);outputs[k]=summary;source_shas=receipts[parents[0]]["source_sha256"]
        else:
            a=outputs[parents[0]];fn={"cwt":wavelet_cwt,"micro":micro_diagnostics,"subgrave":subgrave_zoom,"ultrasound":ultrasound_native,"modulation":modulation_envelope,"alias_clipping":alias_clipping,"r47_stft":stft_waterfall}[op]
            summary=fn(a["x"],a["sr"],**params);outputs[k]=summary;source_shas=[a["sha"]]
        def bytes_of(v):
            if isinstance(v,np.ndarray):return v.nbytes
            if isinstance(v,dict):return sum(bytes_of(x) for x in v.values())
            if isinstance(v,(list,tuple)):return sum(bytes_of(x) for x in v)
            return 0
        if sum(bytes_of(v) for v in outputs.values())>128*1024*1024:raise Abstain("recipe analytic memory budget")
        rec={"schema":"orfeu.r48.node-receipt/1","version":VERSION,"node_id":k,"operation":op,"source_sha256":source_shas,"params":params,
             "dependency_receipt_sha256":[receipts[i]["receipt_sha256"] for i in parents],"output_sha256":digest(summary),"resource_gate":resource,"training_performed":False,"promotion_allowed":False}
        rec["receipt_sha256"]=digest(rec);receipts[k]=rec
    for k,n in nodes.items():
        if n["op"]=="source" and sha256(outputs[k]["path"])!=outputs[k]["sha"]:raise Abstain("source changed while recipe executed")
    # Do not return loaded waveform, only analytic outputs and receipts.
    result={k:v for k,v in outputs.items() if nodes[k]["op"]!="source"}
    final={"schema":"orfeu.r48.recipe-receipt/1","plan_sha256":digest(plan),"node_receipts":receipts,"source_preserved":True,"training_performed":False,"promotion_allowed":False,"audio_generated":False}
    final["receipt_sha256"]=digest(final)
    return result,final



def phase_rotation_edit(path,expected_sha,source_root,output,output_root,*,authorized=False,confirmed_edit=False,angle_deg):
    """Explicit constant quadrature rotation of the supplied PCM only, not a fixed delay."""
    if authorized is not True or confirmed_edit is not True:raise Abstain("explicit edit authorization required")
    angle=_finite_num(angle_deg,-180,180);guard()
    p=_local(path,expected_sha,source_root);x,sr=load_authorized(p,expected_sha,source_root,authorized=True)
    if len(x)>5*sr:raise Abstain("phase edit length <=5s")
    dc=np.mean(x,axis=0)
    # Preserve original DC and rotate positive frequency quadrature uniformly.
    y=np.real(signal.hilbert(x-dc,axis=0)*np.exp(1j*np.deg2rad(angle)))+dc
    if not np.isfinite(y).all() or _peak(y)>2:raise Abstain("phase edit headroom")
    return _write_edit(y,sr,output,output_root,[(p,expected_sha)],{"effect":"constant analytic quadrature phase rotation","angle_deg":angle,"dc_preserved":True,"time_shift":False,"scope":"phase rotation of authorized provided material; finite-edge Hilbert effects possible"})
def compare_authorized_files(reference,reference_sha,candidate,candidate_sha,source_root,method,*,authorized=False,matched_reference=False,aligned=False,calibrated_reference=False,max_delay_ms=50):
    if authorized is not True or matched_reference is not True:raise Abstain("authorized matching reference pair required")
    if method not in ("gcc_phat","coherence_transfer"):raise Abstain("comparison method")
    verify_r47();resource=guard()
    a,sr=load_authorized(reference,reference_sha,source_root,authorized=True);b,bsr=load_authorized(candidate,candidate_sha,source_root,authorized=True)
    if sr!=bsr:raise Abstain("no resampling for comparison")
    if method=="gcc_phat":r=gcc_phat_delay(a,b,sr,same_source=True,max_delay_ms=max_delay_ms)
    else:r=coherence_transfer(a,b,sr,matched_reference=True,aligned=aligned,calibrated_reference=calibrated_reference)
    if sha256(reference)!=reference_sha or sha256(candidate)!=candidate_sha:raise Abstain("source changed during comparison")
    rec={"schema":"orfeu.r48.comparison-receipt/1","version":VERSION,"method":method,"source_sha256":[reference_sha,candidate_sha],"sample_rate_hz":sr,"matched_reference_declared":True,
         "aligned_declared":aligned is True,"calibrated_reference_declared":calibrated_reference is True,"result_sha256":digest(r),"resource_gate":resource,"source_preserved":True,"training_performed":False,"promotion_allowed":False}
    rec["receipt_sha256"]=digest(rec);return r,rec

