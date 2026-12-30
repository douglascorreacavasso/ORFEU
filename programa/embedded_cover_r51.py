from mining_storage import generated
"""Bounded local embedded artwork only. Never decode audio/video frames or fetch covers."""
from pathlib import Path
from dataclasses import dataclass
import base64,hashlib,io,json,os,re,shutil,struct,subprocess,threading,time,warnings
from PIL import Image
MAX_META=16*1024*1024
MAX_IMG=8*1024*1024
MAX_PIXELS=12_000_000
MAX_DIM=8192
MAX_SOURCE=500*1024*1024
MAX_BOXES=20000
MAX_CANDIDATES=8
HEX=re.compile(r'^[0-9a-f]{64}$')
LOCAL=re.compile(r'^/gerados/[^/\\?#]+\.(?:mp3|m4a|mp4|flac|ogg|opus|wav|aac|wma|mov|mkv|webm|m4v|aiff?|mpeg|mpg|avi)$',re.I)
MIMES={'PNG':('image/png','png'),'JPEG':('image/jpeg','jpg'),'WEBP':('image/webp','webp')}
class CoverError(ValueError):pass
class Reader:
 def __init__(self,path):
  self.path=Path(path);self.f=self.path.open('rb');self.size=os.fstat(self.f.fileno()).st_size;self.read_bytes=0
 def __enter__(self):return self
 def __exit__(self,*_):self.f.close()
 def read(self,pos,n):
  if type(pos)is not int or type(n)is not int or pos<0 or n<0 or pos+n>self.size:raise CoverError('metadados truncados')
  if self.read_bytes+n>MAX_META:raise CoverError('limite de metadados')
  self.f.seek(pos);raw=self.f.read(n)
  if len(raw)!=n:raise CoverError('arquivo alterado durante leitura')
  self.read_bytes+=n;return raw
@dataclass
class Candidate:
 raw:bytes
 method:str
 kind:str
 priority:int=0
 declared_mime:str=''
def synchsafe(b):
 if len(b)!=4 or any(x&128 for x in b):raise CoverError('ID3 tamanho inválido')
 return (b[0]<<21)|(b[1]<<14)|(b[2]<<7)|b[3]
def picture(raw,method,ptype=0,mime=''):
 if ptype not in (3,0):return None # frontal / other only, never artist photo or leaflet
 if mime=='-->' or not raw:return None # linked images are never fetched
 if len(raw)>MAX_IMG:raise CoverError('imagem incorporada excede limite')
 return Candidate(raw,method,'front_cover' if ptype==3 else 'embedded_other',0 if ptype==3 else 1,mime)
def desc_end(raw,enc,start):
 if enc in (0,3):
  stop=raw.find(b'\x00',start)
  if stop<0:raise CoverError('descrição ID3 inválida')
  return stop+1
 if enc in (1,2):
  for i in range(start,len(raw)-1,2):
   if raw[i:i+2]==b'\x00\x00':return i+2
 raise CoverError('descrição ID3 inválida')
def apic(frame,major):
 if len(frame)<5:return None
 enc=frame[0]
 if major==2:mime=frame[1:4].decode('latin1');pos=4
 else:
  end=frame.find(b'\x00',1)
  if end<0:raise CoverError('mime ID3 inválido')
  mime=frame[1:end].decode('latin1');pos=end+1
 if pos>=len(frame):raise CoverError('tipo ID3 inválido')
 typ=frame[pos];start=desc_end(frame,enc,pos+1)
 return picture(frame[start:],'id3_pic' if major==2 else 'id3_apic',typ,mime)
