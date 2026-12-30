from mining_storage import work as storage_work, directory as storage_job_dir, generated, ensure_free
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
from mining_resume_r46 import (ResourceHold,UserPause,recover_chunks,checkpoint,cached,resource_failure,verified_segment)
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
                if x['state'] in ('running','waiting_resources'):
                    safe=x.get('stage') in ('vad','separation') and x.get('decoded_sha256') and x.get('coverage')
                    x.update(state='paused' if safe else 'blocked',error='Sessão encerrada; retomada explícita e revalidação exigidas.',stage_label='Pausa - verificar retomada' if safe else 'Bloqueada - original preservado',pause_requested=False)
            write(self.db,self.jobs)
    def state(self,key,**v):
        with self.lock:
            self.jobs[key].update(v,updated=time.time());write(self.db,self.jobs)
    def status(self):
        with self.lock:
            jobs=json.loads(json.dumps(self.jobs))
            for x in jobs.values():
                x['resume_available']=bool(x.get('stage') in ('vad','separation') and x.get('decoded_sha256') and x.get('coverage') and (x['state'] in ('paused','waiting_resources') or (x['state']=='blocked' and x.get('error')=='worker blocked; see job status')))
            live=bool(self.worker and self.worker.is_alive())
            return {'worker_live':live,'waiting_resources':sum(x['state']=='waiting_resources' for x in jobs.values()),'paused':sum(x['state']=='paused' for x in jobs.values()),'jobs':jobs,'csrf':self.csrf,'adapter_available':self.adapter is not None,'max_duration_s':MAX_DURATION_S,'archived':sum(x['state']=='archived' for x in jobs.values()),'running':sum(x['state']=='running' for x in jobs.values()),'awaiting_validation':sum(x['state']=='awaiting_validation' for x in jobs.values())}
    def start(self,url,confirmed,expected_sha=None,group_scope=None):
        if confirmed is not True:raise ValueError('Confirme edição/separação do original selecionado.')
        entry=next((x for x in listar() if x.get('url')==url and 'fonte_original' in x.get('tags',[])),None)
        if entry is None:raise ValueError('Selecione um original importado local.')
        lazy=self.app.extensions.get('lazy_import_r44')
        if lazy and lazy.worker and lazy.worker.is_alive() and threading.current_thread() is not lazy.worker:raise ValueError('Importação local possui o worker; aguarde.')
        path=self.q.source(url);guard();source_sha=sha(path)
        if group_scope is not None:
            label=(entry.get('source_metadata') or {}).get('group_label') or next((t[14:] for t in entry.get('tags',[]) if isinstance(t,str) and t.startswith('grupo_usuario:')),'')
            actual='group:'+label if label else 'ungrouped'
            if group_scope!=actual or expected_sha!=source_sha:raise ValueError('Fonte fora do grupo/SHA explicitamente selecionado.')
        with self.lock:
            if source_sha in self.jobs:
                existing=self.jobs[source_sha]
                if existing['state'] in ('running','waiting_resources','paused','awaiting_validation','archived'):return source_sha
                raise ValueError('Tentativa bloqueada preservada; revisão técnica necessária.')
            if self.worker and self.worker.is_alive():raise ValueError('Há uma entrada em mineração; aguarde.')
            if self.adapter is None:raise ValueError('Separação local indisponível.')
            self.jobs[source_sha]={'url':url,'title':entry['nome'],'source_sha256':source_sha,'state':'running','stage':'technical','stage_label':'1/5 · análise técnica','completed_segments':0,'total_segments':None,'products':[],'created':time.time(),'authorization':'explicit-selected-local-original'}
            if group_scope is not None:self.jobs[source_sha]['batch_group_scope']=group_scope
            write(self.db,self.jobs)
            self.worker=threading.Thread(target=self.run,args=(source_sha,path),daemon=True);self.worker.start()
        return source_sha
    def resume(self,key,confirmed,group_scope):
        if confirmed is not True or not isinstance(key,str) or len(key)!=64:raise ValueError('Confirme retomada da fonte exata.')
        with self.lock:
            if self.worker and self.worker.is_alive():raise ValueError('Outra entrada possui o worker.')
            lazy=self.app.extensions.get('lazy_import_r44')
            if lazy and lazy.worker and lazy.worker.is_alive() and threading.current_thread() is not lazy.worker:raise ValueError('Importação local ativa; aguarde.')
            j=self.jobs.get(key)
            if not j or not self.status()['jobs'][key]['resume_available']:raise ValueError('Sem checkpoint retomável; falha preservada.')
            if self.adapter is None:raise ValueError('Separador local indisponível.')
            if j.get('batch_group_scope',group_scope)!=group_scope:raise ValueError('Grupo divergente.')
            entry=next((x for x in listar() if x.get('url')==j['url'] and 'fonte_original' in x.get('tags',[])),None)
            if entry is None:raise ValueError('Original não está mais no catálogo.')
            label=(entry.get('source_metadata') or {}).get('group_label') or next((t[14:] for t in entry.get('tags',[]) if isinstance(t,str) and t.startswith('grupo_usuario:')),'')
            if group_scope!=('group:'+label if label else 'ungrouped'):raise ValueError('Grupo divergente.')
            path=self.q.source(j['url'])
            if sha(path)!=key:raise ValueError('Original alterado.')
            prior=json.loads(json.dumps(j))
            history=list(j.get('resume_history',[]));history.append({k:prior.get(k) for k in ('state','stage','completed_segments','total_segments','error','updated')})
            self.state(key,state='running',stage_label='Revalidando checkpoint e recibos anteriores',resume_history=history,pause_requested=False,resume_verified=False,error=None)
            self.worker=threading.Thread(target=self.run,args=(key,path,prior),daemon=True);self.worker.start()
        return key
    def pause(self,key,confirmed):
        if confirmed is not True:raise ValueError('Confirme pausa.')
        with self.lock:
            j=self.jobs.get(key)
            if not j or not self.worker or not self.worker.is_alive() or j.get('stage') not in ('vad','separation') or j['state'] not in ('running','waiting_resources'):
                raise ValueError('Pausa disponível após preparação integral da fonte.')
            self.state(key,pause_requested=True)
    def run(self,key,path,prior=None):
        linked=[]
        deadline_job=time.monotonic()+JOB_TIMEOUT_S
        folga=[0.]
        def stable_wait(force=False):
            # At a segment boundary wait for three consecutive conservative samples;
            # preserve progress, never fake processing while waiting for resources.
            import psutil
            if time.monotonic()-folga[0]<30 and self.jobs[key]['state']!='waiting_resources' and not self.jobs[key].get('pause_requested') and time.monotonic()<deadline_job and psutil.virtual_memory().available>=9*2**30:
                try:guard();return      # três medidas boas há pouco: basta conferir de novo
                except Exception:pass
            count=0;end=time.monotonic()+120;waiting=False
            while time.monotonic()<end:
                j=self.jobs[key]
                if j.get('pause_requested') and j.get('stage') in ('vad','separation'):raise UserPause('Pausa após segmento atual.')
                if time.monotonic()>deadline_job:raise TimeoutError('Tempo maximo de tarefa integral excedido.')
                ram_gib=round(psutil.virtual_memory().available/2**30,3);cpu=round(psutil.cpu_percent(.2),2)
                good=ram_gib>=9 and cpu<55;reason='margem RAM/CPU'
                if good:
                    try:guard()
                    except Exception:good=False;reason='guarda nativa reportou recurso indisponível'
                if good:
                    count+=1
                    if count>=3:
                        folga[0]=time.monotonic()
                        if waiting or j['state']=='waiting_resources':
                            label=j.get('resume_stage_label') or j['stage_label']
                            self.state(key,state='running',stage_label=label,error=None,resource_wait_reason=None,last_resource_wait_seconds=round(time.time()-j.get('resource_wait_started',time.time()),2))
                        return
                else:
                    count=0
                    if not waiting:
                        waiting=True
                        self.state(key,state='waiting_resources',resume_stage_label=j.get('resume_stage_label') or j['stage_label'],stage_label='Aguardando recursos - checkpoint preservado',resource_wait_reason=reason,resource_wait_count=j.get('resource_wait_count',0)+1,resource_wait_started=time.time(),last_resource_sample={'ram_available_gib':ram_gib,'cpu_percent':cpu,'reason':reason})
                time.sleep(1)
            raise ResourceHold('Recursos não estabilizaram; retome explicitamente.')
        def check():
            j=self.jobs[key]
            if j.get('pause_requested') and j.get('stage') in ('vad','separation'):raise UserPause('Pausa após segmento atual.')
            try:guard()
            except Exception:stable_wait()
            if time.monotonic()>deadline_job:
                raise TimeoutError('Tempo maximo de tarefa integral excedido; original preservado.')
            try:
                check_disk(work.parent,self.adapter.jobs);ensure_free(self.root,self.root,work.parent,self.adapter.jobs)
            except OSError as e:raise ResourceHold(str(e)) from e
        try:
            try:work=storage_work(self.root,key,required=prior is not None)
            except (OSError,ValueError) as e:
                if prior is not None:raise ResourceHold(str(e)) from e
                raise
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
            try:
                reserve=reserve_space(work.parent,self.adapter.jobs,duration)
                ensure_free(self.root,self.root,work.parent,self.adapter.jobs)
            except OSError as e:raise ResourceHold(str(e)) from e
            def on_segment(ch,done,total):
                h=ch['sha256'];source_id='r15-'+h[:50]
                if source_id in self.adapter.registry.rows:self.adapter.registry.get(source_id)
                else:self.adapter.registry.register(source_id,Path(ch['path']),h,authorized=True)
                ch['source_id']=source_id
                if prior is None:self.state(key,completed_segments=done,total_segments=total)
            if prior is None:
                self.state(key,technical_receipt_sha256=tech['receipt_sha256'],stage='decode',stage_label='2/5 - conversao local integral',expected_duration_s=duration,decoded_bytes_written=0,storage_budget=reserve,completed_segments=0,total_segments=None)
                check()
                work.mkdir(exist_ok=False)
                decoded=work/'decoded.wav'
                def progress(written,total):
                    self.state(key,decoded_bytes_written=written,expected_decode_bytes=total)
                info=decode_full(self.ff(),path,decoded,duration,check,progress)
                if sha(path)!=key:raise ValueError('Original alterado.')
                dec_sha=sha(decoded);self.state(key,decoded_sha256=dec_sha,duration_s=info.duration,decoded_frames=info.frames)
                chunks,cov=write_segments(decoded,work,check,on_segment)
            else:
                assert prior['stage'] in ('vad','separation')
                if prior.get('technical_receipt_sha256')!=tech['receipt_sha256']:raise ValueError('Recibo técnico alterado.')
                if work.is_symlink() or not work.is_dir() or (work/'pipeline-receipt.json').exists() or any(work.glob('*-estimate.wav')):raise ValueError('Checkpoint inválido ou validação já iniciada.')
                info,chunks,cov=recover_chunks(work,prior,duration,check,on_segment);dec_sha=prior['decoded_sha256']
                if sha(path)!=key:raise ValueError('Original alterado.')
                # Verify every prior reported operation, not merely its count.
                need_vad=len(chunks) if prior['stage']=='separation' else prior['completed_segments']
                need_dem=prior['completed_segments'] if prior['stage']=='separation' else 0
                if not 0<=need_vad<=len(chunks) or not 0<=need_dem<=len(chunks):raise ValueError('Contagem anterior inválida.')
                for op,n in (('vad',need_vad),('demucs',need_dem)):
                    for ch in chunks[:n]:
                        if not cached(self.adapter,ch['source_id'],op):raise ValueError('Recibo anterior ausente ou inválido.')
                if prior['state']=='blocked':
                    op='vad' if prior['stage']=='vad' else 'demucs';i=prior['completed_segments']
                    if i>=len(chunks) or not resource_failure(self.adapter,chunks[i]['source_id'],op):raise ValueError('Bloqueio não comprovado como guarda transitória; sem replay.')
                self.state(key,resume_verified=True,resume_reused_vad=need_vad,resume_reused_demucs=need_dem)
            total=len(chunks)
            valid,record=checkpoint(work,key,dec_sha,tech['receipt_sha256'],cov,chunks)
            # Verify all recorded receipts from the prior checkpoint before any new operation.
            for op,rows in valid.items():
                for idx,h in rows.items():
                    r=cached(self.adapter,chunks[int(idx)]['source_id'],op)
                    if not r or r['receipt_sha256']!=h:raise ValueError('Recibo do checkpoint divergente.')
            prior_dem=prior['completed_segments'] if prior and prior['stage']=='separation' else 0
            prior_vad=total if prior and prior['stage']=='separation' else (prior['completed_segments'] if prior else 0)
            if not (prior and prior['stage']=='separation'):
                self.state(key,stage='vad',stage_label='3/5 - atividade vocal provavel (VAD)',resume_stage_label=None,completed_segments=prior_vad,total_segments=total,coverage=cov)
            else:self.state(key,stage='separation',stage_label='4/5 - retomada: revalidando recibos VAD existentes',resume_stage_label=None,completed_segments=prior_dem,total_segments=total,coverage=cov)
            for i,ch in enumerate(chunks):
                check();v=verified_segment(self.adapter,ch['source_id'],'vad',stable_wait);record(i,'vad',v)
                ch['vad_receipt_sha256']=v['receipt_sha256'];ch['speech_likely']=v.get('speech_likely',False);ch['speech_seconds']=v.get('speech_seconds',0)
                if not (prior and prior['stage']=='separation') and i+1>=prior_vad:self.state(key,completed_segments=i+1)
            self.state(key,stage='separation',stage_label='4/5 · separação estimada (Demucs)',resume_stage_label=None,completed_segments=prior_dem,total_segments=total)
            for i,ch in enumerate(chunks):
                check();r=verified_segment(self.adapter,ch['source_id'],'demucs',stable_wait);record(i,'demucs',r)
                if not r.get('source_preserved') or r.get('instrument_identity_confirmed') is not False or set(r['files'])!={x+'.wav' for x in LABELS}:raise ValueError('Contrato de estimativa inválido.')
                job_id=digest({'source_sha256':ch['sha256'],'operation':'demucs','worker':__import__('separation_external_adapter').WORKER_PINS['separation_worker.py']})
                directory=storage_job_dir(self.adapter,job_id)/'result'/('separation-'+r['id'])
                ch.update(separation_receipt_sha256=r['receipt_sha256'],result_dir=str(directory),files=r['files'],residual=r.get('sum_residual_rms'))
                if i+1>=prior_dem:self.state(key,completed_segments=i+1)
            check()
            self.state(key,stage='validation',stage_label='5/5 · verificar, montar e validar estimativas',completed_segments=0,total_segments=len(LABELS))
            products=[];publish=[];omitted=[]
            for j,(label,title) in enumerate(LABELS.items()):
                check()
                tmp=work/(label+'-estimate.wav')
                rms,assembled_cov=assemble_stream(chunks,info.frames,label,tmp,check)
                if assembled_cov['written_frames']!=info.frames:raise ValueError('Estimativa integral incompleta.')
                if rms>1e-5:
                    name='estimativa-r15-'+key[:24]+'-'+label+'.wav'
                    target=work.parent/name
                    if generated(self.root,name,required=False).exists():raise ValueError('Artefato de destino ja existe; sem sobrescrita.')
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
            # R51 artwork uses only the currently completed original, never the whole library.
            # An unavailable or absent cover is independent of the mining receipt.
            cover=self.app.extensions.get('r51_covers')
            if cover:
                try:
                    import psutil
                    if psutil.virtual_memory().available>=9*2**30 and psutil.cpu_percent(.15)<55:
                        cover.extract(self.jobs[key]['url'],key,verified_digest=False,fallback=False)
                except Exception:pass # ancillary artwork cannot invalidate completed separation
            # Bounded metadata only; failure never invalidates extraction.
            grouping=self.app.extensions.get('r50_artist_grouping')
            if grouping:
                try:grouping.observe_source(self.jobs[key]['url'],key)
                except Exception:pass # ancillary metadata cannot invalidate completed separation
            fila=self.app.extensions.get('lazy_import_r44')
            if fila and fila.tem_espera():     # separar as outras primeiro; as medidas desta ficam para o fim da fila
                try:
                    fb=self.app.extensions.get('r49_track_feedback')
                    if fb:fb.prepare_waveforms(key)
                except Exception:pass
                self.state(key,analytics_state='pending_resources',r48_state='pending_resources')
            else:self.run_analytics(key,path)
        except (ResourceHold,UserPause) as e:
            j=self.jobs[key]
            safe=j.get('stage') in ('vad','separation') and j.get('coverage') and j.get('decoded_sha256')
            if not safe and 'work' in locals() and not (work/'pipeline-receipt.json').exists():
                for tmp,target,h in linked:
                    try:
                        if target.is_file() and not target.is_symlink() and target.samefile(tmp) and sha(target)==h:target.unlink()
                    except OSError:pass
            self.state(key,state=('paused' if isinstance(e,UserPause) else 'waiting_resources') if safe else 'blocked',error=str(e),pause_requested=False,stage_label=('Pausa - checkpoint preservado' if isinstance(e,UserPause) else 'Aguardando recursos - retome explicitamente') if safe else 'Bloqueada - original preservado')
        except Exception as e:
            # Never remove source or pre-existing output. Preserve diagnostic work.
            if 'work' in locals() and not (work/'pipeline-receipt.json').exists():
                for tmp,target,h in linked:
                    try:
                        if target.is_file() and not target.is_symlink() and target.samefile(tmp) and sha(target)==h:
                            target.unlink()
                    except OSError:pass
            self.state(key,state='blocked',error=str(e)[:240],stage_label='Bloqueada - original preservado')
    def folga_medidas(self,espera=90):
        """Um pico de uso de um segundo não encerra as medidas: espera passar. Quem está na fila tem a vez."""
        import psutil
        fila=self.app.extensions.get('lazy_import_r44');fim=time.monotonic()+espera
        cede=lambda:bool(fila and fila.worker and fila.worker.is_alive() and (fila.pause_requested or fila.tem_espera()))
        if cede():return False
        if time.monotonic()-getattr(self,'_folga_em',-99)<15:return True
        while True:
            if psutil.virtual_memory().available>=9*2**30 and psutil.cpu_percent(.25)<55:self._folga_em=time.monotonic();return True
            if time.monotonic()>=fim or cede():return False
            time.sleep(2)
    def falta_medir(self,fora=()):
        with self.lock:
            return next((k for k,j in self.jobs.items() if k not in fora and j['state'] in ('awaiting_validation','archived') and 'technical_review_required' not in (j.get('analytics_state'),j.get('r48_state')) and 'pending_resources' in (j.get('analytics_state'),j.get('r48_state'))),None)
    def medir(self,key):
        """Completa as medidas de uma música já separada. Só acrescenta o que falta."""
        with self.lock:
            if self.worker and self.worker.is_alive():raise ValueError('Outra entrada possui o worker.')
            path=self.q.source(self.jobs[key]['url'])
            if sha(path)!=key:raise ValueError('Original alterado.')
            self.worker=threading.Thread(target=self.run_analytics,args=(key,path),daemon=True);self.worker.start()
    def run_analytics(self,key,path):
        try:
            feedback=self.app.extensions.get('r49_track_feedback')
            if feedback:feedback.prepare_waveforms(key)
        except Exception:
            pass
        # R47 auxiliary failure must never invalidate already published R46 estimates.
        try:
            from mining_observations_r47 import scan
            work=storage_work(self.root,key)
            from threadpoolctl import threadpool_limits
            with threadpool_limits(limits=1):
                result=scan(work,key,path,self.jobs[key],self.adapter,progress=lambda **fields:self.state(key,**fields),available=self.folga_medidas)
            self.state(key,**result,analytics_error=None)
        except Exception as e:
            # No replay, no overwrite, and no synthetic completion on invalid provenance.
            self.state(key,analytics_state='technical_review_required',analytics_error=type(e).__name__+': '+str(e)[:140])
        # Independent R48 stage; existing R47 receipts and core estimates stay unchanged.
        try:
            from mining_observations_r48 import scan_r48
            from threadpoolctl import threadpool_limits
            work=storage_work(self.root,key)
            with threadpool_limits(limits=1):
                result=scan_r48(work,key,path,self.jobs[key],self.adapter,progress=lambda **fields:self.state(key,**fields),available=self.folga_medidas)
            self.state(key,**result,r48_error=None)
        except Exception as e:
            self.state(key,r48_state='technical_review_required',r48_error=type(e).__name__+': '+str(e)[:140])
        try:
            if self.jobs[key].get('analytics_state')=='technical_review_required' or self.jobs[key].get('r48_state')=='technical_review_required':
                raise ValueError('technical integrity review required before graph projection')
            # Only verified receipts are projected, no training or identity claim.
            from dsp_observation_graph import record_graph
            work=storage_work(self.root,key)
            self.state(key,dsp_graph_global_status=record_graph(self.root,work,key),dsp_graph_error=None)
        except Exception as e:
            self.state(key,dsp_graph_error=type(e).__name__+': '+str(e)[:140])
        try:
            feedback=self.app.extensions.get('r49_track_feedback')
            if feedback:feedback.drain_queued()
        except Exception:
            pass
    def resume_analytics(self,key,confirmed,group_scope):
        if confirmed is not True or not isinstance(key,str) or len(key)!=64:raise ValueError('Confirme observacao tecnica da fonte exata.')
        with self.lock:
            if self.worker and self.worker.is_alive():raise ValueError('Outra entrada possui o worker.')
            lazy=self.app.extensions.get('lazy_import_r44')
            if lazy and lazy.worker and lazy.worker.is_alive():raise ValueError('Importacao local ativa; aguarde.')
            j=self.jobs.get(key)
            if not j or j.get('state') not in ('awaiting_validation','archived') or j.get('authorization')!='explicit-selected-local-original':
                raise ValueError('Sem recibo de mineracao local finalizado.')
            eligible=('pending_resources','disabled',None,'running')
            if j.get('analytics_state')=='technical_review_required' or j.get('r48_state')=='technical_review_required':
                raise ValueError('Revisao tecnica necessaria; sem repeticao automatica.')
            pending47=os.environ.get('ORFEU_R47_ANALYTICS','1')!='0' and j.get('analytics_state') in eligible
            pending48=os.environ.get('ORFEU_R48_ANALYTICS','1')!='0' and j.get('r48_state') in eligible
            if not (pending47 or pending48):raise ValueError('Observacoes finalizadas ou desativadas.')
            if self.adapter is None:raise ValueError('Separador local indisponivel.')
            if j.get('batch_group_scope',group_scope)!=group_scope:raise ValueError('Grupo divergente.')
            entry=next((x for x in listar() if x.get('url')==j['url'] and 'fonte_original' in x.get('tags',[])),None)
            if entry is None:raise ValueError('Original nao esta mais no catalogo.')
            label=(entry.get('source_metadata') or {}).get('group_label') or next((t[14:] for t in entry.get('tags',[]) if isinstance(t,str) and t.startswith('grupo_usuario:')),'')
            if group_scope!=('group:'+label if label else 'ungrouped'):raise ValueError('Grupo divergente.')
            path=self.q.source(j['url'])
            if sha(path)!=key:raise ValueError('Original alterado.')
            self.state(key,analytics_state='running',analytics_error=None)
            self.worker=threading.Thread(target=self.run_analytics,args=(key,path),daemon=True);self.worker.start()
        return key
    def approve(self,key,confirmed):
        if confirmed is not True:raise ValueError('Confirme aprovação dos resultados estimados.')
        with self.lock:
            j=self.jobs.get(key)
            if not j or j['state']!='awaiting_validation':raise ValueError('Sem resultados aguardando aprovação.')
            if sha(self.q.source(j['url']))!=key:raise ValueError('Original alterado.')
            rec=json.loads((storage_work(self.root,key)/'pipeline-receipt.json').read_text(encoding='utf8'))
            if rec['receipt_sha256']!=digest({k:v for k,v in rec.items() if k!='receipt_sha256'}) or rec['receipt_sha256']!=j['receipt_sha256']:raise ValueError('Recibo divergente.')
            products=list(j['products'])
        # No pipeline lock while taking catalog lock (catalog status calls pipeline.status).
        self.app.extensions['r14_approve_products'](products)
        self.state(key,state='archived',stage='archived',stage_label='Finalizada · resultados aprovados na biblioteca',archived_at=time.time())
