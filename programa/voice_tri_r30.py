"""R30 read-only evidence bridge for speech-only, independently compared engines.
No audio loading, model execution, training, downloads, publishing, or network calls.
"""
import hashlib,json,math,re,os
from pathlib import Path
from flask import jsonify,request

def configured_root():
    raw=os.environ.get('ORFEU_TRI_EVIDENCE_DIR')
    if raw and Path(raw).is_absolute():return Path(raw)
    try:
        from data_root import root_for
        return root_for()/'tri_voice_evidence'
    except (ImportError,ValueError,OSError):return Path.home()/'ORFEU'/'tri_voice_evidence'
ROOT=configured_root()
ENGINES=('XTTS','Qwen3-TTS','VoxCPM2')
ROUNDS=('COMPARACAO-TRI-MOTOR-R1','COMPARACAO-TRI-MOTOR-R2')
SHA_RE=re.compile(r'^[0-9a-f]{64}$')
VERSION_RE=re.compile(r'^[A-Za-z0-9._:/-]{1,120}$')
LIMIT=2*1024*1024
ERRORS={'duracao':'Duração','inteligibilidade':'Inteligibilidade','f0_distante':'F0 distante','F0':'F0','timbre':'Timbre','clipping':'Saturação','ruido':'Ruído','sem_sinal':'Sem sinal','atraso':'Atraso'}
STAGES={'verifying_pins':'Verificação de dependências e pesos','loading':'Carregamento de modelo','generating':'Inferência reportada','generated_pending_comparison':'Geração reportada; aguarda comparação','blocked':'Bloqueio reportado'}
def sha(x):return hashlib.sha256(x).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8')
def valid_sha(x):return isinstance(x,str) and bool(SHA_RE.fullmatch(x))
def require(x):
    if not x:raise ValueError('evidence invalid')
def safe_number(x,lo,hi):
    require(type(x) in (int,float) and math.isfinite(x) and lo<=x<=hi)
    return x
def opt_number(x,lo,hi):return None if x is None else safe_number(x,lo,hi)
def positive_int(x,hi=100_000):
    require(type(x) is int and 0<x<=hi)
    return x
def safe_version(x):require(isinstance(x,str) and bool(VERSION_RE.fullmatch(x)));return x
def _invalid_constant(value):raise ValueError('invalid numeric constant')
def load(root,rel):
    # Only internal, constant relative names plus validated receipt digest reach this helper.
    p=root.joinpath(*rel.split('/')); require(not p.is_symlink())
    p=p.resolve(strict=True); require(p.is_relative_to(root.resolve(strict=True)) and p.is_file())
    a=p.stat();require(0<a.st_size<=LIMIT);raw=p.read_bytes();z=p.stat()
    require(a.st_size==z.st_size==len(raw) and a.st_mtime_ns==z.st_mtime_ns)
    return json.loads(raw.decode('utf8'),parse_constant=_invalid_constant),sha(raw)
def optional(root,rel):
    try:return load(root,rel)
    except FileNotFoundError:return None,None
    except (OSError,ValueError,TypeError,KeyError):return None,'invalid'
