"""Evidence graph augmentation in existing audio_knowledge_r35.sqlite3.
No changes to previous concepts/relations or trained weights. All nodes are
deterministic references to valid immutable local receipts, not identities."""
from pathlib import Path
import sqlite3,json,hashlib
from contextlib import closing
from mining_observations_r47 import parse,digest,receipt_hash

SCHEMA="""
CREATE TABLE IF NOT EXISTS dsp_nodes(id TEXT PRIMARY KEY,kind TEXT NOT NULL,metadata TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS dsp_edges(src TEXT NOT NULL REFERENCES dsp_nodes(id),dst TEXT NOT NULL REFERENCES dsp_nodes(id),kind TEXT NOT NULL,PRIMARY KEY(src,dst,kind));
CREATE TABLE IF NOT EXISTS dsp_pulses(id TEXT PRIMARY KEY,receipt_node TEXT NOT NULL REFERENCES dsp_nodes(id),state TEXT NOT NULL,scope TEXT NOT NULL);
"""
OPS={'source_spectrum','source_features','six_estimate_audit','micro_alias_dag','subgrave','modulation','stereo_profile','cepstrum_delay','partial_summary','wavelet_cwt'}

def nodeid(kind,value):return kind+':'+digest(value)
def add_node(c,kind,value):
    key=nodeid(kind,value);encoded=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)
    c.execute('INSERT OR IGNORE INTO dsp_nodes VALUES(?,?,?)',(key,kind,encoded))
    if tuple(c.execute('SELECT kind,metadata FROM dsp_nodes WHERE id=?',(key,)).fetchone())!=(kind,encoded):
        raise ValueError('DSP graph node conflict')
    return key
def edge(c,a,b,k):c.execute('INSERT OR IGNORE INTO dsp_edges VALUES(?,?,?)',(a,b,k))

def graph_status(root):
    import audio_knowledge_r35 as base
    path=base.dbpath(root)
    out={'nodes':0,'edges':0,'pulses':0,'measured':0,'abstentions':0,'weights_trained':False,'automatic_ranking':False,'human_feedback_events':0,'review_events':0,'scope':'technical observations and explicit human feedback; no neural update'}
    if not path.is_file():return out
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'dsp_nodes','dsp_edges','dsp_pulses'}<=tables:return out
        out.update(nodes=c.execute('SELECT count(*) FROM dsp_nodes').fetchone()[0],
                   edges=c.execute('SELECT count(*) FROM dsp_edges').fetchone()[0],
                   pulses=c.execute('SELECT count(*) FROM dsp_pulses').fetchone()[0],
                   measured=c.execute("SELECT count(*) FROM dsp_pulses WHERE state='measured'").fetchone()[0],
                   abstentions=c.execute("SELECT count(*) FROM dsp_pulses WHERE state='abstention'").fetchone()[0],
                   human_feedback_events=c.execute("SELECT count(*) FROM dsp_pulses WHERE state IN ('feedback_positive','feedback_negative')").fetchone()[0],
                   review_events=c.execute("SELECT count(*) FROM dsp_pulses WHERE id LIKE 'track_review:%'").fetchone()[0])
    return out

def read_observations(work,key):
    work=Path(work)
    if work.is_symlink():raise ValueError('graph work symlink')
    core=parse(work/'pipeline-receipt.json')
    if core['source_sha256']!=key or core['no_training'] is not True or core['no_generation'] is not True:raise ValueError('graph core provenance')
    out=[]
    for name in ('observacoes-r47','observacoes-r48'):
        folder=work/name
        if not folder.exists():continue
        if folder.is_symlink():raise ValueError('graph observation directory linked')
        for p in sorted(folder.glob('????-*.json')):
            doc=parse(p);ct=doc['contract'];i=ct['segment_index'];op=ct['operation']
            if not 0<=i<len(core['segments']) or op not in OPS or doc['status'] not in ('measured','abstention'):raise ValueError('graph observation scope')
            row=core['segments'][i]
            if (ct['parent_sha256']!=key or ct['pipeline_receipt_sha256']!=core['receipt_sha256']
                    or ct['decoded_sha256']!=core['decoded_sha256'] or ct['chunk_sha256']!=row['sha256']
                    or ct['start_sample']!=row['start'] or ct['frames']!=row['frames']
                    or ct['vad_receipt_sha256']!=row['vad_receipt_sha256'] or ct['demucs_receipt_sha256']!=row['separation_receipt_sha256']
                    or doc['training_performed'] is not False or doc['promotion_allowed'] is not False):
                raise ValueError('graph receipt lineage mismatch')
            out.append(doc)
    return out

def record_graph(root,work,key):
    import audio_knowledge_r35 as base
    documents=read_observations(work,key)
    if not documents:return graph_status(root)
    path=base.dbpath(root)
    if not path.is_file():base.init(root)
    if path.is_symlink():raise ValueError('knowledge DB linked')
    with closing(sqlite3.connect(path,timeout=15)) as c,c:
        c.execute('PRAGMA foreign_keys=ON');c.executescript(SCHEMA)
        for d in documents:
            ct=d['contract'];h=d['receipt_sha256']
            src=add_node(c,'local_source',{'sha256':key})
            seg=add_node(c,'verified_decoded_segment',{'parent_sha256':key,'decoded_sha256':ct['decoded_sha256'],'chunk_sha256':ct['chunk_sha256'],
                                                    'index':ct['segment_index'],'start_sample':ct['start_sample'],'frames':ct['frames']})
            method=add_node(c,'method',{'operation':ct['operation'],'implementation_pins':ct['implementation_pins']})
            rec=add_node(c,'observation_receipt',{'receipt_sha256':h,'state':d['status'],'promotion_allowed':False})
            edge(c,src,seg,'contains_verified_segment');edge(c,seg,rec,'observation');edge(c,rec,method,'observed_by_method')
            pulse='technical-observation:'+h
            vals=(pulse,rec,d['status'],'verified observation only; no weights updated')
            c.execute('INSERT OR IGNORE INTO dsp_pulses VALUES(?,?,?,?)',vals)
            if c.execute('SELECT * FROM dsp_pulses WHERE id=?',(pulse,)).fetchone()!=vals:raise ValueError('DSP pulse conflict')
            # For actual DAG receipts, preserve verified dependency links between
            # source/analysis steps, never a claimed weight or invented activity.
            if ct['operation']=='micro_alias_dag' and d['status']=='measured':
                from analytics_r48 import digest as r48_digest
                final=d['measurement']['dag_receipt']
                if final['receipt_sha256']!=r48_digest({k:v for k,v in final.items() if k!='receipt_sha256'}):
                    raise ValueError('DAG digest mismatch')
                nd=final['node_receipts'];graph_nodes={}
                for k,r in nd.items():
                    if r['receipt_sha256']!=r48_digest({n:v for n,v in r.items() if n!='receipt_sha256'}):
                        raise ValueError('DAG node digest mismatch')
                    nn=add_node(c,'dag_step',{'receipt_sha256':r['receipt_sha256'],'operation':r['operation'],'output_sha256':r['output_sha256']})
                    graph_nodes[r['receipt_sha256']]=nn;edge(c,rec,nn,'contains_executed_dag_step')
                for r in nd.values():
                    for parent in r['dependency_receipt_sha256']:
                        if parent not in graph_nodes:raise ValueError('DAG dependency evidence missing')
                        edge(c,graph_nodes[parent],graph_nodes[r['receipt_sha256']],'dependency_observed')
    return graph_status(root)

