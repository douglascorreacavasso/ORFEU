"""Per-estimated-track human feedback, technical review, and recipe queue.
Additive to the existing knowledge DB. No approval, identity claim, deletion,
weight training, or automatic recreation of missing musical content.
"""
from pathlib import Path
import hashlib,json,math,os,re,secrets,sqlite3,threading,time
from contextlib import closing,ExitStack
import numpy as np
import soundfile as sf
from flask import request,jsonify
from separation_external_adapter import sha,canon,DEM,WORKER_PINS
from mining_observations_r47 import parse,digest,receipt_hash,resource_ready
from mining_resume_r46 import owned
import audio_knowledge_r35 as knowledge
from dsp_observation_graph import SCHEMA as GRAPH_SCHEMA,add_node,edge

SCHEMA="""
CREATE TABLE IF NOT EXISTS track_feedback_r49(id TEXT PRIMARY KEY,source_sha TEXT NOT NULL,product_sha TEXT NOT NULL,product_label TEXT NOT NULL,estimator TEXT NOT NULL,decision TEXT NOT NULL,reason TEXT NOT NULL,note TEXT NOT NULL,timestamp_ms INTEGER NOT NULL,previous_id TEXT,receipt TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS track_feedback_r49_lookup ON track_feedback_r49(source_sha,product_sha,product_label,estimator,timestamp_ms);
CREATE TABLE IF NOT EXISTS track_review_r49(id TEXT PRIMARY KEY,source_sha TEXT NOT NULL,product_sha TEXT NOT NULL,product_label TEXT NOT NULL,estimator TEXT NOT NULL,request_id TEXT NOT NULL,kind TEXT NOT NULL,state TEXT NOT NULL,timestamp_ms INTEGER NOT NULL,feedback_id TEXT,receipt TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS track_review_r49_lookup ON track_review_r49(source_sha,product_sha,product_label,estimator,kind,timestamp_ms);
"""
REASONS={'silence_noise','leakage','wrong_voice_instrument','timbre_energy','missing_segment','rhythm_timing','other','accepted_technical'}
LABELS={'vocals','drums','bass','guitar','piano','other'}
ESTIMATOR='demucs-htdemucs_6s@'+DEM+';worker='+WORKER_PINS['separation_worker.py']+';pipeline=orfeu-r15-mining/1;assembly=r16';
class Deferred(RuntimeError):pass

def valid_sha(h):return isinstance(h,str) and bool(re.fullmatch(r'[0-9a-f]{64}',h))
def open_db(root):
    p=knowledge.dbpath(root)
    if not p.is_file():knowledge.init(root)
    if p.is_symlink():raise ValueError('knowledge db link')
    c=sqlite3.connect(p,timeout=15);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.executescript(GRAPH_SCHEMA+SCHEMA)
    return c

def load_json_receipt(txt):
    x=json.loads(txt)
    if x.get('receipt_sha256')!=receipt_hash(x):raise ValueError('feedback receipt digest mismatch')
    return x

def select_product(pipeline,key,product_sha=None,product_label=None,*,verify=False):
    if not valid_sha(key) or product_sha is not None and not valid_sha(product_sha):raise ValueError('sha')
    j=pipeline.jobs.get(key)
    if not j or j.get('source_sha256')!=key or j.get('state') not in ('awaiting_validation','archived') or j.get('authorization')!='explicit-selected-local-original':
        raise ValueError('no finalized authorized mining source')
    work=pipeline.root/'gerados'/('.r15-'+key)
    owned(work,pipeline.root/'gerados')
    rec=parse(work/'pipeline-receipt.json')
    if rec.get('source_sha256')!=key or rec.get('receipt_sha256')!=j.get('receipt_sha256') or rec.get('schema')!='orfeu-r15-mining/1':
        raise ValueError('pipeline receipt mismatch')
    if rec.get('products')!=j.get('products'):raise ValueError('product list differs from verified pipeline')
    products=rec['products']
    if product_sha is None:return j,rec,work,products
    target=next((x for x in products if x.get('sha256')==product_sha and x.get('label')==product_label),None)
    if target is None or target.get('label') not in LABELS or target.get('frames')!=rec['coverage']['decoded_frames']:raise ValueError('product not bound to source duration')
    if sum(x.get('sha256')==product_sha and x.get('label')==product_label for x in products)!=1:raise ValueError('ambiguous track identity')
    def resolve(item):
        u=item['url']
        if not isinstance(u,str) or not re.fullmatch(r'/gerados/[a-zA-Z0-9_.-]+\.wav',u):raise ValueError('product path')
        p=owned(pipeline.root/'gerados'/u.split('/')[-1],pipeline.root/'gerados')
        if verify and sha(p)!=item['sha256']:raise ValueError('product hash changed')
        return p
    path=resolve(target)
    if verify and sha(pipeline.q.source(j['url']))!=key:raise ValueError('original changed')
    return j,rec,work,target,path

