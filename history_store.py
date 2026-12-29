"""Guild-scoped proxy identities and draw history. Authorization belongs to caller."""
import sqlite3
import json
import uuid

class HistoryStore:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS v2_subjects(guild INTEGER NOT NULL, subject TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL, PRIMARY KEY(guild,subject));
        CREATE TABLE IF NOT EXISTS v2_history(guild INTEGER NOT NULL, draw_id TEXT NOT NULL, subject TEXT NOT NULL, character TEXT NOT NULL, rank TEXT NOT NULL, payload TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(guild,draw_id));
        CREATE INDEX IF NOT EXISTS v2_history_subject ON v2_history(guild,subject,character,created);
        ''')
    def register(self, guild, name, discord_id=None):
        name=name.strip()
        if not 1 <= len(name) <= 80: raise ValueError('名前は1〜80文字')
        subject=f'discord:{int(discord_id)}' if discord_id is not None else f'guest:{uuid.uuid4().hex}'
        with self.db:
            self.db.execute('INSERT INTO v2_subjects VALUES(?,?,?,?) ON CONFLICT(guild,subject) DO UPDATE SET name=excluded.name',(guild,subject,name,'discord' if discord_id is not None else 'guest'))
        return subject
    def subjects(self,guild):
        return [dict(r) for r in self.db.execute('SELECT subject,name,kind FROM v2_subjects WHERE guild=? ORDER BY name,subject',(guild,))]
    def record(self,guild,draw_id,subject,character,rank,payload,test=False):
        if test: return False
        with self.db:
            if not self.db.execute('SELECT 1 FROM v2_subjects WHERE guild=? AND subject=?',(guild,subject)).fetchone(): raise ValueError('未登録の抽選者')
            return bool(self.db.execute('INSERT INTO v2_history(guild,draw_id,subject,character,rank,payload) VALUES(?,?,?,?,?,?) ON CONFLICT(guild,draw_id) DO NOTHING',(guild,str(draw_id),subject,character,rank,json.dumps(payload,ensure_ascii=False))).rowcount)
    def history(self,guild,subject,character=None,limit=20):
        rows=self.db.execute('SELECT * FROM v2_history WHERE guild=? AND subject=? AND (? IS NULL OR character=?) ORDER BY rowid DESC LIMIT ?',(guild,subject,character,character,max(1,min(int(limit),100))))
        return [dict(r)|{'payload':json.loads(r['payload'])} for r in rows]
    def stats(self,guild,subject=None,character=None):
        rows=self.db.execute('SELECT rank,count(*) AS n FROM v2_history WHERE guild=? AND (? IS NULL OR subject=?) AND (? IS NULL OR character=?) GROUP BY rank',(guild,subject,subject,character,character)).fetchall()
        total=sum(r['n'] for r in rows)
        return {'total':total,'ranks':{r['rank']:{'count':r['n'],'percent':100*r['n']/total} for r in rows}}
    def close(self): self.db.close()
