"""R46 interruption/resume contract tests with synthetic non-musical PCM; no neural inference."""
import json,tempfile,threading,time,unittest,hashlib
from pathlib import Path
from unittest.mock import patch
import numpy as np,soundfile as sf
from flask import Flask
from hybrid_dsp_registry import SourceRegistry
from separation_external_adapter import Adapter,sha,canon,DEM,VAD,LABELS
from mining_duration_r16 import write_segments,RATE,CHANNELS
from mining_resume_r46 import recover_chunks,cached,resource_failure,request_for,digest
import mining_pipeline_r15 as pipe

class FixtureAdapter(Adapter):
    def __init__(self,registry,jobs):
        super().__init__(registry,jobs,jobs,jobs)
        self.calls=[];self.entered=threading.Event();self.release=threading.Event();self.block_next=False
    def status(self):return {'vad_local':True,'demucs_local':True}
    def fake_complete(self,sid,operation):
        key,req,d=request_for(self,sid,operation)
        d.mkdir();(d/'request.json').write_bytes(canon(req))
        contract={'schema':1,'source_sha256':req['source_sha256'],'operation':operation,'model_sha256':DEM if operation=='demucs' else VAD,'device':'cpu'}
        result_id=digest(contract);rd=d/'result'/('separation-'+result_id);rd.mkdir(parents=True)
        files={}
        if operation=='demucs':
            with sf.SoundFile(req['source_path']) as f:x=f.read(dtype='float32',always_2d=True)
            for n in sorted(LABELS):
                target=rd/n;sf.write(target,x/6,RATE,subtype='FLOAT');files[n]=sha(target)
        r={'contract':contract,'id':result_id,'source_preserved':True,'instrument_identity_confirmed':False,'files':files,'sum_residual_rms':0.0,'speech_likely':False,'speech_seconds':0.0,'synthetic_test_only':True};r['receipt_sha256']=digest(r)
        (rd/'receipt.json').write_bytes(canon(r));(d/'worker-result.json').write_bytes(canon({'job':key,'actual_device':'cpu','result':r}));(d/'status.json').write_bytes(canon({'job':key,'state':'completed','actual_worker_alive':False,'receipt_verified':True}))
        return r
    def fake_guard_failure(self,sid,operation):
        key,req,d=request_for(self,sid,operation);d.mkdir();(d/'request.json').write_bytes(canon(req));(d/'result').mkdir();(d/'worker.log').write_text('Synthetic guard fixture\nhybrid_dsp_registry.Unavailable: resource guard\n',encoding='utf8');(d/'status.json').write_bytes(canon({'state':'blocked','actual_worker_alive':False,'reason':'Unavailable','job':key}))
    def run(self,source_id,operation,confirmed):
        assert confirmed is True
        self.calls.append((source_id,operation))
        if self.block_next:
            self.entered.set()
            assert self.release.wait(15)
            self.block_next=False
        return self.fake_complete(source_id,operation)

class Tech:
    def __init__(self,root,source,src_sha):
        self.root=root;self.original=source;self.src_sha=src_sha
    def source(self,url):return self.original
    def add(self,*a):pass
    def status(self):return {'mode':'complete','items':[{'sha':self.src_sha,'state':'complete','metrics':{'duration':10.0,'receipt_sha256':'a'*64}}]}

