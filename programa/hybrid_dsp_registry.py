"""Sidecar capability router. Legacy routes untouched; new routes opt-in and pinned-source only."""
from __future__ import annotations
from pathlib import Path
import hashlib,json,os,tempfile,importlib.util,threading,re
class Unavailable(RuntimeError):pass
def sha(p):
    dig=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(4*1024*1024),b''):dig.update(block)
    return dig.hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def enabled():return os.getenv('ORFEU_HYBRID_DSP')=='1'
class Router:
    def __init__(self,legacy):
        self.legacy=dict(legacy)
        if set(self.legacy)&{'spectral.v1','eq3.v1'}:raise ValueError('collision')
    def call_legacy(self,name,*args,**kwargs):
        if name not in self.legacy:raise Unavailable('motor legado nao registrado')
        return self.legacy[name](*args,**kwargs) # original callable, no redirection
    def status(self):
        deps=all(importlib.util.find_spec(n) is not None for n in ('numpy','scipy','soundfile'))
        return {'schema':'orfeu.hybrid.capabilities/1','enabled':enabled(),'legacy':sorted(self.legacy),'new':{'spectral.v1':enabled() and deps,'eq3.v1':enabled() and deps},'fallback':'legado preservado; novo contrato indisponivel recusa em vez de trocar por motor diferente','device':'CPU'}
    def new(self,name):
        if not enabled() or not self.status()['new'].get(name):raise Unavailable('novo motor nao habilitado/dependencias ausentes; nenhum fallback equivalente')
        if name=='spectral.v1':
            from hybrid_spectral import analyze
            return analyze
        if name=='eq3.v1':
            from hybrid_eq3 import process
            return process
        raise Unavailable('motor desconhecido')
class SourceRegistry:
    """Only trusted owner-authorized register() at orchestration boundary; never from HTTP."""
    def __init__(self,root,additional_roots=()):
        self.root=Path(root).resolve();self.roots=(self.root,*tuple(Path(p).resolve() for p in additional_roots));self.rows={}
    def source_root(self,p):
        p=Path(p).resolve()
        matches=[r for r in self.roots if p.is_relative_to(r)]
        if len(matches)!=1:raise ValueError('fonte fora do escopo')
        return matches[0]
    def register(self,source_id,path,expected_sha,authorized=False):
        if authorized is not True or not isinstance(source_id,str) or re.fullmatch('[A-Za-z0-9_-]{1,80}',source_id) is None:raise ValueError('autorizacao/ID invalido')
        raw=Path(path);p=raw.resolve()
        if self.source_root(p) is None or raw.is_symlink() or p.suffix.lower() not in ('.wav','.flac') or not p.is_file() or sha(p)!=expected_sha:raise ValueError('fonte fora do escopo/hash divergente')
        item={'path':p,'sha':expected_sha,'size':p.stat().st_size,'mtime':p.stat().st_mtime_ns}
        if source_id in self.rows and self.rows[source_id]!=item:raise ValueError('ID conflitante')
        self.rows[source_id]=item
    def get(self,source_id):
        row=self.rows.get(source_id)
        if row is None:raise ValueError('fonte nao autorizada')
        p=row['path'];s=p.stat()
        if self.source_root(p) is None or (s.st_size,s.st_mtime_ns)!=(row['size'],row['mtime']) or sha(p)!=row['sha']:raise ValueError('fonte alterada')
        return row
