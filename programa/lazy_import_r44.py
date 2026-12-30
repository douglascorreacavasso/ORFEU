from mining_storage import output_root, generated, ensure_free
"""Native, lazy and resumable ORFEU import queue. A selection reads metadata only.
Only a user-authorized file selected in the desktop picker is materialized, one at a time,
when processing is requested. No cloning, generation, voice identity or neural training.
"""
import hashlib,json,os,re,sqlite3,threading,time,uuid,tempfile
from contextlib import closing
from pathlib import Path
from flask import jsonify,request
from qualidade_sonora import EXTENSOES,VIDEO_DEMUXERS,conferir_audio_video
SERVICE=None
SCHEMA="""
CREATE TABLE IF NOT EXISTS entries(seq INTEGER PRIMARY KEY AUTOINCREMENT,id TEXT UNIQUE NOT NULL,path TEXT NOT NULL,path_key TEXT NOT NULL,name TEXT NOT NULL,ext TEXT NOT NULL,size INTEGER NOT NULL,mtime INTEGER NOT NULL,dev TEXT NOT NULL,inode TEXT NOT NULL,group_name TEXT NOT NULL,state TEXT NOT NULL,sha TEXT,url TEXT,stage TEXT,receipt TEXT,error TEXT,reused INTEGER NOT NULL DEFAULT 0,created REAL NOT NULL,updated REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ix_lazy_state ON entries(state,seq);
CREATE TABLE IF NOT EXISTS control(k TEXT PRIMARY KEY,v TEXT NOT NULL);
"""
FINAL=('complete','duplicate','missing','changed','blocked','cancelled')
PENDING=('pending','interrupted')
class MiningCheckpointHold(RuntimeError):pass
def now():return time.time()
def path_sig(p):
    s=p.stat();return (s.st_size,s.st_mtime_ns,str(s.st_dev),str(s.st_ino))
def safe_selected(raw):
    if not isinstance(raw,(str,Path)):raise ValueError('path')
    p=Path(raw)
    if not p.is_absolute() or str(p).startswith('\\\\') or p.is_symlink():raise ValueError('local file')
    p=p.resolve(strict=True)
    if not p.is_file() or p.suffix.lower() not in EXTENSOES:raise ValueError('formato')
    return p
def sha_file(p,check=None):
    h=hashlib.sha256()
    with p.open('rb') as f:
        while True:
            b=f.read(1024*1024)
            if not b:break
            h.update(b)
            if check:check()
    return h.hexdigest()
def same(p,row):
    return not p.is_symlink() and p.is_file() and path_sig(p)==tuple(row[k] for k in ('size','mtime','dev','inode'))
def safe_group(group):
    if not isinstance(group,str) or len(group)>80 or any(ord(c)<32 or ord(c)==127 for c in group):raise ValueError('Grupo inválido.')
    return group.strip()
