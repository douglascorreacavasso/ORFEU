"""Integration fixture: real R46 pipeline plus actual R47 numerical sidecar.

FixtureAdapter simulates deterministic six-track estimation, never represents real
Demucs inference; real Demucs wasn't repeated during live mining. Native receipt,
file equality, hashes, sidecar math and no-replay are genuinely exercised.
"""
import unittest,os,json
from pathlib import Path
from unittest.mock import patch
import test_mining_resume_r46 as fixture
import mining_observations_r47 as side
import mining_pipeline_r15 as pipe
from separation_external_adapter import sha

class Integrated(unittest.TestCase):
    def setUp(self):
        self.f=fixture.ResumeTests('test_non_resource_block_abstains')
        self.f.setUp()
        f=self.f
        self.client=f.app.test_client()
        self.base='http://127.0.0.1'
        self.headers={'Origin':self.base,'X-ORFEU-MINING-CSRF':f.pipeline.csrf}
        self.patches=[
            patch.object(pipe,'listar',return_value=[f.entry]),
            patch.object(pipe,'add_som',side_effect=lambda *args,**kw:f.catalog.append(args)),
            patch.object(pipe,'guard',return_value=None),
            patch('psutil.cpu_percent',return_value=5.0),
            patch('psutil.virtual_memory',return_value=type('RAM',(),{'available':12*2**30})()),
            patch('audio_banks_r32.ingest',return_value=6),
        ]
        for obj in self.patches:obj.start()
        self.payload={'action':'resume_scoped','sha':f.key,'confirmed':True,'group_scope':'ungrouped'}
        self.auxpayload={'action':'resume_analytics_scoped','sha':f.key,'confirmed':True,'group_scope':'ungrouped'}
    def tearDown(self):
        for p in reversed(self.patches):p.stop()
        self.f.tearDown()
    def post(self,payload):
        return self.client.post('/api/r5/mining/command',base_url=self.base,headers=self.headers,json=payload)
    def wait(self):
        w=self.f.pipeline.worker;w.join(90);self.assertFalse(w.is_alive())
        return self.f.pipeline.status()['jobs'][self.f.key]
    def test_actual_sidecar_after_native_receipt_resource_deferral_and_resume(self):
        f=self.f
        # Fail auxiliary resource after one measured receipt (after lineage validation).
        calls=[0]
        orig=side.measure
        def wrapped(*args,**kwargs):
            result=orig(*args,**kwargs)
            calls[0]+=1
            return result
        def available():
            return calls[0]<1
        # Patch default scan guard by explicit replacement. No guard bypass on real job.
        actual=side.scan
        def first(*args,**kwargs):return actual(*args,**{**kwargs,'available':available})
        with patch.object(side,'measure',side_effect=wrapped),patch.object(side,'scan',side_effect=first):
            self.assertEqual(self.post(self.payload).status_code,200)
            j=self.wait()
        self.assertEqual(j['state'],'awaiting_validation',j)
        self.assertEqual(j['bank_tracks'],6)
        self.assertEqual(j['analytics_state'],'pending_resources',j)
        self.assertEqual(j['analytics_measured']+j['analytics_abstentions'],1)
        self.assertEqual(len(f.catalog),6)
        folder=f.work/'observacoes-r47'
        old=next(x for x in folder.glob('0000-*.json'))
        oldhash=sha(old)
        core=sha(f.work/'pipeline-receipt.json')
        native_hashes={p:sha(p) for p in f.jobs.rglob('receipt.json')}
        published={p:sha(p) for p in f.media.glob('estimativa-r15-*')}
        self.assertEqual(len(published),6)
        # Simulate restart to prove re-registering verified chunks does not re-run Demucs.
        f.adapter.registry.rows.clear()
        self.assertEqual(self.post(self.auxpayload|{'group_scope':'group:wrong'}).status_code,422)
        self.assertEqual(self.post(self.auxpayload).status_code,200)
        j=self.wait()
        self.assertEqual(j['analytics_state'],'complete',j)
        self.assertEqual(j['analytics_measured'],9,j)
        self.assertEqual(j['analytics_pending'],0)
        self.assertEqual(j['analytics_reused'],1)
        aggregate=side.parse(folder/'summary.json')['aggregate_source_and_stems']
        self.assertEqual(aggregate['source']['measured_segments'],3)
        self.assertEqual(set(aggregate['six_estimated_tracks']),set(side.LABELS))
        self.assertTrue(all(q['measured_segments']==3 for q in aggregate['six_estimated_tracks'].values()))
        self.assertEqual(sha(old),oldhash)
        self.assertEqual(sha(f.work/'pipeline-receipt.json'),core)
        self.assertEqual({p:sha(p) for p in native_hashes},native_hashes)
        self.assertEqual({p:sha(p) for p in published},published)
        self.assertEqual(sha(f.source),f.key)
        self.assertEqual(f.adapter.calls,[(f.chunks[2]['source_id'],'demucs')])
        self.assertEqual(self.post(self.auxpayload).status_code,422)
        receipts=sorted(folder.glob('????-*.json'))
        self.assertEqual(len(receipts),9)
        spectra=[side.parse(p) for p in folder.glob('*-source_spectrum.json')]
        self.assertTrue(all(r['measurement']['layers'] and r['contract']['parent_sha256']==f.key for r in spectra))
        extraction=[side.parse(p) for p in folder.glob('*-six_estimate_audit.json')]
        self.assertTrue(all(set(r['measurement']['aggregate_descriptors'])==set(side.LABELS) for r in extraction))
        self.assertTrue(all(not r['promotion_allowed'] and not r['training_performed'] for r in extraction))
        # Existing evidence tamper must not be silently recomputed or overwritten.
        old.write_bytes(old.read_bytes()+b'broken')
        tampered=sha(old)
        f.pipeline.run_analytics(f.key,f.source)
        self.assertEqual(f.pipeline.status()['jobs'][f.key]['analytics_state'],'technical_review_required')
        self.assertEqual(sha(old),tampered)
        self.assertEqual(sha(f.work/'pipeline-receipt.json'),core)
    def test_auxiliary_integrity_failure_not_core_failure(self):
        f=self.f
        with patch.object(side,'scan',side_effect=RuntimeError('synthetic sidecar error')):
            self.assertEqual(self.post(self.payload).status_code,200)
            j=self.wait()
        self.assertEqual(j['state'],'awaiting_validation')
        self.assertEqual(j['analytics_state'],'technical_review_required')
        self.assertEqual(len(f.catalog),6)
        self.assertEqual(sha(f.source),f.key)
    def test_disabled_optional_stage_does_not_touch_core(self):
        f=self.f
        with patch.dict(os.environ,{'ORFEU_R47_ANALYTICS':'0'}):
            self.assertEqual(self.post(self.payload).status_code,200)
            j=self.wait()
        self.assertEqual(j['state'],'awaiting_validation')
        self.assertEqual(j['analytics_state'],'disabled')
        self.assertFalse((f.work/'observacoes-r47').exists())
        self.assertEqual(len(f.catalog),6)

if __name__=='__main__':unittest.main(verbosity=2)

