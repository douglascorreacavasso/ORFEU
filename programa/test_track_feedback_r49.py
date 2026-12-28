"""R49 feedback/waveform/reestimate against isolated synthetic fixtures.
No private/user audio, no new model inference, no source or old estimate replaced.
"""
import os
os.environ['ORFEU_R47_ANALYTICS']='0'
os.environ['ORFEU_R48_ANALYTICS']='0'
import unittest,sqlite3,tempfile,json,time
from pathlib import Path
from unittest.mock import patch
import numpy as np,soundfile as sf
from separation_external_adapter import sha
import test_mining_resume_r46 as fixture
import mining_pipeline_r15 as pipe
import track_feedback_r49 as feedback
import audio_knowledge_r35 as knowledge

class FeedbackTests(unittest.TestCase):
    def test_waveform_offset_exact_bins(self):
        with tempfile.TemporaryDirectory() as td:
            sr=16000;t=np.arange(sr*4)/sr
            x=np.zeros((sr*4,2),np.float32)
            x[2*sr:]=(.2*np.sin(2*np.pi*337*t[2*sr:]))[:,None]
            p=Path(td)/'offset-diagnostic.wav';sf.write(p,x,sr,subtype='FLOAT');h=sha(p)
            w=feedback.waveform_measure(None,'a'*64,{'frames':len(x),'duration_s':4,'sha256':h},p,available=lambda:True)
            self.assertEqual(w['frames'],len(x));self.assertEqual(w['duration_s'],4)
            self.assertEqual(w['audibility']['first_relevant_s'],2)
            self.assertEqual(w['audibility']['seconds_above_threshold'],2)
            self.assertEqual(len(w['bins']),480)
            self.assertTrue(all(q['min']==q['max']==0 for q in w['bins'] if q['end_frame']<=2*sr))
            self.assertTrue(any(q['max']>.1 and q['min']<-.1 for q in w['bins'] if q['start_frame']>=2*sr))
            self.assertEqual(w['bins'][0]['start_frame'],0);self.assertEqual(w['bins'][-1]['end_frame'],len(x))
            self.assertTrue(all(a['end_frame']==b['start_frame'] for a,b in zip(w['bins'],w['bins'][1:])))
            self.assertEqual(sha(p),h)
    def test_feedback_history_reverification_and_refine_real(self):
        f=fixture.ResumeTests('test_non_resource_block_abstains');f.setUp()
        pp=[patch.object(pipe,'listar',return_value=[f.entry]),patch.object(pipe,'add_som',side_effect=lambda *args,**kw:f.catalog.append(args)),
            patch.object(pipe,'guard',return_value=None),patch('psutil.cpu_percent',return_value=5.0),
            patch('psutil.virtual_memory',return_value=type('RAM',(),{'available':12*2**30})()),
            patch('audio_banks_r32.ingest',return_value=6)]
        for p in pp:p.start()
        try:
            client=f.app.test_client();base='http://127.0.0.1'
            m=client.post('/api/r5/mining/command',base_url=base,headers={'Origin':base,'X-ORFEU-MINING-CSRF':f.pipeline.csrf},
                json={'action':'resume_scoped','sha':f.key,'confirmed':True,'group_scope':'ungrouped'})
            self.assertEqual(m.status_code,200)
            f.pipeline.worker.join(90);self.assertFalse(f.pipeline.worker.is_alive())
            j=f.pipeline.status()['jobs'][f.key];self.assertEqual(j['state'],'awaiting_validation');self.assertEqual(len(j['products']),6)
            products={q['label']:q for q in j['products']}
            for q in products.values():self.assertEqual(q['frames'],f.previous['decoded_frames'])
            # All fixture estimates are byte-identical. Label must disambiguate.
            self.assertLess(len(set(q['sha256'] for q in products.values())),6)
            old_paths={p:sha(p) for p in f.media.glob('estimativa-r15-*')};source_sha=sha(f.source)
            core_sha=sha(f.work/'pipeline-receipt.json')
            # A diagnostic sentinel weight file and pre-existing tables are
            # preserved across every feedback/review/refine action.
            weights=f.root/'dados_aprendizado'/'diagnostic_weight_fixture.bin'
            weights.write_bytes(b'fixture-no-model-no-training'+bytes(range(32)))
            weight_sha=sha(weights)
            def old_tables():
                with sqlite3.connect(knowledge.dbpath(f.root)) as c:
                    return {n:c.execute('SELECT * FROM '+n+' ORDER BY rowid').fetchall() for n in ('concepts','relations','evidence','vocal_feedback')}
            old_knowledge=old_tables()
            service=f.app.extensions['r49_track_feedback']
            url='/api/r49/track-feedback/status?source_sha='+f.key
            h={'Origin':base,'X-ORFEU-FEEDBACK-CSRF':service.csrf}
            def state():
                response=client.get(url,base_url=base);self.assertEqual(response.status_code,200)
                return {x['label']:x for x in response.get_json()['items']}
            def action(label,command,**fields):
                p=products[label]
                return client.post('/api/r49/track-feedback/command',base_url=base,headers=h,
                    json={'action':command,'source_sha256':f.key,'product_sha256':p['sha256'],'product_label':label,'confirmed':True,**fields})
            st=state();self.assertTrue(all(x['waveform'] and x['waveform']['duration_s']==10 for x in st.values()),{k:v['waveform_state'] for k,v in st.items()})
            self.assertTrue(all(x['waveform']['sha256']==products[k]['sha256'] for k,x in st.items()))
            self.assertEqual(st['drums']['history_count'],0)
            self.assertEqual(action('vocals','feedback',decision='positive',reason='accepted_technical',note='fixture good').status_code,200)
            self.assertEqual(action('drums','feedback',decision='negative',reason='silence_noise',note='fixture quiet').status_code,200)
            st=state();self.assertEqual(st['vocals']['latest']['decision'],'positive');self.assertEqual(st['vocals']['history_count'],1)
            self.assertEqual(st['drums']['latest']['reason'],'silence_noise');self.assertEqual(st['drums']['review_state'],'review_requested')
            id1=st['drums']['latest']['receipt_sha256']
            self.assertEqual(action('drums','feedback',decision='negative',reason='silence_noise',note='fixture quiet').status_code,200)
            self.assertEqual(state()['drums']['history_count'],1);self.assertEqual(state()['drums']['latest']['receipt_sha256'],id1)
            self.assertEqual(action('drums','feedback',decision='negative',reason='leakage',note='fixture second reason').status_code,200)
            self.assertEqual(state()['drums']['history_count'],2)
            self.assertEqual(state()['vocals']['history_count'],1)
            bad={'action':'feedback','source_sha256':f.key,'product_sha256':'0'*64,'product_label':'drums','confirmed':True,'decision':'positive','reason':'accepted_technical','note':''}
            self.assertEqual(client.post('/api/r49/track-feedback/command',base_url=base,headers=h,json=bad).status_code,422)
            self.assertEqual(client.post('/api/r49/track-feedback/command',base_url=base,json=bad).status_code,403)
            # Persistent state survives a new Service object.
            new=feedback.Service(f.pipeline,f.root).status(f.key)
            self.assertEqual(next(x for x in new['items'] if x['label']=='drums')['history_count'],2)
            self.assertEqual(action('drums','reverify').status_code,200)
            f.pipeline.worker.join(90);self.assertFalse(f.pipeline.worker.is_alive())
            r=state()['drums']['reverify'];self.assertEqual(r['state'],'reverified',r)
            data=r['details'];self.assertEqual(data['frames'],products['drums']['frames'])
            self.assertTrue(data['mixture_residual_state']=='measured' and data['rms_difference_abs']<1e-6)
            self.assertEqual(data['waveform']['duration_s'],10)
            self.assertIsNone(data['audibility']['first_relevant_s']) # fixture uniformly quiet
            # Refine unsupported semantic label creates visible persistent request, no fake output.
            self.assertEqual(action('vocals','request_refine').status_code,200)
            self.assertEqual(state()['vocals']['refine']['state'],'awaiting_compatible_estimator')
            self.assertEqual(action('drums','request_refine').status_code,200)
            f.pipeline.worker.join(180);self.assertFalse(f.pipeline.worker.is_alive())
            r=state()['drums']['refine'];self.assertEqual(r['state'],'new_estimate_available',r)
            cand=f.media/r['details']['candidate_url'].split('/')[-1]
            self.assertEqual(sha(cand),r['details']['candidate_sha256'])
            self.assertEqual(sf.info(cand).frames,products['drums']['frames'])
            self.assertNotEqual(sha(cand),products['drums']['sha256'])
            old_request=r['request_id']
            self.assertEqual(action('drums','request_refine').status_code,200)
            self.assertEqual(state()['drums']['refine']['request_id'],old_request)
            self.assertEqual({p:sha(p) for p in old_paths},old_paths)
            self.assertEqual(sha(f.source),source_sha);self.assertEqual(sha(f.work/'pipeline-receipt.json'),core_sha)
            self.assertEqual(f.pipeline.jobs[f.key]['state'],'awaiting_validation')
            self.assertEqual(len(f.catalog),6)
            # Graph contains only real event receipts, positive does not approve.
            status=knowledge.status(f.root)['dsp_observations']
            self.assertGreater(status['pulses'],0);self.assertFalse(status['weights_trained'])
            self.assertEqual(sha(weights),weight_sha)
            self.assertEqual(old_tables(),old_knowledge)
            print('WEIGHT_SENTINEL_SHA_PRESERVED',weight_sha,'EXISTING_KNOWLEDGE_TABLES_PRESERVED',flush=True)
        finally:
            for p in reversed(pp):p.stop()
            f.tearDown()
if __name__=='__main__':unittest.main(verbosity=2)

