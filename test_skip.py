import unittest, asyncio
from skip_store import SkipGate
from queue_store import QueueStore
class TestSkip(unittest.IsolatedAsyncioTestCase):
    async def test_requester(self):
        g=SkipGate()
        with g.session(1,2,3) as e:
            self.assertTrue(g.skip(1,2,3)); self.assertTrue(await g.wait(e,1))
            self.assertFalse(g.skip(1,2,3))
    async def test_admin(self):
        g=SkipGate()
        with g.session(1,2,3) as e:
            self.assertTrue(g.skip(1,2,4,True)); self.assertTrue(e.is_set())
    async def test_denied(self):
        g=SkipGate()
        with g.session(1,2,3) as e:
            self.assertFalse(g.skip(1,2,4)); self.assertFalse(g.skip(9,2,3,True)); self.assertFalse(e.is_set())
    async def test_timeout_cleanup(self):
        g=SkipGate()
        with g.session(1,2,3) as e: self.assertFalse(await g.wait(e,.01))
        self.assertFalse(g.skip(1,2,3))
    async def test_independent(self):
        g=SkipGate()
        with g.session(1,2,3) as a, g.session(4,5,3) as b:
            g.skip(1,2,3); self.assertTrue(a.is_set()); self.assertFalse(b.is_set())
    async def test_result_unchanged(self):
        q=QueueStore(':memory:'); n=q.submit(1,3,'test'); q.approve(1,n)
        r=q.claim(1,lambda _: {'rank':'大吉'}); g=SkipGate()
        with g.session(1,n,3) as e: g.skip(1,n,3); await g.wait(e,1)
        self.assertEqual(r['result'],q.claim(1,lambda _: self.fail('reroll'))['result'])
        self.assertEqual(q.finish(1,n),1); self.assertEqual(q.finish(1,n),0)
