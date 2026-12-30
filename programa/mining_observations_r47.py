from mining_storage import directory as storage_job_dir
"""Optional R47 technical observation sidecar; never blocks or changes R46 results.

Run after native mining receipt is finalized. No transformation, synthesis, identity,
automatic acceptance or training in this sidecar. Retry only missing technical
observations after verifying original, checkpoint, and native worker results.
"""
from pathlib import Path
import hashlib,json,os,time,uuid
import soundfile as sf
from separation_external_adapter import sha,canon,WORKER_PINS
from mining_resume_r46 import cached,owned
from mining_duration_r16 import RATE,CHANNELS,segment_plan,coverage
import dsp_analytics_r47 as spectra
import extraction_r47 as extraction

SCHEMA='orfeu-r47-observation/1'
LABELS=('vocals','drums','bass','guitar','piano','other')
OPERATIONS=('source_spectrum','source_features','six_estimate_audit')
PINS={'dsp_analytics_r47.py':spectra.sha256(spectra.__file__),
      'extraction_r47.py':extraction.sha(extraction.__file__)}
NOT_APPLICABLE={'THD':'requires explicitly designated known stationary calibration tone',
                'RT60_EDT_C80_D50':'requires declared measured impulse response and direct arrival',
                'null_ab':'requires declared two authorized variants of same source; mixture residual measured separately',
                'denoise_dehum_declick_dereverb':'explicit editing operation and valid noise/hum/IR parameters only; not automatic mining',
                'voice_detail':'requires independently established speech-only material; VAD estimate does not establish identity/scope',
                'audio_to_midi':'no timed transcription of protected material; aggregate acoustic features only'}

def digest(obj):
    return hashlib.sha256(canon(obj)).hexdigest()

def receipt_hash(doc):
    return digest({k:v for k,v in doc.items() if k!='receipt_sha256'})

def valid_hash(h):
    return isinstance(h,str) and len(h)==64 and all(c in '0123456789abcdef' for c in h)

def parse(path):
    if path.is_symlink() or not path.is_file():raise ValueError('missing or unsafe receipt')
    doc=json.loads(path.read_bytes())
    if doc.get('receipt_sha256')!=receipt_hash(doc):raise ValueError('receipt hash mismatch')
    return doc

def immutable_write(path,doc):
    payload=canon(doc)
    tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    with tmp.open('xb') as f:
        f.write(payload);f.flush();os.fsync(f.fileno())
    # Link without replace. If a prior result exists, require exact same bytes.
    try:
        os.link(tmp,path)
    except FileExistsError:
        if path.is_symlink() or path.read_bytes()!=payload:raise ValueError('existing receipt differs')
    finally:
        tmp.unlink()

def update_summary(path,doc):
    # Only mutable summary, never replace the individual immutable receipts.
    if path.is_symlink():raise ValueError('summary symlink')
    if path.exists():
        old=parse(path)
        if old['contract']!=doc['contract']:raise ValueError('summary contract changed')
    p=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    with p.open('xb') as f:
        f.write(canon(doc));f.flush();os.fsync(f.fileno())
    os.replace(p,path)

def resource_ready():
    import psutil
    return psutil.virtual_memory().available>=9*2**30 and psutil.cpu_percent(.25)<55

