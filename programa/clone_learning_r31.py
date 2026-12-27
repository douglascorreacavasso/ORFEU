"""Native speech-learning graph: evidence, reference provenance and feedback, not model-weight training."""
import hashlib,json,math,sqlite3
from pathlib import Path
from cortex_acustico import Cortex

SCHEMA="""
CREATE TABLE IF NOT EXISTS clone_learning_nodes(id TEXT PRIMARY KEY,kind TEXT NOT NULL,data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS clone_learning_edges(src TEXT NOT NULL REFERENCES clone_learning_nodes(id),dst TEXT NOT NULL REFERENCES clone_learning_nodes(id),kind TEXT NOT NULL,PRIMARY KEY(src,dst,kind));
CREATE TABLE IF NOT EXISTS clone_learning_receipts(receipt_sha TEXT PRIMARY KEY,case_key TEXT NOT NULL,engine TEXT NOT NULL,receipt_scope TEXT NOT NULL,source_sha TEXT NOT NULL,decision TEXT NOT NULL,metrics TEXT NOT NULL,feedback TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS clone_native_operations(id TEXT PRIMARY KEY,kind TEXT NOT NULL,engine TEXT NOT NULL,candidate_sha TEXT NOT NULL,reference_count INTEGER NOT NULL,decision TEXT NOT NULL);
"""
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def file_sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def node(c,id,kind,data):
    val=canonical(data);c.execute('INSERT OR IGNORE INTO clone_learning_nodes VALUES(?,?,?)',(id,kind,val))
    if c.execute('SELECT kind,data FROM clone_learning_nodes WHERE id=?',(id,)).fetchone()!=(kind,val):raise ValueError('graph collision')
    return id
def edge(c,a,b,kind):c.execute('INSERT OR IGNORE INTO clone_learning_edges VALUES(?,?,?)',(a,b,kind))
def record_operation(root,kind,engine,candidate,refs,expected_sha=None):
    """Only called by native workers after actual output. No transcript, no path, no identity assertion."""
    if kind not in ('clonagem','conversao') or engine not in ('XTTS','OpenVoice','ORFEU-clone'):raise ValueError('operation')
    ch=file_sha(candidate)
    if expected_sha is not None and ch!=expected_sha:raise ValueError('output hash')
    rh=sorted(set(file_sha(p) for p in refs))
    if not rh:raise ValueError('references missing')
    op=digest([kind,engine,ch,rh])
    with Cortex(Path(root)/'cerebro_acustico.ngb').connection() as c:
        c.executescript(SCHEMA)
        with c:
            en=node(c,'native-engine:'+engine,'motor',{'name':engine,'source':'native speech'})
            a=node(c,'native-output:'+ch,'speech_result',{'sha256':ch,'approved':False,'scope':'native speech'})
            o=node(c,'native-operation:'+op,'native_operation',{'kind':kind,'engine':engine,'decision':'awaiting_comparison','weights_changed':False})
            edge(c,en,o,'executed');edge(c,o,a,'produced')
            for h in rh:
                ref=node(c,'native-reference:'+h,'voice_reference',{'sha256':h,'identity_certified':False})
                edge(c,ref,o,'conditioned')
            c.execute('INSERT OR IGNORE INTO clone_native_operations VALUES(?,?,?,?,?,?)',(op,kind,engine,ch,len(rh),'awaiting_comparison'))
    return op
