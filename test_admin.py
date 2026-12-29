import unittest,tempfile
from pathlib import Path
from queue_store import QueueStore
from delivery_store import DeliveryStore
from license_store import LicenseStore
from admin_store import AdminActions
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); p=Path(self.tmp.name)
  self.q=QueueStore(p/'q'); self.d=DeliveryStore(self.q.db); self.l=LicenseStore(p/'l',1); self.l.authorize(1,10); self.l.authorize(1,20)
  self.a=AdminActions(self.q,self.d,self.l); self.x=self.q.submit(10,5,'A'); self.y=self.q.submit(10,6,'B'); self.z=self.q.submit(20,5,'C')
 def tearDown(self): self.q.db.close(); self.l.db.close(); self.tmp.cleanup()
 def run_action(self,a,id=None): return self.a.execute(10,2,2,[],a,id,100)
 def test_approve(self):
  self.assertEqual(self.run_action('approve',self.x),1); self.assertEqual(self.d.get(self.x)['channel'],100); self.assertEqual(self.run_action('approve',self.x),0)
 def test_all(self):
  self.assertEqual(self.run_action('all'),2); self.assertEqual(self.q.waiting(20)[0]['state'],'pending')
 def test_reject(self):
  self.assertEqual(self.run_action('reject',self.x),1); self.assertRaises(ValueError,self.run_action,'reject',self.x)
 def test_order(self):
  self.run_action('up',self.y); self.assertEqual([r['id'] for r in self.q.waiting(10)],[self.y,self.x]); self.run_action('down',self.y); self.assertEqual(self.q.waiting(10)[0]['id'],self.x)
 def test_cross_guild(self): self.assertRaises(ValueError,self.run_action,'approve',self.z)
 def test_permission(self): self.assertRaises(PermissionError,self.a.execute,10,5,2,[],'all',None,100)
 def test_revoked(self):
  self.l.suspend(1,10); self.assertRaises(PermissionError,self.run_action,'all')
 def test_active(self):
  self.run_action('approve',self.x); self.q.claim(10,lambda r:{'rank':'吉'}); self.assertRaises(ValueError,self.run_action,'reject',self.x)
 def test_resume(self):
  self.assertEqual(self.run_action('resume'),0); self.assertEqual(self.q.waiting(10)[0]['state'],'pending')
if __name__=='__main__': unittest.main()