class Service:
    def __init__(self,registry,out_dir,router):
        self.registry=registry;self.out=Path(out_dir).resolve();self.router=router;self.lock=threading.Lock()
        if self.out==registry.root or self.out.is_relative_to(registry.root) or registry.root.is_relative_to(self.out):raise ValueError('saida separada exigida')
        self.out.mkdir(parents=True,exist_ok=True)
    def _load(self,source_id):
        # guard before decoding arbitrary length
        row=self.registry.get(source_id)
        import soundfile as sf
        info=sf.info(row['path'])
        if not 8000<=info.samplerate<=192000 or not 1<=info.channels<=2 or not 16<=info.frames<=info.samplerate*120 or info.frames*info.channels*8>128*1024*1024:raise ValueError('arquivo ultrapassa limites')
        x,sr=sf.read(row['path'],dtype='float64',always_2d=True)
        if (len(x),sr)!=(info.frames,info.samplerate):raise ValueError('metadata divergente')
        return row,x,sr
    def spectral(self,source_id,points=256,bins=32):
        fn=self.router.new('spectral.v1')
        with self.lock:
            row,x,sr=self._load(source_id);out=fn(x,sr,points,bins);self.registry.get(source_id)
        out.update(source_id=source_id,source_sha256=row['sha'],source_preserved=True);return out
    def eq(self,source_id,bands,ceiling_dbfs,confirmed):
        if confirmed is not True:raise ValueError('confirmacao de edicao necessaria')
        fn=self.router.new('eq3.v1')
        with self.lock:
            # Resolve exact source and metadata first; do not decode/process on valid receipt replay.
            row=self.registry.get(source_id)
            import soundfile as sf
            from hybrid_eq3 import normalize_params
            info=sf.info(row['path']);cfg,ceil=normalize_params(bands,info.samplerate,ceiling_dbfs)
            key=hashlib.sha256(canon({'version':'eq3.v1','source_sha256':row['sha'],'bands':cfg,'ceiling_dbfs':ceil})).hexdigest()
            dest=self.out/(key+'.wav');receipt=self.out/(key+'.json')
            if dest.exists() or receipt.exists():
                if not dest.is_file() or not receipt.is_file() or dest.is_symlink() or receipt.is_symlink():raise ValueError('resultado parcial; sem sobrescrita')
                old=json.loads(receipt.read_text())
                valid_digest=hashlib.sha256(canon({k:v for k,v in old.items() if k!='receipt_sha256'})).hexdigest()
                if old.get('receipt_sha256')!=valid_digest or old.get('source_sha256')!=row['sha'] or old.get('output_sha256')!=sha(dest) or old.get('id')!=key or old.get('bands')!=cfg or old.get('ceiling_dbfs')!=ceil:raise ValueError('recibo divergente')
                return {**old,'reused':True,'requested_source_id':source_id}
            row,x,sr=self._load(source_id);y,r=fn(x,sr,cfg,ceil)
            fd,tmp=tempfile.mkstemp(prefix='.hybrid-',suffix='.wav',dir=self.out);os.close(fd);tmp=Path(tmp)
            try:
                sf.write(tmp,y,sr,subtype='FLOAT')
                info=sf.info(tmp);assert (info.frames,info.channels,info.samplerate)==(r['frames'],r['channels'],sr)
                self.registry.get(source_id)
                # Exclusive link: no overwrite even in race. On unsupported volume fail closed.
                os.link(tmp,dest)
                rec={**r,'id':key,'source_id':source_id,'source_sha256':row['sha'],'output_sha256':sha(dest),'source_preserved':True,'reused':False,'output_file':dest.name}
                rec['receipt_sha256']=hashlib.sha256(canon(rec)).hexdigest()
                with receipt.open('x',encoding='utf8') as f:json.dump(rec,f,allow_nan=False)
                return rec
            finally:
                if tmp.exists():tmp.unlink()
def register(app,service):
    """Only adds namespaced routes when enabled; existing Flask routes never modified."""
    if not enabled():return {'registered':False,'reason':'feature_disabled'}
    if app.extensions.get('orfeu_hybrid_dsp'):return {'registered':True,'idempotent':True}
    paths={'/api/hybrid-dsp/status','/api/hybrid-dsp/spectral','/api/hybrid-dsp/eq3'}
    if paths&{r.rule for r in app.url_map.iter_rules()}:raise ValueError('collision with existing route')
    from flask import Blueprint,request,jsonify
    bp=Blueprint('orfeu_hybrid_dsp_r1',__name__,url_prefix='/api/hybrid-dsp')
    def local():
        return request.remote_addr=='127.0.0.1' and request.host.split(':')[0]=='127.0.0.1' and (request.method=='GET' or request.headers.get('Origin')==request.host_url.rstrip('/'))
    @bp.before_request
    def guard():
        if not local():return jsonify({'error':'local origin required'}),403
        if request.method!='GET' and (not request.is_json or request.content_length is None or request.content_length>16000):return jsonify({'error':'bounded JSON required'}),422
    @bp.get('/status')
    def status():return jsonify(service.router.status())
    @bp.post('/spectral')
    def spectrum_route():
        b=request.get_json(silent=True)
        try:
            if type(b) is not dict or set(b)!={'source_id','points','bins'}:raise ValueError('contract invalid')
            return jsonify(service.spectral(b['source_id'],b['points'],b['bins']))
        except Unavailable as e:return jsonify({'error':str(e)}),503
        except (ValueError,TypeError,OSError):return jsonify({'error':'source or parameters refused'}),422
    @bp.post('/eq3')
    def eq_route():
        b=request.get_json(silent=True)
        try:
            if type(b) is not dict or set(b)!={'source_id','bands','ceiling_dbfs','confirmed'}:raise ValueError('contract invalid')
            return jsonify(service.eq(b['source_id'],b['bands'],b['ceiling_dbfs'],b['confirmed']))
        except Unavailable as e:return jsonify({'error':str(e)}),503
        except (ValueError,TypeError,OSError):return jsonify({'error':'source or parameters refused'}),422
    app.register_blueprint(bp);app.extensions['orfeu_hybrid_dsp']=True
    return {'registered':True,'paths':sorted(paths)}

