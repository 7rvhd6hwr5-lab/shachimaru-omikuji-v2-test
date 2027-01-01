import sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from cryptography.fernet import Fernet
from backup_bundle import Bundle,NAMES

class SnapshotConsistency(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name)
  for n in NAMES:
   with sqlite3.connect(self.root/n) as c:
    c.execute('pragma journal_mode=WAL'); c.execute('create table t(x)'); c.execute('insert into t values (1)')
  with sqlite3.connect(self.root/NAMES[0]) as c:
   c.execute('CREATE TABLE draws(id INTEGER PRIMARY KEY, guild INTEGER, result TEXT)')
   c.execute('CREATE TABLE v2_draw_links(queue_id INTEGER PRIMARY KEY, draw_id INTEGER)')
  with sqlite3.connect(self.root/NAMES[1]) as c:
   c.execute('CREATE TABLE v2_queue(id INTEGER PRIMARY KEY, guild INTEGER, result TEXT, state TEXT)')
  self.b=Bundle(self.root,1,Fernet.generate_key())
 def test_all_writers_locked_before_first_copy(self):
  original=sqlite3.connect; checked=[]
  def connect(path,*a,**kw):
   if 'mode=ro' in str(path) and not checked:
    for n in NAMES:
     with original(self.root/n,timeout=0) as c:
      with self.assertRaisesRegex(sqlite3.OperationalError,'locked'): c.execute('update t set x=2')
     checked.append(n)
   return original(path,*a,**kw)
  with patch('backup_bundle.sqlite3.connect',side_effect=connect): data=self.b.snapshot(1)
  self.assertEqual(checked,list(NAMES))
  dest=self.b.restore(1,data)
  for n in NAMES:
   with original(dest/n) as c: self.assertEqual(c.execute('select x from t').fetchone(),(1,))
   with original(self.root/n,timeout=0) as c: c.execute('update t set x=3')
 def test_missing_database_releases_locks(self):
  (self.root/NAMES[-1]).unlink()
  with self.assertRaises(sqlite3.OperationalError): self.b.snapshot(1)
  self.assertFalse((self.root/NAMES[-1]).exists())
  with sqlite3.connect(self.root/NAMES[0],timeout=0) as c: c.execute('update t set x=4')
