
"""Local-only, read-only inspection of explicitly imported numeric audio summaries.

The catalog remains separate from authorial music and learned voices. No
media access, playback, extraction, inference, training or external I/O.
"""
import json
import math
import re
from pathlib import Path

_SHA = re.compile(r"^[a-f0-9]{64}$")
_LABEL = re.compile(r"^Amostra analisada #[0-9]{1,10}$")

def _finite(v, low, high):
    return type(v) in (int, float) and math.isfinite(v) and low <= v <= high

def _series(value, limit, low, high):
    if not isinstance(value, list) or not 1 <= len(value) <= limit:
        return None
    if not all(_finite(v, low, high) for v in value):
        return None
    return value

def read_visual(path):
    path = Path(path)
    if not path.is_file():
        return {"items": [], "source_record_count": 0, "state": "not_imported"}
    if path.is_symlink() or path.stat().st_size > 2_000_000:
        raise ValueError("metadata bounds")
    d = json.loads(path.read_text(encoding="utf-8"))
    count = d.get("source_record_count")
    if not isinstance(d, dict) or not isinstance(d.get("consent"), str) or len(d["consent"]) < 8 or not _SHA.fullmatch(str(d.get("source_checkpoint_sha256", ""))) or type(count) is not int or not 0 <= count <= 10_000_000:
        raise ValueError("metadata provenance required")
    raw = d.get("items")
    if not isinstance(raw, list) or len(raw) > 100:
        raise ValueError("metadata bounds")
    items, seen = [], set()
    for row in raw:
        if not isinstance(row, dict) or not _LABEL.fullmatch(str(row.get("nome", ""))):
            continue
        f = row.get("visual")
        if not isinstance(f, dict) or not _SHA.fullmatch(str(f.get("sha256", ""))) or f["sha256"] in seen:
            continue
        peaks = _series(f.get("picos"), 200, 0, 8)
        rms = _series(f.get("rms"), 200, 0, 8)
        if not peaks or not rms or len(peaks) != len(rms) or any(a < b for a, b in zip(peaks, rms)):
            peaks = rms = None
        bands = _series(f.get("espectro"), 5, 0, 1)
        if bands is None or len(bands) != 5 or not .97 <= sum(bands) <= 1.03:
            bands = None
        if not peaks and not bands:
            continue
        out = {"sha256": f["sha256"], "metodo": ("envelope medido, pico/RMS; cinco bandas" if peaks and bands else "envelope medido, pico/RMS" if peaks else "potência espectral; cinco bandas"), "picos": peaks, "rms": rms, "espectro": bands}
        for k, lo, hi in (("duracao", 0, 100000), ("lufs", -100, 20), ("pico_db", -150, 30), ("lra_db", 0, 100)):
            if _finite(f.get(k), lo, hi):
                out[k] = f[k]
        dna = row.get("dna") if isinstance(row.get("dna"), dict) else {}
        clean_dna = {"bpm": dna["bpm"]} if _finite(dna.get("bpm"), 0, 1000) else {}
        seen.add(f["sha256"])
        items.append({"nome": row["nome"], "tipo": "analise", "tags": ["aprendizagem", "não autoral"], "visual": out, "dna": clean_dna})
    summary = d.get("source_summary")
    safe_summary = None
    if isinstance(summary, dict) and summary.get("preserved") is True and summary.get("phase") == "finished" and all(type(summary.get(k)) is int and 0 <= summary[k] <= 10_000_000 for k in ("processed", "batch_count", "pending", "error")) and summary["processed"] == count:
        safe_summary = {k: summary[k] for k in ("processed", "batch_count", "pending", "error", "phase", "preserved")}
    return {"items": items, "source_record_count": count, "source_summary": safe_summary, "state": "local_reviewed_metadata"}

def register(app, path=None):
    from flask import request, jsonify
    if path is None:
        from data_root import data_path
        path = data_path(str(Path(__file__).resolve().parent), "dados_aprendizado", "visual_observacoes.json")
    @app.get("/api/hub/observacoes")
    def hub_observacoes():
        if request.remote_addr not in ("127.0.0.1", "::1") or request.host.split(":")[0] not in ("127.0.0.1", "localhost"):
            return jsonify({"error": "local only"}), 403
        try:
            return jsonify(read_visual(path))
        except (OSError, ValueError, TypeError, AttributeError):
            return jsonify({"error": "invalid local review metadata"}), 422
