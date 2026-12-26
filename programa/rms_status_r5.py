"""Local, read-only technical receipts. No media access, queue control, or data merge."""
import datetime as dt
import hashlib
import json
import pathlib
import re
import time

HEX = re.compile(r"^[0-9a-f]{64}$")
SCHEMA = "orfeu-rms-continuous-checkpoint/1"

def _read(path, limit):
    p = pathlib.Path(path)
    if not p.is_absolute() or p.is_symlink() or not p.is_file():
        raise ValueError("path")
    with p.open("rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("size")
    return json.loads(raw.decode("utf-8-sig")), hashlib.sha256(raw).hexdigest()

def config(root):
    try:
        c, _ = _read(pathlib.Path(root).resolve() / "r5_receipts_local.json", 16384)
        if c.get("schema") != "orfeu-local-technical-receipts/1":
            raise ValueError("schema")
        return c
    except (ValueError, OSError, TypeError, AttributeError, UnicodeError):
        return {}

def unavailable(reason="Fonte local nao configurada ou nao verificavel."):
    return {"available": False, "active": False, "reason": reason}

def _integer(v, lo=0, hi=10000000):
    if type(v) is not int or not lo <= v <= hi:
        raise ValueError("number")
    return v

def _worker_live(pid, created):
    import psutil
    try:
        p = psutil.Process(pid)
        return p.is_running() and abs(p.create_time() - created) < 0.01
    except (psutil.Error, OSError):
        return False

def rms_status(cfg, now=None, worker_live=None):
    now = time.time() if now is None else now
    worker_live = _worker_live if worker_live is None else worker_live
    try:
        ref = cfg["rms"]
        pin = ref["plan_sha256"].lower()
        if not HEX.fullmatch(pin):
            raise ValueError("pin")
        j, digest = _read(ref["checkpoint"], 8 * 1024 * 1024)
        if j["schema"] != SCHEMA or j["plan_sha256"] != pin:
            raise ValueError("schema")
        mode = j["mode"]
        if mode not in ("running", "paused", "complete", "idle"):
            raise ValueError("mode")
        prior = _integer(ref["prior_complete"], 0, 1000000)
        total = _integer(j["total_short"], 1, 1000000)
        if total != _integer(ref["total_short"], 1, 1000000) or prior > total:
            raise ValueError("total")
        done, complete, blocked, pending = (_integer(j[k], 0, total) for k in
            ("done_new", "complete_total", "blocked", "pending"))
        receipts = j["receipts"]
        if not isinstance(receipts, dict) or len(receipts) != done + blocked:
            raise ValueError("receipt count")
        n_ok = n_blocked = 0
        for key, v in receipts.items():
            if not HEX.fullmatch(key) or not isinstance(v, dict):
                raise ValueError("receipt key")
            if v.get("state") == "completed":
                n_ok += 1
            elif v.get("state") == "blocked":
                n_blocked += 1
            else:
                raise ValueError("receipt state")
        if (n_ok, n_blocked) != (done, blocked) or complete != prior + done:
            raise ValueError("accounting")
        current = j["current"]
        index = None
        if current is not None:
            if mode != "running" or not isinstance(current, dict):
                raise ValueError("current mode")
            index = _integer(current["index"], 1, total-prior)
            key = current["operation_key"]
            if not HEX.fullmatch(key) or key in receipts:
                raise ValueError("current key")
        if complete + blocked + pending + (index is not None) != total:
            raise ValueError("partition")
        if mode == "complete" and (complete+blocked != total or pending or index is not None or (blocked and j.get("reason")!="complete_with_quarantine")):
            raise ValueError("terminal")
        stamp = dt.datetime.fromisoformat(j["updated_utc"].replace("Z","+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("timestamp")
        age = now-stamp.timestamp()
        if age < -10:
            raise ValueError("future timestamp")
        pid, created = j.get("worker_pid"), j.get("worker_created")
        valid_worker = False
        if mode == "running":
            _integer(pid, 1, 2**31-1)
            if type(created) not in (int,float) or not 0 < created <= now+10:
                raise ValueError("worker creation")
            valid_worker = bool(worker_live(pid, created))
        active = mode == "running" and valid_worker and age <= 180
        state = "complete_with_quarantine" if mode=="complete" and blocked else (mode if mode != "running" or active else "unconfirmed")
        return {"available": True, "active": active, "state": state, "reported_state": mode,
                "worker_validated": valid_worker, "worker_pid": pid if active else None,
                "updated_utc": stamp.isoformat(), "age_seconds": round(max(0,age),1),
                "checkpoint_sha256": digest, "plan_sha256": pin, "prior_complete": prior,
                "done_new": done, "complete_total": complete, "total_short": total,
                "blocked": blocked, "pending": pending, "current_index": index if active else None,
                "scope": "RMS tecnico, read-only; separate series, no training or audio output"}
    except (ValueError,OSError,TypeError,KeyError,AttributeError,OverflowError,UnicodeError):
        return unavailable("Checkpoint ausente ou inconsistente; nenhuma contagem presumida.")

def historical_r6(cfg):
    try:
        ref=cfg["r6"]
        j,digest=_read(ref["path"],4*1024*1024)
        if digest != ref["sha256"].lower() or j["schema"]!="orfeu-r5-r6-technical-consolidation/1":
            raise ValueError("integrity")
        vals={k:_integer(j[k]) for k in ("eligible_non_bmo","completed_non_bmo","reused_from_frozen_plan","new_r5","new_r6")}
        if vals["completed_non_bmo"]!=vals["eligible_non_bmo"] or sum(vals[k] for k in ("reused_from_frozen_plan","new_r5","new_r6"))!=vals["completed_non_bmo"]:
            raise ValueError("accounting")
        if any(j[k] is not False for k in ("training","generated_audio","music_cloning","production_data_changed")):
            raise ValueError("scope")
        return {"available":True,"sha256":digest,**vals,"scope":"historical R5/R6; not new RMS items"}
    except (ValueError,OSError,TypeError,KeyError,AttributeError,UnicodeError):
        return unavailable()

def status(root):
    c=config(root)
    return rms_status(c),historical_r6(c)
