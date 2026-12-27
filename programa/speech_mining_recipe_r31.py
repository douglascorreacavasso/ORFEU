"""A persistent 10-round speech mining recipe. No approval by metric alone."""
import json,sqlite3,hashlib,math
from pathlib import Path
from cortex_acustico import Cortex
from clone_learning_r31 import canonical,digest,node,edge,SCHEMA as GRAPH_SCHEMA
ORDER=('Piper-historico','Piper-historico','XTTS','XTTS','Qwen3-TTS','Qwen3-TTS','VoxCPM2','VoxCPM2','Hybrid-four-motors','Hybrid-four-motors')
SCHEMA="""
CREATE TABLE IF NOT EXISTS speech_mining_recipes(id TEXT PRIMARY KEY,group_key TEXT NOT NULL,source_sha TEXT NOT NULL,reference_sha TEXT NOT NULL,state TEXT NOT NULL,comparison_sha TEXT,holdout_sha TEXT,expected_text_sha TEXT,reason TEXT);
CREATE TABLE IF NOT EXISTS speech_mining_rounds(recipe_id TEXT REFERENCES speech_mining_recipes(id),round INTEGER,engine TEXT,receipt_sha TEXT,decision TEXT,metrics TEXT,feedback TEXT,PRIMARY KEY(recipe_id,round));
"""
def valid_hash(x):return isinstance(x,str) and len(x)==64 and all(c in '0123456789abcdef' for c in x)
def queue_reference(root,r):
    if not all(r.get(k) is True for k in ('approved','authorized','clean_speech_user_confirmed')):raise ValueError('Fala exclusiva autorizada obrigatoria')
    if not valid_hash(r.get('source_sha256')) or not valid_hash(r.get('clip_sha256')):raise ValueError('hash')
    key=digest([r['group'],r['source_sha256'],r['clip_sha256']]);group=digest(r['group'])
    with Cortex(Path(root)/'cerebro_acustico.ngb').connection() as c:
        c.executescript(SCHEMA)
        with c:c.execute('INSERT OR IGNORE INTO speech_mining_recipes VALUES(?,?,?,?,?,?,?,?,?)',(key,group,r['source_sha256'],r['clip_sha256'],'awaiting_comparison',None,None,None,'Requer trecho DEV separado, transcricao conferida e trecho inedito reservado.'))
    return key
def configure_case(root,key,comparison_sha,holdout_sha,expected_text_sha):
    if not all(valid_hash(x) for x in (key,comparison_sha,holdout_sha,expected_text_sha)):raise ValueError('hash')
    with Cortex(Path(root)/'cerebro_acustico.ngb').connection() as c:
        c.executescript(SCHEMA)
        with c:
            row=c.execute('SELECT reference_sha,state FROM speech_mining_recipes WHERE id=?',(key,)).fetchone()
            if not row or row[1]!='awaiting_comparison' or len({row[0],comparison_sha,holdout_sha})!=3:raise ValueError('Conjuntos distintos obrigatorios')
            c.execute('UPDATE speech_mining_recipes SET comparison_sha=?,holdout_sha=?,expected_text_sha=?,state=?,reason=? WHERE id=?',(comparison_sha,holdout_sha,expected_text_sha,'ready','Adaptadores precisam estar verificados.',key))
def validated_receipt(r,engine,comparison_sha,text_sha):
    v=dict(r);rid=v.pop('receipt_sha256')
    if digest(v)!=rid or not valid_hash(rid) or v.get('schema')!='motriz.audio-comparison/1' or v.get('voice_engine')!=engine:raise ValueError('Recibo divergente')
    if v.get('reference_file_sha256')!=comparison_sha or v.get('expected_text_sha256')!=text_sha or v.get('asr_independent_verified_by_caller') is not True:raise ValueError('Comparacao divergente')
    if any(v.get(k) is not False for k in ('promotion_allowed','identity_certified','fidelity_certified')):raise ValueError('Promocao indevida')
    m=v['metrics']
    if m.get('status') not in ('candidato_escuta','reprovado_ou_insuficiente','identico_pcm') or m.get('escuta_humana_necessaria') is not True:raise ValueError('Metrica divergente')
    return rid,m
