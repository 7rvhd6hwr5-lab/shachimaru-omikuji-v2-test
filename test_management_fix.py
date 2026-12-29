import unittest,sqlite3,json
from stats_store import StatsStore
from extension_store import ExtensionStore
class Tests(unittest.TestCase):
 def test_migration(self):
  d=sqlite3.connect(':memory:'); q=sqlite3.connect(':memory:')
  d.executescript('CREATE TABLE draws(id INTEGER,guild INTEGER,user INTEGER,result TEXT); CREATE TABLE v2_draw_links(queue_id INTEGER,draw_id INTEGER);')
  q.executescript("CREATE TABLE v2_queue(id INTEGER,guild INTEGER,state TEXT); CREATE TABLE v2_proxy_links(queue_id INTEGER,proxy_id TEXT,member INTEGER); INSERT INTO v2_queue VALUES(1,1,'active'),(2,1,'done'); INSERT INTO v2_proxy_links VALUES(2,'guest',NULL);")
  for n,r in [(1,{'rank':'鯱吉'}),(2,{'rank':'豊穣吉'}),(3,{'rank_key':'吉','character':'シャチ'}),(4,{'rank_key':'吉','character':'シャチ'}),(5,{'rank':'unknown'})]: d.execute('INSERT INTO draws VALUES(?,1,99,?)',(n,json.dumps(r)))
  d.executemany('INSERT INTO v2_draw_links VALUES(?,?)',[(1,3),(2,4)])
  s=StatsStore(d); self.assertEqual(s.migrate_legacy(q),{'imported':3,'skipped':2}); self.assertEqual(s.migrate_legacy(q)['imported'],0); self.assertEqual(s.stats(1,'discord:99')[0],2); self.assertEqual(s.stats(1,'guest:guest')[0],1); self.assertEqual(s.stats(2)[0],0)
 def test_regeneration(self):
  d=sqlite3.connect(':memory:'); d.executescript('CREATE TABLE draws(id INTEGER,guild INTEGER); INSERT INTO draws VALUES(1,1);'); s=ExtensionStore(d)
  for status in ('generated','issued','generated'): s.status(1,1,status)
  self.assertEqual(d.execute('SELECT status FROM v2_header_status').fetchone()[0],'issued')
  with self.assertRaises(ValueError): s.status(2,1,'generated')