def verify_source_context(work,key,path,job,adapter):
    if not valid_hash(key) or job.get('source_sha256')!=key or job.get('authorization')!='explicit-selected-local-original':
        raise ValueError('authorized source contract absent')
    if job.get('state') not in ('awaiting_validation','archived'):raise ValueError('mining receipt not finalized')
    path=Path(path);work=Path(work)
    if work.is_symlink() or not work.is_dir() or path.is_symlink() or sha(path)!=key:raise ValueError('source/work mismatch')
    rec=parse(work/'pipeline-receipt.json')
    if rec.get('schema')!='orfeu-r15-mining/1' or rec.get('source_sha256')!=key or rec.get('receipt_sha256')!=job.get('receipt_sha256') or rec.get('no_generation') is not True or rec.get('no_training') is not True or rec.get('source_preserved') is not True:
        raise ValueError('pipeline receipt mismatch')
    dec=owned(work/'decoded.wav',work)
    if sha(dec)!=rec.get('decoded_sha256'):raise ValueError('decoded SHA mismatch')
    info=sf.info(dec)
    if info.samplerate!=RATE or info.channels!=CHANNELS or info.subtype!='FLOAT':raise ValueError('decoded format')
    expected_plan=segment_plan(info.frames)
    rows=rec.get('segments',[])
    if len(rows)!=len(expected_plan) or rec.get('coverage')!=coverage(expected_plan,info.frames):
        raise ValueError('pipeline coverage mismatch')
    checkpoint_path=work/'resume-checkpoint-r46.json'
    if checkpoint_path.is_symlink() or not checkpoint_path.is_file():raise ValueError('R46 validated checkpoint missing')
    cp=json.loads(checkpoint_path.read_bytes())
    manifest={'schema':'orfeu-mining-resume/1','source_sha256':key,
              'decoded_sha256':rec['decoded_sha256'],'technical_receipt_sha256':rec['technical_receipt_sha256'],
              'coverage':rec['coverage'],'segments':[{k:r[k] for k in ('start','frames','sha256')} for r in rows]}
    if cp.get('manifest')!=manifest or cp.get('manifest_sha256')!=digest(manifest):
        raise ValueError('R46 source lineage mismatch')
    if set(cp.get('receipts',{}))!={'vad','demucs'}:raise ValueError('R46 receipt groups mismatch')
    for i,(r,plan) in enumerate(zip(rows,expected_plan)):
        if any(r.get(k)!=plan[k] for k in ('start','frames')) or not valid_hash(r.get('sha256')):
            raise ValueError('segment manifest mismatch')
        if cp['receipts']['vad'].get(str(i))!=r.get('vad_receipt_sha256') or cp['receipts']['demucs'].get(str(i))!=r.get('separation_receipt_sha256'):
            raise ValueError('R46 native receipt digest mismatch')
    return rec,rows,dec

def segment_context(work,rec,row,i,decoded,adapter):
    """Reverify exact decoded slice, both receipts, and six worker estimate hashes."""
    import numpy as np
    p=owned(Path(work)/f'chunk-{i:04d}.wav',work)
    if sha(p)!=row['sha256']:raise ValueError('chunk SHA mismatch')
    with sf.SoundFile(decoded) as d,sf.SoundFile(p) as f:
        if f.samplerate!=RATE or f.channels!=CHANNELS or f.frames!=row['frames'] or f.subtype!='FLOAT':raise ValueError('chunk metadata')
        d.seek(row['start']);x=d.read(row['frames'],dtype='float32',always_2d=True)
        y=f.read(dtype='float32',always_2d=True)
        if not np.isfinite(y).all() or not np.array_equal(x,y):raise ValueError('chunk does not match decoded samples')
    sid='r15-'+row['sha256'][:50]
    if sid not in adapter.registry.rows:
        adapter.registry.register(sid,p,row['sha256'],authorized=True)
    src=adapter.registry.get(sid)
    if src['sha']!=row['sha256']:raise ValueError('registry mismatch')
    # Byte-identical repeated chunks may reuse one authorized registry entry;
    # native receipt is by SHA, position is proven independently above.
    vad=cached(adapter,sid,'vad');dem=cached(adapter,sid,'demucs')
    if not vad or not dem or vad['receipt_sha256']!=row['vad_receipt_sha256'] or dem['receipt_sha256']!=row['separation_receipt_sha256']:
        raise ValueError('native verified receipt mismatch')
    if dem.get('files')!=row.get('files') or set(dem['files'])!={k+'.wav' for k in LABELS} or dem.get('instrument_identity_confirmed') is not False:
        raise ValueError('exact six estimated tracks are required')
    key=digest({'source_sha256':row['sha256'],'operation':'demucs','worker':WORKER_PINS['separation_worker.py']})
    jobdir=storage_job_dir(adapter,key)
    rd=owned(jobdir/'result'/('separation-'+dem['id']),jobdir.parent)
    items={k:{'path':str(owned(rd/(k+'.wav'),rd)),'sha256':dem['files'][k+'.wav']} for k in LABELS}
    return p,rd,items

