"""Character content selection. No writes; confirmed results are persisted by QueueStore."""
import json, random
from pathlib import Path
from fortune_rules import RANKS, SPECIAL, choose_rank

FIELDS=('総合運','恋愛運','金運','仕事運','健康運','推し運','ガチャ運')
BASE=dict(zip(RANKS,(5,4,4,3,3,2,2,1,1,4,5,5)))

class FortuneContent:
    def __init__(self, path=None):
        self.data=json.loads(Path(path or Path(__file__).with_name('fortunes.json')).read_text(encoding='utf-8'))
        if set(self.data)!=set(SPECIAL): raise ValueError('character data mismatch')
        for c,d in self.data.items():
            if set(d['fields'])!=set(FIELDS) or set(d['oracles'])!=set(RANKS): raise ValueError(f'{c}: missing fields or ranks')
            if any(set(v)!=set('12345') or any(len(p)!=20 for p in v.values()) for v in d['fields'].values()): raise ValueError(f'{c}: invalid star pools')
            if [len(d[k]) for k in ('colors','items','start_lines','result_lines')]!=[50,150,30,50] or sum(map(len,d['oracles'].values()))!=200: raise ValueError(f'{c}: invalid counts')
            if set(d['special_lines'])!=set(RANKS[-3:]) or set(d['special_pools'])!=set(RANKS[-3:]) or any(len(p)!=10 for p in d['special_lines'].values()): raise ValueError(f'{c}: invalid specials')

    @staticmethod
    def pick(entries, recent=(), rng=random):
        # Prefer unused text first. If exhausted, relax oldest exclusions first.
        recent=list(recent)
        while True:
            pool=[e for e in entries if e['text'] not in recent]
            if pool: break
            if not recent: raise ValueError('empty text pool')
            recent.pop()
        tone=rng.choice(sorted({e['tone'] for e in pool}))
        return rng.choice([e['text'] for e in pool if e['tone']==tone])

    def draw(self, char, names, forced=None, recent=(), rng=random):
        rank=forced or choose_rank(rng)
        d=self.data[char]; recent=list(recent)
        fields=[]
        for f in FIELDS:
            n=0 if rank=='ドンマイ！！' else max(1,min(5,BASE[rank]+rng.choice([-1,0,0,1])))
            previous=[t for r in recent[:5] for label,_,t in r.get('fields',[]) if label==f]
            # Keep the existing zero-star display; there is no zero-star text bank.
            fields.append((f,n,self.pick(d['fields'][f][str(max(1,n))],previous,rng)))
        special=rank in RANKS[-3:]
        color=rng.choice(d['special_pools'][rank]['colors'] if special else d['colors'])
        item=rng.choice(d['special_pools'][rank]['items']) if special else self.pick(d['items'],rng=rng)
        return dict(rank=names[int(rank[-1])-1] if special else rank,rank_key=rank,character=char,fields=fields,color=color,item=item,
                    oracle=self.pick(d['oracles'][rank],[r.get('oracle') for r in recent[:10]],rng),
                    start_line=self.pick(d['start_lines'],rng=rng),result_line=self.pick(d['result_lines'],rng=rng),
                    special_line=self.pick(d['special_lines'][rank],rng=rng) if special else '')

def recent_results(db,queue_db,guild,requester,qid,char):
    """Attributed history ordered by actual draw order, not request order."""
    proxy=queue_db.execute('SELECT proxy_id,member FROM v2_proxy_links WHERE queue_id=?',(qid,)).fetchone()
    subject=f'discord:{requester}' if proxy is None else (f'discord:{proxy[1]}' if proxy[1] is not None else f'guest:{proxy[0]}')
    rows=db.execute('''SELECT d.result FROM v2_stats_links s JOIN draws d ON d.id=s.draw_id AND d.guild=s.guild
        WHERE s.guild=? AND s.subject=? AND s.character=? ORDER BY d.id DESC LIMIT 10''',(guild,subject,char))
    return [json.loads(r[0]) for r in rows]

def result_text(r):
    return '\n'.join(x for x in (r.get('result_line'),r.get('special_line')) if x)
