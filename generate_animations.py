from PIL import Image,ImageDraw
from animation import ROOT,CHARS
import math
ROOT.mkdir(exist_ok=True)
for char in CHARS.values():
 for tier in (1,2,3):
  for variant in (('low','mid','high') if tier==1 else ('0','1','2')):
   frames=[]; seconds=tier*5
   for i in range(seconds*8):
    t=i/(seconds*8-1); phase=i/8; glow=tier>1 and (variant=='0' or t>(.45 if variant=='1' else .72)); gold=tier==3 and glow
    bg=(29,44,70) if variant=='low' else (255,232,218) if variant=='high' else (220,239,245)
    accent={'orca':'#398bc4','demon':'#a82946','bear_a':'#b98039','bear_b':'#8753bb'}[char]; accent='#e6ac37' if gold and char in ('orca','bear_a') else accent
    im=Image.new('RGB',(320,240),bg); d=ImageDraw.Draw(im)
    d.rounded_rectangle((12,12,308,228),radius=20,outline=accent,width=3)
    d.rectangle((46,44,274,53),fill='#a84740'); d.rectangle((65,53,76,184),fill='#a84740'); d.rectangle((244,53,255,184),fill='#a84740'); d.rectangle((40,32,280,42),fill='#763b3b')
    if glow:
     for k in range(12):
      a=k*math.pi/6+phase*.4; x=160+int(100*math.cos(a)); y=126+int(80*math.sin(a)); d.line((160,126,x,y),fill=accent,width=3)
     d.ellipse((84,55,236,207),outline=accent,width=4)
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
    bx=160+int(9*math.sin(phase*12)); d.rounded_rectangle((bx-17,175,bx+17,211),radius=5,fill='#bd8447',outline='#704329',width=2); d.line((bx,175,bx+int(9*math.sin(phase*9)),161),fill='#d9ac62',width=4)
    for k in range(7):
     px=25+(k*43+i*2)%270; py=65+(k*29+i*3)%140
     if char=='orca': d.arc((px,py,px+16,py+8),0,180,fill=accent,width=2)
     elif char=='bear_a': d.ellipse((px,py,px+7,py+7),fill=accent)
     else: d.polygon([(px,py-5),(px+4,py),(px,py+5),(px-4,py)],fill=accent)
    frames.append(im.quantize(colors=48))
   suffix=variant; frames[0].save(ROOT/f'{char}_{tier}_{suffix}.gif',save_all=True,append_images=frames[1:],duration=[120,130]*(len(frames)//2),loop=0,optimize=True,disposal=2)