def checked_existing(path,contract):
    if not path.exists():return None
    doc=parse(path)
    if doc.get('contract')!=contract or doc.get('status') not in ('measured','abstention'):
        raise ValueError('observation receipt contract mismatch')
    return doc

def measure(operation,p,work,rd,items,row,parent_key,i):
    if operation=='source_spectrum':
        return spectra.segment_receipt(p,row['sha256'],parent_sha256=parent_key,segment_index=i,start_sample=row['start'],authorized=True)
    if operation=='source_features':
        return extraction.receipt_file(work,p,row['sha256'],authorized=True)
    if operation=='six_estimate_audit':
        return extraction.audit_segment_files(work,p,row['sha256'],rd,items,authorized=True)
    raise ValueError('unknown analytic operation')

def measurement_status(operation,doc):
    if operation=='source_features':
        return 'measured' if any(q.get('status')=='measured' for q in doc['result']['channel_results']) else 'abstention'
    if operation=='six_estimate_audit':
        return 'measured' if doc['measurements']['active_mixture'] else 'abstention'
    return 'measured' # silent PSD is still a valid measured zero-energy spectrum

def aggregate_summary(folder,completed):
    # Median of per-segment means per channel: explicitly not integrated RMS
    # nor a disjoint frame count. The overlapping regions are context.
    import statistics
    source=[];stems={k:[] for k in LABELS};residual=[]
    for row in completed:
        if row['operation'] not in ('source_features','six_estimate_audit'):continue
        doc=parse(folder/f"{row['segment']:04d}-{row['operation']}.json")
        if doc['receipt_sha256']!=row['receipt_sha256']:raise ValueError('summary receipt hash changed')
        if doc['status']!='measured':continue
        got=doc['measurement']
        if row['operation']=='source_features':
            source.append(got['result']['channel_results'])
        else:
            for k in LABELS:stems[k].append(got['aggregate_descriptors'][k]['channel_results'])
            residual.append(got['measurements']['residual_rms'])
    def summary(rows):
        channels=[]
        for c in range(max((len(x) for x in rows),default=0)):
            active=[x[c] for x in rows if c<len(x) and x[c]['status']=='measured']
            vals={}
            for k in ('rms','centroid_hz','rolloff85_hz','flatness','zcr','positive_flux'):
                v=[x[k]['mean'] for x in active if x[k] is not None]
                vals[k]=None if not v else float(statistics.median(v))
            channels.append({'channel':c,'segments_with_signal':len(active),'median_of_segment_means':vals})
        return {'measured_segments':len(rows),'channels':channels}
    return {'scope':'median of overlapping segment summary means; not integrated RMS, duration or identity',
            'source':summary(source),'six_estimated_tracks':{k:summary(v) for k,v in stems.items()},
            'mixture_residual_rms_median':float(statistics.median(residual)) if residual else None}

