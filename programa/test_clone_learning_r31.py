import pathlib,sqlite3,tempfile,unittest,wave,struct,math,sys,os
from flask import Flask
from contextlib import closing
from clone_learning_r31 import record_operation,registrar,status
from cortex_acustico import Cortex
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=pathlib.Path(__file__).resolve().parents[2]);self.root=pathlib.Path(self.tmp.name);self.app=Flask(__name__);registrar(self.app,self.root);self.c=self.app.test_client()
 def tearDown(self):self.tmp.cleanup()
 def audio(self,name,freq):
  p=self.root/name
  with wave.open(str(p),'wb') as z:
   z.setparams((1,2,16000,0,'NONE',''));z.writeframes(b''.join(struct.pack('<h',int(5000*math.sin(2*math.pi*freq*i/16000))) for i in range(1600)))
  return p
 def test_empty(self):
  v=self.c.get('/api/treino/vozes/clonagem/grafo').json;self.assertEqual(v['state'],'no_graph');self.assertEqual(v['receipts'],0)
 def test_remote_blocked(self):
  self.assertEqual(self.c.get('/api/treino/vozes/clonagem/grafo',environ_overrides={'REMOTE_ADDR':'192.0.2.1'}).status_code,403)
 def test_native_operations_and_replay(self):
  a=self.audio('a.wav',170);b=self.audio('b.wav',220)
  with Cortex(self.root/'cerebro_acustico.ngb').connection() as c:
   orig=list(c.execute('SELECT * FROM meta'))
  x=record_operation(self.root,'clonagem','XTTS',a,[b]);self.assertEqual(x,record_operation(self.root,'clonagem','XTTS',a,[b]))
  self.assertNotEqual(x,record_operation(self.root,'conversao','OpenVoice',a,[b]))
  v=self.c.get('/api/treino/vozes/clonagem/grafo').json
  self.assertEqual(v['operations'],2);self.assertEqual(v['receipts'],0);self.assertFalse(v['weights_trained']);self.assertFalse(v['certified']);self.assertGreater(v['edges'],0)
  with closing(sqlite3.connect(self.root/'cerebro_acustico.ngb')) as c:
   self.assertEqual(list(c.execute('SELECT * FROM meta')),orig);self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok');self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
 def test_bad_hash_and_missing_ref(self):
  a=self.audio('a.wav',170)
  with self.assertRaises(ValueError):record_operation(self.root,'clonagem','XTTS',a,[a],'0'*64)
  with self.assertRaises(ValueError):record_operation(self.root,'conversao','OpenVoice',a,[])
  self.assertEqual(status(self.root)['state'],'no_graph')
 def test_real_copied_evidence(self):
  live=pathlib.Path.home()/'AppData/Local/ORFEU/Dados/dados_aprendizado/grafo_vozes/cerebro_acustico.ngb'
  if not live.is_file():self.skipTest('no local graph')
  with closing(sqlite3.connect(live.resolve().as_uri()+'?mode=ro',uri=True)) as a,closing(sqlite3.connect(self.root/'cerebro_acustico.ngb')) as b:a.backup(b)
  v=self.c.get('/api/treino/vozes/clonagem/grafo').json
  with closing(sqlite3.connect(self.root/'cerebro_acustico.ngb')) as db:
   tables={x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
   if 'clone_learning_receipts' not in tables:self.skipTest('live graph has no clone evidence')
   self.assertEqual(v['receipts'],db.execute('SELECT count(*) FROM clone_learning_receipts').fetchone()[0])
   self.assertEqual(v['nodes'],db.execute('SELECT count(*) FROM clone_learning_nodes').fetchone()[0])
   self.assertEqual(v['edges'],db.execute('SELECT count(*) FROM clone_learning_edges').fetchone()[0])
   if 'clone_human_feedback' in tables:
    self.assertEqual(len(v['human_feedback']),min(100,db.execute('SELECT count(*) FROM clone_human_feedback').fetchone()[0]))
   self.assertFalse(v['certified']);self.assertEqual(len(v['rows']),min(500,v['receipts']))
   if v['recommendation']:self.assertFalse(v['recommendation']['configuration_rejected_by_user'])
  self.assertNotIn('sha256',str(v));self.assertNotIn('AppData',str(v))
if __name__=='__main__':unittest.main(verbosity=2)
