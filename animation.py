from pathlib import Path
import random
ROOT=Path(__file__).with_name('animations')
CHARS={'シャチ':'orca','魔王':'demon','熊A':'bear_a','熊B':'bear_b'}
MODES=('通常','昇格','復活')
def select(character,rank,mode='ランダム',rng=random):
    if character=='なろ':
        from PIL import Image
        if mode not in (*MODES, 'ランダム'):
            raise ValueError('invalid mode')
        # Special assets can be installed later without changing lottery rules.
        base=ROOT/'naro_normal.gif'
        special=ROOT/({'特殊1':'naro_special1.gif','特殊2':'naro_special2.gif','特殊3':'naro_special3.gif'}.get(rank,'naro_normal.gif'))
        asset=special if special.is_file() else base
        with Image.open(asset) as gif:
            duration=0
            for frame in range(gif.n_frames):
                gif.seek(frame)
                duration+=gif.info.get('duration',350)
        return asset, duration/1000
    tier={'特殊1':2,'特殊2':4,'特殊3':3}.get(rank,1)
    if mode=='ランダム': mode=rng.choice(MODES) if tier>1 else '通常'
    if mode not in MODES: raise ValueError('invalid mode')
    if tier==1 and mode!='通常': raise ValueError('通常結果では特殊演出を指定できません')
    mood='low' if rank in ('凶','大凶','ドンマイ！！') else 'high' if rank in ('大大吉','大吉') else 'mid'
    suffix=mood if tier==1 else str(MODES.index(mode))
    return ROOT/f'{CHARS[character]}_{tier}_{suffix}.gif', {1:5,2:10,3:15,4:10}[tier]
