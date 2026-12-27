from pathlib import Path
from contextlib import closing
import json,tempfile,shutil,unittest,sqlite3
from flask import Flask
import audio_banks_r32 as b
class ReviewTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[2]);self.root=Path(self.tmp.name)/'data'
  fixture=Path(__file__).resolve().parents[2]/'qa-mineracao-03/data'
  if not fixture.exists():self.skipTest('native QA fixture only')
  shutil.copytree(fixture,self.root)
  self.app=Flask(__name__);self.known='v-'+'a'*32;b.register(self.app,self.root,lambda:([{'candidate_id':self.known,'nome':'QA voz existente','tipo':'voz','source_kind':'native_voice_profile'}]+b.named_profiles(self.root),[]))
  self.client=self.app.test_client();v=self.client.get('/api/r33/review').json;self.source=v['sources'][0];self.headers={'Origin':'http://localhost','X-ORFEU-PROFILE-CSRF':v['csrf']}
 def tearDown(self):self.tmp.cleanup()
 def test_real_reviews(self):
  self.assertEqual(len(self.source['tracks']),6);v=next(x for x in self.source['tracks'] if x['kind']=='voz');i=next(x for x in self.source['tracks'] if x['kind']=='instrumento')
  decisions=[{'asset_id':v['asset_id'],'action':'link_profile','profile_id':self.known,'authorized':True,'speech_exclusive':True},{'asset_id':i['asset_id'],'action':'new_profile','label':'QA novo instrumento','authorized':True}]
  obj={'source_sha':self.source['source_sha'],'decisions':decisions}
  self.assertEqual(self.client.post('/api/r33/review',json=obj).status_code,403)
  for _ in range(2):
   res=self.client.post('/api/r33/review',json=obj,headers=self.headers);self.assertEqual(res.status_code,200,res.json);self.assertFalse(res.json['identity_certified']);self.assertTrue(all(not x['learned'] for x in res.json['decisions']))
  with closing(b.connect(self.root)) as c:
   self.assertEqual(c.execute('SELECT count(*) FROM named_profiles').fetchone()[0],1);self.assertEqual(c.execute('SELECT count(*) FROM linked_artifacts').fetchone()[0],2);self.assertEqual(c.execute('SELECT count(*) FROM review_events').fetchone()[0],2)
  self.assertEqual(b.status(self.root)['learned_instruments'],0);self.assertEqual(b.named_profiles(self.root)[0]['nome'],'QA novo instrumento')
 def test_wrong_type_and_defer(self):
  i=next(x for x in self.source['tracks'] if x['kind']=='instrumento')
  def post(action):return self.client.post('/api/r33/review',json={'source_sha':self.source['source_sha'],'decisions':[{'asset_id':i['asset_id'],**action}]},headers=self.headers)
  self.assertEqual(post({'action':'link_profile','profile_id':self.known,'authorized':True}).status_code,422)
  self.assertEqual(post({'action':'new_profile','label':'x','authorized':False}).status_code,422)
  self.assertEqual(post({'action':'defer'}).status_code,200)
  self.assertEqual(b.review_data(self.root)[0]['tracks'][1]['decision'],'defer')
if __name__=='__main__':unittest.main(verbosity=2)
