import numpy as np,csv,sys,collections
z=np.load('banco_instrumentos/baixados/treino.npz');X=z['e'].astype('f4');Y=z['y'];K=z['k'];CL=[str(c) for c in z['cl']]
q=np.arange(132,277);MT=lambda E:np.hstack([E[:,:1024],E[:,1046:][:,q],E[:,1024:1046]]);X=MT(X)
m=X.mean(0);s=X.std(0)+.05;X=(X-m)/s;r=np.random.default_rng(0);k,h=X.shape[1],192
def treina(X,Y,ep=14,seed=0):
    r=np.random.default_rng(seed);W=[r.normal(size=(k,h))*np.sqrt(2/k),np.zeros(h),r.normal(size=(h,len(CL)))*.05,np.full(len(CL),-2.)];W=[w.astype('f4') for w in W];M=[0*w for w in W];V=[0*w for w in W];t=0;n=len(X);T=ep*(n//256)
    for e in range(ep):
        o=r.permutation(n)
        for a in range(0,n-255,256):
            i=o[a:a+256];x=X[i]*(r.random((256,k))>.25)/.75+.1*r.normal(size=(256,k)).astype('f4');y=Y[i]*.96+.01;H=np.maximum(x@W[0]+W[1],0);D=(r.random(H.shape)>.3)/.7;H=H*D;p=1/(1+np.exp(-(H@W[2]+W[3])));g=(p-y)/256;gh=(g@W[2].T)*(H>0)*D
            G=[x.T@gh+2e-5*W[0],gh.sum(0),H.T@g+2e-5*W[2],g.sum(0)];t+=1;lr=.002*.5*(1+np.cos(np.pi*t/T))
            for j in range(4):M[j]=.9*M[j]+.1*G[j];V[j]=.999*V[j]+.001*G[j]**2;W[j]=(W[j]-lr*(M[j]/(1-.9**t))/(np.sqrt(V[j]/(1-.999**t))+1e-7)).astype('f4')
    return W
f=lambda W,X:1/(1+np.exp(-(np.maximum(X@W[0]+W[1],0)@W[2]+W[3])))
W=treina(X.astype('f4'),Y)
t=np.load('banco_instrumentos/baixados/teste.npz');XT=t['e'].astype('f4');XT=(MT(XT)-m)/s;P=f(W,XT);YT=t['y'];KT=t['k']
vv,gg=CL.index('violao'),CL.index('guitarra')
print('por janela, instrumentos nunca vistos: acerto do primeiro lugar',round(float(np.mean(YT[np.arange(len(P)),P.argmax(1)]>0)),3))
for n in sorted(set(KT)):
    i=KT==n;c=collections.Counter(CL[a] for a in P[i].argmax(1));print(n,int(i.sum()),dict((a,round(b/i.sum(),2)) for a,b in c.most_common(4)),'| violao x guitarra:',round(float((P[i][:,vv]>P[i][:,gg]).mean()),2) if 'guitar' in n else '')

def aperta(W,R=56):
    U,S,Vt=np.linalg.svd(W[0],full_matrices=False);a=U[:,:R]*np.sqrt(S[:R]);b=np.sqrt(S[:R])[:,None]*Vt[:R];ea=abs(a).max(0)/127
    return np.round(a/ea).astype('i1'),ea.astype('f4'),b.astype('f2'),W[1].astype('f2'),W[2].astype('f2'),W[3].astype('f4')
def solta(z):return [(z[0]*z[1])@z[2].astype('f4'),z[3],z[4],z[5]]
def grava(W,f):
    z=aperta(W);np.savez_compressed(f,classes=np.array(CL),quais=q.astype('i2'),media=m.astype('f2'),desvio=s.astype('f2'),a=z[0],ea=z[1],b=z[2],b1=z[3],w2=z[4],b2=z[5]);return z
P2=f(solta(aperta(W)),XT);print('apertado',round(float(np.mean(YT[np.arange(len(P2)),P2.argmax(1)]>0)),3),'diferença média',float(abs(P-P2).mean()))
grava(W,'banco_instrumentos/baixados/cabeca_prova.npz')
# modelo final: tudo o que existe, inclusive o que ficou guardado para a prova
XA=np.vstack([X,XT]).astype('f4');YA=np.vstack([Y,YT]);W=treina(XA,YA,16,1)
grava(W,'programa/ouvido/cabeca.npz')
