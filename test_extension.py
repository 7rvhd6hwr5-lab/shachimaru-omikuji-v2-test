import sqlite3,unittest
from extension_store import ExtensionStore
class Tests(unittest.TestCase):
 def setUp(self):
  self.db=sqlite3.connect(':memory:'); self.db.execute('CREATE TABLE draws(id INTEGER,guild INTEGER)'); self.db.execute('INSERT INTO draws VALUES (1,10)'); self.s=ExtensionStore(self.db)
 def test_names(self):
  self.s.rename(10,'シャチ',['甲','乙','丙']); self.assertEqual(self.s.names(10,'シャチ')[0],'甲'); self.assertEqual(self.s.names(11,'シャチ')[0],'鯱吉'); self.s.reset(10,'シャチ'); self.assertEqual(self.s.names(10,'シャチ')[0],'鯱吉')
 def test_invalid(self):
  with self.assertRaises(ValueError): self.s.rename(10,'シャチ',['甲']*3)
 def test_proxy(self):
  a=self.s.proxy(10,'同名'); b=self.s.proxy(10,'同名'); self.assertNotEqual(a,b); self.assertEqual(self.s.proxy(10,'',prior=a[0]),a)
  with self.assertRaises(ValueError): self.s.proxy(11,'',prior=a[0])
 def test_member(self): self.assertEqual(self.s.proxy(10,'A',123),self.s.proxy(10,'B',123))
 def test_status(self):
  with self.assertRaises(ValueError): self.s.status(10,1,'issued')
  self.s.status(10,1,'generated'); self.s.status(10,1,'issued')
  with self.assertRaises(ValueError): self.s.status(11,1,'generated')
if __name__=='__main__': unittest.main()