def register(app,root,ff):
    p=Pipeline(app,root,ff);app.extensions['r15_pipeline']=p
    from track_feedback_r49 import register as register_feedback
    register_feedback(app,root,p)
    @app.get('/api/r5/mining/status')
    def mining_status():return jsonify(p.status())
    @app.post('/api/r5/mining/command')
    def mining_command():
        if request.remote_addr!='127.0.0.1' or request.headers.get('Origin')!=request.host_url.rstrip('/') or request.headers.get('X-ORFEU-MINING-CSRF')!=p.csrf:return jsonify(error='origem/token'),403
        try:
            d=request.get_json()
            if d.get('action')=='start' and set(d)=={'action','url','confirmed'}:p.start(d['url'],d['confirmed'])
            elif d.get('action')=='start_scoped' and set(d)=={'action','url','confirmed','expected_sha','group_scope'}:p.start(d['url'],d['confirmed'],d['expected_sha'],d['group_scope'])
            elif d.get('action')=='resume_scoped' and set(d)=={'action','sha','confirmed','group_scope'}:p.resume(d['sha'],d['confirmed'],d['group_scope'])
            elif d.get('action')=='resume_analytics_scoped' and set(d)=={'action','sha','confirmed','group_scope'}:p.resume_analytics(d['sha'],d['confirmed'],d['group_scope'])
            elif d.get('action')=='pause_source' and set(d)=={'action','sha','confirmed'}:p.pause(d['sha'],d['confirmed'])
            elif d.get('action')=='approve' and set(d)=={'action','sha','confirmed'}:p.approve(d['sha'],d['confirmed'])
            else:raise ValueError('Comando inválido.')
            return jsonify(p.status())
        except (ValueError,OSError,KeyError,TypeError,RuntimeError) as e:return jsonify(error=str(e)),422
