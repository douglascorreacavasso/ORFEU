"""R48 optional read-only spectral observations for verified R46 chunks.
Conditional effects and native-only measurements remain explicit private tools.
Separate immutable receipts from R47; existing records never overwritten."""
from pathlib import Path
import os,math
import numpy as np
import analytics_r48 as analytic
import spectral_r48 as spectral
from dsp_analytics_r47 import Abstain
from separation_external_adapter import sha
from mining_resume_r46 import owned
from mining_observations_r47 import (digest,receipt_hash,immutable_write,update_summary,checked_existing,
                                      verify_source_context,segment_context,resource_ready,parse)
SCHEMA='orfeu-r48-observation/1'
OPS=('micro_alias_dag','subgrave','modulation','stereo_profile','cepstrum_delay','partial_summary','wavelet_cwt')
PINS={'analytics_r48.py':sha(Path(analytic.__file__)),
      'spectral_r48.py':sha(Path(spectral.__file__))}
DAG={'schema':'orfeu.r48.recipe/1','nodes':[
    {'id':'Source','op':'source','inputs':[],'params':{'role':'chunk'}},
    {'id':'Micro','op':'micro','inputs':['Source'],'params':{}},
    {'id':'Alias','op':'alias_clipping','inputs':['Source'],'params':{}},
    {'id':'Observed','op':'bundle_metrics','inputs':['Micro','Alias'],'params':{}}]}
NOT_APPLICABLE={
    'ultrasound_native':'R46 decoded 44.1 kHz not original native PCM; no claim outside Nyquist',
    'coherence_transfer_gcc_ab':'requires explicitly matched aligned/calibrated reference, not arbitrary stems',
    'THD_room_IR':'calibration tone or measured impulse response only',
    'spatial_masks_FIR16_HPSS_masks':'explicit authorized edit with parameter contract; no automatic writes',
    'freeze_morph_partial_synthesis':'explicit edits of supplied material only; never reconstruct absent content or generate protected music',
    'dry_tail_reverb':'measured aligned IR required; blind WPE not executed',
    'overlapping_speaker':'verified neural overlap model not available; no inference claimed',
    'timbre_clustering':'requires independent segment vector cohort and validated clustering scope, not automatic identity or tags',
    '3D_radar':'view from existing R47 PSD grid; no additional measurement or position inference'
}
def compact(v):
    # R48 analytic matrices represented by dtype/shape/content digest, not raw data.
    return analytic._digestable(v)

def eligible(operation,p,work,row):
    analytic.verify_r47()
    if operation=='micro_alias_dag':
        result,receipt=analytic.execute_analysis_recipe(DAG,{'chunk':{'root':str(work.resolve()),'path':str(p.resolve()),'sha256':row['sha256']}},authorized=True)
        return {'metrics':compact(result),'dag_receipt':receipt,'execution_scope':'actual DAG analysis on decoded chunk'}
    x,sr=analytic.load_authorized(p,row['sha256'],work,authorized=True)
    if operation=='subgrave':r=analytic.subgrave_zoom(x,sr)
    elif operation=='modulation':
        # R46 4.5 s chunks cannot establish .5 Hz (requires ≥8s).
        r=analytic.modulation_envelope(x,sr,min_hz=2,max_hz=40)
    elif operation=='stereo_profile':r=spectral.stereo_profile(x,sr)
    elif operation=='cepstrum_delay':r=spectral.cepstrum_delay(x,sr)
    elif operation=='partial_summary':r=spectral.partial_tracks_summary(x,sr)
    elif operation=='wavelet_cwt':
        # Narrow conservative automatic grid, 4 voices/octave; full 48 voices
        # and other mother wavelets only via explicitly requested analysis.
        r=analytic.wavelet_cwt(x,sr,low_hz=150,high_hz=4800,voices=4,wavelet='morlet',max_cells=120000)
        a=r['coefficient_power_scale_normalized'];m=r['valid_interior']
        r['median_power_per_scale_channel']=[np.median(a[i,m[i],:],axis=0).tolist() if m[i].any() else None for i in range(len(m))]
        r['scale_frequencies_hz']=r['frequencies_hz'].tolist()
    else:raise ValueError('unknown observation mode')
    return {'metrics':compact(r),'measurement_sha256':analytic.digest(r)}

def status_of(operation,data):
    m=data['metrics']
    if operation in ('stereo_profile','cepstrum_delay','partial_summary') and str(m.get('status','')).startswith('abstain'):
        return 'abstention',str(m['status'])
    return 'measured',None

