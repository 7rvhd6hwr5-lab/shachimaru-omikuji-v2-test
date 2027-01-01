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
    def center(s,y,size,color=ink,bold=False):
        f=cached_font(size,bold)
        while d.textlength(str(s),font=f)>900 and size>12:
            size-=2; f=cached_font(size,bold)
        d.text((512,y),str(s),font=f,fill=color,anchor='mt')
    def wrap(s,width,f):
        lines=[]
        for paragraph in str(s).split('\n'):
            line=''
            for ch in paragraph:
                if line and d.textlength(line+ch,font=f)>width: lines.append(line); line=''
                line+=ch
            lines.append(line)
        return lines
    center('おみくじ',52,58,bold=True)
    rank=visible_rank(r)
    if rank:
        center(rank,145,110,red,True)
        d.rectangle((100,125,924,280),outline=red,width=4)
    center(('TEST / ' if test else '')+str(name)+('  /  #'+str(number) if number is not None else ''),300 if rank else 135,28)
    y=355 if rank else 190
    for label,n,desc in r['fields']:
        d.text((75,y),label,font=cached_font(38,True),fill=ink)
        d.text((600,y),'★'*n+'☆'*(5-n),font=cached_font(38),fill=red)
        y+=60
        for line in wrap(desc,870,cached_font(32)):
            d.text((77,y),line,font=cached_font(32),fill=ink); y+=44
        y+=12; d.line((70,y,954,y),fill=red,width=2); y+=20
    for x,label,value in [(65,'ラッキーカラー',r['color']),(525,'ラッキーアイテム',r['item'])]:
        d.text((x+215,y),label,font=cached_font(28,True),fill=red,anchor='mt')
        for j,line in enumerate(wrap(value,420,cached_font(32,True))):
            d.text((x+215,y+45+j*44),line,font=cached_font(32,True),fill=ink,anchor='mt')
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
