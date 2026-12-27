import unittest,tempfile,pathlib,sqlite3
from contextlib import closing
from speech_mining_recipe_r31 import queue_reference,configure_case,run,ORDER
class RecipeTests(unittest.TestCase):
 def setUp(self):self.t=tempfile.TemporaryDirectory(dir=pathlib.Path(__file__).resolve().parents[2]);self.root=pathlib.Path(self.t.name);self.ref={'group':'QA','approved':True,'authorized':True,'clean_speech_user_confirmed':True,'source_sha256':'1'*64,'clip_sha256':'2'*64}
 def tearDown(self):self.t.cleanup()
 def test_queue_idempotent_and_guard(self):
  k=queue_reference(self.root,self.ref);self.assertEqual(k,queue_reference(self.root,self.ref))
  with self.assertRaises(ValueError):queue_reference(self.root,{**self.ref,'authorized':False})
  with self.assertRaises(ValueError):configure_case(self.root,k,'2'*64,'3'*64,'4'*64)
  configure_case(self.root,k,'3'*64,'4'*64,'5'*64)
  v=run(self.root,k,{});self.assertEqual(v['state'],'blocked_adapters');self.assertEqual(set(v['missing']),set(ORDER)|{'MOTRIZ-qualidade-segmentada'})
  with closing(sqlite3.connect(self.root/'cerebro_acustico.ngb')) as c:
   self.assertEqual(c.execute('SELECT count(*) FROM speech_mining_recipes').fetchone()[0],1);self.assertEqual(c.execute('SELECT count(*) FROM speech_mining_rounds').fetchone()[0],0)
if __name__=='__main__':unittest.main(verbosity=2)
