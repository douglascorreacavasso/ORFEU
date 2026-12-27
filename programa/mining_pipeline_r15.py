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
from qualidade_sonora import video_input_options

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
            return {'jobs':jobs,'csrf':self.csrf,'adapter_available':self.adapter is not None,'archived':sum(x['state']=='archived' for x in jobs.values()),'running':sum(x['state']=='running' for x in jobs.values()),'awaiting_validation':sum(x['state']=='awaiting_validation' for x in jobs.values())}
    def start(self,url,confirmed):
        if confirmed is not True:raise ValueError('Confirme edição/separação do original selecionado.')
        entry=next((x for x in listar() if x.get('url')==url and 'fonte_original' in x.get('tags',[])),None)
        if entry is None:raise ValueError('Selecione um original importado local.')
        path=self.q.source(url);guard();source_sha=sha(path)
        with self.lock:
            if source_sha in self.jobs:
                existing=self.jobs[source_sha]
                if existing['state'] in ('running','awaiting_validation','archived'):return source_sha
                raise ValueError('Tentativa bloqueada preservada; revisão técnica necessária.')
            if self.worker and self.worker.is_alive():raise ValueError('Há uma entrada em mineração; aguarde.')
            if self.adapter is None:raise ValueError('Separação local indisponível.')
            self.jobs[source_sha]={'url':url,'title':entry['nome'],'source_sha256':source_sha,'state':'running','stage':'technical','stage_label':'1/5 · análise técnica','completed_segments':0,'total_segments':None,'products':[],'created':time.time(),'authorization':'explicit-selected-local-original'}
            write(self.db,self.jobs)
            self.worker=threading.Thread(target=self.run,args=(source_sha,path),daemon=True);self.worker.start()
        return source_sha
    def run(self,key,path):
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
            tech=row['metrics'];self.state(key,technical_receipt_sha256=tech['receipt_sha256'],stage='decode',stage_label='2/5 · conversão local verificável')
            guard()
            # Owned work directory inside the registry root; never overwrite nor expose its files as library entries.
            work=self.root/'gerados'/('.r15-'+key);work.mkdir(exist_ok=False)
            decoded=work/'decoded.wav'
            cmd=[self.ff(),'-nostdin','-hide_banner','-loglevel','error','-threads','1',*video_input_options(path),'-i',str(path),'-map','0:a:0','-vn','-sn','-dn','-t','181','-ac','2','-ar','44100','-c:a','pcm_f32le','-n',str(decoded)]
            cp=subprocess.run(cmd,capture_output=True,timeout=300,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if cp.returncode or not decoded.is_file():raise ValueError('Conversão local não concluída.')
            info=sf.info(decoded)
            if info.frames<=0 or info.frames>180*44100 or info.channels!=2 or info.samplerate!=44100:raise ValueError('Duração fora do limite local de 180 s; original preservado.')
            if isinstance(tech.get('duration'),(int,float)) and abs(tech['duration']-info.duration)>.6:raise ValueError('Duração convertida divergente.')
            if sha(path)!=key:raise ValueError('Original alterado.')
            dec_sha=sha(decoded);self.state(key,decoded_sha256=dec_sha,duration_s=info.duration)
            # <=4.5 s per pinned engine call, overlaps only for larger authorized sources.
            window=198450;overlap=11025;stride=window-overlap
            starts=[0]
            while starts[-1]+window<info.frames:starts.append(starts[-1]+stride)
            chunks=[]
            with sf.SoundFile(decoded) as f:
                for i,start in enumerate(starts):
                    guard();f.seek(start);x=f.read(min(window,info.frames-start),dtype='float32',always_2d=True)
                    if not np.isfinite(x).all():raise ValueError('Amostras inválidas.')
                    chunk=work/f'chunk-{i:04d}.wav';sf.write(chunk,x,44100,subtype='FLOAT')
                    h=sha(chunk);source_id='r15-'+h[:50]
                    if source_id in self.adapter.registry.rows: self.adapter.registry.get(source_id)
                    else: self.adapter.registry.register(source_id,chunk,h,authorized=True)
                    chunks.append({'start':start,'frames':len(x),'sha256':h,'source_id':source_id,'path':str(chunk)})
            total=len(chunks);self.state(key,stage='vad',stage_label='3/5 · atividade vocal provável (VAD)',completed_segments=0,total_segments=total)
            for i,ch in enumerate(chunks):
                guard();v=self.adapter.run(ch['source_id'],'vad',True)
                ch['vad_receipt_sha256']=v['receipt_sha256'];ch['speech_likely']=v.get('speech_likely',False);ch['speech_seconds']=v.get('speech_seconds',0)
                self.state(key,completed_segments=i+1)
            self.state(key,stage='separation',stage_label='4/5 · separação estimada (Demucs CPU)',completed_segments=0,total_segments=total)
            for i,ch in enumerate(chunks):
                guard();r=self.adapter.run(ch['source_id'],'demucs',True)
                if not r.get('source_preserved') or r.get('instrument_identity_confirmed') is not False or set(r['files'])!={x+'.wav' for x in LABELS}:raise ValueError('Contrato de estimativa inválido.')
                # Adapter already verified the result hashes; locate the exact immutable result.
                job_id=digest({'source_sha256':ch['sha256'],'operation':'demucs','worker':__import__('separation_external_adapter').WORKER_PINS['separation_worker.py']})
                directory=self.adapter.jobs/job_id/'result'/('separation-'+r['id'])
                ch.update(separation_receipt_sha256=r['receipt_sha256'],result_dir=str(directory),files=r['files'],residual=r.get('sum_residual_rms'))
                self.state(key,completed_segments=i+1)
            self.state(key,stage='validation',stage_label='5/5 · verificar, montar e validar estimativas',completed_segments=0,total_segments=len(LABELS))
            products=[]
            for j,(label,title) in enumerate(LABELS.items()):
                guard();data=np.zeros((info.frames,2),dtype=np.float32);weights=np.zeros(info.frames,dtype=np.float32)
                for i,ch in enumerate(chunks):
                    f=Path(ch['result_dir'])/(label+'.wav')
                    if sha(f)!=ch['files'][f.name]:raise ValueError('SHA de estimativa divergente.')
                    samples,sr=sf.read(f,dtype='float32',always_2d=True)
                    if sr!=44100 or len(samples)!=ch['frames'] or samples.shape[1]!=2 or not np.isfinite(samples).all():raise ValueError('Formato de estimativa divergente.')
                    w=np.ones(len(samples),dtype=np.float32)
                    if i:w[:overlap]=np.linspace(0,1,overlap,dtype=np.float32)
                    if i<len(chunks)-1:w[-overlap:]=np.linspace(1,0,overlap,dtype=np.float32)
                    a=ch['start'];z=a+len(samples);data[a:z]+=samples*w[:,None];weights[a:z]+=w
                if np.min(weights)<=0:raise ValueError('Cobertura de segmentos incompleta.')
                data/=weights[:,None];rms=float(np.sqrt(np.mean(data.astype(np.float64)**2)))
                if not math.isfinite(rms):raise ValueError('Métrica inválida.')
                # Silent estimates are documented, not advertised as useful artifacts.
                if rms>1e-5:
                    tmp=work/(label+'-estimate.wav');sf.write(tmp,data,44100,subtype='FLOAT')
                    target=self.root/'gerados'/('estimativa-r15-'+key[:24]+'-'+label+'.wav')
                    if target.exists():raise ValueError('Artefato de destino já existe; sem sobrescrita.')
                    # Same-volume exclusive link: original untouched, no collision.
                    os.link(tmp,target);h=sha(target);assert h==sha(tmp)
                    out_info=sf.info(target);assert out_info.frames==info.frames and out_info.channels==2
                    products.append({'url':'/gerados/'+target.name,'label':label,'title':title+' · '+self.jobs[key]['title'],'sha256':h,'rms':rms,'duration_s':out_info.duration,'type':'voz' if label=='vocals' else 'instrumento'})
                self.state(key,completed_segments=j+1)
            if not products or sha(path)!=key:raise ValueError('Nenhuma estimativa útil ou original alterado.')
            rec={'schema':'orfeu-r15-mining/1','source_sha256':key,'decoded_sha256':dec_sha,'technical_receipt_sha256':tech['receipt_sha256'],'duration_s':info.duration,'segments':[{k:v for k,v in ch.items() if k not in ('path','result_dir','source_id')} for ch in chunks],'products':products,'source_preserved':True,'no_training':True,'no_generation':True,'identity_confirmed':False}
            rec['receipt_sha256']=digest(rec);write(work/'pipeline-receipt.json',rec)
            for x in products:add_som(x['title'],x['url'],tags=['estimativa','separacao-local','r15','proveniencia:'+key,'recibo:'+rec['receipt_sha256']],tipo=x['type'])
            self.state(key,state='awaiting_validation',stage='review',stage_label='Validação dos resultados locais',products=products,receipt_sha256=rec['receipt_sha256'],completed_segments=len(LABELS),total_segments=len(LABELS),speech_likely=any(ch['speech_likely'] for ch in chunks))
        except Exception as e:self.state(key,state='blocked',error=str(e)[:240],stage_label='Bloqueada · original preservado')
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
            elif d.get('action')=='approve' and set(d)=={'action','sha','confirmed'}:p.approve(d['sha'],d['confirmed'])
            else:raise ValueError('Comando inválido.')
            return jsonify(p.status())
        except (ValueError,OSError,KeyError,TypeError,RuntimeError) as e:return jsonify(error=str(e)),422