class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='orfeu-r46-noise-',ignore_cleanup_errors=True);self.root=Path(self.tmp.name).resolve()
        self.media=self.root/'gerados';self.media.mkdir();(self.root/'dados_aprendizado').mkdir();self.jobs=self.root/'jobs';self.jobs.mkdir()
        self.source=self.media/'noise.wav';noise=np.random.default_rng(46).uniform(-.02,.02,size=(RATE*10,CHANNELS)).astype('float32')
        sf.write(self.source,noise,RATE,subtype='FLOAT');self.key=sha(self.source);self.work=self.media/('.r15-'+self.key);self.work.mkdir()
        sf.write(self.work/'decoded.wav',noise,RATE,subtype='FLOAT');self.dec_sha=sha(self.work/'decoded.wav')
        self.adapter=FixtureAdapter(SourceRegistry(self.media),self.jobs)
        def reg(ch,done,total):
            sid='r15-'+ch['sha256'][:50];self.adapter.registry.register(sid,Path(ch['path']),ch['sha256'],authorized=True);ch['source_id']=sid
        self.chunks,self.cov=write_segments(self.work/'decoded.wav',self.work,lambda:None,reg)
        self.assertEqual(len(self.chunks),3)
        for ch in self.chunks:self.adapter.fake_complete(ch['source_id'],'vad')
        for ch in self.chunks[:2]:self.adapter.fake_complete(ch['source_id'],'demucs')
        self.adapter.fake_guard_failure(self.chunks[2]['source_id'],'demucs')
        self.app=Flask('fixture');self.app.extensions['rms_incremental']=Tech(self.root,self.source,self.key);self.app.extensions['orfeu_separation_adapter']=self.adapter
        self.entry={'url':'/gerados/noise.wav','nome':'Fixture noise only','tags':['fonte_original']}
        self.previous={'url':self.entry['url'],'title':self.entry['nome'],'source_sha256':self.key,'state':'blocked','stage':'separation','stage_label':'blocked','completed_segments':2,'total_segments':3,'technical_receipt_sha256':'a'*64,'decoded_sha256':self.dec_sha,'decoded_frames':RATE*10,'coverage':self.cov,'duration_s':10.,'expected_duration_s':10.,'products':[],'error':'worker blocked; see job status','batch_group_scope':'ungrouped','authorization':'explicit-selected-local-original'}
        (self.root/'dados_aprendizado/mining_r15.json').write_bytes(canon({self.key:self.previous}))
        pipe.register(self.app,self.root,lambda:None);self.pipeline=self.app.extensions['r15_pipeline'];self.catalog=[]
    def tearDown(self):
        self.adapter.release.set()
        if self.pipeline.worker:self.pipeline.worker.join(timeout=20)
        self.adapter.pool.shutdown(wait=True);self.tmp.cleanup()
    def wait(self):
        self.pipeline.worker.join(timeout=30);self.assertFalse(self.pipeline.worker.is_alive())
        return self.pipeline.status()['jobs'][self.key]
    def test_interruption_resume_pause_then_idempotent_publish(self):
        client=self.app.test_client();base='http://127.0.0.1';header={'Origin':base,'X-ORFEU-MINING-CSRF':self.pipeline.csrf}
        payload={'action':'resume_scoped','sha':self.key,'confirmed':True,'group_scope':'ungrouped'}
        with patch.object(pipe,'listar',return_value=[self.entry]),patch.object(pipe,'add_som',side_effect=lambda *args,**kw:self.catalog.append(args)),patch.object(pipe,'guard',return_value=None),patch('psutil.cpu_percent',return_value=5.0),patch('psutil.virtual_memory',return_value=type('RAM',(),{'available':12*2**30})()),patch('audio_banks_r32.ingest',return_value=6):
            self.assertEqual(client.post('/api/r5/mining/command',base_url=base,json=payload).status_code,403)
            self.adapter.block_next=True
            r=client.post('/api/r5/mining/command',base_url=base,headers=header,json=payload);self.assertEqual(r.status_code,200,r.get_json())
            self.assertTrue(self.adapter.entered.wait(15))
            self.assertEqual(client.post('/api/r5/mining/command',base_url=base,headers=header,json=payload).status_code,422)
            self.assertEqual(client.post('/api/r5/mining/command',base_url=base,headers=header,json={'action':'pause_source','sha':self.key,'confirmed':True}).status_code,200)
            self.adapter.release.set();j=self.wait();self.assertEqual(j['state'],'paused',j);self.assertEqual(j['completed_segments'],3);self.assertEqual(len(self.catalog),0)
            self.assertEqual(self.adapter.calls,[(self.chunks[2]['source_id'],'demucs')])
            hist=list((self.jobs/'.r46-resource-attempts').glob('*/attempt-*'));self.assertEqual(len(hist),1)
            self.assertTrue((hist[0]/'worker.log').is_file());self.assertTrue((hist[0]/'retry-archive-receipt.json').is_file())
            self.assertEqual(client.post('/api/r5/mining/command',base_url=base,headers=header,json=payload).status_code,200)
            j=self.wait();self.assertEqual(j['state'],'awaiting_validation',j);self.assertEqual(j['bank_tracks'],6)
            self.assertEqual(self.adapter.calls,[(self.chunks[2]['source_id'],'demucs')]);self.assertEqual(len(self.catalog),6);self.assertEqual(sha(self.source),self.key)
            proof=json.loads((self.work/'pipeline-receipt.json').read_text(encoding='utf8'));self.assertTrue(proof['coverage']['full_coverage']);self.assertEqual(len(proof['segments']),3);self.assertTrue(proof['no_training'] and proof['no_generation']);self.assertEqual(proof['receipt_sha256'],digest({k:v for k,v in proof.items() if k!='receipt_sha256'}))
            self.assertEqual(client.post('/api/r5/mining/command',base_url=base,headers=header,json=payload).status_code,422)
            self.assertEqual(len(self.catalog),6)
    def test_chunk_tamper_fails_before_new_work(self):
        p=Path(self.chunks[1]['path'])
        with sf.SoundFile(p) as f:x=f.read(dtype='float32',always_2d=True)
        x[0,0]+=.1;sf.write(p,x,RATE,subtype='FLOAT')
        with self.assertRaises(ValueError):recover_chunks(self.work,self.previous,10.0,lambda:None,lambda *a:None)
        self.assertEqual(self.adapter.calls,[])
    def test_receipt_tamper_fails_closed(self):
        key,req,d=request_for(self.adapter,self.chunks[0]['source_id'],'demucs')
        rd=next((d/'result').iterdir());p=rd/'piano.wav'
        with p.open('ab') as f:f.write(b'tamper')
        with self.assertRaises(ValueError):cached(self.adapter,self.chunks[0]['source_id'],'demucs')
        self.assertEqual(self.adapter.calls,[])
    def test_non_resource_block_abstains(self):
        key,req,d=request_for(self.adapter,self.chunks[2]['source_id'],'demucs')
        (d/'worker.log').write_text('RuntimeError: pin drift\n')
        self.assertIsNone(resource_failure(self.adapter,self.chunks[2]['source_id'],'demucs'))
        self.assertEqual(self.adapter.calls,[])
    def activate_split(self):
        import mining_storage as storage
        import types
        self.extra=tempfile.TemporaryDirectory(prefix='orfeu-split-storage-',ignore_cleanup_errors=True)
        self.addCleanup(self.extra.cleanup)
        self.dest=Path(self.extra.name).resolve()/'artifacts'
        (self.root/'orfeu_dados.json').write_text('{"schema":1}')
        self.storage_disk=patch('mining_storage.shutil.disk_usage',return_value=types.SimpleNamespace(free=40*2**30))
        self.storage_disk.start();self.addCleanup(self.storage_disk.stop)
        storage.prepare(self.root,self.dest)
        self.adapter.registry.roots=(self.media,self.dest/'gerados')
        self.adapter.job_roots=(self.jobs,self.dest/'hybrid_separation_jobs')
        self.adapter.jobs=self.dest/'hybrid_separation_jobs'
    def test_split_legacy_interrupted_receipts_reused_and_new_segment_external(self):
        self.activate_split()
        self.test_interruption_resume_pause_then_idempotent_publish()
        self.assertEqual(len(self.adapter.calls),1)
        self.assertTrue((self.work/'pipeline-receipt.json').is_file())
        self.assertFalse((self.dest/'gerados'/self.work.name).exists())
        key,_,d=request_for(self.adapter,self.chunks[2]['source_id'],'demucs')
        self.assertEqual(d.parent,self.dest/'hybrid_separation_jobs')
        self.assertTrue((d/'worker-result.json').is_file())
        self.assertFalse((self.jobs/key).exists())
    def test_new_split_job_work_and_products_external(self):
        self.activate_split()
        import shutil
        new=self.dest/'gerados'/'new-noise.wav'
        sf.write(new,np.random.default_rng(999).uniform(-.01,.01,size=(RATE*10,CHANNELS)).astype('float32'),RATE,subtype='FLOAT')
        key=sha(new);entry={'url':'/gerados/new-noise.wav','nome':'Synthetic noise fixture','tags':['fonte_original']}
        self.pipeline.q=Tech(self.root,new,key);self.adapter.calls=[]
        def decoded(ff,path,dst,duration,check,progress):
            check();shutil.copyfile(path,dst);return sf.info(dst)
        with patch.object(pipe,'listar',return_value=[entry]),patch.object(pipe,'add_som',side_effect=lambda *args,**kw:self.catalog.append(args)),patch.object(pipe,'guard',return_value=None),patch('psutil.cpu_percent',return_value=5.0),patch('psutil.virtual_memory',return_value=type('RAM',(),{'available':12*2**30})()),patch('audio_banks_r32.ingest',return_value=6),patch.object(pipe,'decode_full',side_effect=decoded),patch.object(self.pipeline,'run_analytics',return_value=None):
            self.assertEqual(self.pipeline.start(entry['url'],True,key,'ungrouped'),key)
            self.pipeline.worker.join(timeout=30);self.assertFalse(self.pipeline.worker.is_alive())
            j=self.pipeline.status()['jobs'][key]
            self.assertEqual(j['state'],'awaiting_validation',j)
            self.assertEqual(len(self.adapter.calls),6)
            w=self.dest/'gerados'/('.r15-'+key)
            self.assertTrue((w/'pipeline-receipt.json').is_file())
            self.assertFalse((self.media/w.name).exists())
            self.assertTrue(all((self.dest/'gerados'/Path(x['url']).name).is_file() for x in j['products']))
            self.assertTrue(all(not (self.media/Path(x['url']).name).exists() for x in j['products']))
            self.assertEqual(sha(new),key)
            self.assertEqual(sha(self.source),self.key)
if __name__=='__main__':unittest.main()