def id3(r,pos=0,limit=None):
 if pos+10>r.size:return [],pos
 h=r.read(pos,10)
 if h[:3]!=b'ID3':return [],pos
 major=h[3];flags=h[5];n=synchsafe(h[6:10]);end=pos+10+n
 if major not in (2,3,4) or (major==2 and flags&0x40):raise CoverError('versão/compressão ID3 não suportada')
 if end>r.size or (limit is not None and end>limit):raise CoverError('tag ID3 truncada')
 body=r.read(pos+10,n)
 if flags&0x80:body=body.replace(b'\xff\x00',b'\xff')
 off=0
 if flags&0x40 and major in (3,4):
  if len(body)<4:raise CoverError('tag ID3 estendida truncada')
  off=(4+int.from_bytes(body[:4],'big')) if major==3 else synchsafe(body[:4])
  if not 4<=off<=len(body):raise CoverError('tag ID3 estendida inválida')
 rows=[];frames=0
 while off+(6 if major==2 else 10)<=len(body) and frames<MAX_BOXES:
  frames+=1;k=body[off:off+(3 if major==2 else 4)]
  if not any(k):break
  if not re.fullmatch(rb'[A-Z0-9]{3,4}',k):raise CoverError('frame ID3 inválido')
  if major==2:n=int.from_bytes(body[off+3:off+6],'big');head=6;ff=0
  else:n=synchsafe(body[off+4:off+8]) if major==4 else int.from_bytes(body[off+4:off+8],'big');head=10;ff=body[off+9]
  if n<=0 or off+head+n>len(body):raise CoverError('frame ID3 truncado')
  if k in (b'APIC',b'PIC'):
   f=body[off+head:off+head+n]
   if (major==3 and ff&0xe0) or (major==4 and ff&0x4c):pass # compressed/encrypted/grouped are not guessed
   else:
    if major==4 and ff&1:f=f[4:]
    if major==4 and ff&2 and not flags&0x80:f=f.replace(b'\xff\x00',b'\xff')
    row=apic(f,major)
    if row is not None:rows.append(row)
    if len(rows)>=MAX_CANDIDATES:break
  off+=head+n
 return rows,end+(10 if major==4 and flags&0x10 else 0)
def flac_picture(raw,method):
 pos=0
 def num():
  nonlocal pos
  if pos+4>len(raw):raise CoverError('FLAC picture truncado')
  v=int.from_bytes(raw[pos:pos+4],'big');pos+=4;return v
 def blob():
  nonlocal pos
  n=num()
  if pos+n>len(raw):raise CoverError('FLAC picture inválido')
  v=raw[pos:pos+n];pos+=n;return v
 typ=num();mime=blob().decode('latin1');blob() # description
 for _ in range(4):num()
 data=blob()
 if pos!=len(raw):raise CoverError('FLAC picture trailing bytes')
 return picture(data,method,typ,mime)
def flac(r,pos=0):
 if r.read(pos,4)!=b'fLaC':return []
 pos+=4;rows=[]
 for _ in range(MAX_BOXES):
  h=r.read(pos,4);last=bool(h[0]&0x80);typ=h[0]&0x7f;n=int.from_bytes(h[1:],'big');pos+=4
  if pos+n>r.size:raise CoverError('FLAC metadata truncado')
  if typ==6:
   if n>MAX_IMG+65536:raise CoverError('FLAC picture excede limite')
   pic=flac_picture(r.read(pos,n),'flac_picture')
   if pic is not None:rows.append(pic)
   if len(rows)>=MAX_CANDIDATES:break
  pos+=n
  if last:break
 return rows
