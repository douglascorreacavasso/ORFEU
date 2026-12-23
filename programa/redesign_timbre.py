"""R6 author-created instrumental fixtures only. CPU MLP + learned additive timbre.
No voices, checkpoint downloads, external API, or arbitrary input paths.
"""
import hashlib, json
import numpy as np
RATE=24000
LABELS=('corda_sintetica','sopro_sintetico','sino_sintetico')
SPECTRA=np.array([[1,.65,.42,.24,.13,.07],[1,.07,.68,.04,.28,.03],[.36,1,.12,.58,.15,.31]])
DECAY=np.array([1.9,.5,5.0])
def specimen(label,note,seed):
    rng=np.random.default_rng(seed); d=.48; t=np.arange(round(RATE*d))/RATE
    f=440*2**((note-69)/12)
    amps=SPECTRA[label]*rng.uniform(.82,1.18,6)
    y=sum(a*np.sin(2*np.pi*f*(i+1)*t+rng.uniform(0,2*np.pi)) for i,a in enumerate(amps))
    y*=np.minimum(1,t/.025)*np.minimum(1,(d-t)/.035)*np.exp(-DECAY[label]*rng.uniform(.83,1.17)*t)
    y=.18*y/max(abs(y)) + rng.normal(0,.00045,len(t))
    return y
def describe(y):
    y=np.asarray(y,dtype=float)
    if y.ndim!=1 or len(y)!=round(RATE*.48) or not np.isfinite(y).all() or max(abs(y))>.95 or np.sqrt(np.mean(y*y))<.003:raise ValueError('sinal inadequado')
    p=abs(np.fft.rfft(y*np.hanning(len(y))))**2
    hz=np.fft.rfftfreq(len(y),1/RATE)
    # Fundamental from the harmonic comb; band candidates have energy at fundamental.
    candidates=np.flatnonzero((hz>=100)&(hz<=650)&(p>p.max()*.015))
    if not len(candidates):raise ValueError('sem fundamental')
    def energies(k):
        return np.array([p[max(0,k*j-3):k*j+4].sum() for j in range(1,7)])
    k=max(candidates,key=lambda k: energies(k).sum())
    e=energies(k); purity=e.sum()/p.sum()
    if purity<.83 or e[0]/e.sum()<.025:raise ValueError('mistura/ruído fora do suporte')
    rms=lambda v:np.sqrt(np.mean(v*v))
    decay=np.log((rms(y[1200:3600])+1e-8)/(rms(y[-3600:-1200])+1e-8))/.28
    return np.r_[np.sqrt(e/e.sum()),decay],float(hz[k])
def dataset(notes,seeds):
    a=[];b=[]
    for k in range(3):
        for n in notes:
            for s in seeds:
                x,_=describe(specimen(k,n,s+19*k+31*n));a.append(x);b.append(k)
    return np.array(a),np.array(b)
def fit():
    X,y=dataset([50,55,60,65,70,75],range(8)); Xc,yc=dataset([52,62,72],range(100,104))
    mu=X.mean(0); scale=np.maximum(X.std(0),.03); Z=(X-mu)/scale
    rng=np.random.default_rng(143); W=rng.normal(0,.15,(7,12)); V=rng.normal(0,.15,(12,3)); b=np.zeros(12);c=np.zeros(3)
    params=[W,b,V,c]; one=np.eye(3)[y]
    losses=[]
    for i in range(301):
        h=np.tanh(Z@W+b); z=h@V+c; p=np.exp(z-z.max(1,keepdims=True)); p/=p.sum(1,keepdims=True)
        if i in (0,100,300):losses.append(float(-np.mean(np.log(p[np.arange(len(y)),y]))))
        delta=(p-one)/len(y); dh=(delta@V.T)*(1-h*h)
        for w,g in zip(params,[Z.T@dh,dh.sum(0),h.T@delta,delta.sum(0)]):w-=.13*g
    cent=np.stack([X[y==k].mean(0) for k in range(3)])
    dist=lambda x,k:np.linalg.norm((x-cent[k])/scale)
    radius=[float(max(dist(x,k) for x in Xc[yc==k])*1.30) for k in range(3)]
    model=dict(mu=mu,scale=scale,W=W,b=b,V=V,c=c,cent=cent,radius=np.array(radius))
    return model,{'treino':len(y),'calibracao':len(yc),'loss':losses,'seed':143,'parametros':sum(q.size for q in params)}
