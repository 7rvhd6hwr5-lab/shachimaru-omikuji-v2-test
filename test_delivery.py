import unittest,tempfile
from pathlib import Path
from queue_store import QueueStore
from delivery_store import DeliveryStore
class TestDelivery(unittest.TestCase):
 def test_restart(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'q.db'; q=QueueStore(p); d=DeliveryStore(q.db); i=q.submit(1,2,'test'); d.approve(1,i,3); q.claim(1,lambda _: {'rank':1}); d.attempt(i,4); d.record(i,5); q.db.close()
   q=QueueStore(p); d=DeliveryStore(q.db); self.assertEqual(d.get(i)['message'],5); self.assertEqual(q.claim(1,lambda _: self.fail('reroll'))['id'],i); self.assertRaises(RuntimeError,d.attempt,i,6); self.assertRaises(RuntimeError,d.record,i,6); q.finish(1,i); self.assertIsNone(q.claim(1,lambda _: None))
 def test_ambiguous(self):
  q=QueueStore(':memory:'); d=DeliveryStore(q.db); i=q.submit(1,2,'test'); d.approve(1,i,3); d.attempt(i,4); self.assertIsNone(d.get(i)['message']); self.assertEqual(d.get(i)['attempted'],1); self.assertRaises(RuntimeError,d.attempt,i,5)
if __name__=='__main__': unittest.main()