def latest_feedback(c,key,ph,label):
    r=c.execute('SELECT * FROM track_feedback_r49 WHERE source_sha=? AND product_sha=? AND product_label=? AND estimator=? ORDER BY rowid DESC LIMIT 1',(key,ph,label,ESTIMATOR)).fetchone()
    return load_json_receipt(r['receipt']) if r else None

def latest_review(c,key,ph,label,kind):
    r=c.execute('SELECT * FROM track_review_r49 WHERE source_sha=? AND product_sha=? AND product_label=? AND estimator=? AND kind=? ORDER BY rowid DESC LIMIT 1',(key,ph,label,ESTIMATOR,kind)).fetchone()
    return load_json_receipt(r['receipt']) if r else None

def graph_event(c,doc,kind,state):
    src=add_node(c,'local_source',{'sha256':doc['source_sha256']})
    prod=add_node(c,'estimated_track',{'source_sha256':doc['source_sha256'],'sha256':doc['product_sha256'],'estimator':doc['estimator'],'label':doc['label'],'identity_confirmed':False})
    ev=add_node(c,kind,{'receipt_sha256':doc['receipt_sha256'],'state':state,'promotion_allowed':False})
    edge(c,src,prod,'estimated_not_identified');edge(c,prod,ev,kind)
    val=(kind+':'+doc['receipt_sha256'],ev,state,'human feedback or technical review; no weights updated')
    c.execute('INSERT OR IGNORE INTO dsp_pulses VALUES(?,?,?,?)',val)
    if tuple(c.execute('SELECT * FROM dsp_pulses WHERE id=?',(val[0],)).fetchone())!=val:raise ValueError('pulse conflict')

def feedback(root,key,target,decision,reason,note):
    if decision not in ('positive','negative') or reason not in REASONS or (decision=='negative' and reason=='accepted_technical') or not isinstance(note,str) or len(note)>500:
        raise ValueError('feedback contract')
    ph=target['sha256'];label=target['label']
    with closing(open_db(root)) as c,c:
        c.execute('BEGIN IMMEDIATE')
        old=latest_feedback(c,key,ph,label)
        if old and all(old[k]==v for k,v in [('decision',decision),('reason',reason),('note',note)]):
            return old,True
        doc={'schema':'orfeu.r49.track-feedback/1','source_sha256':key,'product_sha256':ph,'estimator':ESTIMATOR,'label':label,
             'decision':decision,'reason':reason,'note':note,'timestamp_ms':time.time_ns()//1_000_000,
             'previous_id':old['receipt_sha256'] if old else None,'identity_confirmed':False,'promotion_allowed':False,'weights_trained':False}
        doc['receipt_sha256']=receipt_hash(doc)
        c.execute('INSERT INTO track_feedback_r49 VALUES(?,?,?,?,?,?,?,?,?,?,?)',(doc['receipt_sha256'],key,ph,label,ESTIMATOR,decision,reason,note,doc['timestamp_ms'],doc['previous_id'],canon(doc).decode()))
        graph_event(c,doc,'track_feedback','feedback_'+decision)
        if decision=='negative':
            request_id=digest({'feedback':doc['receipt_sha256'],'kind':'review'})
            make_review(c,key,target,request_id,'review','review_requested',doc['receipt_sha256'],{'reason':reason})
    return doc,False