def decision(y,m):
    try: x,pitch=describe(y)
    except ValueError as e:return {'estado':'abster','motivo':str(e)}
    z=np.tanh((x-m['mu'])/m['scale']@m['W']+m['b'])@m['V']+m['c']
    p=np.exp(z-z.max());p/=p.sum(); k=int(p.argmax())
    d=float(np.linalg.norm((x-m['cent'][k])/m['scale']))
    return {'estado':'aceito' if p[k]>=.9 and d<=m['radius'][k] else 'abster',
            'classe_candidata':LABELS[k],'escore_nao_calibrado':float(p[k]),'distancia':d,'raio':float(m['radius'][k]),'f0_hz':pitch}
def benchmark(m):
    cases=[]; conf=np.zeros((3,4),int); base=np.zeros((3,4),int)
    for k in range(3):
        for n in [53,58,63,68,73]:
            for s in range(200,206):
                signal=specimen(k,n,s+31*n+19*k); r=decision(signal,m)
                x,_=describe(signal); d=np.linalg.norm((x-m['cent'])/m['scale'],axis=1); c=int(d.argmin()); base[k,c if d[c]<=m['radius'][c] else 3]+=1
                col=LABELS.index(r['classe_candidata']) if r['estado']=='aceito' else 3
                conf[k,col]+=1
    for name,x in [('silencio',np.zeros(round(RATE*.48))),('ruido',np.random.default_rng(11).normal(0,.04,round(RATE*.48))),('duas_alturas',.5*(specimen(0,60,800)+specimen(1,65,801))),('recortado',np.ones(round(RATE*.48)))]:
        cases.append({'caso':name,**decision(x,m)})
    return {'holdout':int(conf.sum()),'acertos':int(conf[:,:3].trace()),'aceitos':int(conf[:,:3].sum()),'abstidos':int(conf[:,3].sum()),'matriz':conf.tolist(),'baseline_centroide':{'matriz':base.tolist(),'acertos':int(base[:,:3].trace()),'aceitos':int(base[:,:3].sum()),'abstidos':int(base[:,3].sum())},'mlp_em_sombra':True,'colunas':[*LABELS,'abster'],'fora':cases}
def synthesize(m,label,seed,bpm):
    k=LABELS.index(label); a=m['cent'][k,:6];decay=max(.1,m['cent'][k,6]);rng=np.random.default_rng(seed)
    dur=60/bpm; n=int(dur*RATE); t=np.arange(n)/RATE
    # Seeded original procedural melody, not a learned language/music model.
    notes=rng.choice([57,60,62,64,67,69,72],size=8).tolist(); notes[-1]=60
    parts=[]
    for note in notes:
        f=440*2**((note-69)/12)
        y=sum(v*np.sin(2*np.pi*f*(j+1)*t) for j,v in enumerate(a))
        y*=np.minimum(1,t/.025)*np.minimum(1,(dur-t)/.05)*np.exp(-decay*t)
        parts.append(.12*y/max(abs(y)))
    return np.concatenate(parts),RATE,notes
def run(seed,bpm,label):
    m,train=fit(); proof=benchmark(m)
    if proof['acertos']<72 or proof['aceitos']!=proof['acertos'] or any(x['estado']!='abster' for x in proof['fora']):raise RuntimeError('controle do modelo não passou')
    audio,s,notes=synthesize(m,label,seed,bpm)
    return audio,s,{'treino':train,'evidencia':proof,'classe':label,'notas':notes,'bpm':bpm,'pesos_sha256':hashlib.sha256(json.dumps({k:v.tolist() for k,v in m.items()},sort_keys=True).encode()).hexdigest(),'motor':'MLP CPU em sombra; sintetizador aditivo condicionado por centroide aprendido (baseline operacional)','escopo_modelo':'3 famílias sintéticas, sem voz, música procedural original','reproducao_automatica':False}
