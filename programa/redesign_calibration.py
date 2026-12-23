"""Local, read-only ORFEU cohort calibration; no audio, identifiers, or model weights."""
import argparse, collections, hashlib, json, math, pathlib, sqlite3, statistics
SCHEMA="orfeu-local-calibration/1"
METRICS=("bpm_est","rhythm_conf","centroid_hz","rms_range_db","window_energy_span_db","stereo_side_fraction","clip_fraction","lufs","true_peak","lra")
QUALITY={"lufs","true_peak","lra"}
VERSION="v3-early-credible-peak"
def value(r,k):
    q=r.get("native_quality") or {}
    x=(q.get(k) if q.get("coverage")=="full_track" else None) if k in QUALITY else r.get(k)
    return float(x) if type(x) in (int,float) and math.isfinite(x) else None
def quant(vals,p):
    xs=sorted(vals); k=(len(xs)-1)*p; i=int(k); j=min(i+1,len(xs)-1)
    return round(xs[i]+(xs[j]-xs[i])*(k-i),6)
def summary(rows,k):
    vals=[x for r in rows if (x:=value(r,k)) is not None]
    if not vals:return {"n":0}
    return dict(n=len(vals),p05=quant(vals,.05),q25=quant(vals,.25),median=quant(vals,.5),q75=quant(vals,.75),p95=quant(vals,.95))
def fit(rows):
    groups=collections.defaultdict(list);cal=[];hold=[]
    for i,r in rows:
        ver=r.get("estimator_version","legacy-unspecified")
        groups[ver].append(r)
        if ver==VERSION:
            bucket=int(hashlib.sha256(f"orfeu-r1-disjoint:{i}".encode()).hexdigest()[:8],16)%5
            (hold if bucket==0 else cal).append(r)
    if len(cal)<25 or len(hold)<10:raise ValueError("insufficient cohort")
    by_version={ver:{k:summary(rs,k) for k in METRICS} for ver,rs in groups.items()}
    bands={};validation={}
    for k in METRICS:
        a=summary(cal,k); b=summary(hold,k)
        if a["n"]<25 or b["n"]<10:continue
        bands[k]=a
        vals=[x for r in hold if (x:=value(r,k)) is not None]
        covered=sum(a["p05"]<=x<=a["p95"] for x in vals)
        validation[k]={"n":len(vals),"inside":covered,"fraction":round(covered/len(vals),6)}
    qcounts={ver:dict(collections.Counter((r.get("native_quality") or {}).get("coverage") or "unspecified" for r in rs)) for ver,rs in groups.items()}
    peak={}
    for ver,rs in groups.items():
        q=[r for r in rs if value(r,"true_peak") is not None]
        positives=[r for r in q if value(r,"true_peak")>0]
        peak[ver]={"n_full_track":len(q),"positive_dbtp":len(positives),"positive_dbtp_and_sample_fraction_ge_0_001":sum((value(r,"clip_fraction") or 0)>=.001 for r in positives)}
    return {"schema":SCHEMA,"fit_kind":"descriptive_calibration_only","split":"retrospective_id_hash_80_20_no_audio","fit_n":len(cal),"holdout_n":len(hold),"n":len(rows),"bands":bands,"holdout_coverage":validation,"versions":by_version,"coverage_types":qcounts,"true_peak_audit":peak,"trained_model":False,"quality_claim":False,"auto_apply":False}
def source_digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        while chunk:=f.read(1024*1024):h.update(chunk)
    return h.hexdigest()
def build(db,out):
    db=pathlib.Path(db).resolve();out=pathlib.Path(out).resolve()
    if out==db or not db.is_file() or pathlib.Path(str(db)+"-wal").exists():raise ValueError("closed standalone snapshot required")
    before=source_digest(db)
    with sqlite3.connect(db.as_uri()+"?mode=ro&immutable=1",uri=True) as c:
        if c.execute("pragma integrity_check").fetchone()!=("ok",):raise ValueError("integrity failed")
        counts=dict(c.execute("select status,count(*) from files group by status"))
        if set(counts)-{"processed","duplicate","error","excluded"}:raise ValueError("not terminal")
        rows=[(i,json.loads(f)) for i,f in c.execute("select id,features from files where status='processed' order by id")]
    result=fit(rows);result["inventory_counts"]=counts
    if before!=source_digest(db):raise RuntimeError("source changed")
    out.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2),encoding="utf8")
    return result
def validate(p):
    # The candidate UI accepts only aggregate bands; reject unknown nested fields and values.
    if not isinstance(p,dict) or p.get("schema")!=SCHEMA or p.get("fit_kind")!="descriptive_calibration_only" or any(p.get(k) is not False for k in ("auto_apply","trained_model","quality_claim")):raise ValueError("invalid profile")
    bands=p.get("bands"); coverage=p.get("holdout_coverage")
    if not isinstance(bands,dict) or not isinstance(coverage,dict) or set(bands)!=set(coverage) or set(bands)-set(METRICS):raise ValueError("invalid bands")
    result={"available":True,"mode":"read-only retrospective reference, not training","bands":{},"holdout":{},"auto_apply":False}
    for k,b in bands.items():
        if not isinstance(b,dict) or set(b)!={"n","p05","q25","median","q75","p95"}:raise ValueError("band schema")
        n=b["n"];v=[b[z] for z in ("p05","q25","median","q75","p95")]
        if type(n) is not int or not 25<=n<=10000000 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>1e9 for x in v) or v!=sorted(v):raise ValueError("band values")
        h=coverage[k]
        if set(h)!={"n","inside","fraction"} or type(h["n"]) is not int or type(h["inside"]) is not int or not 10<=h["n"]<=10000000 or not 0<=h["inside"]<=h["n"] or type(h["fraction"]) not in (int,float) or not math.isfinite(h["fraction"]) or abs(h["fraction"]-h["inside"]/h["n"])>1e-6:raise ValueError("holdout data")
        result["bands"][k]=dict(b);result["holdout"][k]=dict(h)
    return result
def load(path):
    p=pathlib.Path(path)
    if p.stat().st_size>128000:raise ValueError("profile too large")
    return validate(json.loads(p.read_text(encoding="utf8")))
def classify(profile,quality):
    if not profile:return {"available":False,"auto_apply":False}
    result={}
    for k in QUALITY:
        b=profile["bands"].get(k);x=quality.get(k)
        if b and type(x) in (int,float) and math.isfinite(x):
            result[k]={"measured":x,"position":"below" if x<b["p05"] else "above" if x>b["p95"] else "within","ref_low":b["p05"],"ref_high":b["p95"]}
    return {"available":True,"reference_position":result,"not_quality_rating":True,"auto_apply":False}
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("db");parser.add_argument("out");a=parser.parse_args()
    build(a.db,a.out);print("local profile built; no audio opened")
