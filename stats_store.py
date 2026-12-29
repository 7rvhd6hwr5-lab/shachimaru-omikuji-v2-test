import json
class StatsStore:
 def __init__(self,db):
  self.db=db
  with db:
   db.execute('CREATE TABLE IF NOT EXISTS v2_stats_links(draw_id INTEGER PRIMARY KEY,guild INTEGER NOT NULL,subject TEXT NOT NULL,rank TEXT NOT NULL,character TEXT NOT NULL)')
 def record(self,guild,draw_id,requester,result,proxy=None):
  subject=f'discord:{requester}' if proxy is None else (f'discord:{proxy[1]}' if proxy[1] is not None else f'guest:{proxy[0]}')
  self.db.execute('INSERT INTO v2_stats_links VALUES (?,?,?,?,?) ON CONFLICT(draw_id) DO NOTHING',(draw_id,guild,subject,result['rank_key'],result['character']))
 def stats(self,guild,subject=None):
  rows=self.db.execute('SELECT rank,count(*) FROM v2_stats_links WHERE guild=? AND (? IS NULL OR subject=?) GROUP BY rank',(guild,subject,subject)).fetchall()
  total=sum(r[1] for r in rows)
  return total,[(r[0],r[1],100*r[1]/total) for r in rows]
 def format(self,guild,subject=None):
  total,rows=self.stats(guild,subject)
  return f'集計対象：{total}回\n'+'\n'.join(f'{rank}: {n}回 ({pct:.1f}%)' for rank,n,pct in rows)
 def migrate_legacy(self,queue_db):
  from fortune_rules import RANKS,SPECIAL
  aliases={name:(c,f'特殊{i+1}') for c,names in SPECIAL.items() for i,name in enumerate(names)}
  report={'imported':0,'skipped':0}
  with self.db:
   rows=self.db.execute('SELECT d.id,d.guild,d.user,d.result,l.queue_id FROM draws d LEFT JOIN v2_draw_links l ON l.draw_id=d.id LEFT JOIN v2_stats_links s ON s.draw_id=d.id WHERE s.draw_id IS NULL').fetchall()
   for n,g,u,raw,q in rows:
    try:
     r=json.loads(raw); rank=r.get('rank_key',r.get('rank')); c=r.get('character','シャチ'); proxy=None
     if q is not None:
      state=queue_db.execute('SELECT state FROM v2_queue WHERE id=? AND guild=?',(q,g)).fetchone()
      if not state or state[0]!='done': raise ValueError('unfinished')
      proxy=queue_db.execute('SELECT proxy_id,member FROM v2_proxy_links WHERE queue_id=?',(q,)).fetchone()
     if rank in aliases: c,rank=aliases[rank]
     if rank=='豊穣吉': rank='旧:豊穣吉'
     if rank not in (*RANKS,'旧:豊穣吉') or c not in SPECIAL or not u: raise ValueError('unknown')
     if q is None and ('rank_key' in r or r.get('proxy') or r.get('proxy_id')): raise ValueError('unverified attribution')
     self.record(g,n,u,{'rank_key':rank,'character':c},proxy); report['imported']+=1
    except (ValueError,TypeError,AttributeError): report['skipped']+=1
  return report
