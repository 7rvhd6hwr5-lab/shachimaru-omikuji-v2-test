import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import animation
from skip_store import SkipGate

class NaroAnimationTests(unittest.TestCase):
    def test_fallback_and_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            frames=[Image.new("RGB",(8,8),(i*20,0,0)) for i in range(9)]
            frames[0].save(root/"naro_normal.gif",save_all=True,append_images=frames[1:],duration=350)
            with patch.object(animation,"ROOT",root):
                for rank in ("吉","特殊1","特殊2","特殊3"):
                    asset,seconds=animation.select("なろ",rank)
                    self.assertEqual(asset.name,"naro_normal.gif")
                    self.assertAlmostEqual(seconds,3.15)
                frames[0].save(root/"naro_special2.gif",duration=500)
                self.assertEqual(animation.select("なろ","特殊2")[0].name,"naro_special2.gif")
                self.assertEqual(animation.select("シャチ","吉")[0].name,"orca_1_mid.gif")

class SkipTests(unittest.IsolatedAsyncioTestCase):
    async def test_isolation(self):
        gate=SkipGate()
        with gate.session(1,2,3) as event:
            self.assertFalse(gate.skip(2,2,3))
            self.assertFalse(gate.skip(1,2,4))
            self.assertTrue(gate.skip(1,2,3))
            self.assertTrue(await gate.wait(event,3.15))
        self.assertFalse(gate.skip(1,2,3))

if __name__=="__main__":
    unittest.main()
