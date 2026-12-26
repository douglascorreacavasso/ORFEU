"""Opt-in controller for an explicitly pinned local RMS queue. No network/media operations."""
import json,os,sys,time,secrets,hashlib,subprocess,threading,uuid,ipaddress,msvcrt
from pathlib import Path
from contextlib import contextmanager
import psutil
from flask import request,jsonify
SCHEMA='orfeu-rms-continuous-checkpoint/1'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def atomic(p,v):
    q=p.with_name(p.name+'.tmp-'+uuid.uuid4().hex)
    try:
        with q.open('x',encoding='utf-8') as f:
            json.dump(v,f,indent=2,allow_nan=False);f.flush();os.fsync(f.fileno())
        for attempt in range(25):
            try:os.replace(q,p);break
            except PermissionError:
                if attempt==24:raise
                time.sleep(.04)
    finally:
        if q.exists():q.unlink()
def local(path):
    p=Path(path).absolute()
    if p.resolve()!=p or p.is_symlink():raise ValueError('reparse/alias path')
    return p
def same_process(pid,created):
    if not isinstance(pid,int) or not isinstance(created,(int,float)):return False
    try:return abs(psutil.Process(pid).create_time()-created)<.001
    except psutil.NoSuchProcess:return False
    except psutil.AccessDenied:return True
