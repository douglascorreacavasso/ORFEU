"""Prova reproduzível Windows/Linux, sem áudio externo, modelos de terceiros ou treino online."""
import json
from pathlib import Path
import sys
import numpy as np
from triagem_neural import MODEL, extrair, backward_train, carregar, avaliar

def sample(family,i):
    rng=np.random.default_rng(8200+791*family+i)
    t=np.arange(20000)/16000.
    f0=rng.uniform(90,390)
    if family==0:y=np.sin(2*np.pi*f0*t)
    elif family==1:y=(sum(np.sin(2*np.pi*f0*k*t)/k for k in [1,2,3,4]))
    elif family==2:y=np.sin(2*np.pi*f0*t)*np.sin(2*np.pi*4*t)
    elif family==3:y=np.sign(np.sin(2*np.pi*f0*t))*.8
    elif family==4:y=np.sin(2*np.pi*(f0*t + 40*t*t))
    elif family==5:y=(np.sin(2*np.pi*f0*t)+np.sin(2*np.pi*(f0+6)*t))*.5
    else:y=(np.exp(-2*t)*np.sin(2*np.pi*f0*t)+rng.normal(0,.18,len(t)))
    y=(rng.uniform(.04,.18))*y
    # Some clean samples intentionally include bass near the cutoff.
    if i%5==0:y+=rng.uniform(.01,.075)*np.sin(2*np.pi*rng.uniform(54,80)*t)
    if i%8==0:y+=rng.uniform(.008,.035)*np.sin(2*np.pi*rng.uniform(25,50)*t)*(np.sin(2*np.pi*2*t)**2)
    label=i%2
    if label:
        q=rng.uniform(21,43)
        y+=rng.uniform(.032,.098)*np.sin(2*np.pi*q*t+rng.uniform(0,2*np.pi))
    return extrair(y,16000),label

def collect(families,n):
    return [(sample(f,i),f) for f in families for i in range(n)]
def score(x,y,label):
    pred=np.asarray(x); truth=np.asarray(y)
    return dict(acertos=int(np.sum(pred==truth)),total=len(y),erro_fp=int(np.sum((pred==1)&(truth==0))),
                erro_fn=int(np.sum((pred==0)&(truth==1))),metodo=label)

def main():
    tr=collect([0,1,2,3],64); ho=collect([4,5,6],40)
    x=np.array([a for (a,y),_ in tr]); y=np.array([y for (a,y),_ in tr])
    xs=np.array([a for (a,y),_ in ho]); ys=np.array([y for (a,y),_ in ho])
    model,losses=backward_train(x,y)
    assert losses[1]<losses[0] and losses[1]<.45
    mjson=json.dumps(model,ensure_ascii=True,separators=(",",":"),allow_nan=False)+"\n"
    if "--freeze-synth" in sys.argv:MODEL.write_text(mjson,"utf8")
    # Read the actual installed-format JSON. The checked-in weights are fixed.
    m=carregar()
    # Strong, training-calibrated comparator: optimize single threshold for four absolute band summaries.
    candidates=[]
    for band in ((0,1,2),(0,1),(1,),(1,2)):
        b=x[:,band].sum(axis=1)
        for t in np.linspace(0,1,201):
            candidates.append((int(np.sum((b>=t)==y)),band,float(t)))
    _,band,thr=max(candidates)
    rule=(xs[:,band].sum(axis=1)>=thr).astype(int)
    raw=[avaliar(a,m) for a in xs]
    full=[int(r["escore_nao_calibrado"]>=.5) for r in raw]
    supported=[r["estado"]!="abster" for r in raw]
    selected=[full[i] if supported[i] else int(rule[i]) for i in range(len(raw))]
    rows=[score(np.zeros(len(ys),dtype=int),ys,"majoritario"),score(rule,ys,"limiar_calibrado"),
          score(full,ys,"mlp_sem_abstencao"),score(selected,ys,"mlp_com_fallback_para_limiar")]
    # Abstention/unit adversarial check: strong out-of-range feature is not reported as confident.
    assert avaliar(np.ones(8)*100,m)["estado"]=="abster"
    try:extrair(np.zeros(16000),16000)
    except ValueError:pass
    else:raise AssertionError("silêncio deveria ser recusado")
    by_family={str(f):[score(rule[i:i+40],ys[i:i+40],"baseline"),score(selected[i:i+40],ys[i:i+40],"mlp+regra")]
                for i,f in zip(range(0,120,40),[4,5,6])}
    payload=dict(treino=len(tr),holdout=len(ho),familias_treino=[0,1,2,3],familias_reserva=[4,5,6],
        perdas=losses,limiar=thr,bandas=band,resultados=rows,por_familia=by_family,
        mlp_abstencoes=len(raw)-sum(supported),pesos_replicaveis=MODEL.read_text("utf8")==mjson,
        promoveu=False,escopo="sinais sintéticos e triagem consultiva; sem efeito automático")
    print(json.dumps(payload,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
