"""Analytical voice diagnostics only. No synthesis, no voice identity claims."""
import numpy as np, math
from audio_core import decode,resample,f0,spectrum,tokens

SR=8000
def aud(v):
    a,s,h=decode(v);return resample(a.mean(axis=1),s,SR).astype(float),h
def fmt(x):
    return None if x is None or not math.isfinite(float(x)) else round(float(x),6)
def features(x):
    if x is None or len(x)==0:return None
    rms=float(np.sqrt(np.mean(x*x)));active=rms>=.001
    p,n=f0(x,SR) if active else (None,0)
    spec=spectrum(x,SR) if active else None
    return {'duration_s':round(len(x)/SR,6),'rms':fmt(rms),'rms_dbfs':fmt(20*math.log10(max(rms,1e-9))),
            'f0_hz':p,'voiced_frames':n,'spectral_bands':None if spec is None else [fmt(v) for v in spec],
            'active':active,'clip_fraction':fmt(np.mean(np.abs(x)>=.999))}
def delta(a,b):
    if a is None or b is None:return {'f0_delta_st':None,'rms_delta_db':None,'timbre_cosine':None}
    p,q=a['f0_hz'],b['f0_hz'];u,v=a['spectral_bands'],b['spectral_bands']
    return {'f0_delta_st':fmt(12*math.log2(q/p)) if p and q else None,'rms_delta_db':fmt(b['rms_dbfs']-a['rms_dbfs']) if a['active'] and b['active'] else None,
            'timbre_cosine':fmt(np.dot(u,v)/max(1e-12,np.linalg.norm(u)*np.linalg.norm(v))) if u is not None and v is not None else None}
def windows(x,y,step):
    if type(step) not in (float,int) or not .25<=step<=1:raise ValueError('janela de 0.25 a 1 s')
    n=int(SR*step);rows=[]
    for i in range(0,max(len(x),len(y)),n):
        a=features(x[i:i+n]);b=features(y[i:i+n])
        st='ambos' if a and b else ('so_referencia' if a else 'so_candidato')
        rows.append({'inicio_s':fmt(i/SR),'fim_ref_s':fmt(min(i+n,len(x))/SR) if a else None,
                     'fim_candidato_s':fmt(min(i+n,len(y))/SR) if b else None,'presenca':st,'referencia':a,'candidato':b,**delta(a,b)})
    for r in rows:
        a,b=r['referencia'],r['candidato']
        da,db=(a['duration_s'] if a else 0),(b['duration_s'] if b else 0)
        r['sobreposicao_s']=fmt(min(da,db));r['sem_par_s']=fmt(abs(da-db))
    paired=[r for r in rows if r['referencia'] and r['candidato'] and (r['referencia']['active'] or r['candidato']['active'])]
    def worst(k,func):
        v=[r[k] for r in paired if r[k] is not None]
        return fmt(func(v)) if v else None
    return {'status':'comparado','janelas':rows,'n_janelas':len(rows),'janelas_sem_par':sum(r['presenca']!='ambos' for r in rows),'duracao_ref_s':len(x)/SR,'duracao_cand_s':len(y)/SR,'segundos_sem_par':fmt(sum(r['sem_par_s'] for r in rows)),
            'f0_pior_janela_abs_st':worst('f0_delta_st',lambda v:max(map(abs,v))),'timbre_pior_janela':worst('timbre_cosine',min),'rms_pior_janela_abs_db':worst('rms_delta_db',lambda v:max(map(abs,v))),
            'janelas_fala_sem_medida':sum(any(r[k] is None for k in ('f0_delta_st','timbre_cosine','rms_delta_db')) for r in paired),'identidade_certificada':False}
def frame_features(x):
    n=320;hop=320;freq=np.fft.rfftfreq(n,1/SR);edges=(0,250,500,1000,2000,3000,4001)
    frames=[]
    for i in range(0,len(x),hop):
        a=x[i:i+n];r=float(np.sqrt(np.mean(a*a)));a=np.pad(a,(0,n-len(a)))
        spec=np.abs(np.fft.rfft(a*np.hanning(n)))**2
        b=np.array([spec[(freq>=l)&(freq<h)].sum() for l,h in zip(edges,edges[1:])])
        frames.append(np.concatenate(([min(1,max(0,(20*math.log10(max(r,1e-9))+60)/60))],b/max(1e-12,b.sum()))))
    return np.array(frames)