class Queue:
    def __init__(self,app,root,ff,*,catalog_list=None,catalog_add=None,guard=None,mode='mining'):
        self.medindo=None;self.medidas_tentadas=set()
        self.app=app;self.root=Path(root).resolve();self.out=output_root(self.root);self.out.mkdir(parents=True,exist_ok=True)
        self.db=self.root/'dados_aprendizado'/'lazy_import_r44.sqlite3';self.db.parent.mkdir(parents=True,exist_ok=True)
        if catalog_list is None or catalog_add is None:
            from biblioteca import listar,add_som
            catalog_list=catalog_list or listar;catalog_add=catalog_add or add_som
        self.catalog_list=catalog_list;self.catalog_add=catalog_add;self.ff=ff
        if guard is None:
            from hybrid_desktop_r5 import guard
        self.guard=guard;self.analysis_mode=mode
        self.lock=threading.RLock();self.worker=None;self.pause_requested=False;self.token=uuid.uuid4().hex
        import psutil
        self.foreign_owner=False
        with closing(self.conn()) as c,c:
            c.executescript(SCHEMA)
            old=c.execute("SELECT v FROM control WHERE k='owner'").fetchone()
            try:
                pid,created=json.loads(old[0]);self.foreign_owner=pid!=os.getpid() and psutil.Process(pid).create_time()==created
            except (TypeError,ValueError,IndexError,psutil.Error):pass
            if not self.foreign_owner:
                c.execute("INSERT OR REPLACE INTO control VALUES('owner',?)",(json.dumps([os.getpid(),psutil.Process().create_time()]),))
                c.execute("UPDATE entries SET state='interrupted',stage='interrupted',updated=? WHERE state='processing'",(now(),))
                c.execute("INSERT OR REPLACE INTO control VALUES('mode','idle')")
    def conn(self):
        c=sqlite3.connect(self.db,timeout=10);c.row_factory=sqlite3.Row;c.execute('PRAGMA busy_timeout=10000');return c
    def mode(self,c):return c.execute("SELECT v FROM control WHERE k='mode'").fetchone()[0]
    def mode_set(self,value):
        with closing(self.conn()) as c,c:c.execute("INSERT OR REPLACE INTO control VALUES('mode',?)",(value,))
    def update(self,i,**v):
        allowed={'state','sha','url','stage','receipt','error','reused'}
        if not set(v)<=allowed:raise ValueError('update')
        v['updated']=now()
        with closing(self.conn()) as c,c:c.execute("UPDATE entries SET "+','.join(k+'=?' for k in v)+" WHERE id=?",list(v.values())+[i])
    def get(self,i):
        with closing(self.conn()) as c:return dict(c.execute("SELECT * FROM entries WHERE id=?",(i,)).fetchone())
    def selected(self,paths,group=''):
        """Trusted native picker only; never called by an HTTP path-registration route."""
        if self.foreign_owner:raise ValueError('Outra instância possui a fila.')
        group=safe_group(group)
        if not isinstance(paths,(list,tuple)) or len(paths)>20000:raise ValueError('Seleção excede 20.000 arquivos.')
        added=duplicates=invalid=0;bytes_added=0
        with self.lock,closing(self.conn()) as c,c:
            for raw in paths:
                try:
                    p=safe_selected(raw);sig=path_sig(p)
                    if sig[0]<=0:invalid+=1;continue
                    key=os.path.normcase(str(p));ident=hashlib.sha256(json.dumps([key,*sig],separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
                    t=now();res=c.execute("INSERT OR IGNORE INTO entries(id,path,path_key,name,ext,size,mtime,dev,inode,group_name,state,stage,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?,'pending','reference_only',?,?)",(ident,str(p),key,p.name[:240],p.suffix.lower(),*sig,group,t,t))
                    if res.rowcount:added+=1;bytes_added+=sig[0]
                    else:duplicates+=1
                except (ValueError,OSError,RuntimeError):invalid+=1
        return {'ok':True,'selected':len(paths),'added':added,'duplicate_paths':duplicates,'invalid':invalid,'bytes_referenced':bytes_added,'media_bytes_read':0,'copied':0}
    def _existing(self,digest):
        for x in self.catalog_list():
            if 'fonte_original' not in (x.get('tags') or []) or (x.get('source_metadata') or {}).get('source_sha256')!=digest:continue
            u=x.get('url')
            if not isinstance(u,str) or not re.fullmatch(r'/gerados/[^/\\?#]+',u):continue
            p=generated(self.root,u.split('/')[-1],required=False)
            if p.is_file() and sha_file(p)==digest:return x
        return None
    def _materialize(self,row,p,digest):
        # Single streaming copy during processing only. The user's original is never moved.
        if row['size']>500*1024*1024:raise ValueError('Arquivo excede limite de processamento de 500 MiB.')
        try:ensure_free(self.root,self.root,self.out)
        except OSError as e:raise MiningCheckpointHold(str(e)) from e
        ext=row['ext'];name='fonte_lazy_'+uuid.uuid4().hex+ext;dst=self.out/name
        with tempfile.TemporaryDirectory(dir=self.out,prefix='.lazy-r44-') as temp:
            q=Path(temp)/name;h=hashlib.sha256();total=0
            with p.open('rb') as a,q.open('xb') as z:
                while True:
                    b=a.read(1024*1024)
                    if not b:break
                    total+=len(b)
                    if total>row['size']:raise ValueError('Origem alterada.')
                    z.write(b);h.update(b)
                z.flush();os.fsync(z.fileno())
            if total!=row['size'] or h.hexdigest()!=digest or not same(p,row):raise ValueError('Origem alterada.')
            video=conferir_audio_video(self.ff(),q) if ext in VIDEO_DEMUXERS else {}
            assert not dst.exists();os.link(q,dst)
        name_txt=Path(row['name']).stem.translate(str.maketrans('','','<>&"'+chr(39)))[:120] or 'Original local'
        group=row['group_name'];tags=['importado','fonte_original','referencia-local-r44']
        if video:tags.append('video_original')
        if group:tags.append('grupo_usuario:'+group)
        provenance={'group_label':group or None,'group_origin':'user' if group else None,'source_sha256':digest,'bytes':total,'original_filename':row['name'],'source_kind':video.get('source_kind','audio'),'duplicate_source_sha':False,'identity_confirmed':False,**video,'import_intent':{'analyze':True,'learn':True,'clone':False,'voice_authorized':False,'learning_state':'not_requested','review_state':'optional_review','clone_state':'not_requested'},'lazy_selection_id':row['id'],'original_preserved':True}
        url='/gerados/'+name
        self.catalog_add(name_txt,url,tags=tags,tipo='musica',source_metadata=provenance)
        return {'nome':name_txt,'url':url,'tags':tags,'source_metadata':provenance}
    def _available(self):
        self.guard();ensure_free(self.root,self.root,self.out)
        p=self.app.extensions.get('r15_pipeline')
        if self.analysis_mode=='mining' and (p is None or not p.status()['adapter_available']):raise RuntimeError('Separador local indisponível.')
        if p and (p.status()['running'] or p.status().get('worker_live')):raise RuntimeError('Outra mineração em curso.')
        tech=self.app.extensions.get('rms_incremental')
        if tech is None or tech.status().get('foreign_owner'):raise RuntimeError('Fila técnica indisponível.')
        if tech.status().get('mode') in ('running','pausing'):raise RuntimeError('Outra medição técnica em curso.')
        try:
            from fila import listar
            if any(x.get('estado') in ('fila','rodando') for x in listar()):raise RuntimeError('Outra tarefa de áudio em curso.')
        except ImportError:pass
    def _process(self,row):
        i=row['id'];p=Path(row['path'])
        if not p.exists():self.update(i,state='missing',stage='source_missing',error='Origem ausente; selecione novamente.');return
        if not same(p,row):self.update(i,state='changed',stage='source_changed',error='Origem alterada; selecione novamente.');return
        if row['size']>500*1024*1024:self.update(i,state='blocked',stage='limit',error='Limite atual de processamento: 500 MiB.');return
        self.update(i,state='processing',stage='hashing',error=None)
        digest=sha_file(p)
        if not same(p,row):self.update(i,state='changed',stage='source_changed',error='Origem alterada durante leitura.');return
        self.update(i,sha=digest,stage='deduplicating')
        entry=self._existing(digest);reused=entry is not None
        if entry is None:
            self.guard();self.update(i,stage='materializing')
            entry=self._materialize(row,p,digest)
        url=entry['url'];self.update(i,url=url,reused=int(reused),stage='technical')
        # Only the currently processed and already SHA-verified local original.
        # Never extract artwork during list selection/intake; artwork failure is nonfatal.
        cover_store=self.app.extensions.get('r51_covers')
        if cover_store:
            try:cover_store.extract(url,digest,verified_digest=True,fallback=False)
            except (OSError,ValueError,RuntimeError):pass
        q=self.app.extensions['rms_incremental']
        q.add(url,entry['nome'],digest)
        if q.status()['mode'] in ('complete','running','paused','resource_wait'):q.start()
        pipe=self.app.extensions.get('r15_pipeline')
        if self.analysis_mode=='mining':
            jobs=pipe.status()['jobs'];j=jobs.get(digest)
            if j and j['state'] in ('awaiting_validation','archived'):
                self.update(i,state='duplicate' if reused else 'complete',stage='receipt_verified',receipt=j['receipt_sha256']);return
            parou=lambda j:bool(j and (j['state']=='paused' or (j['state']=='blocked' and j.get('resume_available'))))
            if j and j['state']=='blocked' and not parou(j):raise RuntimeError('Mineração bloqueada, revisão técnica necessária.')
            label=(entry.get('source_metadata') or {}).get('group_label') or next((t[14:] for t in entry.get('tags',[]) if isinstance(t,str) and t.startswith('grupo_usuario:')),'')
            self.update(i,stage='mining')
            scope='group:'+label if label else 'ungrouped'
            retomadas=0
            def retomar():
                # Iniciar ou continuar a fila já é o pedido de retomada; a pausa da pessoa vem antes.
                while True:
                    if self.pause_requested:raise MiningCheckpointHold('Pausa solicitada; checkpoint preservado.')
                    try:
                        if pipe.worker and pipe.worker.is_alive():raise RuntimeError('Trecho anterior terminando.')
                        self.guard();break
                    except Exception:self.mode_set('resource_wait');time.sleep(2)
                self.mode_set('running');pipe.resume(digest,True,scope)
            if parou(j):retomadas=1;retomar()
            elif not j or j['state']!='waiting_resources':
                while True:
                    try:self.guard();break
                    except Exception:
                        if self.pause_requested:raise MiningCheckpointHold('Pausa antes da separação.')
                        self.mode_set('resource_wait');time.sleep(2)
                self.mode_set('running');pipe.start(url,True,digest,scope)
            deadline=time.monotonic()+7260
            while time.monotonic()<deadline:
                j=pipe.status()['jobs'].get(digest)
                if j and j['state'] in ('awaiting_validation','archived'):
                    self.update(i,state='complete',stage='receipt_verified',receipt=j['receipt_sha256'])
                    for _ in range(40):
                        if not (pipe.worker and pipe.worker.is_alive()):break
                        time.sleep(.25)
                    return
                if j and j['state']=='waiting_resources' and not pipe.status().get('worker_live'):
                    if self.pause_requested:raise MiningCheckpointHold('Pausa solicitada; checkpoint preservado.')
                    if not j.get('resume_available'):raise MiningCheckpointHold('Checkpoint não confirmado para retomada.')
                    self.mode_set('resource_wait')
                    try:self.guard()
                    except Exception:time.sleep(2);deadline=time.monotonic()+7260;continue
                    self.mode_set('running');pipe.resume(digest,True,scope);deadline=time.monotonic()+7260;continue
                if parou(j):
                    if self.pause_requested:raise MiningCheckpointHold('Pausa solicitada; checkpoint preservado.')
                    if retomadas>=2:raise RuntimeError('Não consegui retomar esta música.')
                    retomadas+=1;retomar();deadline=time.monotonic()+7260;continue
                if j and j['state']=='blocked':raise RuntimeError('Mineração bloqueada, revisão técnica necessária.')
                time.sleep(.75)
            raise RuntimeError('Tempo de monitoramento excedido.')
        # Native technical API test / explicitly technical-only workflow.
        deadline=time.monotonic()+900
        while time.monotonic()<deadline:
            st=q.status();z=next((x for x in st['items'] if x['sha']==digest),None)
            if z and z['state']=='complete':
                self.update(i,state='duplicate' if reused else 'complete',stage='technical_receipt',receipt=z['metrics']['receipt_sha256'])
                for _ in range(20):
                    if q.status()['mode']!='running':break
                    time.sleep(.1)
                return
            if z and z['state']=='quarantine':raise RuntimeError('Medição técnica em quarentena.')
            time.sleep(.1)
        raise RuntimeError('Medição técnica excedeu tempo.')
    def tem_espera(self):
        """Há outra música esperando a vez nesta fila que está andando?"""
        if self.analysis_mode!='mining' or not (self.worker and self.worker.is_alive()):return False
        with closing(self.conn()) as c:return c.execute("SELECT 1 FROM entries WHERE state IN ('pending','interrupted') LIMIT 1").fetchone() is not None
    def _medir_uma(self):
        """Fila separada por inteiro: completa as medidas técnicas que ficaram para depois, uma música por vez."""
        pipe=self.app.extensions.get('r15_pipeline')
        if self.analysis_mode!='mining' or not hasattr(pipe,'falta_medir'):return False
        k=pipe.falta_medir(self.medidas_tentadas)
        if not k:return False
        self.medidas_tentadas.add(k);self.medindo=k
        try:
            self.mode_set('running')
            while pipe.worker and pipe.worker.is_alive() and not self.pause_requested:time.sleep(.5)
            if self.pause_requested:self.medidas_tentadas.discard(k);return True
            pipe.medir(k)
            while pipe.worker and pipe.worker.is_alive():time.sleep(.5)
            if self.pause_requested or self.tem_espera():self.medidas_tentadas.discard(k)
        except Exception:pass          # medida auxiliar não derruba a fila nem a separação pronta
        finally:self.medindo=None
        return True
    def loop(self):
        self.medidas_tentadas=set()
        try:
            while not self.pause_requested:
                with closing(self.conn()) as c:
                    x=c.execute("SELECT * FROM entries WHERE state IN ('pending','interrupted') ORDER BY seq LIMIT 1").fetchone()
                if not x:
                    if self._medir_uma():continue
                    self.mode_set('complete');return
                try:self._available()
                except Exception:
                    self.mode_set('resource_wait')
                    if self.analysis_mode!='mining':return
                    time.sleep(2);continue
                with self.lock:
                    if self.pause_requested:break
                    with closing(self.conn()) as c,c:
                        claimed=c.execute("UPDATE entries SET state='processing',stage='claimed',updated=? WHERE id=? AND state IN ('pending','interrupted')",(now(),x['id'])).rowcount
                    if not claimed:continue
                try:self._process(dict(x))
                except MiningCheckpointHold:
                    self.update(x['id'],state='interrupted',stage='mining_checkpoint',error='Checkpoint preservado; retome a fonte na mineração antes de continuar a fila.')
                    self.mode_set('paused' if self.pause_requested else 'resource_wait');return
                except FileNotFoundError:self.update(x['id'],state='missing',stage='source_missing',error='Origem ausente.')
                except Exception as e:self.update(x['id'],state='blocked',stage='processing_blocked',error=type(e).__name__+' — original preservado.')
            self.mode_set('paused')
        finally:
            with self.lock:self.worker=None
    def start(self):
        if self.foreign_owner:raise ValueError('Outra instância possui a fila.')
        with self.lock:
            if self.worker and self.worker.is_alive():
                if self.pause_requested:self.pause_requested=False;self.mode_set('running')
                return
            self.pause_requested=False;self.mode_set('running');self.worker=threading.Thread(target=self.loop,daemon=True,name='orfeu-lazy-import-r44');self.worker.start()
    def pause(self):
        if self.foreign_owner:raise ValueError('Outra instância possui a fila.')
        with self.lock:
            self.pause_requested=True;self.mode_set('pausing' if self.worker and self.worker.is_alive() else 'paused')
    def cancel_pending(self):
        if self.foreign_owner:raise ValueError('Outra instância possui a fila.')
        with self.lock,closing(self.conn()) as c,c:
            self.pause_requested=True;c.execute("UPDATE entries SET state='cancelled',stage='cancelled_before_processing',updated=? WHERE state IN ('pending','interrupted')",(now(),));c.execute("INSERT OR REPLACE INTO control VALUES('mode',?)",('pausing' if self.worker and self.worker.is_alive() else 'paused',))
    def status(self,page=0,limit=50):
        page=max(0,min(100000,int(page)));limit=max(1,min(100,int(limit)))
        with closing(self.conn()) as c:
            counts={x['state']:x['n'] for x in c.execute("SELECT state,count(*) n FROM entries GROUP BY state")};total=sum(counts.values());mode=self.mode(c)
            rows=[dict(x) for x in c.execute("SELECT id,name,ext,size,group_name,state,stage,receipt,error,reused FROM entries ORDER BY seq LIMIT ? OFFSET ?",(limit,page*limit))]
            active=c.execute("SELECT id,name,stage,sha FROM entries WHERE state='processing' ORDER BY seq LIMIT 1").fetchone()
        a=dict(active) if active else None
        if a:
            p=self.app.extensions.get('r15_pipeline');j=p.status()['jobs'].get(a['sha']) if p and a['sha'] else None
            if j and j['state'] in ('running','waiting_resources','paused'):a.update(native_stage=j.get('stage_label'),units_done=j.get('completed_segments'),units_total=j.get('total_segments'))
            a.pop('sha',None)
        live=bool(self.worker and self.worker.is_alive())
        return {'schema':'orfeu-lazy-import/1','mode':mode,'worker_live':live,'foreign_owner':self.foreign_owner,'counts':counts,'total':total,'page':page,'limit':limit,'rows':rows,'active':a,'csrf':self.token,'scope':'paths only until processing; one authorized source at a time; no generation/training','weights_trained':False}
def register(app,root,ff,**kwargs):
    global SERVICE
    q=Queue(app,root,ff,**kwargs);app.extensions['lazy_import_r44']=q;SERVICE=q
    @app.get('/api/r44/lazy/status')
    def lazy_status():
        if request.remote_addr!='127.0.0.1':return jsonify(error='local'),403
        try:return jsonify(q.status(request.args.get('page',0),request.args.get('limit',50)))
        except (ValueError,TypeError):return jsonify(error='page'),400
    @app.post('/api/r44/lazy/command')
    def lazy_command():
        if request.remote_addr!='127.0.0.1' or request.headers.get('Origin')!=request.host_url.rstrip('/') or request.headers.get('X-ORFEU-LAZY-CSRF')!=q.token:return jsonify(error='origem/token'),403
        d=request.get_json(silent=True)
        if not isinstance(d,dict) or set(d)!={'action','confirmed'} or d.get('confirmed') is not True:return jsonify(error='contrato'),400
        action=d['action']
        if q.foreign_owner:return jsonify(error='outra instância possui a fila'),409
        if action in ('start','resume'):q.start()
        elif action=='pause':q.pause()
        elif action=='cancel_pending':q.cancel_pending()
        else:return jsonify(error='ação'),400
        return jsonify(q.status())
    return q
def pick(group):
    """Called solely by NativeOrfeuApi, where OS picker grants explicit selection."""
    import webview
    if SERVICE is None or not webview.windows:return {'ok':False,'reason':'Fila nativa indisponível.'}
    try:
        group=safe_group(group);w=webview.windows[0]
        selection=w.create_file_dialog(webview.FileDialog.OPEN,allow_multiple=True,file_types=('Áudio e vídeo (*.wav;*.flac;*.mp3;*.m4a;*.aac;*.ogg;*.opus;*.aif;*.aiff;*.wma;*.mp4;*.m4v;*.mov;*.webm;*.mkv;*.avi;*.mpeg;*.mpg)','Todos os arquivos (*.*)',))
        if not selection:return {'ok':False,'reason':'Seleção cancelada.'}
        novo=SERVICE.app.extensions.get('biblioteca_r53')
        if novo and not group:return {'ok':True,**novo.adicionar(selection)}
        return SERVICE.selected(selection,group)
    except (ValueError,OSError,RuntimeError):return {'ok':False,'reason':'Seleção inválida ou dispositivo indisponível.'}
