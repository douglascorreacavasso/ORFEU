"""Bounded embedded-credit metadata; no identity inference, no audio decoding."""
import hashlib,json,os,shutil,subprocess,time
from pathlib import Path
MAX_SOURCE=500*1024*1024
def read(path,expected):
 p=Path(path);a=p.stat()
 if p.suffix.lower() not in ('.wav','.mp3','.m4a','.mp4','.flac','.ogg','.opus','.aif','.aiff','.aac','.wma','.mov','.mkv','.webm','.m4v','.avi','.mpeg','.mpg'):return {'state':'abstain_format','entries':[]}
 tool=shutil.which('ffprobe')
 if not tool:return {'state':'abstain_tool_missing','entries':[]}
 if a.st_size>MAX_SOURCE:return {'state':'abstain_large_source','entries':[]}
 import psutil
 if psutil.virtual_memory().available<9*2**30 or psutil.cpu_percent(.15)>=55:return {'state':'waiting_resources','entries':[]}
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 if h.hexdigest()!=expected:return {'state':'abstain_source_changed','entries':[]}
 try:
  cp=subprocess.run([tool,'-v','error','-protocol_whitelist','file,pipe','-probesize','1048576','-analyzeduration','1000000','-show_entries','format_tags=artist,album_artist,performer,band:stream_tags=artist,album_artist,performer,band','-of','json',str(p)],capture_output=True,timeout=6,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  if cp.returncode or len(cp.stdout)>65536:return {'state':'abstain_probe_failed','entries':[]}
  d=json.loads(cp.stdout)
 except (OSError,ValueError,subprocess.TimeoutExpired):return {'state':'abstain_probe_failed','entries':[]}
 b=p.stat()
 if (a.st_size,a.st_mtime_ns)!=(b.st_size,b.st_mtime_ns):return {'state':'abstain_source_changed','entries':[]}
 result=[]
 for src in [d.get('format',{}),*(d.get('streams',[])[:16])]:
  for key,value in (src.get('tags') or {}).items():
   k=key.casefold()
   if k not in ('artist','album_artist','performer','band') or not isinstance(value,str) or not 1<=len(value.strip())<=120 or any(ord(c)<32 for c in value):continue
   r={'field':k,'label':value.strip(),'kind':{'artist':'artist','album_artist':'group','performer':'featured','band':'band'}[k]}
   if r not in result:result.append(r)
 return {'state':'observed' if result else 'absent','entries':result,'method':'ffprobe bounded metadata only','source_sha256':expected,'source_size':a.st_size,'source_mtime_ns':a.st_mtime_ns,'observed_ns':time.time_ns(),'identity_certified':False}
