import unittest
from PIL import Image
from animation import select,CHARS,MODES
from fortune_rules import RANKS
class AnimationTests(unittest.TestCase):
 def test_all_assets(self):
  for c in CHARS:
   for r in RANKS:
    for m in MODES if r.startswith('特殊') else ('通常',):
     p,s=select(c,r,m)
     with Image.open(p) as im:
      self.assertEqual(im.size,(320,240)); self.assertTrue(im.is_animated)
      total=0
      for i in range(im.n_frames):
       im.seek(i); total+=im.info['duration']
      self.assertEqual(total,s*1000)
     self.assertLess(p.stat().st_size,8*1024*1024)
 def test_invalid(self):
  with self.assertRaises(ValueError): select('シャチ','吉','復活')
