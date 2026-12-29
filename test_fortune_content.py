import json, random, tempfile, unittest, sqlite3
from stats_store import StatsStore
from collections import Counter
from pathlib import Path
from fortune_content import FortuneContent, recent_results, FIELDS, result_text
from fortune_rules import RANKS, SPECIAL
from queue_store import QueueStore
from header_store import header
from PIL import Image

class ContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.content=FortuneContent()
    def test_data_counts(self):
        for c,d in self.content.data.items():
            fields=[e for f in d['fields'].values() for p in f.values() for e in p]
            lines=fields+d['items']+d['start_lines']+d['result_lines']+[e for p in d['oracles'].values() for e in p]+[e for p in d['special_lines'].values() for e in p]
            self.assertEqual(len(lines)+len(d['colors']),1210,c)
            self.assertEqual(Counter(e['tone'] for e in lines),{'serious':580,'humor':580},c)
            self.assertEqual(len({e['text'] for e in lines}),1160,c)
            for f in d['fields'].values():
                for p in f.values(): self.assertEqual(Counter(e['tone'] for e in p),{'serious':10,'humor':10})
    def test_all_ranks(self):
        rng=random.Random(42)
        for c,names in SPECIAL.items():
            d=self.content.data[c]
            for rank in RANKS:
                for _ in range(10):
                    r=self.content.draw(c,names,rank,rng=rng)
                    self.assertEqual(r['rank_key'],rank)
                    self.assertEqual(r['character'],c)
                    self.assertEqual([f[0] for f in r['fields']],list(FIELDS))
                    for f,n,t in r['fields']:
                        self.assertIn(t,[e['text'] for e in d['fields'][f][str(max(n,1))]])
                        self.assertEqual(n==0,rank=='ドンマイ！！')
                    self.assertIn(r['oracle'],[e['text'] for e in d['oracles'][rank]])
                    self.assertIn(r['start_line'],[e['text'] for e in d['start_lines']]); self.assertIn(r['result_line'],[e['text'] for e in d['result_lines']])
                    if rank.startswith('特殊'):
                        self.assertIn(r['color'],d['special_pools'][rank]['colors']); self.assertIn(r['item'],d['special_pools'][rank]['items']); self.assertIn(r['special_line'],[e['text'] for e in d['special_lines'][rank]])
                        self.assertEqual(r['rank'],names[int(rank[-1])-1])
                    else:
                        self.assertIn(r['color'],d['colors']); self.assertIn(r['item'],[e['text'] for e in d['items']]); self.assertEqual(r['special_line'],'')
    def test_recent_and_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'q.db'; q=QueueStore(p)
            q.db.execute('CREATE TABLE v2_proxy_links(queue_id INTEGER PRIMARY KEY,proxy_id TEXT,member INTEGER)')
            d=sqlite3.connect(Path(tmp)/'draws.db'); d.execute('CREATE TABLE draws(id INTEGER PRIMARY KEY,guild INTEGER,user INTEGER,result TEXT)'); stats=StatsStore(d)
            rng=random.Random(22)
            def play(g,u,c,proxy=None):
                i=q.submit(g,u,'name',None,proxy); q.approve(g,i)
                def make(row):
                    prev=recent_results(d,q.db,g,u,i,c)
                    r=self.content.draw(c,SPECIAL[c],'吉',prev,rng)
                    for f,n,t in r['fields']:
                        self.assertNotIn(t,[v for x in prev[:5] for label,_,v in x['fields'] if label==f])
                    self.assertNotIn(r['oracle'],[x['oracle'] for x in prev[:10]])
                    return r
                row=q.claim(g,make); self.assertEqual(q.claim(g,lambda _: self.fail('reroll'))['result'],row['result']); 
                with d:
                    num=d.execute('INSERT INTO draws(guild,user,result) VALUES (?,?,?)',(g,u,row['result'])).lastrowid
                    stats.record(g,num,u,json.loads(row['result']),proxy)
                q.finish(g,i)
                return i
            for _ in range(14): play(1,11,'シャチ')
            self.assertEqual(len(recent_results(d,q.db,1,11,999,'シャチ')),10)
            for g,u,c in [(2,11,'シャチ'),(1,12,'シャチ'),(1,11,'魔王')]: self.assertEqual(recent_results(d,q.db,g,u,999,c),[])
            i=play(1,99,'シャチ',('m',11)); self.assertEqual(len(recent_results(d,q.db,1,99,i,'シャチ')),10)
            i=play(1,99,'シャチ',('guest',None)); self.assertEqual(len(recent_results(d,q.db,1,99,i,'シャチ')),1)
            self.assertEqual(recent_results(d,q.db,1,99,999,'シャチ'),[])
            q.db.close(); q=QueueStore(p); self.assertEqual(len(recent_results(d,q.db,1,11,999,'シャチ')),10); q.db.close(); d.close()
    def test_legacy_lines(self): self.assertEqual(result_text({'rank':'吉'}),'')
    def test_headers(self):
        font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
        if not Path(font).exists(): self.skipTest('local Japanese fallback font unavailable')
        for c,names in SPECIAL.items():
            for rank in RANKS:
                r=self.content.draw(c,names,rank,rng=random.Random(1)); im=Image.open(header(r,c,font)); self.assertEqual(im.size,(1125,480)); self.assertEqual(im.mode,'RGBA')
if __name__=='__main__': unittest.main()
