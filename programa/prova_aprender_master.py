"""Tons de bancada próprios, sem melodias externas, voz ou dados de pessoas."""
import argparse
import array
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import random
import shutil
from statistics import mean
import sys
from tempfile import TemporaryDirectory
import wave
from aprender_master import avaliar, extrair, modelo, registrar, sugerir_medidas, MODOS

FAMS={"treino":["seno","harmonicos","quadrado","batimento"],"teste":["triangular","chirp","ruido_filtrado"]}
PERFIS=("uniforme","picos","blocos","rajadas")
RATE=24000
DUR=7


def criar(path,familia,perfil,taxa=RATE):
    rng=random.Random(20261222);f=440; br=0.; x=array.array('h')
    for i in range(taxa*DUR):
        t=i/taxa;fr=2*math.pi*f*t;w=math.sin(fr)
        if familia=="harmonicos": v=.73*w+.22*math.sin(2*fr)+.05*math.sin(3*fr)
        elif familia=="quadrado":v=.72*math.tanh(3*w)
        elif familia=="batimento":v=.52*(w+math.sin(fr*1.018))
        elif familia=="triangular":v=math.asin(w)*.58
        elif familia=="chirp":v=math.sin(2*math.pi*(130*t+27*t*t))
        elif familia=="ruido_filtrado":
            br=br*.55+rng.uniform(-.45,.45);v=br
        else:v=w
        if perfil=="uniforme":amp=.22
        elif perfil=="picos":
            frac=t%1.43;amp=.055 + .86*math.exp(-(frac/.018)**2)
        elif perfil=="blocos":amp=.07 if int(t*1.1)%2==0 else .39
        else:
            frac=t%1.18;amp=.05+.62*max(0,1-abs(frac-.65)/.16)
        # Rampas nas bordas; sem clipping intencional no conjunto elegível.
        v=max(-.96,min(.96,v*amp*min(1,t/.01,(DUR-t)/.015)))
        x.append(round(v*32767))
    if sys.byteorder!="little":x.byteswap()
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(taxa);w.writeframes(x.tobytes())


def principal(out,ff):
    with TemporaryDirectory(prefix="orfeu-prova-master-") as d:
        d=Path(d)
        for f in FAMS["treino"]:
            for p in PERFIS:
                src=d/f"{f}-{p}.wav";criar(src,f,p);registrar(ff,src,f,d/"dados")
        m=modelo(d/"dados")
        def _caso(par):
            f,p=par
            src=d/f"{f}-{p}.wav";criar(src,f,p)
            x=extrair(ff,src);r={i:avaliar(ff,src,x,i) for i in MODOS}
            pred=sugerir_medidas(x,m)
            regra="nivelar" if x['folga_db']<-1.5 and x['faixa_momentanea']>2.5 else "uniformizar"
            return {"familia":f,"perfil":p,"medidas":x,"resultados":r,"candidato":pred,"regra":regra}
        with ThreadPoolExecutor(max_workers=3) as ex:r=list(ex.map(_caso,[(f,p) for f in FAMS["teste"] for p in PERFIS]))
        assert set(FAMS['treino']).isdisjoint(FAMS['teste']) and len(r)==12 and len(m['exemplos'])==16
        por=lambda mode:{k:mean(z["resultados"][mode(z)][k] for z in r) for k in ("erro_lufs","desvio_dinamica_lu","custo")}
        compara={"nativo_uniformizar":por(lambda z:"uniformizar"),"regra_forte_folga_dinamica":por(lambda z:z["regra"]),
                 "memoria":por(lambda z:z["candidato"]["modo"]),
                 "oraculo_executa_os_dois":por(lambda z:min(MODOS,key=lambda i:z["resultados"][i]["custo"]))}
        rel={"escopo":"tons sintéticos próprios; custo = erro do alvo LUFS + 0,4 × mudança de dinâmica + penalidade de pico",
             "grupos":FAMS,"pares_treino":len(m["exemplos"]),"pares_teste":len(r),"comparacao":compara,
             "abstencoes":sum(z["candidato"]["estado"]=="abstencao" for z in r),
             "nivelar_escolhido":sum(z["candidato"]["modo"]=="nivelar" for z in r),
             "violacoes_pico":sum(z["resultados"][z["candidato"]["modo"]]["pico_dbtp"]>-1.45 for z in r),"casos":r}
    out.mkdir(parents=True,exist_ok=True)
    (out/"resultado.json").write_text(json.dumps(rel,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (out/"memoria-sintetica.json").write_text(json.dumps(m,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in rel.items() if k!="casos"},ensure_ascii=False,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("saida",type=Path);p.add_argument("--ffmpeg",default=shutil.which("ffmpeg"));a=p.parse_args()
    if not a.ffmpeg:p.error("FFmpeg não encontrado")
    principal(a.saida,a.ffmpeg)
