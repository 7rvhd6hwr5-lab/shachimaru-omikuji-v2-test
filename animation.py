from pathlib import Path
import random
ROOT=Path(__file__).with_name('animations')
CHARS={'シャチ':'orca','魔王':'demon','熊A':'bear_a','熊B':'bear_b'}
MODES=('通常','昇格','復活')
def select(character,rank,mode='ランダム',rng=random):
    tier=3 if rank=='特殊3' else 2 if rank in ('特殊1','特殊2') else 1
    if mode=='ランダム': mode=rng.choice(MODES) if tier>1 else '通常'
    if mode not in MODES: raise ValueError('invalid mode')
    if tier==1 and mode!='通常': raise ValueError('通常結果では特殊演出を指定できません')
    mood='low' if rank in ('凶','大凶','ドンマイ！！') else 'high' if rank in ('大大吉','大吉') else 'mid'
    suffix=mood if tier==1 else str(MODES.index(mode))
    return ROOT/f'{CHARS[character]}_{tier}_{suffix}.gif', {1:5,2:10,3:15}[tier]
