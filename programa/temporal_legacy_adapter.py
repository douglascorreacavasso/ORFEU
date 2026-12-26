"""Exact representability adapter to the existing millisecond arranjo schema.
Only creates edit metadata, never calls render, synthesis or MIDI."""
import math
from pathlib import Path
from temporal_edit import need,digest
def to_legacy_arranjo(registry,plan,authorized_urls,out_dir):
 q=dict(plan);h=q.pop("plan_sha",None);need(h==digest(q),"plan integrity")
 need(plan["sample_rate"]==48000,"legacy arranger uses 48k; reimport explicitly")
 events=plan["events"];need(1<=len(events)<=48,"legacy 1..48 clip limit")
 pads=sorted({e["pad"] for e in events});need(len(pads)<=16,"legacy track limit")
 root=Path(out_dir).resolve();need(root==registry.root,"same local source root required")
 def ms(n):
  need(type(n) is int and n>=0 and n%48==0,"sub-ms microtime not representable; do not round")
  return n//48
 duration=ms(plan["duration_frames"]);need(duration<=300000,"legacy duration bound")
 tracks=[{"id":"pad-"+str(i),"nome":pid,"ganho_db":0,"balanco":0,"mudo":False,"solo":False,"automacao":{},"fx":[],"bus":""} for i,pid in enumerate(pads)]
 mapping={pid:tracks[i]["id"] for i,pid in enumerate(pads)};clips=[];end=0
 for i,e in enumerate(events):
  row,p=registry.verify(e["asset"],e["sha256"])
  need(e["asset"] in authorized_urls,"trusted legacy URL required")
  url=authorized_urls[e["asset"]];need(type(url) is str and url=="/gerados/"+row["relative"] and p.resolve()==(root/row["relative"]).resolve(),"legacy URL source must match exact SHA registration")
  start,offset,length=ms(e["frame"]),ms(e["source_start_frame"]),ms(e["length_frames"])
  need(length>=20 and start+length<=300000 and offset+length<=1800000,"legacy clip duration bounds")
  st=p.stat();identity=str(st.st_size)+":"+str(st.st_mtime_ns)
  clips.append({"id":"event-"+str(i),"pista":mapping[e["pad"]],"nome":"Recorte fornecido","url":url,"identidade":identity,"inicio_ms":start,"recorte_ms":offset,"duracao_ms":length,"fade_in_ms":0,"fade_out_ms":0,"ganho_db":20*math.log10(e["velocity"]/127),"warp":[]})
  end=max(end,start+length)
 tail=duration-end;need(0<=tail<=5000,"legacy tail cannot represent exact extent")
 return {"titulo":"Edicao de recortes fornecidos","pistas":tracks,"clips":clips,"buses":[],"tail_ms":tail}
