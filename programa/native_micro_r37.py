"""Internal, evidence-backed MOTRIZ microstructure; never promotes or adjusts a voice automatically."""
import importlib.util,json,sqlite3
from pathlib import Path
from contextlib import closing
from audio_banks_r32 import connect,sha,digest
from clone_learning_r31 import SCHEMA,node,edge,canonical
from cortex_acustico import Cortex
ASSET=Path(__file__).resolve().parent/'motriz_micro_assets'
PIN="3950cdbe1719d50e844bd572cf3c76a4fb3c732d7aac3fcf92c7f23f736c964d"
def load():
    p=ASSET/'orfeu_motriz_micro_r4.py'
    if not p.is_file() or sha(p)!=PIN:raise ValueError('micro adapter pin')
    sp=importlib.util.spec_from_file_location('pinned_motriz_micro_r37',p)
    m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);m.manifest()
    return m
def graph_path(root):
    return Path(root)/'dados_aprendizado'/'grafo_vozes'/'cerebro_acustico.ngb'
def graph_record(root,quality_id,receipt):
    out=receipt['outputs'];comp=out['comparison'];cor=out['correction']
    summary={'receipt_sha256':receipt['receipt_sha256'],'quality_receipt_sha256':quality_id,
             'paired_frames':comp['paired_frames'],'energy_abs_median_db':comp['energy_abs_median_db'],
             'f0_abs_median_st':comp['f0_abs_median_st'],'recommendation':cor,
             'energy_quartiles_dbfs':[out['energy']['q25_dbfs'],out['energy']['q75_dbfs']],
             'weights_changed':False,'promotion_allowed':False}
    with Cortex(graph_path(root)).connection() as c:
        c.executescript(SCHEMA)
        with c:
            motor=node(c,'motriz-micro-r37','motor',{'name':'MOTRIZ microstructure R4','source':'native pinned'})
            ref=node(c,'native-reference:'+receipt['reference_sha'],'voice_reference',{'sha256':receipt['reference_sha'],'identity_certified':False})
            result=node(c,'native-output:'+receipt['candidate_sha'],'speech_result',{'sha256':receipt['candidate_sha'],'approved':False,'scope':'native speech'})
            ev=node(c,'native-micro:'+receipt['receipt_sha256']+':'+quality_id,'microstructure_measurement',summary)
            edge(c,motor,ev,'motor_evidence');edge(c,ref,ev,'compared');edge(c,result,ev,'measured')
    return summary
def record(root,quality,contract):
    m=load()
    if quality['reference_sha']!=contract['reference_sha'] or quality['candidate_sha']!=contract['candidate_sha'] or quality['promotion_allowed'] is not False:raise ValueError('quality link')
    opts={k:contract[k] for k in ('reference','candidate','reference_root','candidate_root','reference_sha','candidate_sha','authorized','speech_only')}
    q=json.loads(Path(contract['asr_receipt']).read_text('utf8'))
    if sha(contract['asr_receipt'])!=contract['asr_sha']:raise ValueError('ASR changed')
    # A mismatch or nonzero WER blocks correction. A zero WER alone is not human confirmation.
    opts['same_text_verified']=False
    opts['feedback']='pending'
    from audio_knowledge_r35 import vocal_feedback
    feedback=vocal_feedback(root)
    if any(x.get('candidate_sha')==contract['candidate_sha'] and x.get('reference_sha')==contract['reference_sha'] and x.get('expressivity_status')=='human_rejected' for x in feedback):
        opts['feedback']='candidate_rejected'
    z=m.compare(**opts)
    check=dict(z);rid=check.pop('receipt_sha256')
    if m.digest(check)!=rid or z['promotion_allowed'] is not False or z['weights_changed'] is not False:raise ValueError('micro receipt')
    cor=z['outputs']['correction']
    if cor['automatic_pitch'] is not False or cor['automatic_tempo'] is not False or cor['pitch_semitones']!=0:raise ValueError('unsafe correction')
    qid=quality['receipt_sha256']
    payload=canonical(z)
    with closing(connect(root)) as c,c:
        c.execute('CREATE TABLE IF NOT EXISTS motriz_micro_receipts(id TEXT PRIMARY KEY,quality_id TEXT NOT NULL,receipt TEXT NOT NULL,UNIQUE(quality_id,id))')
        c.execute('INSERT OR IGNORE INTO motriz_micro_receipts VALUES(?,?,?)',(rid,qid,payload))
        if c.execute('SELECT quality_id,receipt FROM motriz_micro_receipts WHERE id=?',(rid,)).fetchone()!=(qid,payload):raise ValueError('micro receipt collision')
    summary=graph_record(root,qid,z)
    # Channel residual is independent of the signed MOTRIZ receipt; record explicitly.
    try:record_channel(root,qid,contract)
    except (OSError,ValueError,RuntimeError,ImportError,sqlite3.Error) as ex:
        with closing(connect(root)) as c,c:
            c.execute('CREATE TABLE IF NOT EXISTS channel_analysis_errors(quality_id TEXT PRIMARY KEY,reason TEXT NOT NULL)')
            c.execute('INSERT OR REPLACE INTO channel_analysis_errors VALUES(?,?)',(qid,type(ex).__name__))
    return summary
