from PIL import Image,ImageDraw
from animation import ROOT,CHARS
import math
from functools import lru_cache
ROOT.mkdir(exist_ok=True)

def mix(a,b,t):
 return tuple(round(x+(y-x)*max(0,min(1,t))) for x,y in zip(a,b))

def smooth(t):
 t=max(0,min(1,t)); return t*t*(3-2*t)

def star(d,x,y,r,col):
 d.polygon([(x,y-r),(x+r*.24,y-r*.24),(x+r,y),(x+r*.24,y+r*.24),(x,y+r),(x-r*.24,y+r*.24),(x-r,y),(x-r*.24,y-r*.24)],fill=col)

@lru_cache(maxsize=32)
def backdrop(char,mood):
 tint={'orca':(69,144,186),'demon':(173,55,88),'bear_a':(188,128,60),'bear_b':(144,87,191)}[char]
 top,bottom={'low':((35,45,67),(134,149,167)), 'mid':(mix(tint,(255,255,255),.7),(255,245,224)), 'high':(mix(tint,(255,218,163),.7),(255,247,213)), 'special':(mix(tint,(20,16,50),.40),mix(tint,(255,255,255),.72)), 'gold':((102,57,50),(255,215,119))}[mood]
 im=Image.new('RGB',(320,240)); d=ImageDraw.Draw(im)
 for y in range(240): d.line((0,y,320,y),fill=mix(top,bottom,y/239))
 for x,y,r in [(0,166,65),(64,178,70),(265,167,77),(319,170,62)]: d.ellipse((x-r,y-r,x+r,y+r),fill=mix(bottom,tint,.24))
 d.rectangle((0,184,320,240),fill=mix(bottom,(144,100,77),.35)); d.polygon([(0,207),(130,184),(190,184),(320,207),(320,240),(0,240)],fill=mix(bottom,(249,223,178),.55))
 for x in (62,246):
  d.rounded_rectangle((x,53,x+12,186),radius=3,fill=(131,48,44)); d.line((x+2,56,x+2,181),fill=(221,110,84),width=3)
 d.polygon([(35,38),(53,35),(267,35),(285,38),(280,46),(40,46)],fill=(87,39,43)); d.rounded_rectangle((43,46,277,56),radius=3,fill=(173,65,54)); d.rectangle((63,68,258,76),fill=(153,52,51))
 for x in (43,277):
  d.line((x,56,x,89),fill=(93,53,53),width=2); d.rounded_rectangle((x-9,87,x+9,111),radius=6,fill=(246,185,100),outline=(135,65,51),width=2); d.line((x-8,92,x+8,92),fill=(135,65,51),width=2)
 d.rounded_rectangle((5,5,314,234),radius=14,outline=mix(top,tint,.45),width=2); d.rounded_rectangle((9,9,310,230),radius=11,outline=mix(bottom,(255,255,255),.4),width=1)
 return im

