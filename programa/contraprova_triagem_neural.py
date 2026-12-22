"""Contraprova independente: subgraves deliberados em sinais sintetizados."""
import json
import numpy as np
from triagem_neural import carregar, extrair, avaliar

def main():
    model=carregar()
    t=np.arange(20000)/16000.
    rng=np.random.default_rng(20261222)
    results={}
    for group in ["subgrave_intencional","oscilacao_indesejada"]:
        ct={"revisar_grave":0,"sem_alerta":0,"abster":0}
        for i in range(32):
            f=rng.uniform(36,62)
            tone=.055*np.sin(2*np.pi*245*t)+.045*np.sin(2*np.pi*415*t)
            bass=.12*np.sin(2*np.pi*f*t)
            if group=="subgrave_intencional":
                # Dynamic bass with a tonal envelope, not an injected defect.
                y=tone+bass*(.2+.8*np.sin(2*np.pi*2*t)**2)
            else:
                y=tone+rng.uniform(.020,.050)*np.sin(2*np.pi*rng.uniform(23,32)*t+rng.uniform(0,6.28))*(1+.15*np.sin(2*np.pi*rng.uniform(.5,1.2)*t))
            r=avaliar(extrair(y,16000),model)
            ct[r["estado"]]+=1
        results[group]=ct
    print(json.dumps({"promover":False,"grupos":results,"total":64,"treino_nesta_prova":False},indent=2))
if __name__=="__main__":main()
