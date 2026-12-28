"""CAIN R24 calibration of NON-MUSICAL synthetic diagnostic data only.
No file input, output audio, voice, music, library or masterisation calls.
"""
import argparse, hashlib, json, math, random, shutil, sqlite3, statistics, subprocess
from pathlib import Path
from contextlib import closing
ENGINE=Path(__file__).with_name("cain24")
CASES=("weak-impulses","offset-impulses","noise-control")
WINDOWS=(25,41,63)
THRESHOLDS=(4,5,6)
SCHEMA=2
FEATURES=("case","window","threshold","offset","noise","amplitude","base_recall","base_precision")
def canon(x): return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def digest(x): return hashlib.sha256(canon(x).encode()).hexdigest()
def native_fixture(case,seed):
    if case not in CASES or type(seed) is not int or not 0<=seed<=2**32-1: raise ValueError("Somente casos sintéticos e semente inteira.")
    r=random.Random(seed)
    offset=.2 if case=="offset-impulses" else .0
    noise=.035 if case=="noise-control" else .025
    amplitude=.18 if case=="weak-impulses" else .25 if case=="offset-impulses" else 0.0
    x=[offset+r.gauss(0,noise) for _ in range(512)]
    truth=set()
    if amplitude:
        for block in range(6):
            i=30+block*77+r.randrange(17)
            truth.add(i);x[i]+=amplitude*(-1 if block%2 else 1)
    return x,truth,[CASES.index(case)*500,int(offset*1000),int(noise*1000),int(amplitude*1000)]
def counts(found,truth):
    return [len(found&truth),len(found-truth),len(truth-found)]
def pass_quality(c):
    tp,fp,fn=c
    return fp<=2 and fn<=1 and (tp>=5 or tp==fn==0)
def baseline(x): return {i for i,v in enumerate(x) if abs(v)>.6}
def detect(x,w,z):
    if w not in WINDOWS or z not in THRESHOLDS: raise ValueError("invalid config")
    half=w//2;out=set()
    for i,v in enumerate(x):
        peer=x[max(0,i-half):i]+x[i+1:i+half+1]
        m=statistics.median(peer)
        mad=statistics.median(abs(a-m) for a in peer)
        if abs(v-m)>z*max(.012,1.4826*mad):out.add(i)
    return out
def request(case):
    def pick(id,role,req,assign):return dict(id=id,role=role,requires=req,delta=[],assign=assign)
    acts=[pick(f"window_{w}",f"window_{w}",[[0,0,0]],[[0,w]]) for w in WINDOWS]
    acts += [pick(f"threshold_{z}",f"threshold_{z}",[[0,25,63],[1,0,0]],[[1,z]]) for z in THRESHOLDS]
    acts += [pick("oracle","oracle",[[0,25,63],[1,4,6],[2,0,0]],[[2,1]])]
    return dict(version=3,id="orfeu-calibration",goal="plan",
        context=dict(domain="orfeu-nonmusic-"+case,initial=[0,0,0],limits=[63,6,1],
                     target=[[0,25,63],[1,4,6],[2,1,1]],actions=acts,horizon=3),
        constraints=dict(budget=400,alternatives=3))
