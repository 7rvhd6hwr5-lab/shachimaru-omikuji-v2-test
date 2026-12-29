import json, uuid
from fortune_rules import SPECIAL,RANKS
class ExtensionStore:
 def __init__(self,db):
  self.db=db
  with db:
   db.execute('CREATE TABLE IF NOT EXISTS v2_names(guild INTEGER, character TEXT, names TEXT, PRIMARY KEY(guild,character))')
   db.execute('CREATE TABLE IF NOT EXISTS v2_proxy(id TEXT PRIMARY KEY,guild INTEGER,name TEXT,member INTEGER)')
   db.execute('CREATE TABLE IF NOT EXISTS v2_header_status(guild INTEGER,draw_id INTEGER,status TEXT,PRIMARY KEY(guild,draw_id))')
 def names(self,g,c):
  r=self.db.execute('SELECT names FROM v2_names WHERE guild=? AND character=?',(g,c)).fetchone()
  return tuple(json.loads(r[0])) if r else SPECIAL[c]
 def rename(self,g,c,names):
  if c not in SPECIAL or len(names)!=3 or len(set(names))!=3 or any(not n.strip() or len(n)>20 for n in names): raise ValueError('異なる名称を3つ、各20文字以内で指定してください')
  with self.db: self.db.execute('INSERT OR REPLACE INTO v2_names VALUES (?,?,?)',(g,c,json.dumps(names,ensure_ascii=False)))
 def reset(self,g,c):
  with self.db: self.db.execute('DELETE FROM v2_names WHERE guild=? AND character=?',(g,c))
 def proxy(self,g,name,member=None,prior=None):
  if prior:
   r=self.db.execute('SELECT id,name,member FROM v2_proxy WHERE guild=? AND id=?',(g,prior)).fetchone()
   if not r: raise ValueError('対象なし')
   return tuple(r)
  if not name.strip() or len(name)>80: raise ValueError('名前は1〜80文字')
  if member:
   r=self.db.execute('SELECT id,name,member FROM v2_proxy WHERE guild=? AND member=?',(g,member)).fetchone()
   if r: return tuple(r)
  key=uuid.uuid4().hex
  with self.db: self.db.execute('INSERT INTO v2_proxy VALUES (?,?,?,?)',(key,g,name,member))
  return key,name,member
 def status(self,g,n,status):
  if status not in ('generated','issued'): raise ValueError('不正な状態')
  with self.db:
   if not self.db.execute('SELECT 1 FROM draws WHERE guild=? AND id=?',(g,n)).fetchone(): raise ValueError('履歴なし')
   if status=='issued' and not self.db.execute('SELECT 1 FROM v2_header_status WHERE guild=? AND draw_id=?',(g,n)).fetchone(): raise ValueError('未生成')
   self.db.execute("INSERT INTO v2_header_status VALUES (?,?,?) ON CONFLICT(guild,draw_id) DO UPDATE SET status=CASE WHEN v2_header_status.status='issued' THEN 'issued' ELSE excluded.status END",(g,n,status))
