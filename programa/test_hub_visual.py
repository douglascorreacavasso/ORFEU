
"""Numeric-only fixtures; no audio, corpus or model access."""
import json
import tempfile
import unittest
from pathlib import Path
from hub_visual import read_visual

class TestHubVisual(unittest.TestCase):
    def test_absent_and_pin(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'reviewed.json'
            self.assertEqual(read_visual(p)['state'], 'not_imported')
            p.write_text('{}',encoding='utf8')
            with self.assertRaises(ValueError):
                read_visual(p)
    def test_filter_and_separation(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'reviewed.json'
            row = {'nome':'Amostra analisada #1','tipo':'musica','url':'invalid',
                   'visual':{'sha256':'b'*64,'picos':[.4,.8],'rms':[.2,.3],
                             'espectro':[.4,.3,.2,.1,0],
                             'lufs':-18.0,'pico_db':-1.0,'duracao':100},
                   'dna':{'bpm':90}}
            obj={'consent':'Fixture numerical, no media access','source_checkpoint_sha256':'a'*64,
                 'source_record_count':1,'items':[row,row],
                 'source_summary':{'processed':1,'batch_count':1,'pending':0,'error':0,'phase':'finished','preserved':True}}
            p.write_text(json.dumps(obj),encoding='utf8')
            result=read_visual(p)
            self.assertEqual(len(result['items']),1)
            self.assertEqual(result['items'][0]['tipo'],'analise')
            self.assertNotIn('url',result['items'][0])
            self.assertEqual(result['source_summary']['processed'],1)
            self.assertEqual(result['items'][0]['visual']['picos'],[.4,.8])
            row['visual']['rms']=[1,1]
            p.write_text(json.dumps(obj),encoding='utf8')
            self.assertIsNone(read_visual(p)['items'][0]['visual']['picos'])
if __name__ == '__main__':
    unittest.main()