def mp4(r):
 rows=[];count=0
 def walk(start,end,parents=()):
  nonlocal count
  if len(parents)>10:raise CoverError('profundidade MP4')
  pos=start
  while pos+8<=end:
   count+=1
   if count>MAX_BOXES:raise CoverError('limite de átomos MP4')
   h=r.read(pos,8);n=int.from_bytes(h[:4],'big');kind=h[4:];head=8
   if n==1:n=int.from_bytes(r.read(pos+8,8),'big');head=16
   if n==0:n=end-pos
   if n<head or pos+n>end:raise CoverError('átomo MP4 inválido')
   a=pos+head;b=pos+n
   if kind in (b'moov',b'udta',b'ilst',b'covr'):walk(a,b,parents+(kind,))
   elif kind==b'meta':
    if a+8<=b:
     probe=r.read(a,8)
     # ISO FullBox normally starts with version/flags; bounded QuickTime variant
     # may start directly with a child atom (recognize only known metadata atoms).
     direct=probe[4:8] in (b'hdlr',b'ilst',b'keys') and 8<=int.from_bytes(probe[:4],'big')<=b-a
     walk(a if direct else a+4,b,parents+(kind,))
   elif kind==b'data' and parents and parents[-1]==b'covr':
    if b-a<8:raise CoverError('covr truncado')
    data_type=int.from_bytes(r.read(a,4),'big')&0xffffff
    if data_type in (0,13,14):
     if b-a-8>MAX_IMG:raise CoverError('covr excede limite')
     pic=picture(r.read(a+8,b-a-8),'mp4_covr',3)
     if pic is not None:rows.append(pic)
     if len(rows)>=MAX_CANDIDATES:return
   pos=b
  if end-pos not in (0,):raise CoverError('átomo MP4 incompleto')
 walk(0,r.size);return rows[:MAX_CANDIDATES]
