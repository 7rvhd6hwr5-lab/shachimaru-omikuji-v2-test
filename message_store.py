"""Persistent display registry; never deletes draw records."""
import time
class MessageStore:
 def __init__(self,db):
  self.db=db
  with db:
   db.execute('CREATE TABLE IF NOT EXISTS v26_messages(guild INTEGER, kind TEXT, draw INTEGER, channel INTEGER, message INTEGER UNIQUE, expires INTEGER, PRIMARY KEY(guild,kind,draw))')
 def bind(self,g,k,d,c,m,now=None):
  if k not in ('result','history') or min(g,d,c,m)<=0: raise ValueError('invalid message')
  with self.db:
   self.db.execute('INSERT INTO v26_messages VALUES(?,?,?,?,?,?) ON CONFLICT(guild,kind,draw) DO NOTHING',(g,k,d,c,m,None if k=='result' else int(time.time() if now is None else now)+3600))
  return self.get(g,k,d)
 def get(self,g,k,d):
  return self.db.execute('SELECT channel,message,expires FROM v26_messages WHERE guild=? AND kind=? AND draw=?',(g,k,d)).fetchone()
 def prune(self,g,now=None):
  now=int(time.time() if now is None else now)
  rows=[]
  for k,n in [('result',5),('history',10)]:
   rows.extend(self.db.execute('SELECT kind,draw,channel,message FROM v26_messages WHERE guild=? AND kind=? ORDER BY message DESC LIMIT -1 OFFSET ?',(g,k,n)).fetchall())
  rows.extend(self.db.execute('SELECT kind,draw,channel,message FROM v26_messages WHERE guild=? AND expires<=?',(g,now)).fetchall())
  return list(dict.fromkeys(map(tuple,rows)))
 def forget(self,g,k,d,m):
  with self.db: self.db.execute('DELETE FROM v26_messages WHERE guild=? AND kind=? AND draw=? AND message=?',(g,k,d,m))
