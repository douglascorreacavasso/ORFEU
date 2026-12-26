"""Read-only long A/B checkpoints; independent of short queue control."""
from pathlib import Path
import re,json
from long_A_status_candidate import snapshot as snapshot_a
from long_B_status_candidate import snapshot as snapshot_b
HEX=re.compile(r"^[0-9a-f]{64}$")

def unavailable(tier):
    return {"available":False,"read_only":True,"scope":"long_"+tier,"state":"unavailable"}

def statuses(root):
    out={"A":unavailable("A"), "B":unavailable("B")}
    try:
        p=Path(root).resolve()/"r5_long_status_local.json"
        if p.is_symlink() or not p.is_file() or p.stat().st_size>16384:return out
        cfg=json.loads(p.read_text(encoding="utf-8-sig"))
        if cfg.get("schema")!="orfeu-rms-long-readonly-local/1":return out
        short=cfg["short_terminal_sha"]
        if not isinstance(short,str) or not HEX.fullmatch(short):return out
    except (OSError,ValueError,TypeError,AttributeError,KeyError):return out
    for tier in ("A","B"):
        try:
            ref=cfg[tier];directory=Path(ref["directory"]);pin=ref["plan_sha"]
            if not directory.is_absolute() or directory.is_symlink() or not HEX.fullmatch(pin):continue
            if tier=="A":out[tier]=snapshot_a(directory,pin,short)
            else:
                a=ref["A_terminal_sha"]
                if not HEX.fullmatch(a):continue
                out[tier]=snapshot_b(directory,pin,short,a)
        except (OSError,ValueError,TypeError,AttributeError,KeyError):continue
    return out