def make_review(c,key,target,request_id,kind,state,feedback_id,details):
    ph=target['sha256'];label=target['label']
    prev=latest_review(c,key,ph,label,kind)
    if prev and prev['request_id']==request_id and prev['state']==state and prev['details']==details:return prev
    doc={'schema':'orfeu.r49.track-review/1','source_sha256':key,'product_sha256':ph,'estimator':ESTIMATOR,'label':target['label'],
         'request_id':request_id,'kind':kind,'state':state,'feedback_id':feedback_id,'details':details,
         'previous_id':prev['receipt_sha256'] if prev else None,'timestamp_ms':time.time_ns()//1_000_000,
         'identity_confirmed':False,'promotion_allowed':False,'weights_trained':False}
    doc['receipt_sha256']=receipt_hash(doc)
    c.execute('INSERT INTO track_review_r49 VALUES(?,?,?,?,?,?,?,?,?,?,?)',(doc['receipt_sha256'],key,ph,label,ESTIMATOR,request_id,kind,state,doc['timestamp_ms'],feedback_id,canon(doc).decode()))
    graph_event(c,doc,'track_review',state)
    return doc

def review_event(root,key,target,request_id,kind,state,feedback_id,details):
    with closing(open_db(root)) as c,c:
        c.execute('BEGIN IMMEDIATE')
        return make_review(c,key,target,request_id,kind,state,feedback_id,details)

def request_review(root,key,target,kind):
    with closing(open_db(root)) as c,c:
        c.execute('BEGIN IMMEDIATE')
        ph=target['sha256'];label=target['label'];fb=latest_feedback(c,key,ph,label);fb_id=fb['receipt_sha256'] if fb else None
        rid=digest({'source':key,'product':ph,'product_label':label,'estimator':ESTIMATOR,'kind':kind,'feedback':fb_id})
        old=latest_review(c,key,ph,label,kind)
        if old and old['request_id']==rid:return old
        state='queued_reverification' if kind=='reverify' else ('queued_compatible_estimator' if target['label']=='drums' else 'awaiting_compatible_estimator')
        details={'reason':fb['reason'] if fb else 'explicit_user_request'}
        if kind=='refine':
            details.update(recipe='r49_hpss_percussive_proxy_v1' if target['label']=='drums' else None,
                           explanation='HPSS percussive proxy is not a confirmed drum; new version, no replacement' if target['label']=='drums' else 'Demucs jointly estimates all tracks; no distinct compatible alternative recipe for this label is validated.')
        return make_review(c,key,target,rid,kind,state,fb_id,details)

def _db(x):return 20*math.log10(x) if x>0 else None