def scan(work,key,path,job,adapter,progress=lambda **kwargs:None,available=resource_ready):
    """Run/resume only missing sidecar measurements; retain all earlier receipts.
    Corrupt receipts/lineage stop only auxiliary observations; core results untouched.
    """
    if os.environ.get('ORFEU_R47_ANALYTICS','1')=='0':
        return {'analytics_state':'disabled','analytics_measured':0,'analytics_abstentions':0}
    # Do not hash large inputs or wait indefinitely when initial resource guard fails.
    if not available():
        return {'analytics_state':'pending_resources','analytics_measured':job.get('analytics_measured',0),
                'analytics_abstentions':job.get('analytics_abstentions',0)}
    rec,rows,dec=verify_source_context(work,key,path,job,adapter)
    work=Path(work)
    folder=work/'observacoes-r47';folder.mkdir(exist_ok=True);owned(folder,work)
    summary_path=folder/'summary.json'
    plan={'schema':SCHEMA,'source_sha256':key,'decoded_sha256':rec['decoded_sha256'],
          'pipeline_receipt_sha256':rec['receipt_sha256'],'implementation_pins':PINS,
          'segments':len(rows),'operations':list(OPERATIONS)}
    total=len(rows)*len(OPERATIONS);measured=abstentions=0;completed=[];reused=0
    def report(state):
        result={'analytics_state':state,'analytics_measured':measured,'analytics_abstentions':abstentions,
                'analytics_total':total,'analytics_pending':total-measured-abstentions,
                'analytics_reused':reused}
        s={'contract':plan,'status':state,'counts':result,'receipts':completed,
           'per_segment_tracks':'six estimated track descriptors; no identities',
           'aggregate_scope':'overlapping native chunks, not integrated signal totals',
           'not_applicable':NOT_APPLICABLE,'training_performed':False,'promotion_allowed':False}
        if state in ('complete','complete_with_abstentions'):s['aggregate_source_and_stems']=aggregate_summary(folder,completed)
        s['receipt_sha256']=receipt_hash(s)
        update_summary(summary_path,s)
        return result|{'analytics_summary_sha256':s['receipt_sha256']}
    # First inspect every existing immutable receipt so resource deferrals do not
    # report previously completed records missing. Do not use them until lineage.
    for i,row in enumerate(rows):
        for op in OPERATIONS:
            expected={'parent_sha256':key,'decoded_sha256':rec['decoded_sha256'],
                      'pipeline_receipt_sha256':rec['receipt_sha256'],'segment_index':i,
                      'start_sample':row['start'],'frames':row['frames'],'chunk_sha256':row['sha256'],
                      'vad_receipt_sha256':row['vad_receipt_sha256'],'demucs_receipt_sha256':row['separation_receipt_sha256'],
                      'operation':op,'implementation_pins':PINS}
            dest=folder/f'{i:04d}-{op}.json'
            doc=checked_existing(dest,expected)
            if doc:
                # Verify actual native segment before reusing receipt later.
                completed.append({'segment':i,'operation':op,'receipt_sha256':doc['receipt_sha256'],'status':doc['status']})
                measured+=doc['status']=='measured';abstentions+=doc['status']=='abstention';reused+=1
    # All segments checked, including existing ones, before any new measurement.
    validated={}
    for i,row in enumerate(rows):
        if not available():return report('pending_resources')
        validated[i]=segment_context(work,rec,row,i,dec,adapter)
    complete_keys={(x['segment'],x['operation']) for x in completed}
    progress(**report('running'))
    for i,row in enumerate(rows):
        p,rd,items=validated[i]
        for op in OPERATIONS:
            if (i,op) in complete_keys:continue
            if not available():return report('pending_resources')
            dest=folder/f'{i:04d}-{op}.json'
            expected={'parent_sha256':key,'decoded_sha256':rec['decoded_sha256'],
                      'pipeline_receipt_sha256':rec['receipt_sha256'],'segment_index':i,
                      'start_sample':row['start'],'frames':row['frames'],'chunk_sha256':row['sha256'],
                      'vad_receipt_sha256':row['vad_receipt_sha256'],'demucs_receipt_sha256':row['separation_receipt_sha256'],
                      'operation':op,'implementation_pins':PINS}
            reason=None;data=None
            try:
                data=measure(op,p,work,rd,items,row,key,i)
                status=measurement_status(op,data)
                if status=='abstention':reason='signal_support_insufficient'
            except (spectra.Abstain,ValueError) as e:
                status='abstention';reason=str(e)[:160]
            except RuntimeError as e:
                if str(e).startswith('resource wait'):return report('pending_resources')
                raise
            # Ensure input hash and all outputs are still exact before persisting.
            if sha(path)!=key or sha(p)!=row['sha256'] or any(sha(Path(v['path']))!=v['sha256'] for v in items.values()):
                raise ValueError('source or stem changed during analytic measurement')
            doc={'schema':SCHEMA,'contract':expected,'status':status,'reason':reason,
                 'measurement':data,'training_performed':False,'promotion_allowed':False,
                 'source_preserved':True,'identity_confirmed':False}
            doc['receipt_sha256']=receipt_hash(doc)
            immutable_write(dest,doc)
            checked_existing(dest,expected)
            measured+=status=='measured';abstentions+=status=='abstention'
            completed.append({'segment':i,'operation':op,'receipt_sha256':doc['receipt_sha256'],'status':status})
            progress(**report('running'))
    if sha(path)!=key:raise ValueError('original changed; receipt not promoted')
    return report('complete' if not abstentions else 'complete_with_abstentions')

