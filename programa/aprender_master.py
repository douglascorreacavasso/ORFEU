"""Advisor experimental do ORFEU; aprende comparação de modos, não vozes nem áudio bruto."""
import argparse
import hashlib
import json
import math
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from qualidade_sonora import medir, processar
from qualidade_diagnostico import curva
from treino_local import salvar_atomic

VERSAO = "orfeu-master-memoria/1"
MODOS = ("uniformizar", "nivelar")
ALVO, TETO = -16.0, -1.5


def _q(x, p):
    v = sorted(x)
    return v[round(p * (len(v) - 1))] if v else None


def _hash(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _mom(ff, path):
    c=curva(ff,path)
    m=[p[1] for p in c["pontos"] if p[1] is not None]
    return c["duracao_medida"], None if len(m)<10 else _q(m,.9)-_q(m,.1)


def extrair(ff, caminho):
    """Usa as mesmas medições reais da aba Qualidade Sonora."""
    a=medir(ff,caminho);dur,faixa=_mom(ff,caminho)
    l,t=a["lufs"],a["true_peak"]
    if l is None or t is None or faixa is None or dur<4 or l < -45 or t > -.05:
        raise ValueError("Sinal fora do laboratório: curto, silencioso, sem medição ou próximo de saturação.")
    return {"lufs":l,"pico_dbtp":t,"faixa_momentanea":faixa,"duracao_s":dur,
            "folga_db": (TETO-t-.2)-(ALVO-l)}


def avaliar(ff, fonte, f, modo):
    with TemporaryDirectory(prefix="orfeu-master-treino-") as d:
        saida=Path(d)/"candidato.wav"
        r=processar(ff,fonte,saida,modo=modo,alvo=ALVO,teto=TETO)
        _,faixa=_mom(ff,saida)
        m=r["depois"];p,l=m["true_peak"],m["lufs"]
        if p is None or l is None or faixa is None:
            raise ValueError("Saída sem medição; não gera exemplo.")
        delta=abs(faixa-f["faixa_momentanea"])
        return {"erro_lufs":abs(l-ALVO),"pico_dbtp":p,"desvio_dinamica_lu":delta,
                "custo":abs(l-ALVO)+.4*delta+10*max(0.,p-TETO-.05)}


def _modelo_caminho(base):
    return Path(base)/"experiencias_master_v1.json"


def modelo(base):
    p=_modelo_caminho(base)
    if not p.exists(): return {"versao":VERSAO,"exemplos":[]}
    m=json.loads(p.read_text(encoding="utf-8"))
    if m.get("versao")!=VERSAO or not isinstance(m.get("exemplos"),list):
        raise ValueError("Banco de experiências incompatível; nada foi sobrescrito.")
    return m


def registrar(ff, caminho, grupo, base):
    """Executa dois modos nativos em saídas descartáveis e salva métricas por grupo."""
    if not isinstance(grupo,str) or not grupo.strip() or len(grupo)>100:
        raise ValueError("Informe uma família de sinais, não um nome de arquivo.")
    f=extrair(ff,caminho);p=Path(caminho)
    with p.open("rb") as fd: uid=hashlib.file_digest(fd,"sha256").hexdigest()
    m=modelo(base);g=_hash("familia-master:"+grupo.strip());exists=next((x for x in m["exemplos"] if x["id"]==uid),None)
    if exists:
        if exists["grupo"]!=g: raise ValueError("Mesmo arquivo já registrado em outro grupo.")
        return {"novo":False,"id":uid}
    if len(m["exemplos"])>=2000: raise ValueError("Limite laboratorial de dois mil exemplos.")
    cand={i:avaliar(ff,p,f,i) for i in MODOS}
    m["exemplos"].append({"id":uid,"grupo":g,"features":f,"resultados":cand})
    # Reutiliza a escrita atômica/checkpoint nativos da bancada de treino.
    salvar_atomic(_modelo_caminho(base),m)
    return {"novo":True,"id":uid,"resultados":cand}


def sugerir_medidas(f, m):
    if m.get("versao")!=VERSAO: raise ValueError("Versão de memória incompatível.")
    def dist(x):
        return math.hypot((f["folga_db"]-x["folga_db"])/8,(f["faixa_momentanea"]-x["faixa_momentanea"])/10,
                          (f["lufs"]-x["lufs"])/18)
    viz=[]; grupos=set()
    for d,_,x in sorted((dist(e["features"]),e["id"],e) for e in m["exemplos"]):
        if d>.95:break
        if x["grupo"] in grupos:continue
        grupos.add(x["grupo"])
        viz.append((1/(.15+d)**2,x))
        if len(viz)>=5:break
    if len(viz)<2:return {"estado":"abstencao","motivo":"não há dois grupos próximos","modo":"uniformizar"}
    estimado=sum(w*(x["resultados"]["uniformizar"]["custo"]-x["resultados"]["nivelar"]["custo"]) for w,x in viz)/sum(w for w,_ in viz)
    if estimado<.4:return {"estado":"sem_troca","modo":"uniformizar","ganho_estimado":estimado}
    return {"estado":"revisar_previa","modo":"nivelar","ganho_estimado":estimado,
            "grupos":len(viz),"aviso":"Sugestão apenas. Compare a prévia, especialmente os transientes."}


def sugerir(ff,caminho,m):
    try: f=extrair(ff,caminho)
    except ValueError as e:return {"estado":"abstencao","motivo":str(e),"modo":"uniformizar"}
    return sugerir_medidas(f,m)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--banco",type=Path,required=True,help="Pasta de experiências isolada")
    p.add_argument("--ffmpeg",default=shutil.which("ffmpeg"))
    op=p.add_mutually_exclusive_group(required=True)
    op.add_argument("--aprender",nargs=2,metavar=("AUDIO","FAMILIA"))
    op.add_argument("--sugerir",metavar="AUDIO")
    a=p.parse_args()
    if not a.ffmpeg:p.error("FFmpeg não encontrado.")
    print(json.dumps(registrar(a.ffmpeg,*a.aprender,a.banco) if a.aprender else sugerir(a.ffmpeg,a.sugerir,modelo(a.banco)),ensure_ascii=False,allow_nan=False))


if __name__=="__main__": main()
