import base64,hashlib,re,math
import numpy as np
MAX_S=12
def decode(v):
    if type(v) is not dict or set(v)!={'pcm16_b64','sr','channels'}:raise ValueError('PCM16 schema')
    sr=v['sr'];ch=v['channels'];b=v['pcm16_b64']
    if type(sr) is not int or not 8000<=sr<=48000 or ch not in (1,2) or type(b) is not str or len(b)>3100000:raise ValueError('PCM limits')
    raw=base64.b64decode(b,validate=True)
    if len(raw)%(ch*2) or not sr*.08<=len(raw)//(ch*2)<=sr*MAX_S:raise ValueError('PCM length')
    return np.frombuffer(raw,dtype='<i2').reshape(-1,ch).astype(np.float32)/32768,sr,hashlib.sha256(raw).hexdigest()
def encode_f32(x):
    return {'sample_format':'float32le','frames':len(x),'data_b64':base64.b64encode(np.asarray(x,dtype='<f4').tobytes()).decode('ascii')}
def resample(x,src,dst):
    if src==dst:return x
    # lowpass before downsample, windowed sinc on original samples
    if dst<src:
        cutoff=dst/src*.45
        z=np.arange(-32,33,dtype=float);k=2*cutoff*np.sinc(2*cutoff*z)*np.hanning(65);k/=k.sum()
        x=np.convolve(x,k,mode='same')
    return np.interp(np.arange(int(len(x)*dst/src))*src/dst,np.arange(len(x)),x)
def trim(x,sr):
    n=max(1,int(sr*.01));used=len(x)//n*n
    if not used:return x
    rms=np.sqrt(np.mean(x[:used].reshape(-1,n)**2,axis=1))
    sel=np.flatnonzero(rms>max(.001,float(rms.max())*.06))
    return x if not len(sel) else x[sel[0]*n:min(len(x),(sel[-1]+1)*n)]
def f0(x,sr):
    frame=int(sr*.045);hop=frame//2;lo=max(2,int(sr/450));hi=int(sr/65);vs=[]
    for s in range(0,len(x)-frame+1,hop):
        y=x[s:s+frame].astype(float);y-=y.mean()
        if np.sqrt(np.mean(y*y))<.005:continue
        a=np.fft.irfft(np.abs(np.fft.rfft(y,2*frame))**2,2*frame)[:frame]
        if a[0]<=1e-10:continue
        a=a/a[0]
        peaks=np.flatnonzero((a[lo:hi]>=a[lo-1:hi-1])&(a[lo:hi]>=a[lo+1:hi+1]))+lo
        if len(peaks):
            mx=float(np.max(a[peaks]));qualified=peaks[a[peaks]>=max(.40,mx*.90)]
            if len(qualified):vs.append(sr/float(qualified[0]))
    return (round(float(np.median(vs)),2) if vs else None,len(vs))
def spectrum(x,sr):
    # average normalized frame band energy: timbre proxy, not speaker embedding
    n=256;hop=128;edges=[0,125,250,500,1000,2000,3000,sr/2+1]
    f=np.fft.rfftfreq(n,1/sr);ss=[]
    for s in range(0,len(x)-n+1,hop):
        y=x[s:s+n]*np.hanning(n);p=np.abs(np.fft.rfft(y))**2
        if p.sum()<1e-9:continue
        b=np.array([p[(f>=a)&(f<b)].sum() for a,b in zip(edges,edges[1:])]);ss.append(b/max(1e-12,b.sum()))
    if not ss:return None
    return np.mean(ss,axis=0)
def tokens(s):return re.findall(r'\w+',s.casefold(),flags=re.UNICODE)
def wer(a,b):
    a,b=tokens(a),tokens(b)
    if not a:return None
    d=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        n=[i]
        for j,y in enumerate(b,1):n.append(min(d[j]+1,n[-1]+1,d[j-1]+(x!=y)))
        d=n
    return d[-1]/len(a)
def assess(a,b,expected,observed,independent_asr=False):
    ar,sra,ha=decode(a);br,srb,hb=decode(b);sr=8000
    if type(expected) is not str or type(observed) is not str or max(len(expected),len(observed))>6000 or type(independent_asr) is not bool:raise ValueError('transcript schema')
    x=trim(resample(ar.mean(axis=1),sra,sr),sr);y=trim(resample(br.mean(axis=1),srb,sr),sr)
    dur_a=len(ar)/sra;dur_b=len(br)/srb;ratio=dur_b/dur_a
    en_a=float(np.sqrt(np.mean(x*x)));en_b=float(np.sqrt(np.mean(y*y)))
    cor=None;lag=None
    if min(en_a,en_b)>.001:
        # bounded lag cross correlation, then compute actual overlap Pearson
        n=1<<int(math.ceil(math.log2(len(x)+len(y))))
        cc=np.fft.irfft(np.conj(np.fft.rfft(x,n))*np.fft.rfft(y,n),n)
        lim=min(sr//4,min(len(x),len(y))//3);ls=np.arange(-lim,lim+1)
        idx=int(ls[np.argmax(cc[ls%n])]);u=x[max(0,-idx):min(len(x),len(y)-idx)];v=y[max(0,idx):min(len(y),len(x)+idx)]
        if len(u)>=sr*.08:
            u=u-u.mean();v=v-v.mean();den=np.linalg.norm(u)*np.linalg.norm(v)
            cor=round(float(np.dot(u,v)/den),6) if den>1e-8 else None;lag=round(idx/sr,6)
    p1,k1=f0(x,sr);p2,k2=f0(y,sr)
    fdelta=abs(12*math.log2(p2/p1)) if p1 and p2 else None
    a1,a2=spectrum(x,sr),spectrum(y,sr)
    sim=round(float(np.dot(a1,a2)/max(1e-12,np.linalg.norm(a1)*np.linalg.norm(a2))),6) if a1 is not None and a2 is not None else None
    w=wer(expected,observed);same=ha==hb and sra==srb and ar.shape==br.shape
    reasons=[]
    if min(en_a,en_b)<=.001:reasons.append('silencio')
    if not .70<=ratio<=1.43:reasons.append('duracao')
    if fdelta is None or min(k1,k2)<2:reasons.append('f0_insuficiente')
    elif fdelta>3:reasons.append('f0_distante')
    if sim is None or sim<.80:reasons.append('timbre_proxy')
    if not independent_asr or w is None:reasons.append('asr_independente_ausente')
    elif w>.15:reasons.append('inteligibilidade')
    if same:status='identico_pcm'
    elif reasons:status='reprovado_ou_insuficiente'
    else:status='candidato_escuta'
    return {'status':status,'sha_pcm_ref':ha,'sha_pcm_candidato':hb,'duracao_ref_s':round(dur_a,6),'duracao_candidato_s':round(dur_b,6),'razao_duracao':round(ratio,6),'correlacao_alinhada':cor,'atraso_s':lag,'f0_ref_hz':p1,'f0_candidato_hz':p2,'f0_delta_semitons':round(fdelta,4) if fdelta is not None else None,'quadros_f0_ref':k1,'quadros_f0_candidato':k2,'timbre_proxy_sim':sim,'wer_transcricao_fornecida':round(w,6) if w is not None else None,'asr_independente_declarado':independent_asr,'clipping_ref':float(np.mean(np.abs(ar)>=.999)),'clipping_candidato':float(np.mean(np.abs(br)>=.999)),'motivos':reasons,'identidade_certificada':False,'fidelidade_certificada':False,'escuta_humana_necessaria':True}

