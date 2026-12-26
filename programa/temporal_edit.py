"""Non-generative temporal edit planner for supplied events and registered sources.
No synthesizer, MIDI creation, audio device, pad preset or source fallback.
"""
import hashlib,json,math,re,struct,threading,wave
from fractions import Fraction
from pathlib import Path
SCHEMA="orfeu.temporal-edit/1";ID=re.compile(r"^[A-Za-z0-9_-]{1,64}$");HEX=re.compile(r"^[0-9a-f]{64}$")
class EditError(ValueError):pass
def need(c,m):
 if not c:raise EditError(m)
def keys(d,required):need(type(d) is dict and set(d)==set(required),"typed fields required")
def intv(v,lo,hi):need(type(v) is int and lo<=v<=hi,"integer out of range");return v
def ident(v):need(type(v) is str and ID.fullmatch(v),"invalid identifier");return v
def shahex(v):need(type(v) is str and HEX.fullmatch(v),"invalid identity");return v
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()
def sha_file(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  while True:
   x=f.read(1024*1024)
   if not x:break
   h.update(x)
 return h.hexdigest()
def round_frame(x):
 # Integer rational half-up; never add separately rounded intervals.
 return (2*x.numerator+x.denominator)//(2*x.denominator)
class Registry:
 """Manifest supplied by authorized local application, not HTTP caller."""
 def __init__(self,root,rows):
  self.root=Path(root).resolve();need(self.root.is_dir(),"source root missing")
  self.rows={};need(type(rows) is list and 1<=len(rows)<=128,"bounded registry")
  for r in rows:
   keys(r,{"id","relative","sha256","scope","authorization","sample_rate","frames","channels"})
   ident(r["id"]);shahex(r["sha256"]);shahex(r["authorization"])
   need(r["scope"] in ("user_provided","synthetic_qa"),"authorized local source required")
   need(r["id"] not in self.rows,"duplicate asset")
   need(r["sample_rate"] in (44100,48000),"PCM sample rate unsupported")
   intv(r["frames"],1,r["sample_rate"]*1800);intv(r["channels"],1,2)
   self.rows[r["id"]]=dict(r)
 def verify(self,aid,expected):
  ident(aid);shahex(expected);need(aid in self.rows,"source unavailable; no synthesized fallback")
  r=self.rows[aid];need(r["sha256"]==expected,"source identity mismatch")
  rel=r["relative"];need(type(rel) is str and 1<=len(rel)<=200 and chr(92) not in rel and ":" not in rel and all(x and not x.startswith(".") for x in rel.split("/")),"relative registered source only")
  raw=self.root/rel
  need(raw.resolve().is_relative_to(self.root) and raw.is_file() and raw.suffix.lower()==".wav" and not any(p.is_symlink() for p in [raw,*raw.parents] if p.is_relative_to(self.root)),"local PCM WAV only")
  need(raw.stat().st_size<=64*1024*1024,"source file too large")
  before=sha_file(raw);need(before==expected,"source changed")
  try:
   with wave.open(str(raw),"rb") as w:
    need(w.getcomptype()=="NONE" and w.getsampwidth()==2 and w.getframerate()==r["sample_rate"] and w.getnframes()==r["frames"] and w.getnchannels()==r["channels"],"PCM16 header/manifest mismatch")
  except (wave.Error,EOFError):raise EditError("unsupported PCM source; reimport through existing editor")
  need(sha_file(raw)==before,"source changed during validation")
  return r,raw
 def read_slice(self,aid,expected,start,length):
  r,p=self.verify(aid,expected);intv(start,0,r["frames"]-1);intv(length,1,r["frames"]-start)
  with wave.open(str(p),"rb") as w:w.setpos(start);data=w.readframes(length)
  need(len(data)==length*r["channels"]*2 and sha_file(p)==expected,"incomplete/changed source")
  return data
def compile_plan(reg,p):
 keys(p,{"schema","sample_rate","tempo_milli","steps_per_beat","swing_ppm","pads","patterns","chain"})
 need(p["schema"]==SCHEMA and p["sample_rate"] in (44100,48000),"schema/sample rate")
 sr=p["sample_rate"];tempo=intv(p["tempo_milli"],20000,400000);division=intv(p["steps_per_beat"],1,16);swing=intv(p["swing_ppm"],0,450000)
 step_duration=Fraction(sr*60000,tempo*division);max_micro=int(step_duration/4)
 pads={};assets={};need(type(p["pads"]) is list and 1<=len(p["pads"])<=32,"bounded pad registry")
 for pad in p["pads"]:
  keys(pad,{"id","asset","sha256","start_frame","length_frames","mute"});pid=ident(pad["id"]);need(pid not in pads and type(pad["mute"]) is bool,"pad duplicate/mute")
  key=(pad["asset"],pad["sha256"])
  if key not in assets:assets[key]=reg.verify(*key)[0]
  row=assets[key];need(row["sample_rate"]==sr,"no automatic resampling")
  a=intv(pad["start_frame"],0,row["frames"]-1);n=intv(pad["length_frames"],1,min(row["frames"]-a,sr*30));pads[pid]=dict(pad,authorization=row["authorization"],source_scope=row["scope"],channels=row["channels"])
 patterns={};need(type(p["patterns"]) is list and 1<=len(p["patterns"])<=64,"bounded patterns")
 for pat in p["patterns"]:
  keys(pat,{"id","steps","events"});pid=ident(pat["id"]);steps=intv(pat["steps"],1,256);need(pid not in patterns and type(pat["events"]) is list and len(pat["events"])<=512,"pattern duplicate/size")
  events=[];event_ids=set()
  for e in pat["events"]:
   keys(e,{"id","pad","step","micro_frames","velocity"});eid=ident(e["id"]);need(eid not in event_ids and e["pad"] in pads,"event duplicate/pad missing");event_ids.add(eid)
   intv(e["step"],0,steps-1);intv(e["micro_frames"],-max_micro,max_micro);intv(e["velocity"],0,127);events.append(dict(e))
  patterns[pid]=(steps,events)
 need(type(p["chain"]) is list and 1<=len(p["chain"])<=64,"bounded chain");chain_steps=0;instances=[];events=[];skipped=0
 for index,part in enumerate(p["chain"]):
  keys(part,{"pattern","repeat"});need(part["pattern"] in patterns,"unknown pattern");repeat=intv(part["repeat"],1,32);steps,pat=patterns[part["pattern"]]
  for rep in range(repeat):
   begin=round_frame(chain_steps*step_duration);end=round_frame((chain_steps+steps)*step_duration)
   need(end<=sr*600,"duration limit")
   instances.append({"pattern":part["pattern"],"chain_index":index,"repeat_index":rep,"start_frame":begin,"end_frame":end})
   for e in pat:
    pad=pads[e["pad"]];absolute=chain_steps+e["step"];offset=Fraction(swing,1000000)*step_duration if absolute%2 else 0
    pos=round_frame(absolute*step_duration+offset)+e["micro_frames"]
    need(begin<=pos<end,"microtime outside pattern")
    if pad["mute"] or e["velocity"]==0:skipped+=1;continue
    length=pad["length_frames"];need(pos+length<=sr*600,"event tail bound")
    events.append({"instance":len(instances)-1,"event":e["id"],"pad":e["pad"],"frame":pos,"length_frames":length,"asset":pad["asset"],"sha256":pad["sha256"],"source_start_frame":pad["start_frame"],"velocity":e["velocity"],"gain_num":e["velocity"],"gain_den":127,"authorization":pad["authorization"],"source_scope":pad["source_scope"]})
    need(len(events)<=10000,"event limit")
   chain_steps+=steps
 total=round_frame(chain_steps*step_duration);need(total>0,"empty timeline")
 # No implicit clips, wrap/tails, notes or generated events; tail must fit arranged extent.
 need(all(e["frame"]+e["length_frames"]<=total for e in events),"explicit arrangement must contain sample tail")
 events.sort(key=lambda e:(e["frame"],e["instance"],e["pad"],e["event"]))
 plan={"schema":SCHEMA,"sample_rate":sr,"duration_frames":total,"instances":instances,"events":events,"skipped":skipped,"pad_map":pads,"source_set":[{"asset":k[0],"sha256":k[1]} for k in sorted(assets)],"no_synthesis":True,"no_playback":True}
 plan["plan_sha"]=digest(plan);return plan
class Transport:
 """Deterministic sample-frame cursor. Emits dispatch metadata; no audio clock/device."""
 def __init__(self,reg,plan):
  q=dict(plan);h=q.pop("plan_sha",None);need(h==digest(q),"plan integrity")
  self.reg=reg;self.plan=json.loads(canon(plan));self.position=0;self.playing=False;self.loop=None;self.lock=threading.RLock()
 def _sources(self):
  try:
   for p in self.plan["source_set"]:self.reg.verify(p["asset"],p["sha256"])
  except (EditError,OSError):self.playing=False;raise
 def status(self):
  return {"frame":self.position,"playing":self.playing,"loop":self.loop,"duration_frames":self.plan["duration_frames"],"plan_sha":self.plan["plan_sha"],"metadata_only":True}
 def command(self,op,value=None):
  with self.lock:
   duration=self.plan["duration_frames"];events=[]
   if op=="play":
    need(value is None,"play fields");self._sources();need(self.position<duration,"seek before playback end");self.playing=True
   elif op=="pause":
    need(value is None,"pause fields");self.playing=False
   elif op=="stop":
    need(value is None,"stop fields");self.playing=False;self.position=0
   elif op=="seek":
    self.position=intv(value,0,duration);self.playing=False
   elif op=="loop":
    if value is None:self.loop=None
    else:
     keys(value,{"start","end"});a=intv(value["start"],0,duration-1);b=intv(value["end"],a+1,duration);self.loop=[a,b]
   elif op=="advance":
    n=intv(value,0,self.plan["sample_rate"]*30);need(self.playing,"transport paused")
    self._sources()
    cursor=self.position;remaining=n;wraps=0;playing=self.playing
    # Work in locals; an invalid advance never partially moves the transport.
    while remaining>0:
     if self.loop and not self.loop[0]<=cursor<self.loop[1]:cursor=self.loop[0]
     limit=self.loop[1] if self.loop else duration;step=min(remaining,limit-cursor)
     need(step>0,"end reached")
     events.extend(dict(e,dispatch_offset=n-remaining+e["frame"]-cursor) for e in self.plan["events"] if cursor<=e["frame"]<cursor+step)
     need(len(events)<=10000,"advance event limit");cursor+=step;remaining-=step
     if cursor==limit:
      if self.loop:
       wraps+=1;need(wraps<=32,"loop wrap limit");cursor=self.loop[0]
      else:playing=False;break
    self.position=cursor;self.playing=playing
   elif op=="pad":
    keys(value,{"id","velocity"});pid=ident(value["id"]);vel=intv(value["velocity"],0,127);need(pid in self.plan["pad_map"],"pad unknown")
    pad=self.plan["pad_map"][pid];self.reg.verify(pad["asset"],pad["sha256"])
    if not pad["mute"] and vel:events=[{"pad":pid,"frame":self.position,"asset":pad["asset"],"sha256":pad["sha256"],"source_start_frame":pad["start_frame"],"length_frames":pad["length_frames"],"velocity":vel,"gain_num":vel,"gain_den":127,"authorization":pad["authorization"],"metadata_only":True}]
   else:raise EditError("unknown transport operation")
   return dict(self.status(),events=events)
def technical_fixture_render(reg,plan):
 """QA only: in-memory impulses/silence. No musical audio file is emitted."""
 q=dict(plan);h=q.pop("plan_sha",None);need(h==digest(q),"fixture plan integrity")
 need(all(x["source_scope"]=="synthetic_qa" for x in plan["events"]),"technical fixture only")
 need(plan["duration_frames"]<=plan["sample_rate"]*4,"fixture duration")
 # integer accumulation with exact declared gains, sample offsets, and explicit tail bounds.
 out=[0]*plan["duration_frames"]
 for e in plan["events"]:
  asset=reg.rows[e["asset"]];need(asset["scope"]=="synthetic_qa" and asset["channels"]==1,"fixture mono only")
  raw=reg.read_slice(e["asset"],e["sha256"],e["source_start_frame"],e["length_frames"])
  samples=struct.unpack("<"+"h"*(len(raw)//2),raw);need(sum(v!=0 for v in samples)<=1,"impulse/silence fixture only")
  for i,s in enumerate(samples):out[e["frame"]+i]+=round_frame(Fraction(s*e["gain_num"],e["gain_den"]))
 return out
