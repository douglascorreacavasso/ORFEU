"""Read-only separate long B status; no launch, paths from server config only."""
from pathlib import Path
import hashlib,json,time,psutil
def snapshot(directory,plan_sha,short_terminal_sha,A_terminal_sha):
 root=Path(directory).resolve();cp=root/'checkpoint.json';plan=root/'LONG-PLAN.json'
 try:
  if any(x.is_symlink() or x.resolve()!=x for x in (cp,plan)):raise ValueError('unsafe path')
  raw_plan=plan.read_bytes()
  if hashlib.sha256(raw_plan).hexdigest()!=plan_sha:raise ValueError('plan hash')
  p=json.loads(raw_plan);raw=cp.read_bytes();c=json.loads(raw)
  if p.get('A_terminal_checkpoint_sha256')!=A_terminal_sha or p.get('short_terminal_checkpoint_sha256')!=short_terminal_sha or p.get('approved_execution_tier')!='B' or c.get('schema')!='orfeu-rms-continuous-checkpoint/1' or c.get('queue_scope')!='long_B' or c.get('plan_sha256')!=plan_sha:raise ValueError('scope')
  done,blocked,pending,total=(c[k] for k in ('complete_total','blocked','pending','total_long_B'));current=c.get('current')
  if any(type(n) is not int or n<0 for n in (done,blocked,pending,total)) or total!=16 or done+blocked+pending+(1 if current else 0)!=total or len(c['receipts'])!=done+blocked:raise ValueError('counts')
  live=False
  if type(c.get('worker_pid')) is int and isinstance(c.get('worker_created'),(int,float)):
   try:live=abs(psutil.Process(c['worker_pid']).create_time()-c['worker_created'])<.001
   except psutil.NoSuchProcess:pass
  age=max(0,time.time()-cp.stat().st_mtime);state=c['mode']
  if state=='running' and (not live or age>150):state='stale'
  if state=='running' and (root/'PAUSE.REQUEST').exists():state='pause_requested'
  return {'schema':'orfeu-rms-long-B-status/1','available':True,'read_only':True,'scope':'long_B','state':state,'done':done,'blocked':blocked,'pending':pending,'total':total,'active_item':bool(current and live),'worker_live':live,'worker_pid':c['worker_pid'] if live else None,'percent_measured':100*done/total,'reason':c.get('reason'),'checkpoint_age_s':age,'checkpoint_sha256':hashlib.sha256(raw).hexdigest(),'A_history':{'measured':190,'total':190,'checkpoint_sha256':A_terminal_sha},'short_history':{'measured':1945,'quarantine':1,'total':1946,'checkpoint_sha256':short_terminal_sha}}
 except (OSError,ValueError,KeyError,TypeError,psutil.Error):return {'schema':'orfeu-rms-long-B-status/1','available':False,'read_only':True,'state':'unavailable','scope':'long_B'}
