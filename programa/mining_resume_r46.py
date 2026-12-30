from mining_storage import directory as storage_job_dir, job_roots as storage_job_roots, source_root
"""R46 checkpoint validation and bounded resource retry for authorized local analysis only."""
from pathlib import Path
import hashlib,json,os,time,uuid
import numpy as np
import soundfile as sf
from separation_external_adapter import sha,canon,WORKER_PINS,Unavailable
from mining_duration_r16 import segment_plan,coverage,RATE,CHANNELS,DURATION_TOLERANCE_S

class ResourceHold(RuntimeError):pass
class UserPause(RuntimeError):pass

def digest(x):return hashlib.sha256(canon(x)).hexdigest()
def owned(p,root):
    p,root=Path(p),Path(root).resolve(strict=True)
    if p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('Unsafe checkpoint path')
    return p

def checkpoint(work,key,decoded_sha,tech_sha,cov,chunks,prior=None):
    """Persist only metadata, not PCM; each receipt is separately revalidated."""
    p=Path(work)/'resume-checkpoint-r46.json'
    rows=[{k:ch[k] for k in ('start','frames','sha256')} for ch in chunks]
    immutable={'schema':'orfeu-mining-resume/1','source_sha256':key,'decoded_sha256':decoded_sha,'technical_receipt_sha256':tech_sha,'coverage':cov,'segments':rows}
    valid={'vad':{},'demucs':{}}
    if p.exists():
        if p.is_symlink():raise ValueError('checkpoint link')
        doc=json.loads(p.read_text(encoding='utf8'))
        if doc['manifest']!=immutable or doc['manifest_sha256']!=digest(immutable):raise ValueError('checkpoint manifest changed')
        valid=doc['receipts']
        if set(valid)!={'vad','demucs'}:raise ValueError('checkpoint receipt groups')
        for op in valid:
            if type(valid[op]) is not dict or any(not k.isdecimal() or not 0<=int(k)<len(rows) or not isinstance(h,str) or len(h)!=64 or any(c not in '0123456789abcdef' for c in h) for k,h in valid[op].items()):raise ValueError('checkpoint receipt schema')
    else:
        if prior:valid=prior
    def save():
        doc={'manifest':immutable,'manifest_sha256':digest(immutable),'receipts':valid,'updated':time.time(),'source_preserved':True,'no_generation':True,'no_training':True}
        tmp=p.with_suffix('.tmp')
        if tmp.exists():raise ValueError('checkpoint temp exists')
        with tmp.open('xb') as f:f.write(canon(doc));f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    save()
    def record(index,op,r):
        h=r['receipt_sha256'];k=str(index)
        if k in valid[op] and valid[op][k]!=h:raise ValueError('checkpoint receipt altered')
        valid[op][k]=h;save()
    return valid,record

def recover_chunks(work,job,duration,check,on_chunk):
    """Revalidate original decoded bytes and every preexisting chunk against decoded slice."""
    work=Path(work);decoded=owned(work/'decoded.wav',work)
    if not decoded.is_file() or sha(decoded)!=job.get('decoded_sha256'):raise ValueError('decoded source changed')
    info=sf.info(decoded)
    if info.channels!=CHANNELS or info.samplerate!=RATE or info.subtype!='FLOAT' or info.frames!=job.get('decoded_frames') or abs(info.duration-duration)>DURATION_TOLERANCE_S:
        raise ValueError('decoded format/duration changed')
    plan=segment_plan(info.frames);cov=coverage(plan,info.frames)
    if cov!=job.get('coverage'):raise ValueError('coverage manifest changed')
    expected={f'chunk-{i:04d}.wav' for i in range(len(plan))}
    if {p.name for p in work.glob('chunk-*.wav')}!=expected:raise ValueError('missing or unexpected chunks')
    rows=[]
    with sf.SoundFile(decoded) as f:
        for i,ch in enumerate(plan):
            check();p=owned(work/f'chunk-{i:04d}.wav',work);ci=sf.info(p)
            if ci.frames!=ch['frames'] or ci.channels!=CHANNELS or ci.samplerate!=RATE or ci.subtype!='FLOAT':raise ValueError('chunk format changed')
            f.seek(ch['start']);orig=f.read(ch['frames'],dtype='float32',always_2d=True)
            with sf.SoundFile(p) as src:actual=src.read(dtype='float32',always_2d=True)
            if not np.isfinite(orig).all() or not np.array_equal(orig,actual):raise ValueError('chunk samples differ from decoded source')
            r={**ch,'sha256':sha(p),'path':str(p)};rows.append(r);on_chunk(r,len(rows),len(plan))
    return info,rows,cov

def request_for(adapter,source_id,operation):
    row=adapter.registry.get(source_id)
    key=digest({'source_sha256':row['sha'],'operation':operation,'worker':WORKER_PINS['separation_worker.py']})
    req={'schema':1,'id':key,'source_id':source_id,'source_root':str(source_root(adapter.registry,row['path'])),'source_path':str(row['path']),'source_sha256':row['sha'],'operation':operation,'confirmed':True}
    d=storage_job_dir(adapter,key)
    return key,req,owned(d,d.parent)

def cached(adapter,source_id,operation):
    key,req,d=request_for(adapter,source_id,operation)
    if not d.exists():return None
    if not d.is_dir() or json.loads(owned(d/'request.json',d).read_bytes())!=req:raise ValueError('job provenance mismatch')
    state=adapter.state(key)
    if state['state']=='completed':
        return {**adapter.verify(d,req),'reused':True}
    return None

