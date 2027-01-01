import unittest,tempfile,sqlite3
from pathlib import Path
from cryptography.fernet import Fernet,InvalidToken
from backup_bundle import Bundle,NAMES
class TestBundle(unittest.TestCase):
 def test_bundle(self):
  with tempfile.TemporaryDirectory() as tmp:
   for n in NAMES:
    with sqlite3.connect(Path(tmp)/n) as c: c.execute('create table t(x)'); c.execute('insert into t values (42)')
   with sqlite3.connect(Path(tmp)/NAMES[0]) as c:
    c.execute('CREATE TABLE draws(id INTEGER PRIMARY KEY, guild INTEGER, result TEXT)')
    c.execute('CREATE TABLE v2_draw_links(queue_id INTEGER PRIMARY KEY, draw_id INTEGER)')
   with sqlite3.connect(Path(tmp)/NAMES[1]) as c:
    c.execute('CREATE TABLE v2_queue(id INTEGER PRIMARY KEY, guild INTEGER, result TEXT, state TEXT)')
   b=Bundle(tmp,1,Fernet.generate_key()); data=b.snapshot(1)
   with self.assertRaises(PermissionError): b.snapshot(2)
   with self.assertRaises(PermissionError): b.restore(2,data)
   with self.assertRaises(InvalidToken): b.restore(1,data[:-10])
   dest=b.restore(1,data)
   for n in NAMES:
    with sqlite3.connect(dest/n) as c: self.assertEqual(c.execute('select x from t').fetchone(),(42,))
   self.assertNotEqual(dest,Path(tmp))
if __name__=='__main__': unittest.main()