for char in CHARS.values():
 for tier in (1,2,3):
  for variant in (('low','mid','high') if tier==1 else ('0','1','2')):
   frames=[]; seconds=tier*5
   for i in range(seconds*8):
    t=i/(seconds*8-1); phase=i/8; reveal=.08 if variant=='0' else .46 if variant=='1' else .72; power=smooth((t-reveal)/.13) if tier>1 else 0; glow=power>.02; gold=tier==3 and glow
    bg=(29,44,70) if variant=='low' else (255,232,218) if variant=='high' else (220,239,245)
    accent={'orca':'#398bc4','demon':'#a82946','bear_a':'#b98039','bear_b':'#8753bb'}[char]; accent='#e6ac37' if gold and char in ('orca','bear_a') else accent
    im=backdrop(char,variant if tier==1 else 'mid').copy()
    if tier>1 and variant=='2' and .35<t<reveal: im=Image.blend(im,backdrop(char,'low'),smooth((t-.35)/.10)*.85)
    if glow: im=Image.blend(im,backdrop(char,'gold' if tier==3 else 'special'),power*.92)
    d=ImageDraw.Draw(im)
    d.ellipse((105,174,215,193),fill='#c2a594')
    if glow:
     for k in range(12):
      a=k*math.pi/6+phase*.23; rr=45+78*power; x=160+int(rr*math.cos(a)); y=126+int(rr*.73*math.sin(a)); d.line((160+26*math.cos(a),126+20*math.sin(a),x,y),fill='#fbe6b3' if gold else accent,width=1+int(power*2))
     d.ellipse((84,69,236,181),outline='#f5d17d' if gold else accent,width=2+int(power*2)); d.ellipse((101,83,219,169),outline=accent,width=2)
    y=112+int(5*math.sin(phase*7)); x=160
    if char=='orca':
     d.polygon([(145,y-26),(157,y-65),(173,y-25)],fill=accent if gold else '#202d40'); d.polygon([(111,y+12),(77,y-8),(83,y+25)],fill='#202d40'); d.ellipse((100,y-35,220,y+43),fill=accent if gold else '#202d40'); d.ellipse((129,y+3,211,y+37),fill='white'); d.ellipse((175,y-20,199,y-8),fill='white'); d.ellipse((190,y-9,196,y-3),fill='#202d40')
    else:
     fur={'demon':'#e8b9a7','bear_a':'#b98760','bear_b':'#b28ad2'}[char]; fur=accent if gold and char=='bear_a' else fur
     for xx in (120,200):
      if char=='demon': d.polygon([(xx-13,y-25),(xx-7,y-65),(xx+15,y-28)],fill='#24202d')
      else: d.ellipse((xx-18,y-49,xx+18,y-13),fill=fur,outline='#59435b',width=2)
     d.rounded_rectangle((128,y+20,192,y+75),radius=12,fill='#292631' if char=='demon' else accent)
     d.ellipse((110,y-39,210,y+42),fill=fur,outline='#59435b',width=2)
     if char=='demon': d.pieslice((108,y-46,212,y+20),180,360,fill='#a72e45'); d.polygon([(115,y-18),(143,y-30),(128,y+2)],fill='#a72e45')
     for xx in (143,177): d.ellipse((xx-3,y-4,xx+3,y+3),fill='#302539')
     if variant=='low': d.arc((151,y+12,169,y+27),180,360,fill='#302539',width=2)
     else: d.arc((151,y+5,169,y+20),0,180,fill='#302539',width=2)
     if char=='bear_b' and glow: d.polygon([(139,y-40),(134,y-61),(150,y-51),(160,y-67),(171,y-51),(186,y-61),(181,y-40)],fill='#f4c64c')
    # Fortune paper rises; revival briefly falters before the final rise.
    rise=smooth((t-.50)/.26)
    if tier>1 and variant=='2': rise=.15*smooth((t-.28)/.12)*(1-smooth((t-.42)/.13)) if t<reveal else smooth((t-reveal)/.14)
    bx=160+int(6*math.sin(phase*12)*max(0,1-t*1.3))
    if rise>.02:
     py=181-int(45*rise); d.rounded_rectangle((148,py,172,193),radius=3,fill='#fff9e8',outline='#976c4a',width=2)
     for yy in range(py+8,min(181,py+28),6): d.line((153,yy,167,yy),fill=accent,width=1)
     if rise>.7: star(d,160,py+5,4,'#f4bd56' if gold else accent)
    d.polygon([(bx-23,181),(bx+23,181),(bx+19,215),(bx-19,215)],fill='#ab6b3a',outline='#693d28'); d.rounded_rectangle((bx-25,176,bx+25,185),radius=3,fill='#d69c57',outline='#693d28',width=2); d.rounded_rectangle((bx-13,190,bx+13,207),radius=4,fill='#ebbf7a',outline='#824b2c'); star(d,bx,198,5,accent)
    for k in range(7+int(12*power)):
     px=25+(k*43+i*2)%270; py=65+(k*29+i*3)%140
     if 95<px<225 and 78<py<214: continue
     if glow: star(d,px,py,3+(k%3)+int(power*2),'#ffe0a1' if gold else accent)
     elif char=='orca': d.arc((px,py,px+16,py+8),0,180,fill=accent,width=2)
     elif char=='bear_a': d.ellipse((px,py,px+7,py+7),fill=accent)
     else: d.polygon([(px,py-5),(px+4,py),(px,py+5),(px-4,py)],fill=accent)
    if gold and power>.6:
     for xx,yy in ((24,24),(295,24),(24,216),(295,216)): star(d,xx,yy,6+int(2*math.sin(phase*4)),'#ffdb80')
    frames.append(im.quantize(colors=64))
   suffix=variant; frames[0].save(ROOT/f'{char}_{tier}_{suffix}.gif',save_all=True,append_images=frames[1:],duration=[120,130]*(len(frames)//2),loop=0,optimize=True,disposal=2)