def record_channel(root,qid,contract):
    from channel_residual_r38 import compare
    v=compare(contract['reference'],contract['reference_sha'],contract['candidate'],contract['candidate_sha'],authorized=contract['authorized'],speech_only=contract['speech_only'])
    rid=digest(v);payload=canonical(v)
    with closing(connect(root)) as c,c:
        c.execute('CREATE TABLE IF NOT EXISTS channel_analysis_receipts(id TEXT PRIMARY KEY,quality_id TEXT NOT NULL,receipt TEXT NOT NULL)')
        c.execute('INSERT OR IGNORE INTO channel_analysis_receipts VALUES(?,?,?)',(rid,qid,payload))
        assert c.execute('SELECT quality_id,receipt FROM channel_analysis_receipts WHERE id=?',(rid,)).fetchone()==(qid,payload)
    summary={'receipt_sha256':rid,'quality_receipt_sha256':qid,'paired_active_frames':v['paired_active_frames'],'alignment_cost':v['alignment_cost'],'bands':v['bands'],'channel_identified':False,'weights_changed':False,'promotion_allowed':False,'automatic_eq':False}
    with Cortex(graph_path(root)).connection() as c:
        c.executescript(SCHEMA)
        with c:
            motor=node(c,'orfeu-channel-r38','motor',{'name':'ORFEU channel residual R38','source':'native code'})
            ref=node(c,'native-reference:'+v['reference_sha'],'voice_reference',{'sha256':v['reference_sha'],'identity_certified':False})
            cand=node(c,'native-output:'+v['candidate_sha'],'speech_result',{'sha256':v['candidate_sha'],'approved':False,'scope':'native speech'})
            ev=node(c,'native-channel:'+rid+':'+qid,'channel_measurement',summary)
            edge(c,motor,ev,'motor_evidence');edge(c,ref,ev,'compared');edge(c,cand,ev,'measured')
    return summary
def feedback_for_round(c,quality_id,candidate_sha):
    # Only a graph receipt linked to the actual measured candidate is eligible.
    result={}
    for kind,key in [('microstructure_measurement','microstructure'),('channel_measurement','channel')]:
        rows=c.execute("SELECT n.data FROM clone_learning_nodes n JOIN clone_learning_edges e ON e.dst=n.id WHERE n.kind=? AND e.src=? AND e.kind='measured'",(kind,'native-output:'+candidate_sha)).fetchall()
        data=[json.loads(r[0]) for r in rows]
        matches=[v for v in data if v.get('quality_receipt_sha256')==quality_id and v.get('promotion_allowed') is False]
        result[key]=matches[0] if len(matches)==1 else {'state':'unavailable','promotion_allowed':False}
    return result

def failure(root,quality_id,ex):
    with closing(connect(root)) as c,c:
        c.execute('CREATE TABLE IF NOT EXISTS motriz_micro_failures(quality_id TEXT PRIMARY KEY,reason TEXT NOT NULL)')
        c.execute('INSERT OR REPLACE INTO motriz_micro_failures VALUES(?,?)',(quality_id,type(ex).__name__))
def state(root):
    with closing(connect(root)) as c:
        tabs={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        n=c.execute('SELECT count(*) FROM motriz_micro_receipts').fetchone()[0] if 'motriz_micro_receipts' in tabs else 0
        f=c.execute('SELECT count(*) FROM motriz_micro_failures').fetchone()[0] if 'motriz_micro_failures' in tabs else 0
    return {'receipts':n,'failed_attempts':f,'weights_trained':False,'scope':'internal authorized speech'}
