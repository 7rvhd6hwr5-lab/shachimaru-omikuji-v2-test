from PIL import Image,ImageDraw
from animation import ROOT,CHARS,MODES
import math
ROOT.mkdir(exist_ok=True)
colors=['#3985bb','#a62c46','#b98550','#9254bd']
def frame(c,seconds,mode,mood,cue,t):
 p=t/(seconds*5); im=Image.new('RGB',(320,240),'#f7e8d7'); d=ImageDraw.Draw(im); col=colors[c]
 bg={'gold':'#ffe29a','special':'#f4d4ed','sad':'#b9c6d9','happy':'#ffe0e6','calm':'#e5efe8'}[mood]
 d.rectangle((0,0,320,240),fill=bg); d.rectangle((0,190,320,240),fill='#e1c6a5')
 d.rectangle((45,43,55,190),fill='#a33d39'); d.rectangle((265,43,275,190),fill='#a33d39'); d.rectangle((30,35,290,48),fill='#a33d39'); d.rectangle((40,60,280,68),fill='#a33d39')
 active=p>.35 if mode==1 else p>.7 if mode==2 else True
 y=int(112+5*math.sin(t*1.2)); x=160
 if active and cue!='なし':
  for k in range(12):
   a=k*math.pi/6+t*.13; rr=65+12*math.sin(t*.3+k); xx=x+rr*math.cos(a); yy=y+rr*math.sin(a); s=3 if cue=='チャンス' else 5 if cue=='激アツ' else 7
   d.polygon([(xx,yy-s),(xx+s,yy),(xx,yy+s),(xx-s,yy)],fill='#f6b92e' if cue=='確定' else col)
 if c==0:
  d.polygon([(116,y),(80,y-22),(84,y+12),(115,y+15)],fill='#202a39'); d.ellipse((105,y-38,213,y+36),fill='#202a39'); d.ellipse((135,y+2,207,y+32),fill='white'); d.ellipse((174,y-20,196,y-8),fill='white'); d.polygon([(145,y-32),(156,y-62),(170,y-32)],fill='#202a39'); eye=184
 elif c==1:
  d.polygon([(120,y+12),(95,y+69),(225,y+69),(200,y+12)],fill='#272332'); d.ellipse((116,y-42,204,y+39),fill='#f3c7ae'); d.pieslice((110,y-48,210,y+28),180,360,fill=col); d.polygon([(120,y-30),(103,y-65),(139,y-42)],fill='#272332'); d.polygon([(200,y-30),(217,y-65),(181,y-42)],fill='#272332'); eye=160
 else:
  for xx in (121,199): d.ellipse((xx-19,y-54,xx+19,y-16),fill=col)
  d.ellipse((110,y-40,210,y+45),fill=col); d.ellipse((140,y+3,180,y+31),fill='#f5d9b9'); eye=160
  if c==3: d.polygon([(138,y-42),(133,y-67),(151,y-55),(160,y-73),(170,y-55),(187,y-67),(182,y-42)],fill='#e9bd48')
 for xx in ([eye] if c==0 else [eye-19,eye+19]): d.ellipse((xx-3,y-8,xx+3,y-2),fill='#171923')
 d.arc((eye-9,y+3,eye+9,y+15),180 if mood=='sad' else 0,360 if mood=='sad' else 180,fill='#171923',width=2)
 bx=160+int(5*math.sin(t*2)); d.rounded_rectangle((bx-20,165,bx+20,202),radius=5,fill='#b87b43',outline='#73442d',width=2); d.rectangle((bx-23,163,bx+23,170),fill='#8b512f')
 return im
if __name__=='__main__':
 for c in range(4):
  for sec,modes,moods,cues in [(5,[0],['gold','sad','happy','calm'],['なし','チャンス','激アツ']),(10,range(3),['special'],['チャンス','激アツ','確定']),(15,range(3),['gold'],['確定'])]:
   for mode in modes:
    for mood in moods:
     for cue in cues:
      frames=[frame(c,sec,mode,mood,cue,t) for t in range(sec*5)]
      frames[0].save(ROOT/f'{c}_{sec}_{mode}_{mood}_{cue}.gif',save_all=True,append_images=frames[1:],duration=200,loop=0,optimize=True)
