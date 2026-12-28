import tempfile,unittest,threading,time,json,hashlib
from pathlib import Path
from flask import Flask
from mining_batch_r52 import register,Batch,hash_file
class Q:
 def __init__(self,root,rows):self.root=root;self.rows=rows
 def source(self,u):return self.root/'gerados'/u.rsplit('/',1)[1]
 def status(self):return {'items':[{'url':r['url'],'sha':r['source_metadata']['source_sha256']} for r in self.rows]}
class Pipe:
 def __init__(self,root,rows):self.root=root;self.q=Q(root,rows);self.jobs={};self.worker_live=False;self.calls=[];self.hold=False;self.fail=set()
 def status(self):return {'jobs':json.loads(json.dumps(self.jobs)),'worker_live':self.worker_live,'running':int(self.worker_live),'adapter_available':True}
 def complete(self,key):
  j=self.jobs[key];root=self.root/'gerados';p=root/('estimate-'+key[:12]+'.wav');p.write_bytes(b'fixture estimate only')
  products=[{'url':'/gerados/'+p.name,'sha256':hash_file(p)}];rec={'source_sha256':key,'products':products,'no_training':True,'no_generation':True}
  rec['receipt_sha256']=hashlib.sha256(json.dumps(rec,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest();w=root/('.r15-'+key);w.mkdir(exist_ok=True);(w/'pipeline-receipt.json').write_text(json.dumps(rec))
  j.update(state='awaiting_validation',products=products,receipt_sha256=rec['receipt_sha256']);self.worker_live=False
 def start(self,u,confirmed,key,scope):
  assert confirmed and hash_file(self.q.source(u))==key
  self.calls.append(('start',key,scope));self.jobs[key]={'url':u,'source_sha256':key,'state':'running','products':[]}
  if key in self.fail:self.jobs[key]['state']='blocked';return
  self.worker_live=True
  if not self.hold:self.complete(key)
 def resume(self,key,confirmed,scope):
  self.calls.append(('resume',key,scope));self.complete(key)
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'gerados').mkdir();self.rows=[];self.keys=[]
  for i in range(3):
   p=self.root/'gerados'/f'{i}.wav';p.write_bytes(('diagnostic '+str(i)).encode());k=hash_file(p);self.keys.append(k);self.rows.append({'url':'/gerados/'+p.name,'nome':p.name,'tags':['fonte_original'],'source_metadata':{'source_sha256':k,'group_label':'Group A' if i<2 else 'Group B'}})
  alias=self.root/'gerados/alias.wav';alias.write_bytes((self.root/'gerados/0.wav').read_bytes());self.rows.append({**self.rows[0],'url':'/gerados/alias.wav'})
  self.p=Pipe(self.root,self.rows);self.app=Flask(__name__);self.ready=True
  def guard():
   if not self.ready:raise RuntimeError('waiting')
  register(self.app,self.root,self.p,lambda:self.rows,guard);self.b=self.app.extensions['r52_mining_batch'];self.client=self.app.test_client()
  self.base='http://127.0.0.1';self.token=self.b.csrf
 def tearDown(self):
  self.b.pause();self.p.worker_live=False
  if self.b.worker:self.b.worker.join(4)
  self.tmp.cleanup()
 def post(self,action,scope=None,code=200):
  d={'action':action,'confirmed':True}
  if scope is not None:d['scope']=scope
  r=self.client.post('/api/r52/mining-batch/command',base_url=self.base,headers={'Origin':self.base,'X-ORFEU-BATCH-CSRF':self.token},json=d);self.assertEqual(r.status_code,code,r.get_json());return r.get_json()
 def wait(self,mode,timeout=12):
  end=time.monotonic()+timeout
  while time.monotonic()<end:
   j=self.b.status()
   if j['mode']==mode:return j
   time.sleep(.04)
  self.fail(self.b.status())
 def test_all_scope_no_validation_and_failed_item(self):
  self.p.fail.add(self.keys[1]);self.post('start','')
  j=self.wait('complete');self.assertEqual(j['counts'],{'complete':2,'blocked':1});self.assertEqual(len(self.p.calls),3)
  self.assertEqual(self.p.jobs[self.keys[0]]['state'],'awaiting_validation');self.assertEqual(self.p.jobs[self.keys[2]]['state'],'awaiting_validation')
  self.assertFalse(j['weights_trained']);self.assertTrue(j['review_optional']);self.assertTrue(j['no_generation'])
  # Restart sees persisted authorization/completion; never auto reruns.
  b=Batch(self.app,self.root,self.p,lambda:self.rows,lambda:None);self.assertEqual(b.status()['counts'],j['counts'])
  self.assertEqual(len(self.p.calls),3)
 def test_scope_resource_wait_pause_and_resume(self):
  self.ready=False;self.p.hold=True;self.post('start','group:Group A')
  self.wait('waiting_resources');self.assertEqual(self.p.calls,[])
  self.ready=True;end=time.monotonic()+8
  while not self.p.calls and time.monotonic()<end:time.sleep(.04)
  self.assertEqual(len(self.p.calls),1);self.post('pause');self.p.complete(self.keys[0]);self.wait('paused')
  self.assertEqual(len(self.p.calls),1);self.p.hold=False;self.post('resume')
  j=self.wait('complete');self.assertEqual(j['counts'],{'complete':2});self.assertEqual([x[1] for x in self.p.calls],self.keys[:2])
 def test_bad_receipt_and_origin(self):
  self.p.start(self.rows[0]['url'],True,self.keys[0],'group:Group A')
  w=self.root/'gerados'/('.r15-'+self.keys[0])/'pipeline-receipt.json';w.write_text('{}')
  r=self.client.post('/api/r52/mining-batch/command',base_url=self.base,json={'action':'start','confirmed':True,'scope':''});self.assertEqual(r.status_code,403)
  self.post('start','group:Group A');j=self.wait('complete');self.assertEqual(j['counts'],{'blocked':1,'complete':1})
  self.assertEqual(len(self.p.calls),2)
if __name__=='__main__':unittest.main(verbosity=2)
