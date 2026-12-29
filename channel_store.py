"""Additive channel registry, stored in the existing main database."""
DEFAULTS={'category':'⛩️ おみくじ','draw':'🎋｜おみくじ','history':'📜｜履歴','admin':'⚙️｜管理'}
class ChannelStore:
 def __init__(self, db):
  self.db=db
  with db:
   db.execute("CREATE TABLE IF NOT EXISTS v26_channels(guild INTEGER NOT NULL, kind TEXT NOT NULL, channel INTEGER NOT NULL UNIQUE, owned INTEGER NOT NULL CHECK(owned IN (0,1)), PRIMARY KEY(guild,kind))")
   db.execute("CREATE TABLE IF NOT EXISTS v26_config(guild INTEGER PRIMARY KEY, repair TEXT NOT NULL DEFAULT 'full', accepting INTEGER NOT NULL DEFAULT 1, approval INTEGER NOT NULL DEFAULT 1)")
   db.execute("CREATE TABLE IF NOT EXISTS v26_names(guild INTEGER, kind TEXT, name TEXT NOT NULL, PRIMARY KEY(guild,kind))")
 def get(self,guild,kind):
  return self.db.execute('SELECT channel,owned FROM v26_channels WHERE guild=? AND kind=?',(guild,kind)).fetchone()
 def bind(self,guild,kind,channel,owned):
  if kind not in DEFAULTS or min(guild,channel)<=0: raise ValueError('invalid channel')
  with self.db:
   self.db.execute('INSERT INTO v26_channels VALUES(?,?,?,?) ON CONFLICT(guild,kind) DO UPDATE SET channel=excluded.channel,owned=excluded.owned',(guild,kind,channel,int(owned)))
 def forget(self,guild,kind,channel):
  with self.db: self.db.execute('DELETE FROM v26_channels WHERE guild=? AND kind=? AND channel=?',(guild,kind,channel))
 def name(self,guild,kind):
  row=self.db.execute('SELECT name FROM v26_names WHERE guild=? AND kind=?',(guild,kind)).fetchone()
  return row[0] if row else DEFAULTS[kind]
 def rename(self,guild,kind,name):
  if kind not in DEFAULTS or not 1<=len(name.strip())<=100: raise ValueError('invalid name')
  with self.db: self.db.execute('INSERT OR REPLACE INTO v26_names VALUES(?,?,?)',(guild,kind,name.strip()))
 def repair(self,guild):
  row=self.db.execute('SELECT repair FROM v26_config WHERE guild=?',(guild,)).fetchone()
  return row[0] if row else 'full'
 def set_repair(self,guild,mode):
  if mode not in ('off','panel','channel','full'): raise ValueError('invalid mode')
  with self.db: self.db.execute('INSERT INTO v26_config(guild,repair) VALUES(?,?) ON CONFLICT(guild) DO UPDATE SET repair=excluded.repair',(guild,mode))
