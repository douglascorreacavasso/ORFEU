import unittest
from threading import Event
from redesign_queue import LocalQueue

class TestQueue(unittest.TestCase):
 def test_cancel_waiting_and_reject_running(self):
  started,proceed=Event(),Event()
  def fake(job,payload):
   started.set();proceed.wait(2)
   return {'id':'fixture'},200
  q=LocalQueue(fake,lambda data:data['id']=='fixture')
  try:
   a=q.submit('a',{});self.assertTrue(started.wait(2))
   b=q.submit('b',{});self.assertEqual(b['estado'],'queued')
   self.assertEqual(q.change(b['id'],'cancelar')['estado'],'cancelled')
   with self.assertRaises(ValueError):q.change(a['id'],'cancelar')
  finally:
   proceed.set();q.close()
  self.assertEqual(q.get(a['id'])['estado'],'completed')
  self.assertEqual(q.change(a['id'],'retirar')['estado'],'withdrawn')
  self.assertEqual(q.get(a['id'])['resultado']['id'],'fixture')
 def test_failed_receipt_and_unknown_id(self):
  def fail(*_):raise RuntimeError()
  q=LocalQueue(fail,lambda _:False)
  a=q.submit('a',{});q.close()
  self.assertEqual(q.get(a['id'])['estado'],'failed')
  self.assertEqual(q.get(a['id'])['codigo'],503)
  with self.assertRaises(KeyError):q.get('missing')