RETRY_REASONS=('worker_resource_guard','worker_timeout','host_restarted')
def worker_alive(st):
    """O processo do trecho pode sobreviver ao programa; o número reaproveitado por outro processo não conta."""
    import psutil
    if st.get('state')=='timeout' or not st.get('pid'):return False
    try:return psutil.Process(st['pid']).create_time()<=st.get('heartbeat',0)
    except psutil.Error:return False

def resource_failure(adapter,source_id,operation):
    key,req,d=request_for(adapter,source_id,operation)
    if not d.is_dir():return None
    if json.loads(owned(d/'request.json',d).read_bytes())!=req:raise ValueError('retry provenance mismatch')
    st=adapter.state(key)
    if (d/'worker-result.json').exists() or any((d/'result').rglob('receipt.json')):return None
    if st.get('state')=='timeout' or (st.get('state')=='interrupted' and st.get('reason')=='host restarted; no running claim'):
        # O tempo acabou ou o programa fechou no meio do trecho: não há resultado, então vale tentar de novo.
        if worker_alive(st):return None
        log=owned(d/'worker.log',d)
        return (key,req,d,st,log) if log.is_file() else None
    if st.get('state')!='blocked' or st.get('actual_worker_alive') is not False:return None
    if st.get('reason') not in ('Unavailable','RuntimeError','resource_guard'):return None
    log=owned(d/'worker.log',d)
    if not log.is_file() or log.stat().st_size>1024*1024:return None
    tail=log.read_text(encoding='utf8',errors='replace').strip().splitlines()[-1:]
    if not tail or not (tail[0].endswith('Unavailable: resource guard') or tail[0].endswith('RuntimeError: resource guard')):return None
    if (d/'worker-result.json').exists() or any((d/'result').rglob('receipt.json')):return None
    return key,req,d,st,log

def verify_retry_history(adapter,key):
    for base in storage_job_roots(adapter):
        _verify_retry_history_at(base,key)
def _verify_retry_history_at(base,key):
    root=base/'.r46-resource-attempts'
    hist=root/key
    if not hist.exists():return
    owned(root,base);owned(hist,root)
    for d in hist.iterdir():
        owned(d,hist)
        if not d.is_dir():raise ValueError('unexpected archived attempt')
        receipt=owned(d/'retry-archive-receipt.json',d)
        if not receipt.is_file():raise ValueError('incomplete resource archive; review required')
        evidence=json.loads(receipt.read_bytes())
        if evidence.get('job')!=key or evidence.get('reason') not in RETRY_REASONS:raise ValueError('archive provenance')
        for name,field in [('status.json','status_sha256'),('request.json','request_sha256'),('worker.log','worker_log_sha256')]:
            if sha(owned(d/name,d))!=evidence[field]:raise ValueError('archive hash changed')

def archive_resource_failure(adapter,source_id,operation,max_attempts=2):
    """Only an exact guard failure without receipt is retryable. Preserve full failed attempt."""
    with adapter.lock:
        failed=resource_failure(adapter,source_id,operation)
        if not failed:return False
        key,req,d,st,log=failed
        f=adapter.futures.get(key)
        if f is not None and not f.done():raise ValueError('worker still owned')
        parent=d.parent/'.r46-resource-attempts';parent.mkdir(exist_ok=True);owned(parent,d.parent)
        hist=parent/key;hist.mkdir(exist_ok=True);owned(hist,parent)
        verify_retry_history(adapter,key)
        previous=[p for base in storage_job_roots(adapter) for p in (base/'.r46-resource-attempts'/key).glob('attempt-*') if p.is_dir()]
        if len(previous)>=max_attempts:raise ValueError('Limite de novas tentativas de recurso; falhas preservadas.')
        target=hist/('attempt-'+uuid.uuid4().hex);owned(target,hist)
        # Exact same-volume move of an immutable failed directory, never delete or overwrite.
        if d.resolve().parent not in storage_job_roots(adapter) or d.name!=key or target.exists():raise ValueError('retry archive target')
        evidence={'job':key,'attempt':len(previous)+1,'status_sha256':sha(d/'status.json'),'request_sha256':sha(d/'request.json'),'worker_log_sha256':sha(log),'reason':{'timeout':'worker_timeout','interrupted':'host_restarted'}.get(st.get('state'),'worker_resource_guard'),'preserved_at':time.time()}
        d.rename(target)
        with (target/'retry-archive-receipt.json').open('xb') as out:out.write(canon(evidence))
        return True

def verified_segment(adapter,source_id,operation,wait,max_attempts=2):
    """Reuse validated result by SHA; wait for guard, retry only exact resource interruption."""
    while True:
        key,_,_=request_for(adapter,source_id,operation);verify_retry_history(adapter,key)
        r=cached(adapter,source_id,operation)
        if r:return r
        wait()
        possible=resource_failure(adapter,source_id,operation)
        if possible:
            archive_resource_failure(adapter,source_id,operation,max_attempts)
            wait()
        try:return adapter.run(source_id,operation,True)
        except Unavailable:
            if not resource_failure(adapter,source_id,operation):raise
            # Next pass waits for stable resources and archives the proven guard failure.