def verified_quarantine(directory,cp,checkpoint_sha,plan_sha,expected_sha):
    # Fixed local approval. Never mutate the original receipt or treat it as measured.
    if not isinstance(expected_sha,str) or len(expected_sha)!=64:raise ValueError('quarantine gate missing')
    qp=directory/'QUARANTINE-APPROVAL.json'
    if qp.is_symlink() or qp.resolve()!=qp or hashlib.sha256(qp.read_bytes()).hexdigest()!=expected_sha:raise ValueError('quarantine pin mismatch')
    q=json.loads(qp.read_text(encoding='utf-8'))
    if set(q)!={'schema','approved','version','plan_sha256','initial_checkpoint_sha256','blocked'} or q['schema']!='orfeu-rms-quarantine-approval/1' or q['approved'] is not True or q['version']!='1.0.21' or q['plan_sha256']!=plan_sha:raise ValueError('quarantine contract')
    if cp.get('quarantine_approval_sha256')!=expected_sha and q['initial_checkpoint_sha256']!=checkpoint_sha:raise ValueError('quarantine checkpoint mismatch')
    actual={k:v for k,v in cp['receipts'].items() if v['state']=='blocked'}
    if set(actual)!=set(q['blocked']) or len(actual)!=1:raise ValueError('unexpected blocked receipts')
    fields=('source_id','source_sha256','receipt_sha256','file_sha256','state')
    for key,v in actual.items():
        if {f:v[f] for f in fields}!=q['blocked'][key]:raise ValueError('quarantine receipt mismatch')
        rp=directory/'receipts'/(key+'.json')
        if rp.is_symlink() or rp.resolve()!=rp or hashlib.sha256(rp.read_bytes()).hexdigest()!=v['file_sha256']:raise ValueError('quarantine receipt bytes mismatch')
        rec=json.loads(rp.read_text(encoding='utf-8'))
        canonical=json.dumps({k:x for k,x in rec.items() if k!='receipt_sha256'},sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
        if rec.get('operation_key')!=key or rec.get('source_id')!=v['source_id'] or rec.get('source_sha256')!=v['source_sha256'] or rec.get('receipt_sha256')!=v['receipt_sha256'] or hashlib.sha256(canonical).hexdigest()!=v['receipt_sha256'] or rec.get('plan_sha256')!=plan_sha or rec.get('state')!='blocked' or rec.get('reason')!='native_parse_or_returncode' or 'metrics' in rec or not all(rec.get(k) is True for k in ('no_audio_output','no_training','no_loudness_replay','source_stat_sha_before_after_verified')):raise ValueError('quarantine receipt contract')
    return set(actual)

class ControlError(Exception):
    def __init__(self,message,status=409):super().__init__(message);self.status=status
class Controller:
    """Server-owned constructor inputs only. Pins must come from an approved installation manifest."""
    def __init__(self,directory,*,plan_sha,worker_sha,python,python_sha,gate,gate_sha,version,installation_sha,enabled=False,quarantine_sha=None):
        self.d=local(directory);self.plan_sha=plan_sha;self.worker_sha=worker_sha
        self.py=local(python);self.python_sha=python_sha;self.gate=local(gate)
        self.gate_sha=gate_sha;self.version=version;self.installation_sha=installation_sha
        self.quarantine_sha=quarantine_sha;self.enabled=enabled is True;self.csrf=secrets.token_urlsafe(32);self.mutex=threading.RLock()
        self.worker=self.d/'run_continuous_controlled.py';self.cp=self.d/'checkpoint.json';self.pl=self.d/'PLAN.json'
        self.intent=self.d/'CONTROL-SESSION.json';self.marker=self.d/'PAUSE.REQUEST'
    def gate_ok(self):
        try:
            g=read(self.gate)
            expected={'schema':'orfeu-rms-installation-gate/1','approved':True,'version':self.version,
                'installation_sha256':self.installation_sha,'plan_sha256':self.plan_sha,
                'worker_sha256':self.worker_sha,'python_sha256':self.python_sha}
            if self.quarantine_sha is not None:
                if self.version!='1.0.21':return False
                expected['quarantine_sha256']=self.quarantine_sha
            return bool(self.enabled and sha(self.gate)==self.gate_sha and g==expected
                and sha(self.worker)==self.worker_sha and sha(self.py)==self.python_sha)
        except (OSError,ValueError):return False
    def _checkpoint(self):
        for p in (self.cp,self.pl,self.marker,self.intent,self.worker):
            if p.exists() and (p.is_symlink() or p.resolve()!=p):raise ControlError('unsafe queue file')
        if sha(self.pl)!=self.plan_sha:raise ControlError('plan pin mismatch')
        raw=self.cp.read_bytes();c=json.loads(raw.decode('utf-8-sig'));c['_snapshot_sha256']=hashlib.sha256(raw).hexdigest()
        if c.get('schema')!=SCHEMA or c.get('plan_sha256')!=self.plan_sha:raise ControlError('checkpoint contract changed')
        if c.get('mode') not in ('idle','running','paused','complete'):raise ControlError('unknown checkpoint mode')
        values=[c.get(k) for k in ('complete_total','pending','blocked','total_short','done_new')]
        if any(type(v) is not int or v<0 for v in values):raise ControlError('invalid counts')
        if sum(values[:3])+(1 if c.get('current') else 0)!=values[3] or len(c.get('receipts',{}))!=values[4]+values[2]:
            raise ControlError('count invariants failed')
        return c
    def _owned(self,c,i):
        if not (i and i.get('session_token')==c.get('controller_token') and i.get('session_token')
                and same_process(c.get('worker_pid'),c.get('worker_created'))
                and same_process(i.get('pid'),i.get('created'))):return False
        try:
            w=psutil.Process(c['worker_pid'])
            argv=w.cmdline()
            if len(argv)<3 or Path(argv[1]).resolve()!=self.worker or argv[2]!='--resume':return False
            # On Windows the venv executable is a launcher; the actual Python worker can be its child.
            ancestors=[w]+w.parents()
            return any(x.pid==i['pid'] and abs(x.create_time()-i['created'])<.001 for x in ancestors)
        except (psutil.Error,OSError,ValueError):return False
    def _session(self):
        return read(self.intent) if self.intent.exists() else {}
    def status(self):
        c=self._checkpoint();i=self._session();live=same_process(c.get('worker_pid'),c.get('worker_created'));owned=self._owned(c,i)
        orphan=c.get('current') or {};child=same_process(orphan.get('ffmpeg_pid'),orphan.get('ffmpeg_created'))
        gate=self.gate_ok();m=c['mode'];reason=c.get('reason');qapproved=set()
        if gate and c['blocked'] and self.quarantine_sha:
            try:qapproved=verified_quarantine(self.d,c,c['_snapshot_sha256'],self.plan_sha,self.quarantine_sha)
            except (ValueError,OSError,KeyError,TypeError):qapproved=set()
        qready=len(qapproved)==c['blocked']
        age=max(0.0,time.time()-self.cp.stat().st_mtime)
        if m=='running' and owned and age>240:state='stale_worker'
        elif m=='running':state=('pause_requested' if self.marker.exists() else 'running') if owned else ('external_worker' if live else 'stale')
        elif live or child:state='draining'
        elif i.get('state')=='starting':state='startup_pending' if time.time()-i.get('requested_at',0)<90 else 'stale_launch'
        elif i.get('state')=='launched' and same_process(i.get('pid'),i.get('created')) and not owned:state='startup_pending' if time.time()-i.get('requested_at',0)<90 else 'stale_launch'
        elif i.get('state') in ('launch_failed','launched') and i.get('session_token')!=c.get('controller_token'):state='stale_launch'
        else:state='complete_with_quarantine' if m=='complete' and c['blocked'] else m
        return {'schema':'orfeu-rms-control-status/1','state':state,'checkpoint_mode':m,'checkpoint_age_s':age,'worker_live':live,'controller_owned':owned,'worker_pid':c.get('worker_pid') if live else None,
            'done':c['complete_total'],'pending':c['pending'],'blocked':c['blocked'],'approved_quarantine':len(qapproved),'total':c['total_short'],'percent':100*c['complete_total']/c['total_short'] if c['total_short'] else 0,
            'current':(orphan.get('source_id') if live else None),'reason':reason,'gate_installed':gate,'read_only':not gate,
            'can_pause':gate and owned and state=='running','can_resume':gate and state=='paused' and not child and not c.get('current') and qready and c['pending']>0 and reason in ('measurement_contract_abstained','resource_or_operator_pause_before_item','resource_or_operator_pause_during_item','operator_pause_at_boundary','resource_paused_before_item','resource_paused_during_item'),
            'checkpoint_sha256':c['_snapshot_sha256'],'scope':'technical RMS and sample peak only; no audio output or training'}
    @contextmanager
    def exclusive(self):
        with self.mutex:
            p=self.d/'CONTROL.LOCK'
            with p.open('a+b') as f:
                if p.stat().st_size==0:f.write(b'0');f.flush()
                f.seek(0)
                try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
                except OSError:raise ControlError('control already held')
                try:yield
                finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
    def _require(self):
        if not self.gate_ok():raise ControlError('installation gate not approved; read-only',403)
    def pause(self):
        self._require()
        with self.exclusive():
            s=self.status()
            if s['state']=='pause_requested' and s['controller_owned']:return s
            if not s['can_pause']:raise ControlError('no controlled worker at this checkpoint')
            atomic(self.marker,{'schema':'orfeu-rms-pause-request/1','requested_at':time.time(),'session_token':self._session()['session_token']})
            return self.status()
    def resume(self):
        self._require()
        with self.exclusive():
            s=self.status()
            if s['state'] in ('running','pause_requested','startup_pending') and self._session().get('session_token'):return s
            if not s['can_resume']:raise ControlError('checkpoint not safe for resume')
            planned=read(self.pl).get('cpu_affinity')
            if type(planned) is not list or len(planned)!=1 or type(planned[0]) is not int or planned[0] not in psutil.Process().cpu_affinity():raise ControlError('planned CPU unavailable')
            if psutil.virtual_memory().available<8*2**30 or psutil.cpu_percent(.2)>=65:raise ControlError('resource gate')
            token=secrets.token_hex(32);i={'schema':'orfeu-rms-control-session/1','state':'starting','session_token':token,'requested_at':time.time(),'checkpoint_before':s['checkpoint_sha256']}
            atomic(self.intent,i)
            if self.marker.exists():
                archive=self.d/('PAUSE.ARCHIVED-'+token+'.json')
                if archive.exists():raise ControlError('marker archive collision')
                os.replace(self.marker,archive)
            env=dict(os.environ);env.pop('ORFEU_RMS_QUARANTINE_SHA256',None)
            if self.quarantine_sha:env['ORFEU_RMS_QUARANTINE_SHA256']=self.quarantine_sha
            env.update(ORFEU_RMS_CONTROLLER_TOKEN=token,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
            try:
                with (self.d/('CONTROL-'+token+'.log')).open('xb') as log:
                    child=subprocess.Popen([str(self.py),str(self.worker),'--resume'],cwd=str(self.d),env=env,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),shell=False)
                pr=psutil.Process(child.pid);created=pr.create_time()
                try:pr.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS);pr.cpu_affinity(planned)
                except psutil.NoSuchProcess:pass
                i.update(state='launched',pid=child.pid,created=created);atomic(self.intent,i)
            except Exception as exc:
                i.update(state='launch_failed',error=type(exc).__name__);atomic(self.intent,i)
                atomic(self.marker,{'schema':'orfeu-rms-pause-request/1','reason':'launch_failed','requested_at':time.time()})
                raise ControlError('launch failed; review before retry')
            return self.status()
