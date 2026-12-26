"""Opt-in local review of authorized metadata only. No media IO or inference."""
import datetime as dt
import hashlib
import json
import math
import pathlib
import re
import sqlite3
from contextlib import contextmanager

SCHEMA = 1
RULESET = "orfeu-biblioteca-revisao/1"
METRICS = {"duration_s": (0, 864000), "lufs": (-120, 20), "true_peak": (-120, 30),
           "lra": (0, 120), "taxa_hz": (1000, 768000), "rms_dbfs": (-180, 20)}
STATUSES = ("pending", "measured", "error")
TAGS = {"tecnica:pendente":"revisao_tecnica","tecnica:medida":"biblioteca_metadados",
        "tecnica:erro":"verificar_erro","tecnica:pico_atencao":"revisao_tecnica",
        "identidade:duplicada":"revisao_duplicatas","identidade:hash_pendente":"revisao_identidade"}
SHA = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"[a-zA-Z0-9_.:@-]{1,128}\Z")

class Conflict(ValueError): pass
class Disabled(ValueError): pass

def canonical(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
def digest(x): return hashlib.sha256(canonical(x).encode("utf-8")).hexdigest()
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def valid_id(x):
    if not isinstance(x,str) or not ID.fullmatch(x): raise ValueError("identificador opaco invalido")
    return x
def valid_sha(x, optional=False):
    if optional and x is None: return None
    if not isinstance(x,str) or not SHA.fullmatch(x): raise ValueError("SHA-256 invalido")
    return x
def bounded_text(x, maxlen):
    if not isinstance(x,str) or not x.strip() or len(x)>maxlen or any(ord(c)<32 for c in x):
        raise ValueError("texto invalido")
    return x
def strict(x, keys):
    if not isinstance(x,dict) or set(x)-set(keys): raise ValueError("campos desconhecidos")
def validate_record(r):
    strict(r, ("origin","source_id","sha256","receipt","status","metrics"))
    origin=valid_id(r.get("origin")); source_id=valid_id(r.get("source_id"))
    h=valid_sha(r.get("sha256"), True); status=r.get("status")
    if status not in STATUSES: raise ValueError("estado tecnico invalido")
    receipt=r.get("receipt"); strict(receipt, ("producer","id","sha256"))
    receipt={"producer":valid_id(receipt.get("producer")),"id":valid_id(receipt.get("id")),
             "sha256":valid_sha(receipt.get("sha256"))}
    vals=r.get("metrics",{}); strict(vals,METRICS)
    out={}
    for k,v in vals.items():
        low,high=METRICS[k]
        if v is None: out[k]=None;continue
        if type(v) not in (int,float) or not math.isfinite(v) or not low<=v<=high:
            raise ValueError("metrica invalida: "+k)
        if k in ("duration_s","taxa_hz") and v<=0: raise ValueError("metrica zero")
        if k=="taxa_hz" and type(v) is not int: raise ValueError("taxa deve ser inteira")
        out[k]=v
    if status!="measured" and any(v is not None for v in out.values()):
        raise ValueError("estado nao medido nao aceita medidas")
    if status=="measured" and not any(v is not None for v in out.values()):
        raise ValueError("estado medido sem evidencia")
    return dict(origin=origin,source_id=source_id,sha256=h,status=status,receipt=receipt,metrics=out)

def derive(alias_rows):
    """No thresholds beyond true_peak >= 0 dBTP warning; not a quality certificate."""
    labels=set()
    statuses={r["status"] for r in alias_rows}
    for s in statuses: labels.add({"pending":"tecnica:pendente","measured":"tecnica:medida","error":"tecnica:erro"}[s])
    if any(r["metrics"].get("true_peak") is not None and r["metrics"]["true_peak"]>=0 for r in alias_rows):
        labels.add("tecnica:pico_atencao")
    if any(r["sha256"] is None for r in alias_rows):labels.add("identidade:hash_pendente")
    if len(alias_rows)>1 and all(r["sha256"] is not None for r in alias_rows): labels.add("identidade:duplicada")
    return sorted(labels)
def routes(labels):
    return sorted({TAGS[t] for t in labels if t in TAGS})
def valid_labels(labels, suggested):
    if not isinstance(labels,list) or len(labels)>32 or len(set(labels))!=len(labels): raise ValueError("etiquetas invalidas")
    out=[]
    for t in labels:
        if t in TAGS:
            if t not in suggested: raise ValueError("etiqueta tecnica sem evidencia: "+t)
        elif isinstance(t,str) and t.startswith("usuario:"):
            bounded_text(t[8:],80)
        else: raise ValueError("etiqueta desconhecida; use usuario: para anotacao humana")
        out.append(t)
    return sorted(out)

class ReviewStore:
    """Dedicated SQLite file, caller-supplied validated data directory. Never opens media."""
    def __init__(self, directory, enabled=False):
        self.enabled=enabled is True
        self.directory=pathlib.Path(directory)
        self.path=self.directory/"biblioteca_revisao_v1.sqlite3"
        if not self.enabled:return
        if not self.directory.is_absolute():raise ValueError("diretorio absoluto obrigatorio")
        self.directory.mkdir(exist_ok=True,parents=True)
        if self.path.is_symlink():raise ValueError("banco nao pode ser link")
        with self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS assets(asset_key TEXT PRIMARY KEY,sha256 TEXT UNIQUE,revision INTEGER NOT NULL,
              state TEXT NOT NULL,selected TEXT NOT NULL,last_review TEXT);
            CREATE TABLE IF NOT EXISTS aliases(origin TEXT NOT NULL,source_id TEXT NOT NULL,asset_key TEXT NOT NULL REFERENCES assets(asset_key),
              active_record TEXT NOT NULL,PRIMARY KEY(origin,source_id));
            CREATE TABLE IF NOT EXISTS receipts(producer TEXT NOT NULL,receipt_id TEXT NOT NULL,receipt_sha TEXT NOT NULL,
              canonical_record TEXT NOT NULL,PRIMARY KEY(producer,receipt_id));
            CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY,asset_key TEXT NOT NULL REFERENCES assets(asset_key),
              revision INTEGER NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,previous TEXT NOT NULL,created TEXT NOT NULL,
              UNIQUE(asset_key,revision));
            """)
            c.execute("INSERT OR IGNORE INTO settings VALUES('schema',?)",(str(SCHEMA),))
            if c.execute("SELECT v FROM settings WHERE k='schema'").fetchone()[0]!=str(SCHEMA):
                raise ValueError("schema desconhecido")
    @contextmanager
    def _db(self):
        if not self.enabled: raise Disabled("revisao desativada")
        if self.path.is_symlink():raise ValueError("banco nao pode ser link")
        c=sqlite3.connect(self.path,timeout=5); c.row_factory=sqlite3.Row;c.execute("PRAGMA foreign_keys=ON")
        try:
            with c: yield c
        finally: c.close()
    def _asset(self,c,key):
        a=c.execute("SELECT * FROM assets WHERE asset_key=?",(key,)).fetchone()
        if a is None:raise ValueError("item inexistente")
        aliases=[json.loads(x[0]) for x in c.execute("SELECT active_record FROM aliases WHERE asset_key=? ORDER BY origin,source_id",(key,))]
        sugg=derive(aliases);selected=json.loads(a["selected"])
        return dict(asset_key=key,sha256=a["sha256"],revision=a["revision"],state=a["state"],aliases=aliases,
                    suggested_tags=sugg,suggested_destinations=routes(sugg),confirmed_tags=selected,
                    confirmed_destinations=routes(selected),last_review=a["last_review"],
                    scope="metadata consultiva; nenhuma movimentacao de arquivos ou treino")
    def _event(self,c,key,kind,before,payload,revision):
        eid=digest({"asset_key":key,"revision":revision,"kind":kind,"payload":payload})
        c.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?)",(eid,key,revision,kind,canonical(payload),canonical(before),now()))
        return eid
    def ingest_authorized(self, record):
        """Only called by trusted host adapter with existing authorized receipt; never exposed by HTTP."""
        r=validate_record(record); encoded=canonical(r); h=r["sha256"]; origin=r["origin"]; sid=r["source_id"]; rec=r["receipt"]
        key="sha256:"+h if h else "alias:"+digest([origin,sid])
        with self._db() as c:
            c.execute("BEGIN IMMEDIATE")
            prior=c.execute("SELECT canonical_record FROM receipts WHERE producer=? AND receipt_id=?",(rec["producer"],rec["id"])).fetchone()
            old=c.execute("SELECT asset_key,active_record FROM aliases WHERE origin=? AND source_id=?",(origin,sid)).fetchone()
            if prior:
                if prior[0]!=encoded:raise Conflict("recibo reutilizado com dados divergentes")
                if not old:raise Conflict("recibo sem alias")
                return self._asset(c,old[0])
            # Don't silently transfer reviewed alias or overwrite a hash. Host must resolve identity changes.
            if old and old[0]!=key:raise Conflict("identidade mudou; requer reconciliacao explicita")
            existing=c.execute("SELECT 1 FROM assets WHERE asset_key=?",(key,)).fetchone()
            if not existing:c.execute("INSERT INTO assets VALUES(?,?,0,'pending','[]',NULL)",(key,h))
            before=self._asset(c,key)
            c.execute("INSERT INTO receipts VALUES(?,?,?,?)",(rec["producer"],rec["id"],rec["sha256"],encoded))
            c.execute("INSERT INTO aliases VALUES(?,?,?,?) ON CONFLICT(origin,source_id) DO UPDATE SET active_record=excluded.active_record",(origin,sid,key,encoded))
            # Any new authorized evidence invalidates prior decision, but NOT history.
            rev=before["revision"]+1
            self._event(c,key,"ingest",before,{"origin":origin,"source_id":sid,"receipt":rec,"invalidates":before["last_review"]},rev)
            c.execute("UPDATE assets SET revision=?,state='pending',selected='[]',last_review=NULL WHERE asset_key=?",(rev,key))
            return self._asset(c,key)
    def list(self,limit=100,offset=0,state=None):
        if type(limit) is not int or not 1<=limit<=200 or type(offset) is not int or offset<0 or state not in (None,"pending","confirmed","corrected"):
            raise ValueError("filtro invalido")
        with self._db() as c:
            q="SELECT asset_key FROM assets";params=[]
            if state:q+=" WHERE state=?";params.append(state)
            q+=" ORDER BY asset_key LIMIT ? OFFSET ?";params.extend([limit,offset])
            return [self._asset(c,r[0]) for r in c.execute(q,params)]
    def get(self,key):
        with self._db() as c:return self._asset(c,key)
    def review(self,key,expected,decision,labels=None,note=None):
        if type(expected) is not int or expected<1 or decision not in ("confirm","correct","undo"):raise ValueError("revisao invalida")
        if note is not None:bounded_text(note,500)
        with self._db() as c:
            c.execute("BEGIN IMMEDIATE")
            before=self._asset(c,key)
            if before["revision"]!=expected:raise Conflict("revisao desatualizada")
            rev=expected+1
            if decision=="undo":
                if labels is not None or not before["last_review"]:raise ValueError("nada para desfazer")
                last=c.execute("SELECT previous,payload,kind FROM events WHERE event_id=? AND asset_key=?",(before["last_review"],key)).fetchone()
                if not last or last["kind"] not in ("confirm","correct"):raise Conflict("historico invalido")
                prev=json.loads(last["previous"]);selected=prev["confirmed_tags"];state=prev["state"];last_review=prev["last_review"]
                payload={"decision":"undo","undo_of":before["last_review"],"tags":selected,"destinations":routes(selected)}
            else:
                if decision=="confirm":
                    if labels is not None:raise ValueError("confirmar usa exatamente a sugestao atual")
                    selected=before["suggested_tags"];state="confirmed"
                else:
                    # Corrections may remove evidence-based suggestions or add human-only labels.
                    # Never promote unsupported technical tags; no implicit labels from free text.
                    selected=valid_labels(labels,before["suggested_tags"]);state="corrected"
                    if not note:raise ValueError("correcao exige motivo")
                payload={"decision":decision,"tags":selected,"destinations":routes(selected)}
                last_review=None
            payload.update(note=note,sha256=before["sha256"],provenance=[{"origin":a["origin"],"source_id":a["source_id"],"receipt":a["receipt"]} for a in before["aliases"]],ruleset=RULESET,actor="user_confirmed")
            eid=self._event(c,key,decision,before,payload,rev)
            if decision!="undo":last_review=eid
            c.execute("UPDATE assets SET revision=?,state=?,selected=?,last_review=? WHERE asset_key=?",(rev,state,canonical(selected),last_review,key))
            return self._asset(c,key)
    def history(self,key,limit=100):
        if type(limit) is not int or not 1<=limit<=200:raise ValueError("limite invalido")
        with self._db() as c:
            self._asset(c,key)
            return [{**dict(r),"payload":json.loads(r["payload"]),"previous":json.loads(r["previous"])}
                    for r in c.execute("SELECT * FROM events WHERE asset_key=? ORDER BY revision DESC LIMIT ?",(key,limit))]
    def graph_events(self, key, after_revision=0, limit=100):
        """Paginated operational outbox. Only user feedback and explicit evidence-invalidations."""
        if type(after_revision) is not int or after_revision<0 or type(limit) is not int or not 1<=limit<=200:
            raise ValueError("cursor invalido")
        out=[]
        with self._db() as c:
            asset=self._asset(c,key)
            for e in c.execute("SELECT * FROM events WHERE asset_key=? AND revision>? ORDER BY revision",(key,after_revision)):
                p=json.loads(e["payload"])
                if e["kind"]=="ingest":
                    if not p.get("invalidates"):continue
                    provenance=[{"origin":p["origin"],"source_id":p["source_id"],"receipt":p["receipt"]}]
                    tags=[];dest=[]; undo=p["invalidates"]; actor="authorized_evidence_update";kind="invalidate"
                else:
                    provenance=p["provenance"];tags=[t for t in p["tags"] if t in TAGS]; dest=p["destinations"]
                    undo=p.get("undo_of");actor="user_confirmed";kind=e["kind"]
                out.append({"schema":"orfeu-library-operational-feedback/1","event_id":e["event_id"],
                    "asset_key":key,"revision":e["revision"],"kind":kind,"created":e["created"],
                    "provenance":provenance,"sha256":asset["sha256"],"confirmed_tags":tags,
                    "confirmed_destinations":dest,"undo_of":undo,"ruleset":RULESET,"actor":actor,
                    "scope":"operational-only; no media, no personal notes, no model training"})
                if len(out)==limit:break
        return out

def registrar(app, store):
    """Host must enable only after consent; no ingestion endpoint and no media resolver."""
    from flask import jsonify,request
    if not store.enabled:return False
    @app.get("/api/biblioteca/revisao-local")
    def orfeu_review_local_list():
        try:
            state=request.args.get("state");return jsonify(items=store.list(int(request.args.get("limit",100)),int(request.args.get("offset",0)),state))
        except (ValueError,TypeError,OverflowError):return jsonify(erro="Filtro invalido"),422
    @app.get("/api/biblioteca/revisao-local/<path:key>")
    def orfeu_review_local_detail(key):
        try:return jsonify(item=store.get(key),history=store.history(key))
        except (ValueError,TypeError):return jsonify(erro="Item invalido"),404
    @app.post("/api/biblioteca/revisao-local/<path:key>")
    def orfeu_review_local_write(key):
        # explicit local JSON only; host session policy still applies.
        if not request.is_json or request.content_length is None or request.content_length>16*1024:return jsonify(erro="Pedido invalido"),413
        if request.headers.get("Sec-Fetch-Site") in ("cross-site",):return jsonify(erro="Origem externa bloqueada"),403
        try:
            d=request.get_json(silent=True);strict(d,("revision","decision","labels","note"))
            return jsonify(item=store.review(key,d.get("revision"),d.get("decision"),d.get("labels"),d.get("note")))
        except Conflict as e:return jsonify(erro=str(e)),409
        except (ValueError,TypeError):return jsonify(erro="Revisao invalida"),422
    return True