def status(graph_root):
    db=Path(graph_root)/'cerebro_acustico.ngb'
    if not db.is_file():return {'state':'no_graph','nodes':0,'edges':0,'receipts':0,'feedback':0,'operations':0,'rows':[],'kinds':{},'relations':[],'weights_trained':False}
    c=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True,timeout=5)
    try:
        tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'clone_learning_nodes','clone_learning_edges','clone_learning_receipts'}<=tables:return {'state':'no_clone_evidence','nodes':0,'edges':0,'receipts':0,'feedback':0,'operations':0,'rows':[],'kinds':{},'relations':[],'weights_trained':False}
        n=c.execute('SELECT count(*) FROM clone_learning_nodes').fetchone()[0];e=c.execute('SELECT count(*) FROM clone_learning_edges').fetchone()[0]
        kinds=dict(c.execute('SELECT kind,count(*) FROM clone_learning_nodes GROUP BY kind'))
        relations=[{'from':a,'to':b,'count':count} for a,b,count in c.execute('SELECT a.kind,b.kind,count(*) FROM clone_learning_edges x JOIN clone_learning_nodes a ON x.src=a.id JOIN clone_learning_nodes b ON x.dst=b.id GROUP BY a.kind,b.kind')]
        rows=[]
        rejected={x[0] for x in c.execute("SELECT configuration_receipt FROM clone_human_feedback WHERE decision='rejected_by_user'")} if 'clone_human_feedback' in tables else set()
        segment_vetos={x[0] for x in c.execute("SELECT comparison_receipt FROM clone_segment_veto WHERE decision='rejected'")} if 'clone_segment_veto' in tables else set()
        human=[{'engine':e,'decision':d,'scope':sc,'reason':reason} for e,d,sc,reason in c.execute('SELECT engine,decision,scope,reason FROM clone_human_feedback ORDER BY rowid DESC LIMIT 100')] if 'clone_human_feedback' in tables else []
        for rid,engine,scope,decision,m,f in c.execute('SELECT receipt_sha,engine,receipt_scope,decision,metrics,feedback FROM clone_learning_receipts ORDER BY rowid LIMIT 500'):
            m=json.loads(m);f=json.loads(f)
            def num(k):
                v=m.get(k);return v if type(v) in (int,float) and math.isfinite(v) else None
            rows.append({'engine':engine,'scope':scope,'decision':decision,'wer':num('wer_transcricao_fornecida'),'timbre':num('timbre_proxy_sim'),'duration':num('duracao_candidato_s'),'f0_delta':num('f0_delta_semitons'),'errors':m.get('motivos',[]),'feedback_tested':bool(f),'configuration_rejected_by_user':rid in rejected,'configuration_rejected_by_segment_gate':rid in segment_vetos})
        # Rank only DEV candidates, never use held-out comparison for optimization.
        eligible=[r for r in rows if r['scope']=='dev_round' and r['decision']=='candidato_escuta' and r['wer'] is not None and r['timbre'] is not None and not r['configuration_rejected_by_user'] and not r['configuration_rejected_by_segment_gate']]
        best=min(eligible,key=lambda r:(r['wer'],-r['timbre'])) if eligible else None
        ops=c.execute('SELECT count(*) FROM clone_native_operations').fetchone()[0] if 'clone_native_operations' in tables else 0
        recipes=[]
        if 'speech_mining_recipes' in tables:
            recipes=[{'state':st,'completed':num,'total':10,'reason':reason} for st,num,reason in c.execute('SELECT r.state,(SELECT count(*) FROM speech_mining_rounds x WHERE x.recipe_id=r.id),r.reason FROM speech_mining_recipes r ORDER BY r.rowid DESC LIMIT 50')]
        return {'segment_vetos':len(segment_vetos),'human_feedback':human,'recipes':recipes,'state':'available','nodes':n,'edges':e,'receipts':c.execute('SELECT count(*) FROM clone_learning_receipts').fetchone()[0],'feedback':kinds.get('recipe_feedback',0),'operations':ops,'rows':rows,'kinds':kinds,'relations':relations,'recommendation':best,'weights_trained':False,'certified':False}
    finally:c.close()
def registrar(app,graph_root):
    from flask import jsonify,request
    @app.get('/api/treino/vozes/clonagem/grafo')
    def clone_graph():
        if request.remote_addr not in ('127.0.0.1','::1'):return jsonify(error='local somente'),403
        try:return jsonify(status(graph_root))
        except (OSError,sqlite3.Error,ValueError):return jsonify(error='Grafo indisponivel; nenhum progresso presumido.'),503