def scan_r48(work,key,path,job,adapter,progress=lambda **fields:None,available=resource_ready):
    if os.environ.get('ORFEU_R48_ANALYTICS','1')=='0':
        return {'r48_state':'disabled','r48_measured':0,'r48_abstentions':0}
    if not available():
        return {'r48_state':'pending_resources','r48_measured':job.get('r48_measured',0),'r48_abstentions':job.get('r48_abstentions',0)}
    rec,rows,decoded=verify_source_context(work,key,path,job,adapter)
    work=Path(work);folder=work/'observacoes-r48';folder.mkdir(exist_ok=True);owned(folder,work)
    plan={'schema':SCHEMA,'source_sha256':key,'decoded_sha256':rec['decoded_sha256'],
          'pipeline_receipt_sha256':rec['receipt_sha256'],'implementation_pins':PINS,
          'segments':len(rows),'operations':list(OPS),'automatic_cwt_grid':'Morlet 150–4800 Hz 4 voices/octave'}
    total=len(rows)*len(OPS);records=[];reused=0;measured=0;abstain=0
    def contract(i,row,op):
        return {'parent_sha256':key,'decoded_sha256':rec['decoded_sha256'],'pipeline_receipt_sha256':rec['receipt_sha256'],
                'segment_index':i,'start_sample':row['start'],'frames':row['frames'],'chunk_sha256':row['sha256'],
                'vad_receipt_sha256':row['vad_receipt_sha256'],'demucs_receipt_sha256':row['separation_receipt_sha256'],
                'operation':op,'implementation_pins':PINS}
    def report(state):
        counts={'r48_state':state,'r48_measured':measured,'r48_abstentions':abstain,'r48_total':total,
                'r48_pending':total-measured-abstain,'r48_reused':reused}
        summary={'contract':plan,'counts':counts,'receipts':records,'not_applicable':NOT_APPLICABLE,
                 'scope':'decoded chunk observations only; no content identities, synthesis or reconstruction',
                 'training_performed':False,'promotion_allowed':False}
        if state.startswith('complete'):
            stats={op:{'measured':0,'abstention':0} for op in OPS}
            for r in records:stats[r['operation']][r['status']]+=1
            summary['methods_summary']=stats
        summary['receipt_sha256']=receipt_hash(summary);update_summary(folder/'summary.json',summary)
        return counts|{'r48_summary_sha256':summary['receipt_sha256']}
    for i,row in enumerate(rows):
        for op in OPS:
            doc=checked_existing(folder/f'{i:04d}-{op}.json',contract(i,row,op))
            if doc:
                records.append({'segment':i,'operation':op,'status':doc['status'],'receipt_sha256':doc['receipt_sha256']})
                reused+=1;measured+=doc['status']=='measured';abstain+=doc['status']=='abstention'
    valid={}
    for i,row in enumerate(rows):
        if not available():return report('pending_resources')
        valid[i]=segment_context(work,rec,row,i,decoded,adapter)
    done={(r['segment'],r['operation']) for r in records}
    progress(**report('running'))
    for i,row in enumerate(rows):
        p,_,items=valid[i]
        for op in OPS:
            if (i,op) in done:continue
            if not available():return report('pending_resources')
            data=None;reason=None
            try:
                data=eligible(op,p,work,row);status,reason=status_of(op,data)
            except (Abstain,ValueError) as e:
                if 'resource window' in str(e) or 'resource wait' in str(e):return report('pending_resources')
                status='abstention';reason=str(e)[:160]
            except RuntimeError as e:
                if str(e).startswith('resource wait'):return report('pending_resources')
                raise
            if sha(path)!=key or sha(p)!=row['sha256'] or any(sha(Path(v['path']))!=v['sha256'] for v in items.values()):
                raise ValueError('source or native worker result changed')
            ct=contract(i,row,op)
            doc={'schema':SCHEMA,'contract':ct,'status':status,'reason':reason,'measurement':data,
                 'training_performed':False,'promotion_allowed':False,'identity_confirmed':False,'source_preserved':True}
            doc['receipt_sha256']=receipt_hash(doc)
            out=folder/f'{i:04d}-{op}.json';immutable_write(out,doc);checked_existing(out,ct)
            measured+=status=='measured';abstain+=status=='abstention'
            records.append({'segment':i,'operation':op,'status':status,'receipt_sha256':doc['receipt_sha256']})
            progress(**report('running'))
    if sha(path)!=key:raise ValueError('original changed')
    return report('complete' if not abstain else 'complete_with_abstentions')

