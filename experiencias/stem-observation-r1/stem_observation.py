"""Experimental typed six-stem RMS observations for the existing AcousticPulse store.

No audio I/O, graph weight adjustment, identity attribution or neural training.
The six named source estimates are not spectral bands or whole-mix RMS.
Use only an explicitly marked isolated candidate DB. Input is pinned metadata.
"""
from __future__ import annotations
import hashlib, json, math, re, threading
from pathlib import Path
from acoustic_pulses import AcousticPulse, digest

STEMS = ("drums", "bass", "other", "vocals", "guitar", "piano")
SHA = re.compile(r"^[0-9a-f]{64}$")
MARKER = "ORFEU_STEM_OBSERVATION_CANDIDATE"
RECEIPT_SCHEMA = "orfeu-native-demucs-cuda-local-features/1"

def _check(v, msg):
    if not v:
        raise ValueError(msg)

def _json(raw, pin, limit):
    _check(isinstance(raw, bytes) and 0 < len(raw) <= limit and
           isinstance(pin,str) and SHA.fullmatch(pin) and
           hashlib.sha256(raw).hexdigest() == pin, "metadata pin mismatch")
    value = json.loads(raw)
    _check(type(value) is dict, "metadata object")
    return value

def _number(x, lo, hi):
    _check(type(x) in (int,float) and math.isfinite(x) and lo <= x <= hi,
           "finite numeric range")
    return float(x)

def prepare(receipt_raw, receipt_pin, plan_raw, plan_pin, manifest_raw, manifest_pin):
    r = _json(receipt_raw,receipt_pin,100_000)
    plan = _json(plan_raw,plan_pin,2_000_000)
    man = _json(manifest_raw,manifest_pin,8_000_000)
    _check(r.get("schema")==RECEIPT_SCHEMA and r.get("ok") is True and
           all(r.get(k) is False for k in ("training","production_graph_write","network","audio_output")) and
           all(r.get(k) is True for k in ("source_stat_verified_before","source_sha_verified_after","source_stat_verified_after","cached_weight_sha_verified_after","no_stems_persisted")) and
           r.get("external_attempts_blocked")==[], "not a verified non-producing receipt")
    _check(plan.get("schema")=="orfeu-r5-quality-plan/1" and
           man.get("schema")=="orfeu.approved-metric-review/1" and
           "Previously authorized local ORFEU corpus, numeric analysis metadata only" in str(man.get("source_authorization","")) and
           r.get("quality_plan_sha256")==plan_pin and r.get("source_authorized_manifest_sha256")==manifest_pin,
           "source contract or manifest")
    ident=r.get("source_id"); src=r.get("source_sha256")
    _check(type(ident) is int and ident>=0 and isinstance(src,str) and SHA.fullmatch(src),
           "source identity")
    _check(type(plan.get("jobs")) is list and type(man.get("rows")) is list,"manifest rows")
    jobs=[x for x in plan["jobs"] if type(x) is dict and x.get("id")==ident]
    approved=[x for x in man["rows"] if type(x) is dict and x.get("source_id")==ident]
    _check(len(jobs)==1 and len(approved)==1 and jobs[0].get("source_sha256")==src and
           jobs[0].get("state") in ("pending","reused") and
           approved[0].get("source_media_sha256")==src and approved[0].get("eligibility")=="eligible_partial",
           "source not eligible or duplicate")
    _check(all(isinstance(r.get(k),str) and SHA.fullmatch(r[k]) for k in ("model_sha256","source_pin")),
           "model lineage")
    v=r.get("rms")
    _check(type(v) is dict and set(v)==set(STEMS),"six exact named stem RMS fields")
    rms={k:_number(v[k],0,8) for k in STEMS}
    full=_number(jobs[0].get("duration_s"),.001,86400)
    offset=_number(r.get("excerpt_offset_s"),0,full)
    req=_number(r.get("excerpt_duration_requested_s"),.001,30)
    windows=r.get("decoded_window")
    _check(type(windows) is list and len(windows)==1 and type(windows[0]) is dict,
           "single bounded decoded window")
    decoded=_number(windows[0].get("duration_s"),.001,30)
    sr=windows[0].get("sr")
    _check(type(sr) is int and 8000<=sr<=192000 and r.get("sample_rate")==sr and
           windows[0].get("channels") in (1,2) and abs(req-decoded)<=.25 and offset+decoded<=full+.01,
           "window bounds")
    _check(type(r.get("forward_devices")) is list and r["forward_devices"] and
           all(type(x) is dict and str(x.get("input_device","")).startswith("cuda:") and
               str(x.get("parameter_device","")).startswith("cuda:") for x in r["forward_devices"]),
           "actual CUDA forward required")
    key=digest({"source_sha256":src,"model_sha256":r["model_sha256"],"native_source_pin":r["source_pin"],
                "offset_s":offset,"decoded_s":decoded,"sample_rate":sr,"metric_schema":"six_stem_rms/1"})
    obs={"id":key,"receipt_sha256":receipt_pin,"source_sha256":src,"model_sha256":r["model_sha256"],
         "native_source_pin":r["source_pin"],"plan_sha256":plan_pin,"manifest_sha256":manifest_pin,
         "offset_s":offset,"decoded_s":decoded,"sample_rate":sr,"rms":rms,
         "state":"candidate_review_only","training":False}
    metrics={"duration_s":full,"amostra_s":decoded,"segment_count":1,"segment_coverage":decoded/full}
    return obs,metrics