def dtw(x,y):
    if min(np.sqrt(np.mean(x*x)),np.sqrt(np.mean(y*y)))<.001: return {'status':'atividade_insuficiente','custo_medio':None,'caminho':[],'identidade_certificada':False}
    a,b=frame_features(x),frame_features(y);n,m=len(a),len(b)
    cost=np.linalg.norm(a[:,None,:]-b[None,:,:],axis=2);d=np.full((n+1,m+1),np.inf);d[0,0]=0;back=np.zeros((n,m),np.uint8)
    for i in range(n):
        for j in range(m):
            opts=(d[i,j],d[i,j+1]+.04,d[i+1,j]+.04);k=int(np.argmin(opts));d[i+1,j+1]=cost[i,j]+opts[k];back[i,j]=k
    path=[];i,j=n-1,m-1
    while i>=0 and j>=0:
        path.append((i,j));k=int(back[i,j]);i-=k!=2;j-=k!=1
    path.reverse()
    anchor=np.array([j*.04-i*.04 for i,j in path])
    return {'status':'alinhado','custo_medio':fmt(d[n,m]/len(path)),'caminho':[[fmt(i*.04),fmt(j*.04)] for i,j in path],
            'atraso_mediano_s':fmt(np.median(anchor)),'atraso_abs_p90_s':fmt(np.percentile(np.abs(anchor),90)),
            'duracao_ref_s':len(x)/SR,'duracao_cand_s':len(y)/SR,'passos':len(path),'identidade_certificada':False}
def edit_alignment(a,b):
    n,m=len(a),len(b);d=np.empty((n+1,m+1),np.int32);d[:,0]=np.arange(n+1);d[0,:]=np.arange(m+1);back=np.zeros((n+1,m+1),np.uint8)
    back[1:,0]=1;back[0,1:]=2
    for i in range(1,n+1):
        for j in range(1,m+1):
            options=(int(d[i-1,j-1])+(a[i-1]!=b[j-1]),int(d[i-1,j])+1,int(d[i,j-1])+1);k=min(range(3),key=options.__getitem__);d[i,j]=options[k];back[i,j]=k
    i,j=n,m;ops=[]
    while i or j:
        k=int(back[i,j])
        if k==0:ops.append({'op':'igual' if a[i-1]==b[j-1] else 'substituicao','ref':a[i-1],'cand':b[j-1]});i-=1;j-=1
        elif k==1:ops.append({'op':'omissao','ref':a[i-1],'cand':None});i-=1
        else:ops.append({'op':'insercao','ref':None,'cand':b[j-1]});j-=1
    return int(d[n,m]),list(reversed(ops))
def intelligibility(expected,observed,independent):
    if type(expected) is not str or type(observed) is not str or max(len(expected),len(observed))>600 or type(independent) is not bool:raise ValueError('transcricoes max 600 caracteres')
    a,b=tokens(expected),tokens(observed)
    if not a:raise ValueError('texto esperado vazio')
    dist,ops=edit_alignment(a,b)
    # CER dynamic row, no phoneme analysis from text alone.
    aa=''.join(a);bb=''.join(b);p=list(range(len(bb)+1))
    for i,x in enumerate(aa,1):
        t=[i]
        for j,y in enumerate(bb,1):t.append(min(t[-1]+1,p[j]+1,p[j-1]+(x!=y)))
        p=t
    return {'status':'medido' if independent else 'independente_nao_confirmada','wer':fmt(dist/len(a)),'cer':fmt(p[-1]/len(aa)),'operacoes':ops,
            'fonemas_verificados':False,'asr_independente_declarado':independent,'identidade_certificada':False}
