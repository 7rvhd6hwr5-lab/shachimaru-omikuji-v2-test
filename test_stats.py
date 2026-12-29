import unittest,sqlite3
from stats_store import StatsStore
from queue_store import QueueStore
class Tests(unittest.TestCase):
 def test_attribution(self):
  db=sqlite3.connect(':memory:'); s=StatsStore(db); r={'rank_key':'特殊1','character':'シャチ'}
  with db:
   s.record(1,1,99,r,('a',10)); s.record(1,2,10,r); s.record(1,3,99,r,('b',None)); s.record(1,4,99,r,('c',None)); s.record(1,1,99,r,('a',10))
  self.assertEqual(s.stats(1,'discord:10')[0],2); self.assertEqual(s.stats(1,'discord:99')[0],0); self.assertEqual(s.stats(1,'guest:b')[0],1); self.assertEqual(s.stats(1,'guest:c')[0],1); self.assertEqual(s.stats(2)[0],0); self.assertEqual(s.stats(1)[0],4)
 def test_atomic_proxy(self):
  q=QueueStore(':memory:')
  with self.assertRaises(sqlite3.OperationalError): q.submit(1,2,'A',None,proxy=('a',None))
  self.assertEqual(q.waiting(1),[])
  q.db.execute('CREATE TABLE v2_proxy_links(queue_id INTEGER PRIMARY KEY,proxy_id TEXT,member INTEGER)')
  n=q.submit(1,2,'A',None,proxy=('a',None)); self.assertEqual(q.db.execute('SELECT proxy_id FROM v2_proxy_links WHERE queue_id=?',(n,)).fetchone()[0],'a')