class WaveAccumulator:
    def __init__(self,info,h):
        self.info=info;self.sha=h;self.b=min(480,info.frames);self.edges=np.arange(self.b+1,dtype=np.int64)*info.frames//self.b
        self.minimum=np.full(self.b,np.inf);self.maximum=np.full(self.b,-np.inf);self.power=np.zeros(self.b);self.count=np.zeros(self.b,dtype=np.int64)
        self.offset=0;self.seconds=[]
    def add(self,x):
        start=self.offset;end=start+len(x);self.offset=end
        if x.ndim!=2 or not np.isfinite(x).all() or end>self.info.frames:raise ValueError('waveform PCM invalid')
        self.seconds.append({'start_s':start/self.info.samplerate,'duration_s':len(x)/self.info.samplerate,
                             'rms_dbfs':_db(float(np.sqrt(np.mean(x*x)))),'peak_dbfs':_db(float(np.max(np.abs(x))))})
        first=max(0,int(np.searchsorted(self.edges,start,side='right')-1))
        last=min(self.b-1,int(np.searchsorted(self.edges,end-1,side='right')-1))
        for i in range(first,last+1):
            a=max(start,int(self.edges[i]))-start;b=min(end,int(self.edges[i+1]))-start
            q=x[a:b]
            if len(q):
                self.minimum[i]=min(self.minimum[i],float(np.min(q)));self.maximum[i]=max(self.maximum[i],float(np.max(q)))
                self.power[i]+=float(np.sum(q*q));self.count[i]+=q.size
    def finish(self):
        if self.offset!=self.info.frames or (self.count<=0).any():raise ValueError('incomplete waveform')
        bins=[{'start_frame':int(self.edges[i]),'end_frame':int(self.edges[i+1]),'min':float(self.minimum[i]),
               'max':float(self.maximum[i]),'rms_dbfs':_db(math.sqrt(self.power[i]/self.count[i]))} for i in range(self.b)]
        active=[q for q in self.seconds if q['rms_dbfs'] is not None and q['rms_dbfs']>-45]
        aud={'threshold_dbfs':-45,'first_relevant_s':active[0]['start_s'] if active else None,
             'seconds_above_threshold':len(active),'duration_above_threshold_s':sum(q['duration_s'] for q in active),
             'measured_seconds':len(self.seconds),'heuristic_only':True,'segments':self.seconds}
        return {'sha256':self.sha,'duration_s':self.info.frames/self.info.samplerate,'frames':self.info.frames,
                'sample_rate':self.info.samplerate,'channels':self.info.channels,'bins':bins,
                'threshold_dbfs':-45,'audibility':aud,
                'scope':'actual PCM min/max across channels per bin, RMS of all samples; digital heuristic, not human audibility'}

def waveform_measure(pipeline,key,target,path,available=resource_ready):
    if not available():raise Deferred('resource wait')
    info=sf.info(path)
    if info.frames!=target['frames'] or abs(info.duration-target['duration_s'])>1/info.samplerate:
        raise ValueError('target estimate format mismatch')
    acc=WaveAccumulator(info,target['sha256'])
    last=time.monotonic()
    with sf.SoundFile(path) as f:
        while True:
            if time.monotonic()-last>=1:
                if not available():raise Deferred('resource wait')
                last=time.monotonic()
            x=f.read(info.samplerate,dtype='float64',always_2d=True)
            if not len(x):break
            acc.add(x)
    if sha(path)!=target['sha256']:raise ValueError('estimate SHA changed')
    return acc.finish()

