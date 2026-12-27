"""Aggregate analysis of user-provided separated estimates; never reconstructs a song."""
import numpy as np,soundfile as sf,scipy.signal as sig,math
def descriptors(path,max_seconds=60):
    with sf.SoundFile(path) as f:
        sr=f.samplerate;n=min(len(f),int(sr*max_seconds));x=f.read(n,dtype='float32',always_2d=True).mean(1)
    if not len(x):raise ValueError('empty')
    rms=float(np.sqrt(np.mean(x*x)));db=20*math.log10(max(rms,1e-10))
    # Read only compact aggregate descriptors. No notes, sequence, audio or beat locations retained.
    freq,ps=sig.welch(x,fs=sr,nperseg=min(2048,len(x)));total=float(ps.sum())
    centroid=float((freq*ps).sum()/max(total,1e-20));bands=[float(ps[(freq>=a)&(freq<b)].sum()/max(total,1e-20)) for a,b in zip([20,100,250,500,1000,2000,4000],[100,250,500,1000,2000,4000,24000])]
    hop=max(1,round(sr/100));n= len(x)//hop;energy=np.sqrt(np.mean(x[:n*hop].reshape(n,hop)**2,axis=1,dtype=np.float64)) if n else np.array([])
    bpm=None;confidence=0.;reason='insufficient_signal_or_periodicity'
    if db>-45 and len(energy)>=500:
        z=np.maximum(0,np.diff(np.log(np.maximum(energy,1e-6))));z=z-np.mean(z);a=sig.correlate(z,z,method='fft')[len(z)-1:];a=a/max(a[0],1e-12)
        fps=sr/hop;lo=round(fps*.30);hi=min(len(a)-1,round(fps*1.5));peaks,_=sig.find_peaks(a[lo:hi+1])
        if len(peaks):
            lag=lo+peaks[np.argmax(a[lo+peaks])];confidence=float(a[lag])
            if confidence>=.28:bpm=round(60*fps/lag,2);reason='estimated_periodicity_not_identity'
    return {'scope':'aggregate spectral/periodicity descriptors, not a melody or rhythm reconstruction','analyzed_seconds':len(x)/sr,'rms_dbfs':db,'spectral_centroid_hz':centroid,'spectral_band_fractions':bands,'tempo_bpm_estimated':bpm,'periodicity_proxy':confidence,'tempo_reason':reason,'melody_identity_confirmed':False,'rhythm_confirmed':False}
def compare(a,b):
    x,y=np.array(a['spectral_band_fractions']),np.array(b['spectral_band_fractions'])
    return {'spectral_cosine_proxy':float(x@y/max(np.linalg.norm(x)*np.linalg.norm(y),1e-12)),'estimated_tempo_difference_bpm':abs(a['tempo_bpm_estimated']-b['tempo_bpm_estimated']) if a['tempo_bpm_estimated'] is not None and b['tempo_bpm_estimated'] is not None else None,'identity_certified':False}