def bridge(script,payload):
    node=shutil.which("node")
    if not node: raise RuntimeError("Node/CAIN indisponível.")
    p=subprocess.run([node,str(ENGINE/script)],input=canon(payload),text=True,encoding="utf-8",
        capture_output=True,timeout=12,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    return json.loads(p.stdout)
def candidates(case):
    out=[]
    for _ in range(3):
        q=request(case)
        q["constraints"]["alternatives"]=1
        excluded={f"window_{w}" for w,z in out}|{f"threshold_{z}" for w,z in out}
        q["context"]["actions"]=[a for a in q["context"]["actions"] if a["id"] not in excluded]
        response=bridge("bridge-r24.cjs",{"action":"request","request":q,"memory":{}})
        r=response["result"]
        if response.get("ok") is not True or r.get("version")!=3 or r.get("id")!=q["id"] or type(r.get("used")) is not int or not 0<=r["used"]<=400:
            raise ValueError("CAIN response")
        if len(r["alternatives"])!=1:raise ValueError("no plan")
        a=r["alternatives"][0];w,z,oracle=a["state"]
        if w not in WINDOWS or z not in THRESHOLDS or oracle!=1 or a["path"]!=[f"window_{w}",f"threshold_{z}","oracle"] or a.get("roles")!=a["path"] or a.get("cost")!=3:
            raise ValueError("independent replay failed")
        if any(w==oldw or z==oldz for oldw,oldz in out):raise ValueError("duplicate candidate")
        out.append([w,z])
    return out
def metrics(c):
    tp,fp,fn=c
    return [round(1000*tp/(tp+fn)) if tp+fn else 1000,round(1000*tp/(tp+fp)) if tp+fp else 1000]
def evidence(case,seed,w,z,cycle):
    x,truth,context=native_fixture(case,seed)
    base=counts(baseline(x),truth);result=counts(detect(x,w,z),truth)
    desc=[context[0],round(w*1000/63),round(z*1000/6),*context[1:],*metrics(base)]
    d=dict(schema=SCHEMA,case=case,seed=seed,config=[w,z],cycle=cycle,baseline=base,result=result,
           features=desc,label=int(pass_quality(result)))
    return {**d,"receipt":digest(d)}
def calibrate(profile,case,seed,manual=False):
    if type(manual) is not bool:raise ValueError("manual")
    x,truth,_=native_fixture(case,seed)
    b=counts(baseline(x),truth)
    if not manual and pass_quality(b):
        return {"status":"native_reference_passed","baseline":b,"candidates":[],"synthetic_only":True}
    try: plans=candidates(case)
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,subprocess.SubprocessError):
        return {"status":"cain_unavailable","baseline":b,"candidates":[],"synthetic_only":True}
    path=Path(profile)/"orfeu-cain-r24-diagnostic.sqlite"
    path.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(path,timeout=5)) as db,db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS receipts (cycle INTEGER, case_id TEXT, seed INTEGER, config TEXT, evidence TEXT, digest TEXT PRIMARY KEY)")
        db.execute("CREATE TABLE IF NOT EXISTS state (name TEXT PRIMARY KEY, snapshot TEXT)")
        cycle=db.execute("SELECT COALESCE(max(cycle),0)+1 FROM receipts").fetchone()[0]
        old=db.execute("SELECT cycle FROM receipts WHERE case_id=? AND seed=? LIMIT 1",(case,seed)).fetchone()
        if old:cycle=old[0]
        previously=db.execute("SELECT evidence FROM receipts ORDER BY cycle, rowid").fetchall()
        # Re-evaluate each receipt from independent synthetic truth; arbitrary saved labels rejected.
        allrows=[]
        for (raw,) in previously:
            row=json.loads(raw)
            if row!=evidence(row["case"],row["seed"],*row["config"],row["cycle"]):
                raise ValueError("stored receipt mismatch")
            allrows.append(row)
        added=[]
        reseen={(r["case"],r["seed"],tuple(r["config"])) for r in allrows}
        for w,z in plans:
            row=evidence(case,seed,w,z,cycle)
            if (case,seed,(w,z)) not in reseen:
                if len(allrows)+len(added)>=300:raise RuntimeError("archive full")
                added.append(row)
        states={k:json.loads(v) for k,v in db.execute("SELECT name,snapshot FROM state")}
        res=bridge("orfeu-memory.cjs",{"rows":allrows+added,"added":[r["receipt"] for r in added],"state":states})
        for row in added:
            db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?)",(cycle,case,seed,canon(row["config"]),canon(row),row["receipt"]))
        for k,v in res["state"].items(): db.execute("INSERT OR REPLACE INTO state VALUES (?,?)",(k,canon(v)))
    return {"status":"cain_calibrated","baseline":b,"synthetic_only":True,"new_receipts":len(added),
            "candidates":[evidence(case,seed,*p,cycle) for p in plans],"graph":res["stats"],"ranking_previous":res["ranking_previous"],"neural":res["neural"]}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile",type=Path,required=True)
    p.add_argument("--case",choices=CASES,default=CASES[0])
    p.add_argument("--seed",type=int,default=37)
    p.add_argument("--manual",action="store_true")
    a=p.parse_args();print(canon(calibrate(a.profile,a.case,a.seed,a.manual)))
if __name__=="__main__":main()