def gate(e):
    fields={'wer':.15,'f0_delta_abs_st':3,'timbre_cosseno':.8,'razao_duracao':1,'dtw_custo':.35,'janelas_sem_par':0,'clipping_max':.005,'f0_pior_janela_abs_st':3,'timbre_pior_janela':.75,'rms_pior_janela_abs_db':8,'segundos_sem_par':.18,'janelas_fala_sem_medida':0}
    if type(e['medidas']) is not dict or set(e['medidas'])!=set(fields) or type(e['asr_independente_declarado']) is not bool or e['feedback_humano'] not in ('reprovado','pendente','aprovado_para_escuta') or type(e['origem']) is not str or not e['origem']:raise ValueError('contrato gate')
    m=e['medidas'];reasons=[]
    for k,v in m.items():
        if v is not None and (type(v) not in (int,float) or not math.isfinite(v) or v<0):raise ValueError('metrica')
        if v is None:reasons.append(k+'_ausente')
    if e['feedback_humano']=='reprovado':reasons.append('veto_humano')
    if not e['asr_independente_declarado']:reasons.append('asr_independente_ausente')
    for k,ok in [('wer',lambda v:v<=.15),('f0_delta_abs_st',lambda v:v<=3),('timbre_cosseno',lambda v:.8<=v<=1.00001),('razao_duracao',lambda v:.85<=v<=1.18),('dtw_custo',lambda v:v<=.35),('janelas_sem_par',lambda v:v==0),('clipping_max',lambda v:v<=.005),('f0_pior_janela_abs_st',lambda v:v<=3),('timbre_pior_janela',lambda v:.75<=v<=1.00001),('rms_pior_janela_abs_db',lambda v:v<=8),('segundos_sem_par',lambda v:v<=.18),('janelas_fala_sem_medida',lambda v:v==0)]:
        if m[k] is not None and not ok(m[k]):reasons.append(k+'_fora_limite')
    return {'status':'reprovado' if reasons else 'candidato_escuta','motivos':reasons,'promocao_permitida':False,'identidade_certificada':False,'fidelidade_certificada':False,'limites':'heuristicos_pending_calibracao','escuta_humana_necessaria':True}
def execute(mode,e):
    try:
        keys={'janelas':{'referencia','candidato','janela_s','autorizado'},'dtw':{'referencia','candidato','autorizado'},'pitch':{'referencia','candidato','autorizado'},'timbre':{'referencia','candidato','autorizado'},'texto':{'texto_esperado','texto_asr','asr_independente_declarado','autorizado'},'gate':{'medidas','asr_independente_declarado','feedback_humano','origem','autorizado'}}[mode]
        if type(e) is not dict or set(e)!=keys or e['autorizado'] is not True:raise ValueError('entrada/autorizacao')
        if mode=='texto':return intelligibility(e['texto_esperado'],e['texto_asr'],e['asr_independente_declarado'])
        if mode=='gate':return gate(e)
        x,h=aud(e['referencia']);y,g=aud(e['candidato'])
        if mode=='janelas':out=windows(x,y,e['janela_s'])
        elif mode=='dtw':out=dtw(x,y)
        else:
            a,b=features(x),features(y);d=delta(a,b)
            if mode=='pitch':out={'status':'medido' if d['f0_delta_st'] is not None else 'insuficiente','f0_ref_hz':a['f0_hz'],'f0_cand_hz':b['f0_hz'],'delta_st':d['f0_delta_st'],'quadros_ref':a['voiced_frames'],'quadros_cand':b['voiced_frames']}
            else:out={'status':'medido' if d['timbre_cosine'] is not None else 'insuficiente','bandas_ref':a['spectral_bands'],'bandas_cand':b['spectral_bands'],'cosseno':d['timbre_cosine'],'representacao':'energia_spectral_proxy_nao_identidade'}
            out['identidade_certificada']=False
        out.update(sha_pcm_ref=h,sha_pcm_candidato=g)
        return out
    except (ValueError,TypeError,OverflowError,KeyError,IndexError) as x:return {'erro':str(x),'identidade_certificada':False}
