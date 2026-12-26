"""Pure operational ranker math; no pre-trained weights or data."""

import hashlib,json,math,random

ACTIONS=("integrity_review","coverage_review","performance_review")

FIELDS=("checksum_ok","metadata_ratio","coverage_ratio","latency_ms","retry_count","worker_error")

class ContractError(ValueError):pass

def need(ok,msg):
 if not ok:raise ContractError(msg)

def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False,ensure_ascii=True)

def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()

def metric(m):
 need(type(m) is dict and set(m)==set(FIELDS),"typed metrics only")
 need(type(m["checksum_ok"]) is bool and type(m["worker_error"]) is bool,"boolean operational fields")
 for k,maxv in (("metadata_ratio",1),("coverage_ratio",1),("latency_ms",1000),("retry_count",10)):
  x=m[k];need(type(x) in (int,float) and math.isfinite(x) and 0<=x<=maxv,"unsupported numeric metric")
 return [1.0-float(m["checksum_ok"]),1-m["metadata_ratio"],1-m["coverage_ratio"],m["latency_ms"]/1000,m["retry_count"]/10,float(m["worker_error"])]

def initial(seed=231):
 r=random.Random(seed);u=lambda n:[r.uniform(-.2,.2) for _ in range(n)]
 return {"w1":[u(6) for _ in range(8)],"b1":[0.]*8,"w2":[u(8) for _ in range(3)],"b2":[0.]*3}

def forward(w,x):
 h=[math.tanh(sum(a*b for a,b in zip(row,x))+b) for row,b in zip(w["w1"],w["b1"])]
 z=[sum(a*b for a,b in zip(row,h))+b for row,b in zip(w["w2"],w["b2"])]
 zmax=max(z);v=[math.exp(t-zmax) for t in z];total=sum(v);return h,[t/total for t in v]

def train_weight(w,rows,epochs=24):
 w=json.loads(canon(w));r=random.Random(832)
 for epoch in range(epochs):
  order=list(rows);r.shuffle(order)
  for m,label in order:
   x=metric(m);h,p=forward(w,x);idx=ACTIONS.index(label);dz=[v-(i==idx) for i,v in enumerate(p)]
   dh=[sum(dz[i]*w["w2"][i][j] for i in range(3))*(1-h[j]**2) for j in range(8)]
   rate=.06
   for i in range(3):
    for j in range(8):w["w2"][i][j]-=rate*dz[i]*h[j]
    w["b2"][i]-=rate*dz[i]
   for j in range(8):
    for k in range(6):w["w1"][j][k]-=rate*dh[j]*x[k]
    w["b1"][j]-=rate*dh[j]
 return w

def infer(w,m):
 try:x=metric(m)
 except ContractError:return {"action":None,"abstain":True,"reason":"outside typed support"}
 if m["checksum_ok"] and m["metadata_ratio"]>=.95 and m["coverage_ratio"]>=.9 and m["latency_ms"]<=250 and m["retry_count"]<=2 and not m["worker_error"]:return {"action":None,"abstain":True,"reason":"no operational anomaly"}
 _,p=forward(w,x);indices=sorted(range(3),key=lambda i:p[i],reverse=True);i,j=indices[:2]
 # Safety: never rank another technical review ahead of a failed checksum without explicit inspection.
 if not m["checksum_ok"] and ACTIONS[i]!="integrity_review":return {"action":None,"abstain":True,"reason":"integrity gate","confidence":p[i]}
 if p[i]<.72 or p[i]-p[j]<.25:return {"action":None,"abstain":True,"reason":"confidence/margin","confidence":p[i],"probabilities":dict(zip(ACTIONS,p))}
 return {"action":ACTIONS[i],"abstain":False,"confidence":p[i],"probabilities":dict(zip(ACTIONS,p)),"review_required":True}

def evaluate(w,rows):
 total=len(rows);right=answered=selective=0
 for row in rows:
  _,p=forward(w,metric(row["metrics"]));label=ACTIONS[max(range(3),key=lambda i:p[i])];right+=label==row["label"]
  r=infer(w,row["metrics"]);answered+=not r["abstain"];selective+=r["action"]==row["label"]
 return {"n":total,"accuracy":right/total,"coverage":answered/total,"selective_accuracy":selective/answered if answered else None,"answered":answered}