def comment_packet(raw,method):
 pos=0
 def le():
  nonlocal pos
  if pos+4>len(raw):raise CoverError('comentário truncado')
  n=int.from_bytes(raw[pos:pos+4],'little');pos+=4;return n
 def blob():
  nonlocal pos
  n=le()
  if pos+n>len(raw):raise CoverError('comentário inválido')
  v=raw[pos:pos+n];pos+=n;return v
 blob();n=le()
 if n>MAX_BOXES:raise CoverError('limite de comentários')
 pictures=[];legacy=[]
 for _ in range(n):
  tag=blob();key,sep,v=tag.partition(b'=')
  key=key.upper()
  if sep and key in (b'METADATA_BLOCK_PICTURE',b'COVERART'):
   if len(v)>((MAX_IMG+65536)*4//3+8):raise CoverError('imagem base64 excede limite')
   try:data=base64.b64decode(v,validate=True)
   except Exception:raise CoverError('imagem base64 inválida')
   c=flac_picture(data,method+'_picture') if key==b'METADATA_BLOCK_PICTURE' else picture(data,method+'_coverart',0)
   if c is not None:(pictures if key==b'METADATA_BLOCK_PICTURE' else legacy).append(c)
   if len(pictures)+len(legacy)>=MAX_CANDIDATES:break
 return pictures+legacy
def ogg(r):
 pos=0;serial=None;packet=bytearray();phase=0
 for _ in range(4096):
  if pos+27>r.size:break
  h=r.read(pos,27)
  if h[:4]!=b'OggS' or h[4]!=0:raise CoverError('página Ogg inválida')
  sn=h[14:18];lacing=r.read(pos+27,h[26]);a=pos+27+h[26];b=a+sum(lacing)
  if b>r.size:raise CoverError('página Ogg truncada')
  if serial is None:serial=sn
  if sn==serial:
   for n in lacing:
    if len(packet)+n>MAX_META:raise CoverError('pacote Ogg excede limite')
    packet.extend(r.read(a,n));a+=n
    if n<255:
     raw=bytes(packet);packet.clear()
     if phase==0:
      if not (raw.startswith(b'\x01vorbis') or raw.startswith(b'OpusHead')):return []
      phase=1
     elif phase==1:
      if raw.startswith(b'\x03vorbis'):return comment_packet(raw[7:],'vorbis')
      if raw.startswith(b'OpusTags'):return comment_packet(raw[8:],'opus')
      return []
  pos=b
 return []
def riff_id3(r):
 if r.size<12:return []
 h=r.read(0,12)
 if h[:4]!=b'RIFF' or h[8:]!=b'WAVE':return []
 pos=12;end=min(r.size,8+int.from_bytes(h[4:8],'little'))
 for _ in range(MAX_BOXES):
  if pos+8>end:break
  h=r.read(pos,8);n=int.from_bytes(h[4:],'little');start=pos+8
  if start+n>end:raise CoverError('RIFF truncado')
  if h[:4].lower()==b'id3 ':return id3(r,start,start+n)[0]
  pos=start+n+(n&1)
 return []
def header_candidates(path):
 with Reader(path) as r:
  head=r.read(0,min(12,r.size));rows=[];known=False
  if head[:3]==b'ID3':
   rows,end=id3(r);known=True
   if end+4<=r.size and r.read(end,4)==b'fLaC':rows+=flac(r,end)
  elif head[:4]==b'fLaC':rows=flac(r);known=True
  elif head[:4]==b'OggS':rows=ogg(r);known=True
  elif head[4:8] in (b'ftyp',b'moov',b'wide',b'free',b'mdat'):rows=mp4(r);known=True
  elif head[:4]==b'RIFF':rows=riff_id3(r);known=True
  elif Path(path).suffix.lower()=='.mp3':known=True # no ID3 at header
  return rows,r.read_bytes,known
def validate(c):
 if not c.raw or len(c.raw)>MAX_IMG:raise CoverError('limite imagem')
 with warnings.catch_warnings():
  warnings.simplefilter('error',Image.DecompressionBombWarning)
  with Image.open(io.BytesIO(c.raw)) as im:
   fmt=im.format;w,h=im.size
   if fmt not in MIMES or w<1 or h<1 or w>MAX_DIM or h>MAX_DIM or w*h>MAX_PIXELS or getattr(im,'n_frames',1)!=1:raise CoverError('formato/dimensões inválidos')
   im.verify()
  with Image.open(io.BytesIO(c.raw)) as im:im.load()
 mime,ext=MIMES[fmt]
 declared=c.declared_mime.casefold().strip()
 declared={'jpg':'image/jpeg','jpeg':'image/jpeg','png':'image/png','image/jpg':'image/jpeg','webp':'image/webp'}.get(declared,declared)
 if declared and declared not in (mime,'application/octet-stream'):raise CoverError('MIME de imagem divergente')
 return {'mime':mime,'ext':ext,'width':w,'height':h,'method':c.method,'picture_kind':c.kind,'bytes':len(c.raw),'image_sha256':hashlib.sha256(c.raw).hexdigest()}
def bounded_command(cmd,max_bytes,timeout):
 p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 raw=bytearray();too_big=False
 def read():
  nonlocal too_big
  while True:
   b=p.stdout.read(65536)
   if not b:return
   if len(raw)+len(b)>max_bytes:
    too_big=True
    try:p.terminate()
    except OSError:pass
    return
   raw.extend(b)
 t=threading.Thread(target=read,daemon=True);t.start()
 try:
  code=p.wait(timeout=timeout);t.join(1)
  if code or too_big or t.is_alive():raise CoverError('leitura de imagem externa local interrompida')
  return bytes(raw)
 except subprocess.TimeoutExpired:raise CoverError('timeout metadados')
 finally:
  if p.poll() is None:p.terminate();p.wait(timeout=5)
  p.stdout.close()
def attached_picture(path,ffmpeg=None):
 fp=shutil.which('ffprobe');ff=shutil.which('ffmpeg') or ffmpeg
 if not fp and ffmpeg:
  expected=Path(ffmpeg).with_name('ffprobe.exe' if os.name=='nt' else 'ffprobe')
  if expected.is_file():fp=str(expected)
 if not fp or not ff:return None
 raw=bounded_command([fp,'-v','error','-protocol_whitelist','file,pipe','-probesize','1048576','-analyzeduration','0','-show_entries','stream=index,codec_type,codec_name:stream_disposition=attached_pic','-of','json',str(path)],128*1024,8)
 d=json.loads(raw)
 for s in d.get('streams',[]):
  idx=s.get('index')
  if s.get('codec_type')=='video' and s.get('disposition',{}).get('attached_pic')==1 and s.get('codec_name') in ('mjpeg','png','webp') and type(idx)is int and 0<=idx<1024:
   raw=bounded_command([str(ff),'-v','error','-nostdin','-protocol_whitelist','file,pipe','-threads','1','-probesize','1048576','-analyzeduration','0','-i',str(path),'-map',f'0:{idx}','-frames:v','1','-c:v','copy','-f','image2pipe','pipe:1'],MAX_IMG,12)
   return picture(raw,'ffprobe_attached_pic',3)
 return None
def inspect(path,*,fallback=False,ffmpeg=None):
 """Return verified artwork and actual metadata; no inference or generated artwork."""
 try:rows,n,known=header_candidates(path)
 except (CoverError,OSError,OverflowError) as e:return {'state':'blocked','reason':str(e),'header_read_only':True},None
 invalid=False
 for c in sorted(rows,key=lambda v:v.priority):
  try:return {'state':'embedded','metadata':validate(c),'header_bytes_read':n,'header_read_only':True},c.raw
  except Exception:invalid=True # malformed embedded image never escapes the request
 if fallback:
  try:
   c=attached_picture(path,ffmpeg)
   if c:return {'state':'embedded','metadata':validate(c),'header_bytes_read':n,'header_read_only':False},c.raw
  except Exception:invalid=True # malformed attachment or local probe fails closed
 return {'state':'blocked' if invalid or not known else 'absent','reason':'imagem inválida ou formato não verificável' if invalid or not known else 'nenhuma capa incorporada verificável','header_bytes_read':n,'header_read_only':True},None



class CoverStore:
 """Private SHA-keyed manifest, safe image cache inside existing generated-artifact folder."""
 def __init__(self,root):
  self.root=Path(root).resolve(strict=True)
  self.media=self.root/'gerados';self.cache=self.root/'dados_aprendizado'/'capas_embutidas_r51'
  self.lock=threading.Lock()
 def source(self,url):
  if not isinstance(url,str) or not LOCAL.fullmatch(url):raise CoverError('origem não autorizada')
  try:p=generated(self.root,url.split('/')[-1])
  except ValueError as e:raise CoverError('origem local indisponível') from e
  if not p.is_file():raise CoverError('origem local indisponível')
  return p
 def sig(self,p):
  s=p.stat();return {'bytes':s.st_size,'mtime_ns':s.st_mtime_ns,'device':int(s.st_dev),'inode':int(s.st_ino)}
 def cachepath(self,key):
  if not isinstance(key,str) or not HEX.fullmatch(key):raise CoverError('SHA inválido')
  if self.cache.is_symlink() or self.cache.parent.is_symlink() or not self.cache.resolve().is_relative_to(self.root):raise CoverError('cache inválido')
  return self.cache/(key+'.json')
 def read(self,key):
  p=self.cachepath(key)
  if not p.is_file() or p.is_symlink() or p.stat().st_size>128*1024:return None
  try:
   doc=json.loads(p.read_text(encoding='utf8'))
   if not isinstance(doc,dict) or doc.get('schema')!='orfeu-embedded-cover/1' or doc.get('source_sha256')!=key or doc.get('state') not in ('embedded','absent','blocked') or not isinstance(doc.get('bindings'),dict):return None
   return doc
  except (OSError,ValueError,TypeError):return None
 def image(self,doc,*,hash_check=False):
  u=doc.get('cover_url');m=doc.get('metadata') or {}
  if not isinstance(m,dict):return None
  key=m.get('image_sha256');w=m.get('width');h=m.get('height')
  if type(w)is not int or type(h)is not int or not (0<w<=MAX_DIM and 0<h<=MAX_DIM and w*h<=MAX_PIXELS):return None
  if (m.get('mime'),m.get('ext')) not in MIMES.values() or m.get('method') not in ('id3_apic','id3_pic','mp4_covr','flac_picture','vorbis_picture','vorbis_coverart','opus_picture','opus_coverart','ffprobe_attached_pic') or m.get('picture_kind') not in ('front_cover','embedded_other'):return None
  if type(m.get('bytes')) is not int or not 0<m['bytes']<=MAX_IMG:return None
  if not isinstance(key,str) or not HEX.fullmatch(key) or m.get('ext') not in ('png','jpg','webp'):return None
  if u!='/gerados/capa-r51-'+key+'.'+m['ext']:return None
  p=self.media/u.split('/')[-1]
  if p.is_symlink() or not p.is_file() or p.resolve().parent!=self.media.resolve() or self.sig(p)!=doc.get('image_signature') or p.stat().st_size!=m['bytes']:return None
  if hash_check and self.sha(p)!=key:return None
  return p
 def sha(self,p):
  d=hashlib.sha256()
  with p.open('rb') as f:
   for raw in iter(lambda:f.read(1024*1024),b''):d.update(raw)
  return d.hexdigest()
 def public(self,doc):
  state=doc.get('state','unknown')
  v={'state':state,'metadata':doc.get('metadata') if state=='embedded' else None,'source_preserved':True,'generated_cover':False,'fallback_checked':bool(doc.get('fallback_checked'))}
  if state=='embedded':
   v.update(cover_url=doc['cover_url'],cover_origin='embedded')
  elif state=='absent':v['reason']='Nenhuma capa incorporada verificável.'
  elif state=='blocked':v['reason']='Metadados ou imagem não verificáveis. Original preservado.'
  return v
 def binding_path(self,url):
  if not isinstance(url,str) or not LOCAL.fullmatch(url):raise CoverError('origem inválida')
  self.cachepath('0'*64)
  return self.cache/('binding-'+hashlib.sha256(url.encode('utf8')).hexdigest()+'.json')
 def bound_sha(self,url,signature):
  p=self.binding_path(url)
  if p.is_symlink() or not p.is_file() or p.stat().st_size>4096:return None
  try:
   v=json.loads(p.read_text(encoding='utf8'))
   if v.get('url')==url and v.get('signature')==signature and HEX.fullmatch(v.get('source_sha256','')):return v['source_sha256']
  except (OSError,ValueError,TypeError):pass
  return None
 def set_binding(self,url,key,signature):
  p=self.binding_path(url)
  if p.is_symlink():raise CoverError('vínculo cache inválido')
  import tempfile
  fd,tmp=tempfile.mkstemp(dir=self.cache,prefix='.binding-r51-',suffix='.tmp')
  try:
   with os.fdopen(fd,'w',encoding='utf8') as o:json.dump({'url':url,'source_sha256':key,'signature':signature},o,ensure_ascii=False);o.flush();os.fsync(o.fileno())
   os.replace(tmp,p)
  finally:
   if os.path.exists(tmp):os.unlink(tmp)
 def lookup(self,url,key):
  """List GET is pure metadata/stat only: never extract, hash, decode or write."""
  try:
   p=self.source(url);signature=self.sig(p);key=key or self.bound_sha(url,signature)
   if not key:return None
   doc=self.read(key)
   if doc is None or doc['bindings'].get(url)!=signature:return None
   if doc.get('state')=='embedded' and self.image(doc) is None:return None
   return self.public(doc)
  except (OSError,CoverError,TypeError,ValueError,KeyError,AttributeError):return None
 def write_doc(self,key,doc):
  p=self.cachepath(key);self.cache.mkdir(parents=True,exist_ok=True)
  # Recheck after creation to avoid traversing symlink/reparse substitution.
  p=self.cachepath(key)
  if p.is_symlink():raise CoverError('recibo de capa inválido')
  import tempfile
  fd,tmp=tempfile.mkstemp(dir=self.cache,prefix='.capa-r51-',suffix='.tmp')
  try:
   with os.fdopen(fd,'w',encoding='utf8') as o:json.dump(doc,o,ensure_ascii=False,indent=2);o.flush();os.fsync(o.fileno())
   os.replace(tmp,p)
  finally:
   if os.path.exists(tmp):os.unlink(tmp)
 def persist_image(self,raw,m):
  import tempfile
  key=m['image_sha256'];p=self.media/('capa-r51-'+key+'.'+m['ext'])
  if p.resolve().parent!=self.media.resolve() or p.is_symlink():raise CoverError('destino capa inválido')
  if p.exists():
   if not p.is_file() or p.stat().st_size!=m['bytes'] or self.sha(p)!=key:raise CoverError('cache de imagem divergente')
  else:
   fd,tmp=tempfile.mkstemp(dir=self.media,prefix='.embedded-r51-',suffix='.tmp')
   try:
    with os.fdopen(fd,'wb') as o:o.write(raw);o.flush();os.fsync(o.fileno())
    try:os.link(tmp,p)
    except FileExistsError:
     if p.is_symlink() or self.sha(p)!=key:raise CoverError('cache de imagem concorrente divergente')
   finally:os.unlink(tmp)
  return '/gerados/'+p.name,self.sig(p)
 def extract(self,url,key=None,*,verified_digest=False,fallback=False,ffmpeg=None):
  """Only one source during actual processing or explicit individual request."""
  if not self.lock.acquire(blocking=False):return {'state':'waiting','reason':'Outra capa está sendo conferida.','source_preserved':True}
  try:
   p=self.source(url);before=self.sig(p)
   if before['bytes']>MAX_SOURCE:return {'state':'blocked','reason':'Limite de arquivo local de 500 MiB.','source_preserved':True}
   if not verified_digest:
    import psutil
    if psutil.virtual_memory().available<8*2**30 or psutil.cpu_percent(.15)>=65:return {'state':'waiting','reason':'Aguardando recursos para conferir a capa.','source_preserved':True}
    actual=self.sha(p)
    if key is not None and key!=actual:return {'state':'blocked','reason':'Original mudou desde o recibo anterior.','source_preserved':True}
    key=actual
   elif not isinstance(key,str) or not HEX.fullmatch(key):raise CoverError('SHA comprovado exigido')
   if self.sig(p)!=before:raise CoverError('arquivo mudou durante leitura')
   doc=self.read(key)
   if doc and doc.get('state')=='embedded' and self.image(doc,hash_check=True):
    bindings=dict(doc['bindings'])
    if len(bindings)<128 or url in bindings:bindings[url]=before
    doc['bindings']=bindings;self.write_doc(key,doc);self.set_binding(url,key,before);return self.public(doc)
   if doc and doc.get('state')=='absent' and (not fallback or doc.get('fallback_checked')):
    bindings=dict(doc['bindings'])
    if len(bindings)<128 or url in bindings:bindings[url]=before
    doc['bindings']=bindings;self.write_doc(key,doc);self.set_binding(url,key,before);return self.public(doc)
   result,raw=inspect(p,fallback=fallback,ffmpeg=ffmpeg)
   if self.sig(p)!=before:raise CoverError('arquivo mudou durante leitura de metadados')
   bindings=dict(doc.get('bindings',{})) if doc else {}
   if len(bindings)<128 or url in bindings:bindings[url]=before
   doc={'schema':'orfeu-embedded-cover/1','source_sha256':key,'bindings':bindings,'state':result['state'],'metadata':result.get('metadata'),'reason':result.get('reason'),'fallback_checked':bool(fallback and (shutil.which('ffprobe') or (ffmpeg and Path(ffmpeg).with_name('ffprobe.exe' if os.name=='nt' else 'ffprobe').is_file()))),'updated':time.time(),'source_preserved':True}
   if result['state']=='embedded':
    doc['cover_url'],doc['image_signature']=self.persist_image(raw,result['metadata'])
   self.write_doc(key,doc);self.set_binding(url,key,before)
   return self.public(doc)
  except (OSError,CoverError,ValueError,TypeError,KeyError,AttributeError):return {'state':'blocked','reason':'Capa local não pôde ser verificada. Original preservado.','source_preserved':True}
  finally:self.lock.release()
