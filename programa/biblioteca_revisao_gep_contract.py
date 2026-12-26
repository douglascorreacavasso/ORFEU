"""Validate a review event for a host-owned real GEP adapter; no graph I/O."""
import re
from biblioteca_revisao import TAGS,RULESET,routes,valid_id,valid_sha
FIXTURE_MARKERS=("fixture","synthetic","qa-","test-","fixture-")
def validate_production_event(event, verify_authorized_receipt):
    """Require caller's real receipt resolver. It must check known live source provenance,
    never QA or imported candidate databases. This function is not a graph writer."""
    keys={"schema","event_id","asset_key","revision","kind","created","provenance","sha256","confirmed_tags",
          "confirmed_destinations","undo_of","ruleset","actor","scope"}
    if not isinstance(event,dict) or set(event)!=keys or event["schema"]!="orfeu-library-operational-feedback/1" or event["ruleset"]!=RULESET:
        raise ValueError("contrato de evento invalido")
    valid_sha(event["event_id"]);valid_sha(event["sha256"],optional=True)
    if type(event["revision"]) is not int or event["revision"]<1:raise ValueError("revisao invalida")
    if event["kind"] not in ("confirm","correct","undo","invalidate"):raise ValueError("tipo invalido")
    if event["actor"]!=("authorized_evidence_update" if event["kind"]=="invalidate" else "user_confirmed"):
        raise ValueError("ator invalido")
    if event["kind"] in ("undo","invalidate"):valid_sha(event["undo_of"])
    elif event["undo_of"] is not None:raise ValueError("undo indevido")
    tags=event["confirmed_tags"]
    if not isinstance(tags,list) or any(t not in TAGS for t in tags) or len(set(tags))!=len(tags) or routes(tags)!=event["confirmed_destinations"]:
        raise ValueError("etiquetas e roteamento inconsistentes")
    if not callable(verify_authorized_receipt) or not isinstance(event["provenance"],list) or not event["provenance"]:
        raise ValueError("resolvedor de proveniencia real obrigatorio")
    for p in event["provenance"]:
        if not isinstance(p,dict) or set(p)!={"origin","source_id","receipt"}:raise ValueError("proveniencia invalida")
        origin=valid_id(p["origin"]);sid=valid_id(p["source_id"]);r=p["receipt"]
        if not isinstance(r,dict) or set(r)!={"producer","id","sha256"}:raise ValueError("recibo invalido")
        producer=valid_id(r["producer"]);rid=valid_id(r["id"]);valid_sha(r["sha256"])
        if any(m in v.lower() for m in FIXTURE_MARKERS for v in (origin,sid,producer,rid)):
            raise ValueError("fixture/QA proibido em grafo de producao")
        if verify_authorized_receipt(p) is not True:raise ValueError("recibo real nao verificado")
    if event["sha256"] is not None and event["asset_key"]!="sha256:"+event["sha256"]:raise ValueError("identidade de hash inconsistente")
    if event["sha256"] is None and not re.fullmatch(r"alias:[0-9a-f]{64}",event["asset_key"]):raise ValueError("identidade de alias invalida")
    return dict(event)

