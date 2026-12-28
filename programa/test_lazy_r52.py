import tempfile,unittest,time
from pathlib import Path
from flask import Flask
from lazy_import_r44 import Queue
class TestLazyAuto(unittest.TestCase):
 def test_resource_wait_continues_without_validation(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);sources=p/'orig';sources.mkdir();files=[]
   for i in range(2):
    f=sources/f'{i}.wav';f.write_bytes(b'fixture metadata');files.append(str(f))
   q=Queue(Flask('qa'),p/'data',lambda:None,catalog_list=lambda:[],catalog_add=lambda *a,**k:None,guard=lambda:None,mode='mining')
   q.selected(files);ready=False;seen=[]
   def available():
    if not ready:raise RuntimeError('resource wait')
   q._available=available
   def process(row):seen.append(row['id']);q.update(row['id'],state='complete',stage='receipt_verified',receipt='a'*64)
   q._process=process;q.start()
   try:
    end=time.monotonic()+5
    while q.status()['mode']!='resource_wait' and time.monotonic()<end:time.sleep(.05)
    self.assertEqual(q.status()['counts']['pending'],2);self.assertTrue(q.status()['worker_live']);self.assertFalse(seen)
    ready=True;end=time.monotonic()+8
    while q.status()['worker_live'] and time.monotonic()<end:time.sleep(.05)
    self.assertEqual(q.status()['mode'],'complete');self.assertEqual(q.status()['counts']['complete'],2);self.assertEqual(len(seen),2)
   finally:
    q.pause()
    if q.worker:q.worker.join(5)
if __name__=='__main__':unittest.main(verbosity=2)