def dl(root,engine):
    prefix='QWEN' if engine=='Qwen3-TTS' else 'VOX'
    try:
        plan,_=load(root,prefix+'-DOWNLOAD-PLAN.json');proof,ph=optional(root,prefix+'-DOWNLOAD-PROOF.json')
        repo='Qwen/Qwen3-TTS-12Hz-0.6B-Base' if prefix=='QWEN' else 'openbmb/VoxCPM2'
        require(plan['repo']==repo and re.fullmatch(r'[0-9a-f]{40}',plan['revision']))
        files=plan['files'];require(isinstance(files,list) and 0<len(files)<=1000)
        def filemap(items):
            out={}
            for f in items:
                n=f['name']
                require(isinstance(n,str) and 0<len(n)<=180 and re.fullmatch(r'[A-Za-z0-9._/-]+',n) and not n.startswith('/') and '..' not in n.split('/') and n not in out)
                out[n]=positive_int(f['size'],100_000_000_000)
            return out
        planned=filemap(files);total=sum(planned.values());require(total==plan['bytes'])
        v={'state':'awaiting_receipt','planned_files':len(files),'planned_bytes':total,'verified_files':None,'verified_bytes':None,'revision':plan['revision'][:12]}
        if proof:
            require(proof['verified'] is True and proof['repo']==repo and proof['revision']==plan['revision'] and proof['bytes']==total)
            require(filemap(proof['files'])==planned and all(valid_sha(f['sha256']) for f in proof['files']))
            v.update(state='receipt_complete',verified_files=len(files),verified_bytes=total,receipt=ph[:12])
        elif ph=='invalid':v['state']='invalid_receipt'
        if prefix=='VOX':
            vae,vh=optional(root,'VOX-VAE-PROOF.json')
            if vae:
                require(vae['repo']==repo and vae['revision']==plan['revision'] and vae['name']=='audiovae.pth' and vae['load_only_weights'] is True and valid_sha(vae['sha256']))
                v.update(vae_state='receipt_complete',vae_bytes=positive_int(vae['size'],100_000_000_000),vae_receipt=vh[:12])
            else:v['vae_state']='invalid_receipt' if vh=='invalid' else 'awaiting_receipt'
        return v
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return {'state':'unconfirmed'}
def local_case_contract(root):
    # Owner-local metadata; not in Git, not accepted from HTTP parameters.
    c,_=load(root,'LOCAL-CASE-CONTRACT.json')
    require(c['schema']=='orfeu-tri-voice-local-case/1' and valid_sha(c['conditioning_reference_sha']))
    require(all(isinstance(c[k],str) and 1<=len(c[k])<=120 for k in ('conditioning_label','target_label')))
    require(set(c['engine_dirs'])=={'Qwen3-TTS','VoxCPM2'})
    require(all(isinstance(v,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,100}',v) for v in c['engine_dirs'].values()))
    require(isinstance(c['independent_target_flag'],str) and re.fullmatch(r'[A-Za-z0-9_]{1,100}',c['independent_target_flag']))
    return c
def inference(root,engine):
    if engine=='XTTS':return {'state':'existing_engine'}
    try:c=local_case_contract(root)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return {'state':'no_execution_receipt'}
    name=c['engine_dirs'][engine]
    v,vh=optional(root,name+'/INFERENCE-RECEIPT.json')
    if v:
        try:
            require(v['model_inference_real'] is True and v[c['independent_target_flag']] is True and v['promotion'] is False and v['identity_certified'] is False and v['weights_updated'] is False)
            require(valid_sha(v['candidate_sha']) and valid_sha(v['reference_sha']) and re.fullmatch(r'[0-9a-f]{40}',v['model_revision']))
            require(v['reference_sha']==c['conditioning_reference_sha'])
            return {'state':'generated_receipt','receipt':vh[:12],'candidate_sha':v['candidate_sha'],'expected_text_sha':sha(v['target_text'].encode()),'duration_s':safe_number(v['duration_s'],.01,360),'latency_s':safe_number(v['latency_s'],0,100000),'mode':safe_version(v['mode']),'model_revision':v['model_revision'][:12]}
        except (ValueError,TypeError,KeyError,AttributeError):return {'state':'invalid_receipt'}
    if vh=='invalid':return {'state':'invalid_receipt'}
    j,jh=optional(root,name+'/status.json')
    if isinstance(j,dict) and j.get('stage') in STAGES and j.get('not_approved') is True and j.get('speech_only') is True:
        stage=j['stage'];out={'state':'blocked_reported' if stage=='blocked' else 'checkpoint_only','checkpoint':STAGES[stage],'live_worker_confirmed':False,'checkpoint_receipt':jh[:12]}
        err=j.get('error_type')
        if stage=='blocked' and isinstance(err,str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,79}',err):out['error_type']=err
        return out
    return {'state':'no_execution_receipt'}
def validate_round(root,round_name,baseline=None):
    c=local_case_contract(root)
    x,xh=load(root,round_name+'/SUMMARY.json')
    require(x['schema']=='orfeu-tri-motor-heldout-comparison/1' and x['reference_conditioning']==c['conditioning_label'] and x['target']==c['target_label'] and valid_sha(x['target_sha']) and x['weights_updated'] is False and x['approved'] is False)
    require(isinstance(x['rows'],list) and 1<=len(x['rows'])<=3)
    result={};all_rows={}
    for row in x['rows']:
        engine=row['engine'];require(engine in ENGINES and engine not in result)
        if baseline and engine in baseline['raw']:
            require(row==baseline['raw'][engine] and x['target_sha']==baseline['target_sha'])
        r=row['receipt'];rid=r['receipt_sha256'];require(valid_sha(rid))
        rr={k:v for k,v in r.items() if k!='receipt_sha256'}
        require(sha(canon(rr))==rid and r['schema']=='motriz.audio-comparison/1' and r['voice_engine']==engine and r['voice_version']==row['version'])
        require(r['reference_file_sha256']==x['target_sha'] and r['candidate_file_sha256']==row['compared_PCM16_sha'] and valid_sha(row['raw_candidate_sha']) and valid_sha(row['compared_PCM16_sha']))
        require(row['heldout_clip'] is True and row['not_promotion'] is True and r['asr_independent_verified_by_caller'] is True and r['identity_certified'] is False and r['fidelity_certified'] is False and r['promotion_allowed'] is False and r['negative_results_preserved'] is True)
        require(all(valid_sha(r[k]) for k in ('motor_code_sha256','core_sha256','executor_sha256','expected_text_sha256','asr_text_sha256','asr_receipt_sha256')))
        # Copied R1 rows must resolve to original R1 receipts; never accept a newer divergent rewrite.
        origin=ROUNDS[0] if baseline and engine in baseline['raw'] else round_name
        original,_=load(root,origin+'/receipts/'+rid+'.json');require(original==r)
        a,ah=load(root,origin+'/'+engine+'-ASR.json')
        require(ah==r['asr_receipt_sha256'] and a['reference_sha']==x['target_sha'] and a['candidate_sha']==row['raw_candidate_sha'] and sha(a['expected_text'].encode())==r['expected_text_sha256'] and sha(a['text'].encode())==r['asr_text_sha256'] and a['text']==row['asr_text'])
        m=r['metrics'];require(m['identidade_certificada'] is False and m['fidelidade_certificada'] is False and m['escuta_humana_necessaria'] is True)
        require(m['status'] in ('reprovado_ou_insuficiente','candidato_escuta','identico_pcm'))
        require(isinstance(m['motivos'],list) and len(m['motivos'])<=20 and all(isinstance(v,str) for v in m['motivos']))
        public={'version':safe_version(row['version']),'receipt':rid[:12],'round':1 if origin==ROUNDS[0] else 2,
                'state':'rejected_or_insufficient' if m['status']=='reprovado_ou_insuficiente' or m['motivos'] else 'awaiting_human_review','approved':False,
                'metrics':{'duration_ref_s':safe_number(m['duracao_ref_s'],.001,360),'duration_candidate_s':safe_number(m['duracao_candidato_s'],.001,360),'duration_ratio':safe_number(m['razao_duracao'],.00001,1000),'f0_delta_st':opt_number(m['f0_delta_semitons'],-200,200),'timbre_proxy':opt_number(m['timbre_proxy_sim'],0,1),'wer':opt_number(m['wer_transcricao_fornecida'],0,20),'alignment_corr':opt_number(m['correlacao_alinhada'],-1,1)},
                'errors':[ERRORS.get(v,'Critério adicional do comparador') for v in m['motivos']],'asr_independent':True,'identity_certified':False,'fidelity_certified':False}
        require(abs(public['metrics']['duration_candidate_s']/public['metrics']['duration_ref_s']-public['metrics']['duration_ratio'])<.002)
        inf=inference(root,engine)
        if engine!='XTTS':require(inf['state']=='generated_receipt' and row['raw_candidate_sha']==inf['candidate_sha'] and r['expected_text_sha256']==inf['expected_text_sha'])
        result[engine]=public;all_rows[engine]=row
    if baseline:require(set(baseline['raw'])<=set(all_rows))
    return {'public':result,'raw':all_rows,'target_sha':x['target_sha'],'source_sha':xh,'case_count':1}
def memory(root,baseline):
    if baseline is None:return {'state':'unconfirmed'}
    try:
        v,vh=load(root,'MEMORIA-HIBRIDA-R1/PROOF-MEMORIA.json');s=v['summary']
        require(v['schema']=='orfeu-multimodel-error-memory/1' and v['source_sha']==baseline['source_sha'] and valid_sha(v['db_sha']))
        db=root/'MEMORIA-HIBRIDA-R1'/'experiencias.sqlite3'
        require(not db.is_symlink() and db.resolve(strict=True).is_relative_to(root.resolve(strict=True)) and db.stat().st_size<=LIMIT and sha(db.read_bytes())==v['db_sha'])
        require(all(v['tests'].get(k) is True for k in ('receipt_integrity','replay_zero_dup','tamper_rejected','no_training_on_holdout','no_promotion','db_integrity')))
        require(s['weights_changed'] is False and s['promotion'] is False and s['neural_training_allowed'] is False and s['cases_distinct']==1)
        rows=s['engines'];require(len(rows)==len(baseline['public']) and len({r['engine'] for r in rows})==len(rows))
        for r in rows:
            m=baseline['public'][r['engine']]['metrics']
            require(r['approved'] is False and r['wer']==m['wer'] and r['duration_ratio']==m['duration_ratio'] and r['f0_delta_st']==m['f0_delta_st'] and r['timbre_proxy']==m['timbre_proxy'])
        return {'state':'receipts_verified','round':1,'experiences':len(rows),'cases_distinct':1,'hypotheses':positive_int(v['hypotheses']),'human_labels':safe_number(s['human_labels'],0,100000),'training_allowed':False,'weights_changed':False,'receipt':vh[:12],
                'hypothesis_examples':['Conferir transcrição e condicionamento em novo caso DEV','Investigar duração e segmentação sem reutilizar o holdout','Medir prosódia e F0 de nova referência confirmada']}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return {'state':'unconfirmed'}
def collect(root=ROOT):
    root=Path(root);base=None;latest=None;round_number=None;warnings=[]
    try:base=validate_round(root,ROUNDS[0]);latest=base;round_number=1
    except (OSError,ValueError,TypeError,KeyError,AttributeError):warnings.append('R1 sem cadeia de recibos verificável')
    if base and (root/ROUNDS[1]/'SUMMARY.json').is_file():
        try:latest=validate_round(root,ROUNDS[1],base);round_number=2
        except (OSError,ValueError,TypeError,KeyError,AttributeError):warnings.append('R2 sem cadeia de recibos verificável; exibindo R1')
    cards=[]
    for engine in ENGINES:
        d={'state':'existing_engine'} if engine=='XTTS' else dl(root,engine)
        inf=inference(root,engine);result=latest['public'].get(engine) if latest else None
        # Never publish private asset paths, phrase text, full hashes, or error bodies.
        inf={k:v for k,v in inf.items() if k not in ('candidate_sha','expected_text_sha')}
        cards.append({'engine':engine,'download':d,'inference':inf,'comparison':result,'ui_execution_enabled':False if engine!='XTTS' else None})
    return {'schema':'orfeu-tri-voice-status/1','round':round_number,'case_count':1 if latest else 0,'compared':len(latest['public']) if latest else 0,'approved':0,
            'engines':cards,'memory':memory(root,base),'warnings':warnings,'identity_certified':False,'fidelity_certified':False,'weights_updated':False,
            'execution_contract':{'schema':'orfeu-tri-voice-request/1','mode':'serial_same_task','enabled':False,'reason':'Comparação integrada ainda sem comando de fila nativo homologado; XTTS permanece independente.'}}
def register(app,evidence_root=None):
    root=ROOT if evidence_root is None else Path(evidence_root)
    @app.get('/api/r30/voice/tri/status')
    def tri_voice_status():
        if request.remote_addr!='127.0.0.1' or request.host.partition(':')[0] not in ('127.0.0.1','localhost') or (request.headers.get('Origin') and request.headers['Origin']!=request.host_url.rstrip('/')) or request.headers.get('Sec-Fetch-Site')=='cross-site':
            return jsonify(error='consulta local apenas'),403
        response=jsonify(collect(root));response.headers['Cache-Control']='no-store';response.headers['X-Content-Type-Options']='nosniff';return response