class StemObservationStore:
    def __init__(self, root, db):
        root=Path(root).resolve(); db=Path(db).resolve()
        _check((root/MARKER).is_file() and db.is_relative_to(root),"isolated candidate required")
        self.db=db; self.lock=threading.RLock()

    def record(self, receipt_raw, receipt_pin, plan_raw, plan_pin, manifest_raw, manifest_pin):
        obs,metrics=prepare(receipt_raw,receipt_pin,plan_raw,plan_pin,manifest_raw,manifest_pin)
        pulse=AcousticPulse(self.db,approved={receipt_pin:digest({k:float(v) for k,v in metrics.items()})})
        with self.lock:
            with pulse.db() as c:
                c.execute("""CREATE TABLE IF NOT EXISTS acoustic_stem_observations(
                    id TEXT PRIMARY KEY, receipt_sha256 TEXT UNIQUE NOT NULL,
                    source_sha256 TEXT NOT NULL, model_sha256 TEXT NOT NULL, native_source_pin TEXT NOT NULL,
                    plan_sha256 TEXT NOT NULL, manifest_sha256 TEXT NOT NULL,
                    offset_s REAL NOT NULL, decoded_s REAL NOT NULL, sample_rate INTEGER NOT NULL,
                    drums REAL NOT NULL, bass REAL NOT NULL, other REAL NOT NULL, vocals REAL NOT NULL,
                    guitar REAL NOT NULL, piano REAL NOT NULL, graph_receipt_sha TEXT NOT NULL,
                    state TEXT NOT NULL CHECK(state='candidate_review_only'),
                    training INTEGER NOT NULL CHECK(training=0))""")
                old=c.execute("select receipt_sha256 from acoustic_stem_observations where id=?",(obs["id"],)).fetchone()
                _check(not old or old[0]==receipt_pin,"observation identity conflict")
            # Existing native graph sees only the truthful time coverage, never a relabelled stem.
            graph=pulse.plan({"task_id":"stem-"+obs["id"][:48],
                "source":{"kind":"authorized_metadata","sha256":receipt_pin,"authorized":True,"separation_allowed":True},
                "metrics":metrics,"goal":"separation_review","review_only":True})
            values=(obs["id"],receipt_pin,obs["source_sha256"],obs["model_sha256"],obs["native_source_pin"],
                plan_pin,manifest_pin,obs["offset_s"],obs["decoded_s"],obs["sample_rate"],
                *(obs["rms"][k] for k in STEMS),graph["receipt_sha"],obs["state"],0)
            with pulse.db() as c:
                c.execute("insert or ignore into acoustic_stem_observations values("+",".join("?"*len(values))+")",values)
                saved=c.execute("select * from acoustic_stem_observations where id=?",(obs["id"],)).fetchone()
                _check(saved==values,"typed observation readback mismatch")
            return {"observation_id":obs["id"],"receipt_sha256":receipt_pin,
                    "graph_receipt_sha":graph["receipt_sha"],"idempotent":bool(old),
                    "state":obs["state"],"training":False,"weights_changed":False}

