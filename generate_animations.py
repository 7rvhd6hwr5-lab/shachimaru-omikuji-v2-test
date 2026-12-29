from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance
import math
import shutil
from animation import ROOT, CHARS

ART = Path(__file__).with_name('omikuji_art.png')

def smooth(t):
    t=max(0,min(1,t)); return t*t*(3-2*t)

def generate():
    ROOT.mkdir(exist_ok=True)
    sheet=Image.open(ART).convert('RGB')
    w,h=sheet.size
    for char in CHARS.values():
        if char == 'bear_b':
            for source in ROOT.glob('bear_a_*.gif'):
                shutil.copyfile(source, ROOT / source.name.replace('bear_a_', 'bear_b_', 1))
            continue
        row={'orca':0,'demon':1,'bear_a':2,'bear_b':2}[char]
        panels=[sheet.crop((round(c*w/3)+7,round(row*h/3)+7,round((c+1)*w/3)-7,round((row+1)*h/3)-7)).resize((320,320),Image.Resampling.LANCZOS) for c in range(3)]
        for tier in (1,2,3):
            for variant in (('low','mid','high') if tier==1 else ('0','1','2')):
                frames=[]; n=tier*25
                for i in range(n):
                    t=i/(n-1); reveal={'0':.12,'1':.48,'2':.72}.get(variant,1)
                    power=smooth((t-reveal)/.12) if tier>1 else 0
                    base=panels[0]
                    if tier>1: base=Image.blend(base,panels[tier-1],power)
                    elif variant=='high': base=ImageEnhance.Color(base).enhance(1.08)
                    if variant=='low': base=ImageEnhance.Brightness(base).enhance(.88)
                    if variant=='2' and .35<t<reveal: base=ImageEnhance.Brightness(base).enhance(1-.38*math.sin(math.pi*(t-.35)/(reveal-.35)))
                    zoom=1.025+.018*round(math.sin(t*math.pi*4)**2*3)/3
                    side=int(320/zoom); off=(320-side)//2
                    im=base.crop((off,off,off+side,off+side)).resize((320,320),Image.Resampling.BICUBIC)
                    d=ImageDraw.Draw(im)
                    for k in range(4+int(power*8)):
                        x=12+(k*73+i*2)%296; y=10+(k*43+i*3)%300
                        if 45<x<275 and 35<y<295: continue
                        r=2+int(power*3); col='#ffe9a3' if tier==3 else '#fff7e9'
                        d.polygon([(x,y-r),(x+1,y-1),(x+r,y),(x+1,y+1),(x,y+r),(x-1,y+1),(x-r,y),(x-1,y-1)],fill=col)
                    frames.append(im)
                atlas=Image.new('RGB',(320,320*len(frames[::5])))
                for j,frame in enumerate(frames[::5]): atlas.paste(frame,(0,j*320))
                palette=atlas.quantize(colors=128,method=Image.Quantize.MEDIANCUT)
                frames=[frame.quantize(palette=palette,dither=Image.Dither.NONE) for frame in frames]
                frames[0].save(ROOT/f'{char}_{tier}_{variant}.gif',save_all=True,append_images=frames[1:],duration=200,loop=0,optimize=True,disposal=1)

if __name__=='__main__': generate()