def run(root,key,adapters,progress=lambda done,total,stage:None,quality_validator=None):
    """Adapter contract: actual generation + independent comparison; each receives only DEV, never holdout.
    Adapters are trusted in-process native executors; no client-supplied receipt accepted over HTTP."""
    with Cortex(Path(root)/'cerebro_acustico.ngb').connection() as c:
        c.executescript(SCHEMA+GRAPH_SCHEMA)
        row=c.execute('SELECT reference_sha,state,comparison_sha,expected_text_sha FROM speech_mining_recipes WHERE id=?',(key,)).fetchone()
        if not row or row[1] not in ('ready','failed','running'):raise ValueError('Receita nao pronta')
        missing=set(ORDER)-set(adapters)
        if quality_validator is None:missing.add("MOTRIZ-qualidade-segmentada")
        if missing:
            with c:c.execute('UPDATE speech_mining_recipes SET state=?,reason=? WHERE id=?',('ready','Adaptadores ainda indisponiveis: '+', '.join(sorted(missing)),key))
            return {'state':'blocked_adapters','missing':sorted(missing)}
        history=[]
        with c:c.execute('UPDATE speech_mining_recipes SET state=?,reason=NULL WHERE id=?',('running',key))
        try:
            for i,engine in enumerate(ORDER,1):
                old=c.execute('SELECT engine,metrics,feedback FROM speech_mining_rounds WHERE recipe_id=? AND round=?',(key,i)).fetchone()
                if old:
                    if old[0]!=engine:raise ValueError('Ordem divergente')
                    history.append({'engine':engine,'metrics':json.loads(old[1]),'feedback':json.loads(old[2])});continue
                progress(i-1,10,engine)
                r,fb=adapters[engine]({'round':i,'reference_sha':row[0],'comparison_sha':row[2],'expected_text_sha':row[3],'previous':tuple(history)})
                rid,m=validated_receipt(r,engine,row[2],row[3]);raw_metrics=dict(m)
                q=quality_validator(r,fb)
                if q.get('reference_sha')!=r['reference_file_sha256'] or q.get('candidate_sha')!=r['candidate_file_sha256'] or q.get('promotion_allowed') is not False:raise ValueError('MOTRIZ quality receipt mismatch')
                gate=q['outputs']['gate-qualidade-voz']
                fb={**fb,'motriz_segment_quality':q['receipt_sha256'],'gate_result':gate}
                from native_micro_r37 import feedback_for_round
                auxiliary=feedback_for_round(c,q['receipt_sha256'],r['candidate_file_sha256'])
                fb={**fb,'internal_audio_feedback':auxiliary}

                if gate.get('status')!='candidato_escuta':m={**m,'status':'reprovado_ou_insuficiente','motivos':list(m.get('motivos',[]))+['motriz_segment_gate']}
                with c:
                    c.execute('INSERT INTO speech_mining_rounds VALUES(?,?,?,?,?,?,?)',(key,i,engine,rid,m['status'],canonical(m),canonical(fb)))
                    c.execute('INSERT OR IGNORE INTO clone_learning_receipts VALUES(?,?,?,?,?,?,?,?)',(rid,key,engine,'dev_round',digest(r),m['status'],canonical(raw_metrics),canonical(fb)))
                    en=node(c,'recipe-engine:'+engine,'motor',{'name':engine,'source':'native recipe'})
                    ca=node(c,'native-recipe:'+key,'case',{'name':'native speech DEV','identity_certified':False})
                    rec=node(c,'native-measurement:'+rid,'measurement',{'scope':'dev_round','decision':m['status'],'metrics':m,'weights_changed':False})
                    ar=node(c,'native-output:'+r['candidate_file_sha256'],'speech_result',{'sha256':r['candidate_file_sha256'],'approved':False,'scope':'native speech'})
                    edge(c,en,rec,'motor_evidence');edge(c,ca,rec,'evaluated');edge(c,ar,rec,'measured')
                    feedback=node(c,'native-feedback:'+digest([rid,fb]),'recipe_feedback',{'feedback':fb,'weights_changed':False})
                    edge(c,feedback,rec,'correction_tested');edge(c,feedback,en,'recipe_for_motor')
                    for error in m['motivos']:
                        er=node(c,'native-error:'+digest(error),'error_family',{'criterion':error})
                        edge(c,rec,er,'failed_criterion')
                history.append({'engine':engine,'metrics':m,'feedback':fb})
                progress(i,10,engine)
            with c:c.execute('UPDATE speech_mining_recipes SET state=?,reason=? WHERE id=?',('review_required','10 comparacoes; validar holdout e escuta, sem aprovar automaticamente.',key))
            return {'state':'review_required','rounds':len(history),'approved':False}
        except Exception as exc:
            with c:c.execute('UPDATE speech_mining_recipes SET state=?,reason=? WHERE id=?',('failed',type(exc).__name__,key))
            raise
