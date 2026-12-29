"""Persistent panel settings and access checks, independent of Discord."""
class PanelCore:
 def __init__(self,store,licenses):
  self.store,self.licenses=store,licenses; self.db=store.db
  with self.db:
   self.db.execute('CREATE TABLE IF NOT EXISTS v26_panels(guild INTEGER, kind TEXT, channel INTEGER NOT NULL, message INTEGER NOT NULL UNIQUE, PRIMARY KEY(guild,kind))')
 def settings(self,g):
  r=self.db.execute('SELECT accepting,approval FROM v26_config WHERE guild=?',(g,)).fetchone(); return tuple(map(bool,r)) if r else (True,True)
 def toggle(self,g,key):
  if key not in ('accepting','approval'): raise ValueError('invalid setting')
  with self.db:
   self.db.execute('INSERT OR IGNORE INTO v26_config(guild) VALUES(?)',(g,)); self.db.execute(f'UPDATE v26_config SET {key}=1-{key} WHERE guild=?',(g,))
  return self.settings(g)
 def bind(self,g,k,c,m):
  row=self.store.get(g,k)
  if k not in ('draw','history','admin') or not row or row[0]!=c: raise ValueError('channel mismatch')
  with self.db: self.db.execute('INSERT INTO v26_panels VALUES(?,?,?,?) ON CONFLICT(guild,kind) DO UPDATE SET channel=excluded.channel,message=excluded.message',(g,k,c,m))
 def panel(self,g,k): return self.db.execute('SELECT channel,message FROM v26_panels WHERE guild=? AND kind=?',(g,k)).fetchone()
 def allowed(self,g,k,c,m,actor,owner,roles):
  if not g or not self.licenses.active(g): return False
  row=self.panel(g,k); ch=self.store.get(g,k)
  return bool(row and tuple(row)==(c,m) and ch and ch[0]==c and (k!='admin' or self.licenses.is_admin(actor,g,owner,roles)))
