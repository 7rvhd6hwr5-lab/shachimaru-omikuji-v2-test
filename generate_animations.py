from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageSequence
import math, shutil
from animation import ROOT

def generate():
    ROOT.mkdir(exist_ok=True)
    for char in ('orca','demon','bear_a'):
        with Image.open(Path(__file__).with_name(f'normal_{char}.gif')) as src:
            seq=[(f.convert('RGB'),f.info.get('duration',100)) for f in ImageSequence.Iterator(src)]
        total=sum(d for _,d in seq)
        def pose(t):
            for im,d in seq:
                if t<d:return im.copy()
                t-=d
            return seq[-1][0].copy()
        for tier in (1,2,4,3):
            for v in (('low','mid','high') if tier==1 else ('0','1','2')):
                frames=[]; n={1:25,2:50,4:50,3:75}[tier]
                for i in range(n):
                    t=i/(n-1); p=min(.999,t*(1.35 if tier>1 else 1)); im=pose(p*total)
                    onset={'0':.12,'1':.48,'2':.72,'low':1,'mid':.5,'high':.25}[v]
                    power=max(0,min(1,(t-onset)/.18))*(.35 if tier==1 else .55 if tier==2 else .85 if tier==4 else 1)
                    if v=='2' and .42<t<.72: im=ImageEnhance.Brightness(im).enhance(1-.45*math.sin(math.pi*(t-.42)/.30))
                    color=(255,218,105) if tier==3 else {'orca':(110,210,255),'demon':(255,100,120),'bear_a':(255,195,100)}[char]
                    im=Image.blend(im,Image.new('RGB',im.size,color),power*.13)
                    draw=ImageDraw.Draw(im)
                    for k in range(int(power*18)):
                        x=8+(k*73+i*3)%304;y=8+(k*43+i*5)%304
                        if 48<x<272 and 45<y<290:continue
                        r=2+int(power*3);draw.polygon([(x,y-r),(x+1,y-1),(x+r,y),(x+1,y+1),(x,y+r),(x-1,y+1),(x-r,y),(x-1,y-1)],fill=color)
                    if tier==4 and power>0:
                        for j in range(3):
                            r=int(25+((i*9+j*43)%190))
                            draw.arc((160-r,160-r,160+r,160+r), i*13+j*120, i*13+j*120+75, fill=color,width=3)
                    frames.append(im)
                sample=frames[::5]; atlas=Image.new('RGB',(320,320*len(sample)))
                for j,f in enumerate(sample):atlas.paste(f,(0,j*320))
                pal=atlas.quantize(colors=128); fs=[f.quantize(palette=pal,dither=Image.Dither.NONE) for f in frames]
                fs[0].save(ROOT/f'{char}_{tier}_{v}.gif',save_all=True,append_images=fs[1:],duration=200,loop=0,optimize=True,disposal=1)
    for p in ROOT.glob('bear_a_*.gif'):shutil.copyfile(p,ROOT/p.name.replace('bear_a_','bear_b_',1))
if __name__=='__main__':generate()
