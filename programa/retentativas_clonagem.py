"""Seleção conservadora e planejamento de retentativas de cover.
A régua avalia requisitos técnicos, nunca identidade vocal ou gosto musical.
"""
MAX_RETRIES=2
HINTS={
    "transformacao":"Make a genuinely new performance, not a copy of the source audio.",
    "duracao":"Match the reference segment duration; avoid extra introductions or endings.",
    "cobertura_ativa":"Keep the complete active musical phrase and avoid missing passages.",
    "harmonia_mix":"Preserve the source harmonic progression and key.",
    "ataques_mix":"Preserve the source beat positions, tempo and rhythmic attacks.",
    "texto_reconhecido":"Sing the requested lyrics in order without adding or omitting words.",
    "cobertura_melodica":"Preserve the voiced phrase boundaries and sung note coverage.",
    "melodia_50_cents":"Follow the source vocal note sequence and intonation closely.",
    "harmonia_acompanhamento":"Preserve the backing harmonic progression.",
    "ataques_acompanhamento":"Preserve the timing of the backing arrangement.",
    "grupos_preservados":"Keep the existing instrumental balance and arrangement.",
    "grupos_alterados":"Use the specifically requested alternate arrangement instead of copying the original backing.",
}

def validar_limite(value):
    if type(value) is not int or not 0<=value<=MAX_RETRIES:
        raise ValueError("Retentativas por célula: 0–2.")
    return value

def eligible(item):
    return (item.get("integridade")=="hash e áudio válidos"
            and not item.get("duplicado_de")
            and not (item.get("medidas") or {}).get("pcm_identico")
            and bool(item.get("triagem")))

def same_task(a,b):
    return (bool(a.get("referencia_sha256")) and
            a.get("referencia_sha256")==b.get("referencia_sha256") and
            a.get("texto_pedido")==b.get("texto_pedido") and
            a.get("idioma_geracao")==b.get("idioma_geracao"))

def melhor(a,b):
    """True only for a comparable candidate with a strict measured improvement.
    Reject losses of previously passing criteria and disappearing known failures.
    """
    if not eligible(a):return False
    if not same_task(a,b):return False
    if not eligible(b):return True
    ga,gb=a["triagem"],b["triagem"]
    if ga.get("versao")!=gb.get("versao"):return False
    ca={x["criterio"]:x["estado"] for x in ga["criterios"]}
    cb={x["criterio"]:x["estado"] for x in gb["criterios"]}
    if ca.keys()!=cb.keys():return False
    if any((v=="ok" and ca[k]!="ok") or
           (v=="falha" and ca[k]=="inconclusivo") for k,v in cb.items()):return False
    return any(v=="falha" and ca[k]=="ok" for k,v in cb.items())

def escolher(cell):
    items=cell.get("audios",[])
    if not items:return None
    preferred=next((i for i in items if i.get("arquivo")==cell.get("preferida_tecnica")),items[0])
    for item in items:
        if melhor(item,preferred):preferred=item
    if eligible(preferred):cell["preferida_tecnica"]=preferred["arquivo"]
    else:cell.pop("preferida_tecnica",None)
    return preferred

def instrucoes(item):
    """Only known, actionable failures trigger another generation."""
    return [HINTS[k] for k in (item.get("triagem") or {}).get("falhas",[]) if k in HINTS]