def reverify_measure(pipeline,key,target,rec,work,path,available=resource_ready):
    """Streaming numeric inspection only. Mixture residual is conditional on six verified aligned published files."""
    if not available():raise Deferred('resource wait')
    info=sf.info(path)
    if info.frames!=target['frames'] or abs(info.duration-target['duration_s'])>1/info.samplerate:
        raise ValueError('target estimate format mismatch')
    peers={};all_products=rec['products'];mixture=None
    for x in all_products:
        if x['label']==target['label']:continue
        u=x['url'];p=owned(pipeline.root/'gerados'/u.split('/')[-1],pipeline.root/'gerados')
        a=sf.info(p)
        if sha(p)!=x['sha256'] or (a.frames,a.samplerate,a.channels)!=(info.frames,info.samplerate,info.channels):
            raise ValueError('peer estimate provenance mismatch')
        peers[x['label']]=(p,x['sha256'])
    if len(all_products)==6 and {x['label'] for x in all_products}==LABELS:
        p=owned(work/'decoded.wav',work)
        a=sf.info(p)
        if sha(p)==rec['decoded_sha256'] and (a.frames,a.samplerate,a.channels)==(info.frames,info.samplerate,info.channels):
            mixture=p
    acc=WaveAccumulator(info,target['sha256']);n=0;sumx=0.;sumxx=0.;peak=0.;clips=0;sumr=0.;sumref=0.;corr={k:[0.,0.,0.] for k in peers}
    with ExitStack() as st:
        src=st.enter_context(sf.SoundFile(path))
        others={k:st.enter_context(sf.SoundFile(p)) for k,(p,h) in peers.items()}
        ref=st.enter_context(sf.SoundFile(mixture)) if mixture else None
        last=time.monotonic()
        while True:
            if time.monotonic()-last>=1:
                if not available():raise Deferred('resource wait during streaming reverify')
                last=time.monotonic()
            x=src.read(info.samplerate,dtype='float64',always_2d=True)
            if not len(x):break
            if not np.isfinite(x).all():raise ValueError('invalid PCM')
            acc.add(x)
            xx=float(np.sum(x*x));sumx+=float(x.sum());sumxx+=xx;n+=x.size
            peak=max(peak,float(np.max(np.abs(x))));clips+=int(np.sum(np.abs(x)>=1))
            total=x.copy() if ref else None
            for k,f in others.items():
                y=f.read(len(x),dtype='float64',always_2d=True)
                if y.shape!=x.shape or not np.isfinite(y).all():raise ValueError('peer sample mismatch')
                corr[k][0]+=float(np.sum(x*y));corr[k][1]+=float(np.sum(y));corr[k][2]+=float(np.sum(y*y))
                if ref:total+=y
            if ref:
                z=ref.read(len(x),dtype='float64',always_2d=True)
                if z.shape!=x.shape or not np.isfinite(z).all():raise ValueError('decoded sample mismatch')
                sumr+=float(np.sum((z-total)**2));sumref+=float(np.sum(z*z))
    if n!=info.frames*info.channels or sha(path)!=target['sha256'] or any(sha(p)!=h for p,h in peers.values()):
        raise ValueError('estimate changed')
    if mixture and sha(mixture)!=rec['decoded_sha256']:raise ValueError('decoded changed')
    rms=math.sqrt(sumxx/n);rms_dbfs=_db(rms);correlations={}
    for k,(xy,sy,yy) in corr.items():
        varx=max(0.,sumxx-sumx**2/n);vary=max(0.,yy-sy**2/n)
        correlations[k]=float(np.clip((xy-sumx*sy/n)/math.sqrt(varx*vary),-1,1)) if varx*vary>1e-30 else None
    wave=acc.finish()
    return {'waveform':wave,'audibility':wave['audibility'],'frames':info.frames,'sample_rate':info.samplerate,'channels':info.channels,'rms_dbfs':rms_dbfs,
            'sample_peak_dbfs':_db(peak),'rms_linear':rms,'original_receipt_rms_linear':target['rms'],
            'rms_difference_abs':abs(rms-target['rms']),'sample_clip_fraction':clips/n,
            'nearly_silent':rms_dbfs is None or rms_dbfs<-60,'activity_threshold_dbfs':-60,
            'cross_estimate_correlation_proxy':correlations,
            'mixture_residual_relative_db':_db(math.sqrt(sumr/sumref)) if mixture and sumref>0 else None,
            'mixture_residual_state':'measured' if mixture and sumref>0 else 'abstain_six_aligned_verified_estimates_required',
            'scope':'same existing local estimated track; correlation proxy not proven leakage, no identity or automatic gain',
            'source_preserved':True,'identity_confirmed':False}