def registrar(app,controller):
    """Same-origin local-only endpoints; no guest path or arbitrary commands."""
    def local_request(mutation=False):
        try:
            loop=ipaddress.ip_address(request.remote_addr).is_loopback
            host=request.host.split(':')[0].strip('[]')
            local_host=host in ('127.0.0.1','localhost','::1')
        except (ValueError,TypeError):return False
        if not loop or not local_host or request.headers.get('X-Forwarded-For') or request.headers.get('Forwarded'):return False
        origin=request.headers.get('Origin')
        if origin and origin!=request.host_url.rstrip('/'):return False
        if mutation:
            return origin==request.host_url.rstrip('/') and request.headers.get('X-ORFEU-RMS-CSRF')==controller.csrf and request.is_json and request.get_json(silent=True)=={'confirmed':True}
        return request.headers.get('Sec-Fetch-Site','same-origin') in ('same-origin','none')
    @app.get('/api/rms-controle/status')
    def rms_control_status():
        if not local_request():return jsonify(error='local only'),403
        try:return jsonify({**controller.status(), "csrf":controller.csrf})
        except (ControlError,OSError,ValueError) as exc:return jsonify(state='error',read_only=True,error=str(exc)),409
    def action(name):
        if not local_request(True):return jsonify(error='explicit local same-origin confirmation required'),403
        try:return jsonify(getattr(controller,name)())
        except ControlError as exc:return jsonify(error=str(exc)),exc.status
        except (OSError,ValueError):return jsonify(error='queue contract failure'),409
    @app.post('/api/rms-controle/pausar')
    def rms_control_pause():return action('pause')
    @app.post('/api/rms-controle/retomar')
    def rms_control_resume():return action('resume')

