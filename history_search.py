"""Search completed, attributed draws only; scope enforced in SQL."""
class HistorySearch:
 def __init__(self,db): self.db=db
 def search(self,g,actor,*,admin=False,latest=False,name=None,exact=False,draw=None,rank=None,start=None,end=None,page=0):
  if type(page) is not int or page<0 or page>100000: raise ValueError('page')
  sql='SELECT d.id,d.name,d.result,d.created FROM draws d JOIN v2_stats_links s ON s.draw_id=d.id AND s.guild=d.guild WHERE d.guild=?'; args=[g]
  if not admin and not latest: sql+=' AND s.subject=?'; args.append(f'discord:{actor}')
  if latest and any(x is not None for x in (name,draw,rank,start,end)): raise ValueError('latest is not search')
  for val,clause in [(draw,'d.id=?'),(rank,'s.rank=?'),(start,'d.created>=?'),(end,'d.created<?')]:
   if val is not None: sql+=' AND '+clause; args.append(val)
  if name is not None:
   sql+=' AND '+('d.name=?' if exact else 'instr(d.name,?)>0'); args.append(name)
  return self.db.execute(sql+' ORDER BY d.id DESC LIMIT 5 OFFSET ?',args+[page*5]).fetchall()
