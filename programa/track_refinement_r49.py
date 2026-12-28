"""Versioned explicit reestimate recipe for the percussive-estimate label only.
HPSS is signal partitioning of user supplied existing local PCM, not an instrument
identity detector. Old Demucs estimates, source and receipts remain immutable."""
from pathlib import Path
import os,uuid
import numpy as np
import soundfile as sf
from mining_observations_r47 import verify_source_context,segment_context,parse,immutable_write,receipt_hash,resource_ready
from mining_duration_r16 import RATE,CHANNELS,assemble_stream
from mining_resume_r46 import owned
from separation_external_adapter import sha
import extraction_r47 as dsp
from track_feedback_r49 import select_product,review_event,Deferred,waveform_measure

RECIPE='r49_hpss_percussive_proxy_v1'
PIN=sha(Path(dsp.__file__))

def perform(service,key,ph,label,q,available=resource_ready):
    pipeline=service.pipeline
    if label!='drums':raise ValueError('no compatible alternate estimator for label')
    if not available():raise Deferred('resource wait')
    j,old,work,target,oldpath=select_product(pipeline,key,ph,label,verify=True)
    rec,rows,decoded=verify_source_context(work,key,pipeline.q.source(j['url']),j,pipeline.adapter)
    request_id=q['request_id']
    folder=pipeline.root/'gerados'/('.r49-refine-'+request_id)
    folder.mkdir(exist_ok=True);owned(folder,pipeline.root/'gerados')
    manifest={'recipe':RECIPE,'implementation_sha256':PIN,'source_sha256':key,'replaced_product_sha256':ph,
              'pipeline_receipt_sha256':rec['receipt_sha256'],'request_id':request_id,
              'identity_confirmed':False,'promotion_allowed':False,'no_generation':True}
    plan=dict(manifest);plan['receipt_sha256']=receipt_hash(plan)
    immutable_write(folder/'plan.json',plan)
    chunks=[];used=0
    for i,row in enumerate(rows):
        if not available():raise Deferred('resource wait between segments')
        p,_,_=segment_context(work,rec,row,i,decoded,pipeline.adapter)
        d=folder/f'chunk-{i:04d}';d.mkdir(exist_ok=True);owned(d,folder)
        wave=d/'percussive.wav';f=d/'receipt.json'
        claim={'parent_sha256':key,'chunk_sha256':row['sha256'],'frames':row['frames'],'start_sample':row['start'],
               'recipe':RECIPE,'implementation_sha256':PIN,'request_id':request_id}
        if f.exists():
            prior=parse(f)
            if prior['contract']!=claim or prior['output_sha256']!=sha(wave):raise ValueError('refine checkpoint differs')
            used+=1
        else:
            if wave.exists():raise ValueError('unreceipted output preserved; review required')
            x,sr,_=dsp.local(work,p,row['sha256'],True)
            estimates,meta=dsp.hpss(x,sr,authorized=True)
            y=estimates['percussive_estimate']
            if y.shape!=x.shape or not np.isfinite(y).all():raise ValueError('invalid percussive candidate shape')
            tmp=d/('wave-'+uuid.uuid4().hex+'.wav')
            sf.write(tmp,y,sr,subtype='FLOAT')
            if sha(p)!=row['sha256']:raise ValueError('source chunk changed')
            h=sha(tmp)
            try:os.link(tmp,wave)
            finally:tmp.unlink()
            prior={'schema':'orfeu.r49.refine-segment/1','contract':claim,'output_sha256':h,
                   'scope':'HPSS percussive proxy, not confirmed drums','metadata':meta,'promotion_allowed':False,'no_generation':True}
            prior['receipt_sha256']=receipt_hash(prior);immutable_write(f,prior)
        info=sf.info(wave)
        if info.frames!=row['frames'] or info.samplerate!=RATE or info.channels!=CHANNELS:
            raise ValueError('refine format drift')
        chunks.append({**row,'result_dir':str(d),'files':{'percussive.wav':prior['output_sha256']}})
    def check():
        if not available():raise Deferred('resource wait during assembly')
    check()
    output=folder/'candidate.wav'
    final=folder/'candidate-receipt.json'
    if final.exists():
        result=parse(final)
        if result.get('contract')!=manifest or result['sha256']!=sha(output):raise ValueError('candidate receipt changed')
    else:
        if output.exists():raise ValueError('unreceipted candidate preserved; review required')
        tmp=folder/('assembly-'+uuid.uuid4().hex+'.wav')
        rms,cov=assemble_stream(chunks,old['coverage']['decoded_frames'],'percussive',tmp,check)
        check()
        if sha(oldpath)!=ph or sha(pipeline.q.source(j['url']))!=key:
            raise ValueError('old product or original changed')
        info=sf.info(tmp)
        h=sha(tmp);os.link(tmp,output);tmp.unlink()
        result={'schema':'orfeu.r49.refine-candidate/1','contract':manifest,'sha256':h,
                'rms_linear':rms,'duration_s':info.duration,'frames':info.frames,
                'full_coverage':cov['written_frames']==old['coverage']['decoded_frames'],
                'scope':'existing signal percussive component; not identity or missing music reconstruction',
                'training_performed':False,'promotion_allowed':False}
        result['receipt_sha256']=receipt_hash(result)
        immutable_write(final,result)
    if result.get('full_coverage') is not True:raise ValueError('candidate incomplete')
    public=pipeline.root/'gerados'/('reestimativa-r49-'+request_id[:32]+'-percussiva.wav')
    if public.exists():
        if public.is_symlink() or sha(public)!=result['sha256']:raise ValueError('existing candidate version conflict')
    else:os.link(output,public)
    if sha(oldpath)!=ph or sha(public)!=result['sha256']:raise ValueError('candidate or old product changed')
    return {'candidate_sha256':result['sha256'],'candidate_url':'/gerados/'+public.name,
            'candidate_duration_s':result['duration_s'],'candidate_frames':result['frames'],
            'candidate_rms_linear':result['rms_linear'],'recipe':RECIPE,'implementation_sha256':PIN,
            'candidate_receipt_sha256':result['receipt_sha256'],'reused_segments':used,'old_estimate_preserved':True,
            'scope':'new isolated HPSS percussive estimate, not confirmed instrument; no approval, no replacing old track'}

def run(service,key,ph,label,q):
    target=next(t for t in service.pipeline.jobs[key]['products'] if t['sha256']==ph and t['label']==label)
    try:
        from threadpoolctl import threadpool_limits
        review_event(service.root,key,target,q['request_id'],'refine','refinement_running',q['feedback_id'],{'recipe':RECIPE})
        with threadpool_limits(limits=1):details=perform(service,key,ph,label,q)
        review_event(service.root,key,target,q['request_id'],'refine','new_estimate_available',q['feedback_id'],details)
    except Deferred:
        review_event(service.root,key,target,q['request_id'],'refine','refine_pending_resources',q['feedback_id'],{'recipe':RECIPE,'reason':'guard, checkpoints preserved'})
    except Exception as e:
        review_event(service.root,key,target,q['request_id'],'refine','technical_review_required',q['feedback_id'],
                     {'recipe':RECIPE,'reason':type(e).__name__+': '+str(e)[:140]})

