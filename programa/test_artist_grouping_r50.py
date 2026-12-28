import hashlib,json,tempfile,unittest,sqlite3
from pathlib import Path
from flask import Flask
from unittest.mock import patch
import artist_grouping_r50 as m
class TestR50(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);(self.root/'gerados').mkdir();(self.root/'dados_aprendizado').mkdir()
  self.records=[];self.tech=[];self.keys=[]
  titles=['Demo A - Track 1','Demo A - Track 2','Demo B - Track 3','Demo C - Track 4']
  for i,title in enumerate(titles):
   path=self.root/'gerados'/f'x{i}.wav';path.write_bytes(('diagnostic fixture '+str(i)).encode());sha=m.file_sha(path);self.keys.append(sha)
   u='/gerados/'+path.name;self.records.append({'url':u,'nome':title,'original_name':title,'tipo':'musica','source_kind':'native_biblioteca','source_metadata':{'source_sha256':sha,'source_kind':'audio'}});self.tech.append({'url':u,'sha':sha,'state':'complete'})
  # Same SHA additional URL and synthetic source; must not produce duplicate row or assumed voice identity.
  alias=self.root/'gerados/alias.wav';alias.write_bytes((self.root/'gerados/x0.wav').read_bytes());self.records.append({**self.records[0],'url':'/gerados/alias.wav'});self.tech.append({'url':'/gerados/alias.wav','sha':self.keys[0],'state':'complete'})
  self.weights=self.root/'dados_aprendizado/weights.bin';self.weights.write_bytes(b'unchanged');self.before=m.file_sha(self.weights);self.originals={p.name:m.file_sha(p) for p in (self.root/'gerados').glob('*')}
  self.app=Flask(__name__);self.provider=lambda:(self.records,self.tech,{'jobs':{self.keys[0]:{'state':'awaiting_validation','products':[{'url':'/gerados/product.wav','label':'vocals','sha256':'0'*64}]}},'approved':set(),'pending':{'/gerados/product.wav'}})
  m.register(self.app,self.root,self.provider);self.client=self.app.test_client();self.base='http://localhost';self.state=self.get()
 def tearDown(self):
  self.assertEqual(m.file_sha(self.weights),self.before);self.assertEqual({p.name:m.file_sha(p) for p in (self.root/'gerados').glob('*')},self.originals);self.t.cleanup()
 def get(self):return self.client.get('/api/r50/artist-groups/status',base_url=self.base).get_json()
 def post(self,d,ok=200):
  r=self.client.post('/api/r50/artist-groups/command',base_url=self.base,headers={'Origin':self.base,'X-ORFEU-R50-CSRF':self.state['csrf']},json={**d,'confirmed':True})
  self.assertEqual(r.status_code,ok,r.get_json());return r.get_json()
 def row(self,j,k):return next(x for x in j['rows'] if x['source_sha256']==k)
 def target(self,j,k):return {'source_sha256':k,'link_id':self.row(j,k)['links'][0]['link_id']}
 def test_metadata_group_and_states(self):
  j=self.state;self.assertEqual(len(j['rows']),4);self.assertEqual(len(self.row(j,self.keys[0])['urls']),2);self.assertEqual(j['model_state'],'abstain_model_unavailable')
  g=next(x for x in j['groups'] if x['entity']['label']=='Demo A');self.assertEqual(len(g['suggested']),2);self.assertFalse(g['confirmed'])
  self.assertEqual(self.row(j,self.keys[0])['products'][0]['state'],'awaiting_validation')
  t=[self.target(j,k) for k in self.keys[:2]]
  j=self.post({'action':'review','targets':t,'state':'confirmed','reason':'manual review'})
  self.assertEqual(j['history_count'],2);self.assertEqual(len(next(x for x in j['groups'] if x['entity']['label']=='Demo A')['confirmed']),2)
  j=self.post({'action':'review','targets':t,'state':'confirmed','reason':'manual review'});self.assertEqual(j['history_count'],2)
  j=self.post({'action':'review','targets':[t[0]],'state':'excluded','reason':'not same group'});self.assertEqual(j['history_count'],3);self.assertEqual(self.row(j,self.keys[0])['links'][0]['state'],'excluded')
  j=self.post({'action':'review','targets':[t[0]],'state':'suggested','reason':'review again'});self.assertEqual(j['history_count'],4)
  self.assertEqual(self.get()['history_count'],4)
 def test_cross_source_atomic_origin(self):
  t=self.target(self.state,self.keys[0]);bad={**t,'source_sha256':self.keys[1]}
  self.post({'action':'review','targets':[t,bad],'state':'confirmed','reason':'bad cross'},422)
  self.assertEqual(self.get()['history_count'],0)
  r=self.client.post('/api/r50/artist-groups/command',base_url=self.base,json={});self.assertEqual(r.status_code,403)
  self.post({'action':'review','targets':[t],'state':'rejected','reason':'not equivalent'});self.assertEqual(self.get()['history_count'],1)
 def test_vocal_nm(self):
  k1,k2,k3,k4=self.keys
  self.post({'action':'manual_credit','source_sha256':k1,'kind':'band','label':'Band One','role':'band'})
  v={'action':'manual_voice','source_sha256':k1,'label':'Voice One','reference_sha256':k1,'role':'lead','reference_authorized':True}
  self.post({**v,'reference_authorized':False},422);j=self.post(v);voice=j['voice_profiles'][0]
  j=self.post({'action':'same_voice_other_band','source_sha256':k3,'voice_profile_id':voice['id'],'band_label':'Band Two','role':'backing'})
  j=self.post({**v,'source_sha256':k3,'label':'Voice Two','reference_sha256':k2,'role':'lead'})
  r=self.row(j,k3);self.assertTrue(r['multiple_voice_links']);self.assertEqual(r['overlap_state'],'unknown');self.assertEqual(len([x for x in r['links'] if x['entity']['kind']=='voice' and x['state']=='confirmed']),2)
  self.assertFalse(j['weights_trained']);self.assertFalse(j['automatic_ranking']);self.assertTrue(all(not x['identity_certified'] for x in r['links']))
  self.assertEqual(len([x for x in r['links'] if x['entity']['kind']=='band' and x['entity']['label']=='Band Two']),1)
  self.assertEqual(self.get()['history_count'],5)
 def test_embedded_metadata_receipt_and_manual_confirmation(self):
  k=self.keys[0];p=self.root/'gerados/x0.wav';st=p.stat()
  receipt={'state':'observed','entries':[{'field':'artist','kind':'artist','label':'Demo A'},{'field':'album_artist','kind':'group','label':'Album Group'}],'source_sha256':k,'source_size':st.st_size,'source_mtime_ns':st.st_mtime_ns,'method':'fixture metadata receipt','identity_certified':False}
  with patch('artist_metadata_r50.read',return_value=receipt) as probe:
   j=self.post({'action':'inspect_tags','source_sha256':k});self.assertEqual(j['metadata_probe_state'],'observed')
   self.post({'action':'inspect_tags','source_sha256':k});self.assertEqual(probe.call_count,1)
  row=self.row(j,k);self.assertEqual(row['metadata_state'],'observed');self.assertEqual(j['history_count'],0)
  link=next(x for x in row['links'] if x['entity']['label']=='Demo A');self.assertEqual(link['origin'],'embedded_metadata');self.assertEqual(link['state'],'suggested')
  j=self.post({'action':'review','targets':[{'source_sha256':k,'link_id':link['link_id']}],'state':'confirmed','reason':'manual approval'})
  self.assertEqual(j['history_count'],1);self.assertFalse(self.row(j,k)['identity_certified'])
 def test_unknown_and_tamper(self):
  self.post({'action':'manual_voice','source_sha256':self.keys[0],'label':'x','reference_sha256':'0'*64,'role':'lead','reference_authorized':True},422)
  t=self.target(self.state,self.keys[0]);p=self.root/'gerados/x0.wav';b=p.read_bytes();alias=self.root/'gerados/alias.wav'
  p.write_bytes(b'changed');alias.write_bytes(b'changed')
  try:self.post({'action':'review','targets':[t],'state':'confirmed','reason':'review'},422)
  finally:p.write_bytes(b);alias.write_bytes(b)
if __name__=='__main__':unittest.main(verbosity=2)
