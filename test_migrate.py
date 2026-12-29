import unittest, tempfile, sqlite3, json
from pathlib import Path
from migrate import migrate
class Test(unittest.TestCase):
 def test_migration(self):
  with tempfile.TemporaryDirectory() as d:
   a,b=Path(d)/'old.db',Path(d)/'new.db'
   with sqlite3.connect(a) as db:
    db.executescript('CREATE TABLE draws(id INTEGER PRIMARY KEY,guild INTEGER,user INTEGER,name TEXT,result TEXT,created TEXT); CREATE TABLE licenses(guild INTEGER PRIMARY KEY,theme TEXT); INSERT INTO licenses VALUES(1,"熊A");')
    db.execute('INSERT INTO draws VALUES(1,1,2,?,?,?)',('名前',json.dumps({'rank':'大吉'}),'2026-12-29'))
   self.assertEqual(migrate(a,b),1)
   with sqlite3.connect(b) as db:
    self.assertEqual(db.execute('SELECT rank,character FROM v2_history').fetchone(),('大吉','シャチ'))
    self.assertEqual(db.execute('SELECT enabled FROM licenses').fetchone(),(0,))
    self.assertEqual(db.execute('SELECT theme FROM v2_themes').fetchone(),('熊A',))
   with sqlite3.connect(a) as db: self.assertEqual(db.execute('SELECT theme FROM licenses').fetchone(),('熊A',))
   with self.assertRaises(FileExistsError): migrate(a,b)
 def test_bad_json(self):
  with tempfile.TemporaryDirectory() as d:
   a,b=Path(d)/'old.db',Path(d)/'new.db'
   with sqlite3.connect(a) as db:
    db.executescript("CREATE TABLE draws(id,guild,user,name,result,created); INSERT INTO draws VALUES(1,1,2,'a','bad','date');")
   with self.assertRaises(ValueError): migrate(a,b)
   self.assertFalse(b.exists())
if __name__=='__main__': unittest.main()