class Service:
    def __init__(self,pipeline,root):
        self.pipeline=pipeline;self.root=Path(root);self.csrf=secrets.token_hex(32)
    def status(self,key):
        j,rec,work,products=select_product(self.pipeline,key)
        items=[]
        with closing(open_db(self.root)) as c:
            for p in products:
                ph=p['sha256'];label=p['label'];latest=latest_feedback(c,key,ph,label)
                reviews={k:latest_review(c,key,ph,label,k) for k in ('review','reverify','refine','waveform')}
                history=c.execute('SELECT count(*) FROM track_feedback_r49 WHERE source_sha=? AND product_sha=? AND product_label=? AND estimator=?',(key,ph,label,ESTIMATOR)).fetchone()[0]
                last=max((reviews[x] for x in ('refine','reverify','review') if reviews[x]),key=lambda q:q['timestamp_ms'],default=None)
                items.append({'product_sha256':ph,'label':p['label'],'latest':latest,'history_count':history,
                              'review_state':last['state'] if last else None,'reverify':reviews['reverify'],'refine':reviews['refine'],
                              'waveform_state':reviews['waveform']['state'] if reviews['waveform'] else None,
                              'waveform':reviews['reverify']['details'].get('waveform') if reviews['reverify'] and reviews['reverify']['state']=='reverified' else (reviews['waveform']['details'].get('waveform') if reviews['waveform'] else None),
                              'identity_confirmed':False,'promotion_allowed':False})
        return {'csrf':self.csrf,'source_sha256':key,'items':items,'estimator':ESTIMATOR,'feedback_scope':'preprocessing quality only; no training or ranking','weights_trained':False,'automatic_ranking':False}
    def busy(self):
        p=self.pipeline;lazy=p.app.extensions.get('lazy_import_r44')
        return bool(p.worker and p.worker.is_alive() or lazy and lazy.worker and lazy.worker.is_alive())
    def run_reverify(self,key,ph,label,q):
        p=self.pipeline
        try:
            j,rec,work,target,path=select_product(p,key,ph,label,verify=True)
            review_event(self.root,key,target,q['request_id'],'reverify','reverification_running',q['feedback_id'],{})
            from threadpoolctl import threadpool_limits
            with threadpool_limits(limits=1):result=reverify_measure(p,key,target,rec,work,path)
            if sha(p.q.source(j['url']))!=key:raise ValueError('original altered during reverify')
            review_event(self.root,key,target,q['request_id'],'reverify','reverified',q['feedback_id'],result)
        except Deferred:
            target=next(t for t in p.jobs[key]['products'] if t['sha256']==ph and t['label']==label)
            review_event(self.root,key,target,q['request_id'],'reverify','pending_resources',q['feedback_id'],{'reason':'>=9GiB, CPU<55% guard'})
        except Exception as e:
            target=next(t for t in p.jobs[key]['products'] if t['sha256']==ph and t['label']==label)
            review_event(self.root,key,target,q['request_id'],'reverify','technical_review_required',q['feedback_id'],{'reason':type(e).__name__+': '+str(e)[:120]})
    def request(self,key,ph,label,kind):
        p=self.pipeline
        with p.lock:
            j,rec,work,target,path=select_product(p,key,ph,label,verify=True)
            q=request_review(self.root,key,target,kind)
            if kind=='reverify' and q['state'] in ('queued_reverification','pending_resources','reverification_running') and not self.busy():
                p.worker=threading.Thread(target=self.run_reverify,args=(key,ph,label,q),daemon=True);p.worker.start()
            if kind=='refine' and q['state'] in ('queued_compatible_estimator','refine_pending_resources','refinement_running') and not self.busy():
                # Real limited recipe dispatcher implemented in track_refinement_r49.
                p.worker=threading.Thread(target=self.run_refine,args=(key,ph,label,q),daemon=True);p.worker.start()
            return q
    def prepare_waveforms(self,key):
        # Called as bounded auxiliary after new core results or explicit old-source request.
        if os.environ.get('ORFEU_R49_WAVEFORMS','1')=='0' or not resource_ready():return
        p=self.pipeline
        try:
            j,rec,work,products=select_product(p,key)
            for product in products:
                if not resource_ready():return
                ph=product['sha256'];label=product['label']
                with closing(open_db(self.root)) as c:
                    old=latest_review(c,key,ph,label,'waveform')
                if old and old['state']=='waveform_measured':continue
                rid=digest({'source':key,'product':ph,'label':label,'estimator':ESTIMATOR,'kind':'waveform','schema':1})
                try:
                    j,rec,work,target,path=select_product(p,key,ph,label,verify=True)
                    review_event(self.root,key,target,rid,'waveform','waveform_running',None,{})
                    wave=waveform_measure(p,key,target,path)
                    if sha(p.q.source(j['url']))!=key:raise ValueError('source changed')
                    review_event(self.root,key,target,rid,'waveform','waveform_measured',None,{'waveform':wave})
                except Deferred:
                    review_event(self.root,key,product,rid,'waveform','pending_resources',None,{})
                    return
                except Exception as e:
                    review_event(self.root,key,product,rid,'waveform','technical_review_required',None,{'reason':type(e).__name__+': '+str(e)[:120]})
        except (ValueError,OSError,KeyError):return
    def request_waveforms(self,key):
        p=self.pipeline
        with p.lock:
            j,rec,work,products=select_product(p,key)
            for product in products:
                ph=product['sha256'];label=product['label']
                with closing(open_db(self.root)) as c:old=latest_review(c,key,ph,label,'waveform')
                if old and old['state']=='waveform_measured':continue
                rid=digest({'source':key,'product':ph,'label':label,'estimator':ESTIMATOR,'kind':'waveform','schema':1})
                review_event(self.root,key,product,rid,'waveform','queued_waveform',None,{'reason':'explicit user waveform request'})
            if not self.busy():
                p.worker=threading.Thread(target=self.prepare_waveforms,args=(key,),daemon=True);p.worker.start()
    def drain_queued(self):
        # Called on the serial worker after source mining; at most one approved task.
        if not resource_ready():return
        with closing(open_db(self.root)) as c:
            rows=c.execute('''SELECT t.* FROM track_review_r49 t JOIN
             (SELECT MAX(rowid) rid FROM track_review_r49 GROUP BY source_sha,product_sha,product_label,estimator,kind) x
             ON t.rowid=x.rid WHERE t.state IN ('queued_reverification','queued_compatible_estimator','refine_pending_resources','queued_waveform','pending_resources')
             ORDER BY t.timestamp_ms,t.rowid LIMIT 1''').fetchall()
        if not rows:return
        q=load_json_receipt(rows[0]['receipt']);key=q['source_sha256'];ph=q['product_sha256'];label=q['label']
        if q['kind']=='waveform':self.prepare_waveforms(key)
        elif q['kind']=='reverify':self.run_reverify(key,ph,label,q)
        elif q['kind']=='refine':self.run_refine(key,ph,label,q)
    def run_refine(self,key,ph,label,q):
        from track_refinement_r49 import run
        run(self,key,ph,label,q)

