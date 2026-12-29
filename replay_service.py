import asyncio, time, uuid
from history_search import HistorySearch
from message_store import MessageStore

class ReplayService:
 def __init__(self,db,active,clock=time.time):
  self.db,self.active,self.clock=db,active,clock
  self.store=MessageStore(db); self.locks={}
  with db:
   db.execute('CREATE TABLE IF NOT EXISTS v26_replay_pending(guild INTEGER, draw INTEGER, channel INTEGER, marker TEXT, created INTEGER, PRIMARY KEY(guild,draw))')
   db.execute('CREATE TABLE IF NOT EXISTS v26_replay_rate(guild INTEGER, actor INTEGER, at REAL, PRIMARY KEY(guild,actor))')
 async def publish(self,g,actor,d,c,admin,send,find):
  async with self.locks.setdefault(g,asyncio.Lock()):
   if not self.active(g): raise PermissionError('inactive')
   rows=HistorySearch(self.db).search(g,actor,admin=admin,draw=d)
   if not rows: raise PermissionError('draw unavailable')
   existing=self.store.get(g,'history',d)
   if existing:
    if existing[0]!=c: raise RuntimeError("履歴チャンネル変更済み")
    return existing[1]
   pending=self.db.execute('SELECT channel,marker,created FROM v26_replay_pending WHERE guild=? AND draw=?',(g,d)).fetchone()
   if pending:
    if pending[0]!=c: raise RuntimeError("履歴チャンネル変更済み")
    m=await find(*pending)
    if m is None: raise RuntimeError('投稿結果不明')
    if not self.active(g): raise PermissionError('inactive')
    return self.finish(g,d,pending[0],m,pending[2])
   now=self.clock(); rate=self.db.execute('SELECT at FROM v26_replay_rate WHERE guild=? AND actor=?',(g,actor)).fetchone()
   if rate and now-rate[0]<10: raise ValueError('10秒後に再試行してください')
   marker='omikuji-replay:'+uuid.uuid4().hex
   with self.db:
    self.db.execute('INSERT INTO v26_replay_pending VALUES(?,?,?,?,?)',(g,d,c,marker,int(now)))
    self.db.execute('INSERT OR REPLACE INTO v26_replay_rate VALUES(?,?,?)',(g,actor,now))
   if not self.active(g): raise PermissionError("inactive")
   m=await send(rows[0],marker)
   return self.finish(g,d,c,m,int(now))
 def finish(self,g,d,c,m,created):
  self.store.bind(g,'history',d,c,m,created)
  with self.db: self.db.execute('DELETE FROM v26_replay_pending WHERE guild=? AND draw=?',(g,d))
  return m
 async def reconcile(self,g,find):
  async with self.locks.setdefault(g,asyncio.Lock()):
   if not self.active(g): return
   for d,c,marker,created in self.db.execute('SELECT draw,channel,marker,created FROM v26_replay_pending WHERE guild=?',(g,)).fetchall():
    m=await find(c,marker,created)
    if not self.active(g): return
    if m is not None: self.finish(g,d,c,m,created)
