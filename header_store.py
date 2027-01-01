from display_rank import visible_rank
"""Transparent header renderer and guild-scoped distribution state. Caller authorizes operations."""
import io, os, math, sqlite3, json
from functools import lru_cache
from threading import local
_font_local = local()
def _font(path, index, sz):
    return ImageFont.truetype(path,sz,index=index)
from PIL import Image, ImageDraw, ImageFont
FIELDS=['総合運','恋愛運','金運','仕事運','健康運','推し運','ガチャ運']
def header(r, character='シャチ丸', font_path=None):
    im=Image.new('RGBA',(1125,480)); d=ImageDraw.Draw(im)
    path=font_path or os.getenv('FONT_PATH','/usr/local/share/fonts/MochiyPopOne-Regular.ttf')
    if not hasattr(_font_local, "cache"):
        _font_local.cache=lru_cache(maxsize=64)(_font)
    index=int(os.getenv("FONT_INDEX","0"))
    def load_font(sz):
        return _font_local.cache(path,index,sz)
    def put(s,x,y,w,h,size,center=False):
        for sz in range(size,9,-1):
            font=load_font(sz)
            lines=[]
            for p in str(s).split('\n'):
                line=''
                for c in p:
                    if line and d.textlength(line+c,font=font)>w-4: lines.append(line); line=''
                    line+=c
                lines.append(line)
            pitch=sz+5
            if len(lines)*pitch<=h and all(d.textlength(l,font=font)<=w-4 for l in lines): break
        else: raise ValueError('ヘッダーの文字が収まりません')
        for i,l in enumerate(lines): d.text((x+w/2 if center else x+2,y+i*pitch),l,font=font,fill='black',anchor='mt' if center else 'lt')
    fields=r['fields']
    if [f[0] for f in fields]!=FIELDS: raise ValueError('運勢項目が不正です')
    rank=visible_rank(r)
    if rank: put(rank,338,15,449,55,36,True)
    for i,(label,n,msg) in enumerate(fields):
        if not isinstance(n,int) or not 0<=n<=5: raise ValueError('星数が不正です')
        x=18 if i<5 else 825; y=90+(i if i<5 else i-5)*73
        put(label,x,y,140,29,23)
        for j in range(5):
            pts=[(x+145+j*25+math.cos(-math.pi/2+k*math.pi/5)*10*(1 if k%2==0 else .43),y+13+math.sin(-math.pi/2+k*math.pi/5)*10*(1 if k%2==0 else .43)) for k in range(10)]
            d.polygon(pts,fill='black' if j<n else None,outline='black',width=2)
        put(msg,x,y+30,282,43,19)
    for i,(label,key) in enumerate([('ラッキーカラー','color'),('ラッキーアイテム','item')]):
        put(label,825,255+i*85,282,29,23); put(r[key],825,285+i*85,282,50,21)
    put(character+'からのお告げ',340,190,445,40,28,True)
    put(r['oracle'],340,245,445,220,30,True)
    out=io.BytesIO(); im.save(out,'PNG'); out.seek(0); return out

class HeaderStore:
    def __init__(self,path):
        self.db=sqlite3.connect(path,timeout=10)
        self.db.execute('CREATE TABLE IF NOT EXISTS v2_headers(guild INTEGER, draw_id TEXT, png BLOB NOT NULL, issued INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(guild,draw_id))')
        self.db.commit()
    def status(self,guild,draw_id):
        row=self.db.execute('SELECT issued FROM v2_headers WHERE guild=? AND draw_id=?',(guild,str(draw_id))).fetchone()
        return '未生成' if row is None else '配布済み' if row[0] else '生成済み・未配布'
    def generate(self,guild,draw_id,character='シャチ丸',font_path=None):
        args=(guild,str(draw_id))
        row=self.db.execute('SELECT png FROM v2_headers WHERE guild=? AND draw_id=?',args).fetchone()
        if row: return row[0]
        row=self.db.execute('SELECT payload FROM v2_history WHERE guild=? AND draw_id=?',args).fetchone()
        if not row: raise LookupError('抽選履歴がありません')
        png=header(json.loads(row[0]),character,font_path).getvalue()
        with self.db: self.db.execute('INSERT OR IGNORE INTO v2_headers(guild,draw_id,png) VALUES(?,?,?)',(*args,png))
        return self.db.execute('SELECT png FROM v2_headers WHERE guild=? AND draw_id=?',args).fetchone()[0]
    def mark_issued(self,guild,draw_id):
        with self.db: return bool(self.db.execute('UPDATE v2_headers SET issued=1 WHERE guild=? AND draw_id=?',(guild,str(draw_id))).rowcount)
    def close(self): self.db.close()
