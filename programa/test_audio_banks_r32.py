import pathlib,tempfile,unittest,sqlite3,io,wave,math,struct
from contextlib import closing
from flask import Flask
import audio_banks_r32 as b
class BankTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=pathlib.Path(__file__).resolve().parents[2]);self.root=pathlib.Path(self.t.name);self.id='b-'+'a'*32
  self.a=Flask(__name__);b.register(self.a,self.root,lambda:([{'candidate_id':self.id,'tipo':'voz'}],[]));self.c=self.a.test_client();self.url='/api/r32/profiles/'+self.id
  self.csrf=self.c.get(self.url).json['csrf'];self.headers={'Origin':'http://localhost','X-ORFEU-PROFILE-CSRF':self.csrf}
 def tearDown(self):self.t.cleanup()
 def wav(self):
  f=io.BytesIO()
  with wave.open(f,'wb') as w:
   w.setparams((1,2,16000,0,'NONE',''));w.writeframes(b''.join(struct.pack('<h',int(3000*math.sin(2*math.pi*190*i/16000))) for i in range(16000)))
  f.seek(0);return f
 def test_reject_retrain(self):
  self.assertEqual(self.c.post(self.url+'/feedback',json={'action':'reject'}).status_code,403)
  x=self.c.post(self.url+'/feedback',json={'action':'reject'},headers=self.headers).json;self.assertEqual(x['state'],'rejected');self.assertEqual(b.profile_flags(self.root)[self.id],'rejected');self.assertFalse(x['weights_trained'])
  y=self.c.post(self.url+'/feedback',json={'action':'retrain'},headers=self.headers).json;self.assertEqual(y['state'],'awaiting_reference_validation');self.assertEqual(y['cycle'],2);self.assertFalse(y['training_running'])
  with closing(b.connect(self.root)) as c:self.assertEqual(c.execute('SELECT count(*) FROM events').fetchone()[0],2);self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
 def test_direct_upload_and_replay(self):
  no=self.c.post(self.url+'/sample',headers=self.headers,data={'audio':(self.wav(),'a.wav'),'authorized':'true'});self.assertEqual(no.status_code,422)
  for i in range(2):
   v=self.c.post(self.url+'/sample',headers=self.headers,data={'audio':(self.wav(),'a.wav'),'authorized':'true','speech_exclusive':'true'});self.assertEqual(v.status_code,200,v.json);self.assertEqual(len(v.json['samples']),1);self.assertFalse(v.json['learned'])
  x=v.json['samples'][0];self.assertEqual(x['state'],'awaiting_review')
  resp=self.c.get(x['url']);self.assertEqual(resp.status_code,200);resp.close()
 def test_unknown_and_progress(self):
  self.assertEqual(self.c.get('/api/r32/profiles/b-'+('b'*32)).status_code,404)
  s=self.c.get('/api/r32/banks/status').json;self.assertEqual(s['learned_voices'],0);self.assertFalse(s['mining_complete_for_verified_sources']);self.assertFalse(s['weights_trained'])
 def test_real_bank_candidate(self):
  db=pathlib.Path(__file__).resolve().parents[2]/'candidate-data-r2/dados_aprendizado/audio_banks_r32.sqlite3'
  if not db.is_file():self.skipTest('no isolated actual bank')
  with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c,closing(b.connect(self.root)) as d:c.backup(d)
  v=self.c.get('/api/r32/banks/status').json;self.assertEqual(v['sources_receipt_verified'],9);self.assertEqual(v['tracks_receipt_verified'],54);self.assertEqual(v['estimated']['vocal_estimated'],9);self.assertEqual(v['estimated']['instrument_estimated'],45);self.assertEqual(v['learned_voices'],0)
if __name__=='__main__':unittest.main(verbosity=2)
