"""Régua experimental de triagem. Não estima identidade de pessoas nem treina pesos."""
import hashlib
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from persistencia_galeria import salvar_json

VERSION="triagem-v1"
MUSICAL=("voz_a","pt","instrumentos","voz_b")
# Limiares de engenharia iniciais, não calibrados em um corpus de canto.
LIMITS={"cobertura":.75,"harmonia_mix":.65,"ataques":.35,
        "texto":.75,"cobertura_vozeada":.65,"notas_50c":.70,
        "harmonia_base":.65,"ataques_base":.35,
        "grupos_preservados":.75,"grupos_alterados":.85}

def finite(v):
    return type(v) in (int,float) and math.isfinite(v)

def avaliar(kind,item,source_hash):
    tests=[]
    def check(code,value,rule,limit,advice):
        if not finite(value):status="inconclusivo"
        else:status="ok" if (value>=limit if rule==">=" else value<=limit) else "falha"
        tests.append(dict(criterio=code,valor=value if finite(value) else None,
                          operador=rule,limiar=limit,estado=status,acao=advice))
    integrity=item.get("integridade","")
    valid=integrity=="hash e áudio válidos"
    tests.append(dict(criterio="integridade",valor=integrity or None,estado="ok" if valid else "falha",acao="Verificar arquivo, hash e decodificação; não substituir evidência original."))
    if kind in MUSICAL:
        if not source_hash:
            tests.append(dict(criterio="original",valor=None,estado="inconclusivo",acao="Reavaliar o original antes de comparar."))
        elif item.get("duplicado_de") or item.get("medidas",{}).get("pcm_identico") is True:
            tests.append(dict(criterio="transformacao",valor=item.get("duplicado_de","PCM idêntico"),estado="falha",acao="Gerar uma candidata realmente diferente; manter a anterior no histórico."))
        else:
            tests.append(dict(criterio="transformacao",valor="PCM distinto" if valid else None,estado="ok" if valid else "inconclusivo",acao="Diferença de PCM não comprova transformação musical."))
        m=item.get("medidas") or {};d=item.get("medidas_separadas") or {};mel=d.get("melodia") or {}
        duration=m.get("duracao_original_s");delta=m.get("diferenca_duracao_s")
        check("duracao",abs(delta) if finite(delta) else None,"<=",max(.5,.05*duration) if finite(duration) else .5,"Ajustar a duração solicitada e conferir cortes no trecho.")
        check("cobertura_ativa",m.get("cobertura_ativa"),">=",LIMITS["cobertura"],"Examinar lacunas e trechos ausentes no tempo absoluto.")
        # Mix harmony/attacks are only diagnostic for a changed arrangement.
        if kind in ("voz_a","pt"):
            check("harmonia_mix",m.get("similaridade_harmonica"),">=",LIMITS["harmonia_mix"],"Preservar a progressão harmônica da referência.")
            check("ataques_mix",m.get("correlacao_ataques"),">=",LIMITS["ataques"],"Preservar ataques e posicionamento rítmico.")
        check("texto_reconhecido",item.get("similaridade_texto"),">=",LIMITS["texto"],"Revisar a letra solicitada e a transcrição; ASR de canto pode errar.")
        check("cobertura_melodica",mel.get("cobertura_vozeada") if mel.get("quadros_comparaveis",0)>=10 else None,">=",LIMITS["cobertura_vozeada"],"Usar a auditoria profunda e conferir trechos sem voz comparável.")
        check("melodia_50_cents",mel.get("proporcao_ate_50_cents"),">=",LIMITS["notas_50c"],"Revisar os intervalos da curva de afinação; não confundir melodia com identidade.")
        if kind in ("voz_a","pt"):
            backing=d.get("acompanhamento") or {}
            check("harmonia_acompanhamento",backing.get("similaridade_harmonica"),">=",LIMITS["harmonia_base"],"Conferir acompanhamento separado e harmonia.")
            check("ataques_acompanhamento",backing.get("correlacao_ataques"),">=",LIMITS["ataques_base"],"Conferir ataques do acompanhamento.")
            check("grupos_preservados",d.get("sobreposicao_grupos"),">=",LIMITS["grupos_preservados"],"Revisar distribuição de energia das faixas estimadas.")
        else:
            check("grupos_alterados",d.get("sobreposicao_grupos"),"<=",LIMITS["grupos_alterados"],"Conferir se a distribuição estimada dos grupos mudou; não comprova troca de instrumentos.")
    elif kind=="fala":
        check("texto_reconhecido",item.get("similaridade_texto"),">=",LIMITS["texto"],"Revisar pronúncia e transcrição da fala.")
    failed=[t["criterio"] for t in tests if t["estado"]=="falha"]
    unknown=[t["criterio"] for t in tests if t["estado"]=="inconclusivo"]
    state="reprovada na triagem" if failed else "inconclusiva" if unknown else "passou na triagem técnica"
    return {"versao":VERSION,"estado":state,"criterios":tests,"falhas":failed,"pendentes":unknown,
            "limites":"experimentais, não calibrados; não certificam clonagem ou identidade vocal",
            "revisao_humana_necessaria":True}

def registrar_historico(folder,row):
    """Idempotent content-addressed local evidence snapshots; no audio copied or uploaded."""
    folder=Path(folder);path=folder/"historico_avaliacoes.json"
    if path.exists():
        doc=json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(doc,dict) or not isinstance(doc.get("episodios"),dict):
            raise ValueError("Histórico de avaliações inválido; preserve o arquivo para reparo.")
    else:doc={"formato":1,"episodios":{}}
    original=row.get("celulas",{}).get("original",{}).get("audios",[])
    ref=next((x.get("sha256") for x in original if x.get("integridade")=="hash e áudio válidos"),None)
    changed=False
    for kind,cell in row.get("celulas",{}).items():
        if kind=="original":continue
        for item in cell.get("audios",[]):
            gate=item.get("triagem")
            if not gate:continue
            episode={"musica_id":row["id"],"tipo":kind,"original_sha256":ref,"candidata_sha256":item.get("sha256"),
                     "triagem":gate,"trechos":(item.get("medidas_separadas") or {}).get("linha_melodica",[])}
            fingerprint=hashlib.sha256(json.dumps(episode,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
            if fingerprint not in doc["episodios"]:
                doc["episodios"][fingerprint]={**episode,"utc":datetime.now(timezone.utc).isoformat()}
                changed=True
    if changed:salvar_json(path,doc)
    return len(doc["episodios"])

def resumo(root):
    states=Counter();criteria=Counter();types={};songs=0
    for path in sorted((Path(root)/"musicas").glob("*/manifest.json")):
        try:row=json.loads(path.read_text(encoding="utf-8"))
        except (OSError,ValueError):continue
        songs+=1
        for kind,cell in row.get("celulas",{}).items():
            if kind=="original":continue
            for item in cell.get("audios",[]):
                g=item.get("triagem") or {}
                state=g.get("estado","não avaliada")
                states[state]+=1
                types.setdefault(kind,Counter())[state]+=1
                criteria.update(g.get("falhas",[]))
    return {"versao":VERSION,"musicas":songs,"candidatas_por_estado":dict(states),
            "por_tipo":{k:dict(v) for k,v in types.items()},"falhas_por_criterio":dict(criteria.most_common()),
            "aviso":"Triagem técnica experimental, não confirmação de identidade ou qualidade perceptiva."}
