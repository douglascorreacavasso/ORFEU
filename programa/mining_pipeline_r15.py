"""R15 explicit local-source mining. Technical receipts are not products.
Only analysis/estimated separation of a selected imported original; no training,
voice identity, cloning, generation, external fetch or automatic processing.
"""
import hashlib,json,os,secrets,threading,time,subprocess,math,shutil
from pathlib import Path
import numpy as np
import soundfile as sf
from flask import request,jsonify
from hybrid_desktop_r5 import guard
from separation_external_adapter import sha,canon
from biblioteca import add_som,listar
from mining_duration_r16 import (MAX_DURATION_S, JOB_TIMEOUT_S, expected_duration, reserve_space, check_disk, decode_full, write_segments, assemble_stream)

LABELS={'vocals':'Estimativa vocal','drums':'Estimativa de percussão','bass':'Estimativa de baixo','guitar':'Estimativa de guitarra','piano':'Estimativa de teclas','other':'Estimativa de outros sons'}
def digest(x):return hashlib.sha256(canon(x)).hexdigest()
def write(path,d):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,allow_nan=False),encoding='utf8');os.replace(tmp,path)
class Pipeline:
    def __init__(self,app,root,ff):
        self.app=app;self.root=Path(root).resolve();self.ff=ff;self.q=app.extensions['rms_incremental'];self.adapter=app.extensions.get('orfeu_separation_adapter');self.lock=threading.RLock();self.csrf=secrets.token_hex(32);self.worker=None
        self.db=self.root/'dados_aprendizado'/'mining_r15.json';self.jobs={}
        if self.db.is_file():
            self.jobs=json.loads(self.db.read_text(encoding='utf8'))
            for x in self.jobs.values():
                if x['state']=='running':x.update(state='blocked',error='Interrompido ao fechar; nenhum replay automático.')
            write(self.db,self.jobs)
    def state(self,key,**v):
        with self.lock:
            self.jobs[key].update(v,updated=time.time());write(self.db,self.jobs)
    def status(self):
        with self.lock:
            jobs=json.loads(json.dumps(self.jobs))
            return {'jobs':jobs,'csrf':self.csrf,'adapter_available':self.adapter is not None,'max_duration_s':MAX_DURATION_S,'archived':sum(x['state']=='archived' for x in jobs.values()),'running':sum(x['state']=='running' for x in jobs.values()),'awaiting_validation':sum(x['state']=='awaiting_validation' for x in jobs.values())}
    def start(self,url,confirmed,expected_sha=None,group_scope=None):
        if confirmed is not True:raise ValueError('Confirme edição/separação do original selecionado.')
        entry=next((x for x in listar() if x.get('url')==url and 'fonte_original' in x.get('tags',[])),None)
        if entry is None:raise ValueError('Selecione um original importado local.')
        path=self.q.source(url);guard();source_sha=sha(path)
        if group_scope is not None:
            label=(entry.get('source_metadata') or {}).get('group_label') or next((t[14:] for t in entry.get('tags',[]) if isinstance(t,str) and t.startswith('grupo_usuario:')),'')
            actual='group:'+label if label else 'ungrouped'
            if group_scope!=actual or expected_sha!=source_sha:raise ValueError('Fonte fora do grupo/SHA explicitamente selecionado.')
        with self.lock:
            if source_sha in self.jobs:
                existing=self.jobs[source_sha]
                if existing['state'] in ('running','awaiting_validation','archived'):return source_sha
                raise ValueError('Tentativa bloqueada preservada; revisão técnica necessária.')
            if self.worker and self.worker.is_alive():raise ValueError('Há uma entrada em mineração; aguarde.')
            if self.adapter is None:raise ValueError('Separação local indisponível.')
            self.jobs[source_sha]={'url':url,'title':entry['nome'],'source_sha256':source_sha,'state':'running','stage':'technical','stage_label':'1/5 · análise técnica','completed_segments':0,'total_segments':None,'products':[],'created':time.time(),'authorization':'explicit-selected-local-original'}
            if group_scope is not None:self.jobs[source_sha]['batch_group_scope']=group_scope
            write(self.db,self.jobs)
            self.worker=threading.Thread(target=self.run,args=(source_sha,path),daemon=True);self.worker.start()
        return source_sha
    def run(self,key,path):
        linked=[]
        deadline_job=time.monotonic()+JOB_TIMEOUT_S
        def check():
            guard()
            if time.monotonic()>deadline_job:
                raise TimeoutError('Tempo maximo de tarefa integral excedido; original preservado.')
            check_disk(self.root,self.adapter.jobs)
        try:
            self.q.add(self.jobs[key]['url'],self.jobs[key]['title'],key)
            deadline=time.monotonic()+900
            while True:
                q=self.q.status();row=next(x for x in q['items'] if x['sha']==key)
                if row['state']=='complete':break
                if row['state']=='quarantine':raise ValueError('Análise técnica em quarentena.')
                if q['mode'] in ('paused','pausing','resource_wait'):raise ValueError('Fila técnica pausada ou sem recursos; original preservado.')
                if q['mode']=='complete' and row['state']=='pending':self.q.start()
                if time.monotonic()>deadline:raise ValueError('Tempo da análise técnica excedido.')
                time.sleep(.2)
            tech=row['metrics']
            duration=expected_duration(tech)
            reserve=reserve_space(self.root,self.adapter.jobs,duration)
            self.state(key,technical_receipt_sha256=tech['receipt_sha256'],stage='decode',stage_label='2/5 - conversao local integral',expected_duration_s=duration,decoded_bytes_written=0,storage_budget=reserve,completed_segments=0,total_segments=None)
            check()
            # Owned work directory; fail closed rather than reusing partial results.
            work=self.root/'gerados'/('.r15-'+key);work.mkdir(exist_ok=False)
            decoded=work/'decoded.wav'
            def progress(written,total):
                self.state(key,decoded_bytes_written=written,expected_decode_bytes=total)
            info=decode_full(self.ff(),path,decoded,duration,check,progress)
            if sha(path)!=key:raise ValueError('Original alterado.')
            dec_sha=sha(decoded);self.state(key,decoded_sha256=dec_sha,duration_s=info.duration,decoded_frames=info.frames)
            def on_segment(ch,done,total):
                h=ch['sha256'];source_id='r15-'+h[:50]
                if source_id in self.adapter.registry.rows:self.adapter.registry.get(source_id)
                else:self.adapter.registry.register(source_id,Path(ch['path']),h,authorized=True)
                ch['source_id']=source_id
                self.state(key,completed_segments=done,total_segments=total)
            chunks,cov=write_segments(decoded,work,check,on_segment)
            total=len(chunks)
            self.state(key,stage='vad',stage_label='3/5 - atividade vocal provavel (VAD)',completed_segments=0,total_segments=total,coverage=cov)
            for i,ch in enumerate(chunks):
                check();v=self.adapter.run(ch['source_id'],'vad',True);check()
                ch['vad_receipt_sha256']=v['receipt_sha256'];ch['speech_likely']=v.get('speech_likely',False);ch['speech_seconds']=v.get('speech_seconds',0)
                self.state(key,completed_segments=i+1)
            self.state(key,stage='separation',stage_label='4/5 · separação estimada (Demucs CPU)',completed_segments=0,total_segments=total)
            for i,ch in enumerate(chunks):
                check();r=self.adapter.run(ch['source_id'],'demucs',True);check()
                if not r.get('source_preserved') or r.get('instrument_identity_confirmed') is not False or set(r['files'])!={x+'.wav' for x in LABELS}:raise ValueError('Contrato de estimativa inválido.')
                # Adapter already verified the result hashes; locate the exact immutable result.
                job_id=digest({'source_sha256':ch['sha256'],'operation':'demucs','worker':__import__('separation_external_adapter').WORKER_PINS['separation_worker.py']})
                directory=self.adapter.jobs/job_id/'result'/('separation-'+r['id'])
                ch.update(separation_receipt_sha256=r['receipt_sha256'],result_dir=str(directory),files=r['files'],residual=r.get('sum_residual_rms'))
                self.state(key,completed_segments=i+1)
            self.state(key,stage='validation',stage_label='5/5 · verificar, montar e validar estimativas',completed_segments=0,total_segments=len(LABELS))
            products=[];publish=[];omitted=[]
            for j,(label,title) in enumerate(LABELS.items()):
                check()
                tmp=work/(label+'-estimate.wav')
                rms,assembled_cov=assemble_stream(chunks,info.frames,label,tmp,check)
                if assembled_cov['written_frames']!=info.frames:raise ValueError('Estimativa integral incompleta.')
                if rms>1e-5:
                    target=self.root/'gerados'/('estimativa-r15-'+key[:24]+'-'+label+'.wav')
                    if target.exists():raise ValueError('Artefato de destino ja existe; sem sobrescrita.')
                    out_info=sf.info(tmp);h=sha(tmp)
                    products.append({'url':'/gerados/'+target.name,'label':label,'title':title+' - '+self.jobs[key]['title'],'sha256':h,'rms':rms,'duration_s':out_info.duration,'frames':out_info.frames,'type':'voz' if label=='vocals' else 'instrumento'})
                    publish.append((tmp,target,h))
                else:
                    omitted.append({"label":label,"rms":rms,"frames":assembled_cov["written_frames"],"reason":"below_estimate_rms_threshold","threshold":1e-5})
                self.state(key,completed_segments=j+1)
            if not products or sha(path)!=key:raise ValueError('Nenhuma estimativa util ou original alterado.')
            if any(not ch.get('vad_receipt_sha256') or not ch.get('separation_receipt_sha256') for ch in chunks):
                raise ValueError('Recibos de segmentos incompletos.')
            # Publish only after all stems were checked. On link failure, remove
            # only the newly created links that still refer to our exact file.
            for tmp,target,h in publish:
                check();os.link(tmp,target);linked.append((tmp,target,h))
                if sha(target)!=h:raise ValueError('SHA de destino divergente.')
            rec={'schema':'orfeu-r15-mining/1','source_sha256':key,'decoded_sha256':dec_sha,'technical_receipt_sha256':tech['receipt_sha256'],'duration_s':info.duration,'coverage':cov,'max_duration_s':MAX_DURATION_S,'decode_method':'full-eof-bounded','segments':[{k:v for k,v in ch.items() if k not in ('path','result_dir','source_id')} for ch in chunks],'products':products,'omitted_estimates':omitted,'source_preserved':True,'no_training':True,'no_generation':True,'identity_confirmed':False}
            rec['receipt_sha256']=digest(rec);write(work/'pipeline-receipt.json',rec)
            for x in products:add_som(x['title'],x['url'],tags=['estimativa','separacao-local','r15','proveniencia:'+key,'recibo:'+rec['receipt_sha256']],tipo=x['type'])
            self.state(key,state='awaiting_validation',stage='review',stage_label='Validação dos resultados locais',products=products,receipt_sha256=rec['receipt_sha256'],completed_segments=len(LABELS),total_segments=len(LABELS),speech_likely=any(ch['speech_likely'] for ch in chunks))
            try:
                from audio_banks_r32 import ingest as ingest_bank
                count=ingest_bank(self.root,self.jobs[key],rec)
                self.state(key,bank_state='verified_estimates',bank_tracks=count)
            except Exception as exc:
                self.state(key,bank_state='awaiting_bank_validation',bank_error=type(exc).__name__)
        except Exception as e:
            # Never remove source or pre-existing output. Preserve diagnostic work.
            if 'work' in locals() and not (work/'pipeline-receipt.json').exists():
                for tmp,target,h in linked:
                    try:
                        if target.is_file() and not target.is_symlink() and target.samefile(tmp) and sha(target)==h:
                            target.unlink()
                    except OSError:pass
            self.state(key,state='blocked',error=str(e)[:240],stage_label='Bloqueada - original preservado')
    def approve(self,key,confirmed):
        if confirmed is not True:raise ValueError('Confirme aprovação dos resultados estimados.')
        with self.lock:
            j=self.jobs.get(key)
            if not j or j['state']!='awaiting_validation':raise ValueError('Sem resultados aguardando aprovação.')
            if sha(self.q.source(j['url']))!=key:raise ValueError('Original alterado.')
            rec=json.loads((self.root/'gerados'/('.r15-'+key)/'pipeline-receipt.json').read_text(encoding='utf8'))
            if rec['receipt_sha256']!=digest({k:v for k,v in rec.items() if k!='receipt_sha256'}) or rec['receipt_sha256']!=j['receipt_sha256']:raise ValueError('Recibo divergente.')
            products=list(j['products'])
        # No pipeline lock while taking catalog lock (catalog status calls pipeline.status).
        self.app.extensions['r14_approve_products'](products)
        self.state(key,state='archived',stage='archived',stage_label='Finalizada · resultados aprovados na biblioteca',archived_at=time.time())
def register(app,root,ff):
    p=Pipeline(app,root,ff);app.extensions['r15_pipeline']=p
    @app.get('/api/r5/mining/status')
    def mining_status():return jsonify(p.status())
    @app.post('/api/r5/mining/command')
    def mining_command():
        if request.remote_addr!='127.0.0.1' or request.headers.get('Origin')!=request.host_url.rstrip('/') or request.headers.get('X-ORFEU-MINING-CSRF')!=p.csrf:return jsonify(error='origem/token'),403
        try:
            d=request.get_json()
            if d.get('action')=='start' and set(d)=={'action','url','confirmed'}:p.start(d['url'],d['confirmed'])
            elif d.get('action')=='start_scoped' and set(d)=={'action','url','confirmed','expected_sha','group_scope'}:p.start(d['url'],d['confirmed'],d['expected_sha'],d['group_scope'])
            elif d.get('action')=='approve' and set(d)=={'action','sha','confirmed'}:p.approve(d['sha'],d['confirmed'])
            else:raise ValueError('Comando inválido.')
            return jsonify(p.status())
        except (ValueError,OSError,KeyError,TypeError,RuntimeError) as e:return jsonify(error=str(e)),422
