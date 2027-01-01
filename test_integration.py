import unittest, tempfile, json
from pathlib import Path
from fortune_rules import choose_rank, display_rank, WEIGHTS
from queue_store import QueueStore
from history_store import HistoryStore
from license_store import LicenseStore
from header_store import HeaderStore
class Integration(unittest.TestCase):
 def test_flow(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'test.db'
   q=QueueStore(p); h=HistoryStore(p); l=LicenseStore(p,1); headers=HeaderStore(p)
   l.authorize(1,10); self.assertTrue(l.is_admin(2,10,2)); self.assertFalse(l.active(20))
   s=h.register(10,'test',3); n=q.submit(10,3,s); q.approve(10,n)
   row=q.claim(10,lambda _: {'rank':choose_rank()}); self.assertEqual(row['id'],n)
   again=QueueStore(p).claim(10,lambda _: self.fail('reroll')); self.assertEqual(row['result'],again['result'])
   payload=json.loads(row['result']); rank=payload['rank']; self.assertTrue(h.record(10,n,s,'シャチ',rank,payload)); self.assertFalse(h.record(10,n,s,'シャチ',rank,payload)); self.assertEqual(h.stats(10)['total'],1); self.assertEqual(h.stats(20)['total'],0)
   self.assertEqual(headers.status(10,n),'未生成'); self.assertEqual(q.finish(10,n),1); self.assertIsNone(q.claim(10,lambda _: {})); l.suspend(1,10); self.assertFalse(l.active(10))
 def test_weights(self):
  self.assertEqual(sum(WEIGHTS),200); self.assertEqual(WEIGHTS[-3:],(14,7,3)); self.assertEqual(display_rank('特殊3','シャチ'),'黄金鯱吉')
if __name__=='__main__': unittest.main(verbosity=2)