def register(app,root,pipeline):
    s=Service(pipeline,root);app.extensions['r49_track_feedback']=s
    @app.get('/api/r49/track-feedback/status')
    def r49_feedback_status():
        if request.remote_addr!='127.0.0.1':return jsonify(error='local only'),403
        try:return jsonify(s.status(request.args.get('source_sha')))
        except (ValueError,OSError,KeyError,TypeError,RuntimeError) as e:return jsonify(error=str(e)[:180]),422
    @app.post('/api/r49/track-feedback/command')
    def r49_feedback_cmd():
        if request.remote_addr!='127.0.0.1' or request.headers.get('Origin')!=request.host_url.rstrip('/') or request.headers.get('X-ORFEU-FEEDBACK-CSRF')!=s.csrf:
            return jsonify(error='origin/token'),403
        try:
            d=request.get_json();action=d.get('action');key=d['source_sha256'];ph=d.get('product_sha256');label=d.get('product_label')
            if d.get('confirmed') is not True:raise ValueError('confirmation required')
            if action=='feedback' and set(d)=={'action','source_sha256','product_sha256','product_label','decision','reason','note','confirmed'}:
                j,rec,work,target,path=select_product(pipeline,key,ph,label,verify=True)
                feedback(root,key,target,d['decision'],d['reason'],d['note'])
            elif action in ('reverify','request_refine') and set(d)=={'action','source_sha256','product_sha256','product_label','confirmed'}:
                s.request(key,ph,label,'reverify' if action=='reverify' else 'refine')
            elif action=='prepare_waveforms' and set(d)=={'action','source_sha256','confirmed'}:
                s.request_waveforms(key)
            else:raise ValueError('command contract')
            return jsonify(s.status(key))
        except (ValueError,OSError,KeyError,TypeError,RuntimeError,AttributeError) as e:return jsonify(error=str(e)[:180]),422

