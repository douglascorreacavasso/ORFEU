import sys,pickle,random,numpy as np,multiprocessing as mp,collections,os
os.environ['OMP_NUM_THREADS']=os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path.insert(0,'programa')
from scipy.signal import fftconvolve,butter,sosfilt
JUNTA={'baixo_sint':'baixo','violino':'arcos','cordas':'arcos','viola_violoncelo':'arcos','trompete':'metais','trompa':'metais','trombone_tuba':'metais'}
raw=pickle.load(open('banco_instrumentos/baixados/banco.pkl','rb'));B=collections.defaultdict(lambda:collections.defaultdict(list))
for c,l in raw.items():
    for f,i,x in l:
        if 'shinyguitar/acoustic' in i:continue
        B[JUNTA.get(c,c)][f+':'+i].append(x)
CL=sorted(B);TESTE={'tonejs'}
INT={'nsynth:guitar_acoustic_014','nsynth:guitar_acoustic_021'}
def separado(k):return k.split(':')[0]=='tonejs' or k in RES
nsg=sorted(k for c in('violao','guitarra') for k in B[c] if k.startswith('nsynth'))
RES={k for k in nsg if k.startswith('nsynth:guitar_a')};RES=set(sorted(RES)[:2])|{sorted(k for k in nsg if 'electronic' in k)[0]}
CORDA={'violao','piano','harpa','piano_eletrico','mallets','cravo','banjo_sitar'}
def frase(c,teste,r,n):
    ks=[k for k in B[c] if separado(k)==teste]
    if not ks:return None,None
    fs=sorted({k.split(':')[0] for k in ks});f=r.choice(fs);k=r.choice([k for k in ks if k.startswith(f)]);notas=B[c][k];y=np.zeros(n+70000,'f4');t=r.randint(0,4000);passo=r.choice([1600,2400,3200,4800,8000,12000,24000])
    if len(notas)>12:a=r.randrange(len(notas)-8);notas=r.sample(notas,8) if r.random()<.5 else notas[a:a+9]
    mono=c in('gaita','flauta','palhetas','saxofone','metais','baixo') and r.random()<.8
    while t<n:
        q=1 if mono else r.choice([1,1,2,3,4,6]) if c!='bateria' else r.choice([1,1,2])
        for j in range(q):
            x=r.choice(notas).astype('f4')/32768*r.uniform(.4,1)
            if mono:x=x[:int(passo*r.uniform(.9,1.6))+400].copy();x[-300:]*=np.linspace(1,0,300)
            s=t+j*r.choice([0,0,160,400]);y[s:s+len(x)]+=x[:len(y)-s]
        t+=int(passo*r.choice([.5,1,1,1,2]))
    y=y[:n]
    if c=='guitarra' and r.random()<.6:
        y=np.tanh(y/(np.abs(y).max()+1e-6)*10**r.uniform(.2,1.9));y=sosfilt(butter(2,[80,r.uniform(3000,5500)],'band',fs=16000,output='sos'),y)
    return y.astype('f4'),k
def efeito(y,r):
    if r.random()<.6:
        m=int(16000*r.uniform(.15,1.2));h=np.random.default_rng(r.randrange(1<<30)).normal(size=m)*np.exp(-np.arange(m)/m*6.9);h/=np.sqrt((h**2).sum());y=y+r.uniform(.05,.5)*fftconvolve(y,h)[:len(y)]
    if r.random()<.6:
        S=np.fft.rfft(y);f=np.fft.rfftfreq(len(y),1/16000)+30;g=np.interp(np.log(f),np.log([30,150,500,1500,4000,8030]),[r.uniform(-7,7) for _ in range(6)]);y=np.fft.irfft(S*10**(g/20),len(y))
    if r.random()<.25:y=sosfilt(butter(4,r.uniform(3500,7000),fs=16000,output='sos'),y)
    return y.astype('f4')
def lote(a):
    seed,teste,qtd=a;import ouvido_r53 as O
    r=random.Random(seed);n=16000*5+400;E=[];Y=[];K=[]
    for _ in range(qtd):
        prim=r.choice(CL) if r.random()<.72 else r.choice(['violao','guitarra'])
        cs=[prim]+([r.choice([c for c in CL if c!=prim])] if r.random()<(.45 if not teste else .0) else [])+([r.choice(CL)] if r.random()<.12 and not teste else [])
        y=np.zeros(n,'f4');lab=np.zeros((5,len(CL)),'f4');par=[];nome=''
        for j,c in enumerate(dict.fromkeys(cs)):
            x,k=frase(c,teste,r,n)
            if x is None:continue
            nome=nome or k;x=efeito(x,r);x/=np.sqrt((x**2).mean())+1e-6;par.append((c,x*10**(-(r.uniform(-3,22) if j else 0)/20)))
        if not par:continue
        y=sum(p for _,p in par);
        for w in range(5):
            s=slice(w*15360,w*15360+15600);tot=np.sqrt((y[s]**2).mean())+1e-9
            for c,p in par:
                d=20*np.log10(np.sqrt((p[s]**2).mean())/tot+1e-9);lab[w,CL.index(c)]=1 if d>-11 else .5 if d>-17 else 0
        if r.random()<.5:y=y+np.random.default_rng(r.randrange(1<<30)).normal(size=n)*10**(-r.uniform(35,60)/20)
        y*=10**(-r.uniform(12,34)/20);e,c,v=O.escutar(y)
        ok=v[:5]>-50;E.append(np.hstack([e[:5],c[:5]])[ok]);Y.append(lab[ok]);K+= [nome]*int(ok.sum())
    return np.concatenate(E).astype('f2'),np.concatenate(Y),K
if __name__=='__main__':
    with mp.Pool(4) as p:
        for nome,t,m,s0 in(('treino',False,240,0),('teste',True,24,9000)):
            R=p.map(lote,[(s0+i,t,50) for i in range(m)],1);np.savez('banco_instrumentos/baixados/%s.npz'%nome,e=np.concatenate([r[0] for r in R]),y=np.concatenate([r[1] for r in R]),k=np.array(sum([r[2] for r in R],[])),cl=CL);print(nome,sum(len(r[1]) for r in R),flush=True)
