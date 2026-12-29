import time, uuid
class ReplayGuard:
 def __init__(self,db):
  self.db=db
  with db:
   db.execute('CREATE TABLE IF NOT EXISTS v26_send_intent(guild INTEGER, kind TEXT, key TEXT, PRIMARY KEY(guild,kind,key))')
   cols={r[1] for r in db.execute('PRAGMA table_info(v26_send_intent)')}
   for name,typ in [('marker','TEXT'),('created','INTEGER')]:
    if name not in cols: db.execute(f'ALTER TABLE v26_send_intent ADD COLUMN {name} {typ}')
 def reserve(self,g,k,key):
  with self.db: return self.db.execute('INSERT OR IGNORE INTO v26_send_intent(guild,kind,key,marker,created) VALUES(?,?,?,?,?)',(g,k,str(key),'omikuji-panel:'+uuid.uuid4().hex,int(time.time()))).rowcount==1
 def pending(self,g,k,key):
  return self.db.execute('SELECT marker,created FROM v26_send_intent WHERE guild=? AND kind=? AND key=?',(g,k,str(key))).fetchone()
 def clear(self,g,k,key):
  with self.db: self.db.execute('DELETE FROM v26_send_intent WHERE guild=? AND kind=? AND key=?',(g,k,str(key)))
 async def release(self,g,k,key,authorized,find,confirmed=False):
  if not confirmed or not authorized(): raise PermissionError('confirmation and administrator required')
  row=self.pending(g,k,key)
  if not row: return False
  if not row[0]: raise RuntimeError('legacy reservation requires offline inspection')
  if await find(*row) is not None: raise RuntimeError('existing message must be reconciled')
  if not authorized(): raise PermissionError('authorization changed')
  with self.db:
   return self.db.execute("DELETE FROM v26_send_intent WHERE guild=? AND kind=? AND key=? AND marker=? AND created=?",(g,k,str(key),*row)).rowcount==1
