from display_rank import visible_rank
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
from threading import local
_font_local = local()
from io import BytesIO

def font(size,bold=False):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSerifCJK-'+('Bold' if bold else 'Regular')+'.ttc',size,index=0)

def render_result(r, name='', number=None, test=False):
    if not hasattr(_font_local, "cache"):
        _font_local.cache=lru_cache(maxsize=64)(font)
    cached_font=_font_local.cache
    W=1024; ink='#25211e'; red='#b32620'; paper='#fffaf0'
    im=Image.new('RGB',(W,3000),paper); d=ImageDraw.Draw(im)
    def fit(s, box, size, color=ink, bold=False, center=True):
        s=str(s); x0,y0,x1,y1=box
        while size>=1:
            f=cached_font(size,bold)
            l,t,r,b=d.textbbox((0,0),s,font=f)
            if r-l<=x1-x0-2 and b-t<=y1-y0-2: break
            size-=1
        else: raise ValueError('text cannot fit')
        x=(x0+x1-l-r)//2 if center else x0-l+1
        y=(y0+y1-t-b)//2
        bounds=d.textbbox((x,y),s,font=f)
        assert bounds[0]>=x0 and bounds[1]>=y0 and bounds[2]<=x1 and bounds[3]<=y1
        d.text((x,y),s,font=f,fill=color)
    def center(s,y,size,color=ink,bold=False):
        fit(s,(62,y,962,y+size+8),size,color,bold)
    def wrap(s,width,f):
        lines=[]
        for paragraph in str(s).split('\n'):
            line=''
            for ch in paragraph:
                l,t,r,b=d.textbbox((0,0),line+ch,font=f)
                if line and r-l>width-4: lines.append(line); line=''
                line+=ch
            lines.append(line)
        return lines
    center('おみくじ',52,58,bold=True)
    rank=visible_rank(r)
    if rank:
        d.rectangle((100,125,924,280),outline=red,width=4)
        fit(rank,(124,141,900,264),110,red,True)
    center(('TEST / ' if test else '')+str(name)+('  /  #'+str(number) if number is not None else ''),300 if rank else 135,28)
    y=355 if rank else 190
    for label,n,desc in r['fields']:
        fit(label,(75,y,575,y+52),38,bold=True,center=False)
        fit('★'*n+'☆'*(5-n),(600,y,949,y+52),38,red,center=False)
        y+=60
        for line in wrap(desc,870,cached_font(32)):
            fit(line,(77,y,947,y+42),32,center=False); y+=44
        y+=12; d.line((70,y,954,y),fill=red,width=2); y+=20
    for x,label,value in [(65,'ラッキーカラー',r['color']),(525,'ラッキーアイテム',r['item'])]:
        fit(label,(x,y,x+430,y+40),28,red,True)
        for j,line in enumerate(wrap(value,420,cached_font(32,True))):
            fit(line,(x,y+45+j*44,x+430,y+87+j*44),32,bold=True)
    y+=45+44*max(len(wrap(r[k],420,cached_font(32,True))) for k in ('color','item'))+24
    for label,value in [({'シャチ':'シャチ丸','熊B':'らべあ'}.get(r.get('character'),r.get('character','シャチ丸'))+'のお告げ',r['oracle'])]:
        center(label,y,32,red,True); y+=49
        for line in wrap(value,870,cached_font(38,True)):
            center(line,y,38,bold=True); y+=53
        y+=24
    for line in wrap('\n'.join(r[k] for k in ('result_line','special_line') if r.get(k)),870,cached_font(28)):
        if line: center(line,y,28); y+=40
    if y+40>im.height: raise ValueError('result image too long')
    im=im.crop((0,0,W,y+40)); d=ImageDraw.Draw(im); d.rectangle((22,22,W-23,im.height-23),outline=red,width=5)
    out=BytesIO(); im.save(out,'PNG',compress_level=3); out.seek(0); return out
