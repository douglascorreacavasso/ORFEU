"""R1 three-band parametric EQ + optional sample-peak ceiling. Not compressor/limiter/true-peak mastering."""
import math
import numpy as np
from scipy import signal
from hybrid_spectral import audio_matrix
def _num(v,lo,hi,label):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError(label+' fora do limite')
    return float(v)
def validate_bands(bands,sr):
    if type(bands) is not list or len(bands)!=3:raise ValueError('exatamente 3 bandas parametricas')
    out=[]
    for b in bands:
        if type(b) is not dict or set(b)!={'frequency_hz','gain_db','q'}:raise ValueError('campos da banda invalidos')
        out.append({'frequency_hz':_num(b['frequency_hz'],20,.45*sr,'frequencia'),'gain_db':_num(b['gain_db'],-12,12,'ganho'),'q':_num(b['q'],.3,4,'Q')})
    if sorted({b['frequency_hz'] for b in out})!=[b['frequency_hz'] for b in out]:raise ValueError('centros distintos e em ordem crescente')
    return out
def _peaking(b,sr):
    A=10**(b['gain_db']/40);w=2*math.pi*b['frequency_hz']/sr;al=math.sin(w)/(2*b['q']);co=math.cos(w)
    b0,b1,b2=1+al*A,-2*co,1-al*A;a0,a1,a2=1+al/A,-2*co,1-al/A
    sos=np.array([b0/a0,b1/a0,b2/a0,1.,a1/a0,a2/a0],dtype=np.float64)
    if np.max(np.abs(np.roots(sos[3:])))>=1:raise ValueError('filtro instavel')
    return sos
def normalize_params(bands,sr,ceiling_dbfs):
    cfg=validate_bands(bands,sr);ceil=None if ceiling_dbfs is None else _num(ceiling_dbfs,-12,-.1,'teto amostral')
    return cfg,ceil
def process(samples,sr,bands,ceiling_dbfs=-1):
    x=audio_matrix(samples,sr);cfg,ceil=normalize_params(bands,sr,ceiling_dbfs)
    before=float(np.max(np.abs(x)));sos=[_peaking(b,sr) for b in cfg if b['gain_db']!=0]
    y=signal.sosfilt(np.asarray(sos),x,axis=0) if sos else x.copy()
    peak=float(np.max(np.abs(y)));gain=1.0
    if ceil is not None and peak>10**(ceil/20):
        gain=10**(ceil/20)/peak;y=y*gain
    if not np.all(np.isfinite(y)):raise RuntimeError('resultado nao finito')
    return y,{'schema':'orfeu.hybrid.eq3/1','bands':cfg,'sample_rate':sr,'frames':x.shape[0],'channels':x.shape[1],'sample_peak_before':before,'sample_peak_after_eq':peak,'sample_peak_after':float(np.max(np.abs(y))),'ceiling_dbfs':ceil,'global_attenuation_db':20*math.log10(gain),'active_filters':len(sos),'engine':'scipy SOS CPU peaking EQ (RBJ)','true_peak_certified':False,'dynamic_multiband_compressor':False,'training':False,'generative':False}
