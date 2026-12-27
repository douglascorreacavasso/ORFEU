"""Persistent technical-only measurement queue. No source audio output or training."""
import hashlib, json, math, os, re, sqlite3, subprocess, threading, time, secrets
from pathlib import Path
from flask import jsonify, request
import psutil
import numpy as np

HEX=re.compile(r"^[0-9a-f]{64}$")
URL=re.compile(r"^/gerados/[^/\\?#]+\.(wav|flac|mp3|m4a|aac|ogg|opus|aiff?|wma|mp4|m4v|mov|webm|mkv|avi|mpeg|mpg)$",re.I)
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for c in iter(lambda:f.read(1024*1024),b''):h.update(c)
    return h.hexdigest()
def jread(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def technical(ff,path):
    from qualidade_sonora import video_input_options
    # Decode one selected stream, count power in bounded memory; PCM never stored.
    cmd=[ff,'-nostdin','-hide_banner','-threads','1','-filter_threads','1',*video_input_options(path),'-i',str(path),'-map','0:a:0','-vn','-sn','-dn','-acodec','pcm_s16le','-f','s16le','-progress','pipe:2','pipe:1']
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        pp=psutil.Process(proc.pid);pp.cpu_affinity(pp.cpu_affinity()[:1])
        if os.name=='nt':pp.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    except (psutil.Error,ValueError,AttributeError):pass
    lines=[]
    def drain():
        for line in iter(proc.stderr.readline,b''):
            lines.append(line)
            if len(lines)>256:del lines[:128]
    reader=threading.Thread(target=drain,daemon=True);reader.start()
    count=total=peak=0;tail=b''
    try:
        while True:
            raw=proc.stdout.read(1024*1024)
            if not raw:break
            raw=tail+raw;tail=raw[len(raw)//2*2:];raw=raw[:len(raw)//2*2]
            v=np.frombuffer(raw,dtype='<i2').astype(np.int64)
            if v.size:
                count+=int(v.size);total+=int(np.dot(v,v));peak=max(peak,int(np.max(np.abs(v))))
        if proc.wait(timeout=30)!=0 or not count or tail:raise RuntimeError('Decodificação técnica inválida')
        reader.join(5);stderr=b''.join(lines).decode('utf8','replace')
        times=re.findall(r'out_time_us=(\d+)',stderr)
        return {'rms_mean_dbfs_s16':round(10*math.log10(total/count/32768**2),4) if total else None,'sample_peak_dbfs_s16':round(20*math.log10(peak/32768),4) if peak else None,'duration':int(times[-1])/1e6 if times else None,'sample_count':count,'silence':peak==0}
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
        proc.stdout.close();proc.stderr.close()
class History:
    def __init__(self,root):
        self.index={};self.summary={'available':False,'reason':'Histórico verificado não configurado'}
        try:
            cfg=jread(root/'r5_incremental_history_local.json')
            if cfg['schema']!='orfeu-rms-history-pins/1':raise ValueError()
            sums={};index={}
            for tier in ('short','A','B','C1','C2','C3'):
                ref=cfg['tiers'][tier];p=Path(ref['path'])
                if not p.is_absolute() or p.is_symlink() or not HEX.fullmatch(ref['sha256']) or sha(p)!=ref['sha256']:raise ValueError('checkpoint')
                d=jread(p)
                if d['mode'] not in ('complete','complete_with_quarantine') or d.get('current') or d.get('pending'):raise ValueError('not terminal')
                done=sum(x['state']=='completed' for x in d['receipts'].values());blocked=sum(x['state']!='completed' for x in d['receipts'].values())
                sums[tier]={'done':d.get('complete_total',done),'blocked':d.get('blocked',blocked),'sha256':ref['sha256']}
                for key,item in d['receipts'].items():
                    if HEX.fullmatch(key) and HEX.fullmatch(item['source_sha256']):index[item['source_sha256']]=(p.parent/'receipts'/(key+'.json'),item)
            prior=cfg['prior'];cp=Path(prior['path'])
            if sha(cp)!=prior['sha256']:raise ValueError('prior checkpoint')
            plan=jread(Path(cfg['tiers']['short']['path']).parent/'PLAN.json')
            if plan['prior_checkpoint_sha256']!=prior['sha256']:raise ValueError('prior pin')
            d=jread(cp)
            if d['mode']!='complete' or len(d['receipts'])!=32:raise ValueError('prior incomplete')
            for key,item in d['receipts'].items():
                if item['state']!='completed' or not HEX.fullmatch(key):raise ValueError('prior item')
                path=cp.parent/'receipts'/(key+'.json')
                r=jread(path)
                if sha(path)!=item['sha256'] or r['source_id']!=item['source_id'] or r['receipt_sha256']!=item['receipt_sha256'] or r['state']!='completed':raise ValueError('prior receipt')
                index[r['source_sha256']]=(path,{**item,'file_sha256':item['sha256']})
            self.index=index;self.summary={'available':True,'tiers':sums,'done':sum(x['done'] for x in sums.values()),'blocked':sum(x['blocked'] for x in sums.values()),'read_only':True}
        except (OSError,ValueError,KeyError,TypeError) as e:self.summary['reason']='Recibos históricos indisponíveis ou não verificados'
    def get(self,digest):
        if digest not in self.index:return None
        p,item=self.index[digest]
        if item['state']!='completed':raise ValueError('Fonte em quarentena no histórico')
        if not p.is_file() or sha(p)!=item['file_sha256']:raise ValueError('Recibo histórico não íntegro')
        r=jread(p)
        if r['source_sha256']!=digest or r['receipt_sha256']!=item['receipt_sha256'] or not r['no_audio_output'] or not r['no_training']:raise ValueError('Recibo incompatível')
        return {**r['metrics'],'duration':r.get('decoded_duration_estimate_s'),'sample_count':r.get('sample_count'),'historical_receipt_sha256':r['receipt_sha256']}
class Queue:
    def __init__(self,root,ff):
        self.root=Path(root).resolve();self.ff=ff;self.lock=threading.RLock();self.worker=None;self.token=secrets.token_hex(32);self.history=History(self.root)
        self.db=self.root/'dados_aprendizado'/'rms_incremental_v1.sqlite3';self.db.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.executescript("""CREATE TABLE IF NOT EXISTS jobs(sha TEXT PRIMARY KEY,url TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'pending',metrics TEXT,error TEXT,attempts INTEGER NOT NULL DEFAULT 0,updated REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS sources(url TEXT PRIMARY KEY,sha TEXT NOT NULL,title TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);""")
            # A stopped app cannot own a live in-process worker. Never reset another live owner.
            owner=c.execute("SELECT value FROM meta WHERE key='owner'").fetchone()
            try:
                pid,created=json.loads(owner[0]);live=psutil.Process(pid).create_time()==created
            except (TypeError,ValueError,psutil.Error):live=False
            self.foreign_owner=live
            if not live:
                c.execute("UPDATE jobs SET state='pending' WHERE state='running'")
                c.execute("INSERT OR REPLACE INTO meta VALUES('owner',?)",(json.dumps([os.getpid(),psutil.Process().create_time()]),))
                c.execute("INSERT OR REPLACE INTO meta VALUES('mode',?)",('paused' if c.execute("SELECT 1 FROM jobs WHERE state='pending' LIMIT 1").fetchone() else 'complete',))
    def connect(self):
        c=sqlite3.connect(self.db,timeout=10);c.row_factory=sqlite3.Row;c.execute('PRAGMA busy_timeout=10000');return c
    def source(self,url):
        if not isinstance(url,str) or not URL.fullmatch(url):raise ValueError('URL inválida')
        p=self.root/'gerados'/url.split('/')[-1]
        if not p.is_file() or p.is_symlink() or p.resolve().parent!=(self.root/'gerados').resolve():raise ValueError('Original indisponível')
        return p
    def add(self,url,title,digest=None):
        if self.foreign_owner:raise ValueError('Fila pertence a outra instância')
        p=self.source(url);digest=digest or sha(p)
        if not HEX.fullmatch(digest):raise ValueError('SHA inválido')
        with self.lock,self.connect() as c:
            c.execute("INSERT OR IGNORE INTO jobs(sha,url,updated) VALUES(?,?,?)",(digest,url,time.time()))
            c.execute("INSERT OR REPLACE INTO sources VALUES(?,?,?)",(url,digest,title[:120]))
        return digest
    def mode(self,c):return c.execute("SELECT value FROM meta WHERE key='mode'").fetchone()[0]
    def setmode(self,c,mode):c.execute("INSERT OR REPLACE INTO meta VALUES('mode',?)",(mode,))
    def start(self):
        with self.lock,self.connect() as c:
            if self.foreign_owner:raise ValueError('Outra instância possui a fila')
            if not self.history.summary['available']:raise ValueError('Histórico técnico não verificado; fila preservada')
            self.setmode(c,'running')
            if not self.worker or not self.worker.is_alive():
                self.worker=threading.Thread(target=self.run,daemon=True);self.worker.start()
    def pause(self):
        with self.lock,self.connect() as c:
            if self.foreign_owner or self.mode(c)!='running':raise ValueError('Fila não ativa')
            self.setmode(c,'pausing')
    def run(self):
        while True:
            with self.lock,self.connect() as c:
                if self.mode(c)!='running':self.setmode(c,'paused');return
                row=c.execute("SELECT * FROM jobs WHERE state='pending' ORDER BY updated LIMIT 1").fetchone()
                if not row:self.setmode(c,'complete');return
                if psutil.virtual_memory().available<8*2**30 or psutil.cpu_percent(.1)>=65:self.setmode(c,'resource_wait');return
                c.execute("UPDATE jobs SET state='running',attempts=attempts+1,updated=? WHERE sha=?",(time.time(),row['sha']))
            try:
                p=self.source(row['url']);digest=row['sha']
                if sha(p)!=digest:raise ValueError('Original modificado desde o registro')
                historical=self.history.get(digest)
                if historical is not None:m={**historical,'reused':True}
                else:
                    m=technical(self.ff(),p)
                    from qualidade_sonora import medir
                    m.update(medir(self.ff(),p));m['reused']=False
                if sha(p)!=digest:raise ValueError('Original modificado durante a medição')
                m.update({'source_sha256':digest,'no_training':True,'no_audio_output':True})
                m['receipt_sha256']=hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()
                state='complete';err=None
            except Exception as e:m=None;state='quarantine';err=str(e)[:300]
            with self.lock,self.connect() as c:
                c.execute("UPDATE jobs SET state=?,metrics=?,error=?,updated=? WHERE sha=?",(state,json.dumps(m) if m else None,err,time.time(),row['sha']))
    def status(self):
        with self.lock,self.connect() as c:
            states={r['state']:r['n'] for r in c.execute('SELECT state,count(*) n FROM jobs GROUP BY state')}
            rows=[{**dict(r),'metrics':json.loads(r['metrics']) if r['metrics'] else None} for r in c.execute('SELECT s.url,s.title,s.sha,j.state,j.metrics,j.error,j.attempts FROM sources s JOIN jobs j ON s.sha=j.sha')]
            return {'mode':self.mode(c),'counts':states,'items':rows,'history':self.history.summary,'csrf':self.token,'foreign_owner':self.foreign_owner}
def register(app,root,ff):
    q=Queue(root,ff);app.extensions['rms_incremental']=q
    @app.get('/api/r5/incremental/status')
    def incremental_status():return jsonify(q.status())
    @app.post('/api/r5/incremental/command')
    def incremental_command():
        if request.headers.get('Origin') not in (None,request.host_url.rstrip('/')) or request.headers.get('X-ORFEU-TECH-CSRF')!=q.token:return jsonify(error='origem/token'),403
        try:
            d=request.get_json()
            if d['action']=='pause':q.pause()
            elif d['action']=='start':
                rule=next(r for r in app.url_map.iter_rules() if r.rule=='/api/r5/catalogo')
                items=app.view_functions[rule.endpoint]().get_json()['items']
                already={x['url'] for x in q.status()['items']}
                for x in items:
                    if x.get('source_kind')=='native_biblioteca' and 'fonte_original' in x.get('tags',[]) and x['url'] not in already:q.add(x['url'],x['nome'])
                q.start()
            else:raise ValueError('Comando inválido')
            return jsonify(q.status())
        except (ValueError,OSError,KeyError,TypeError) as e:return jsonify(error=str(e)),422
