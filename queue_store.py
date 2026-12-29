"""Persistent guild-scoped queue. Caller must enforce Discord admin permissions."""
import sqlite3, json
from contextlib import contextmanager

class QueueStore:
    def __init__(self, path):
        self.db=sqlite3.connect(path, isolation_level=None, timeout=10)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS v2_queue(id INTEGER PRIMARY KEY, guild INTEGER NOT NULL, requester INTEGER NOT NULL, subject TEXT NOT NULL, state TEXT NOT NULL, position INTEGER NOT NULL, result TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE UNIQUE INDEX IF NOT EXISTS v2_one_active ON v2_queue(guild) WHERE state='active';
        CREATE INDEX IF NOT EXISTS v2_queue_order ON v2_queue(guild,state,position,id);''')
    @contextmanager
    def tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK'); raise
    def submit(self,guild,requester,subject,limit=1,proxy=None):
        with self.tx():
            n=self.db.execute("SELECT count(*) FROM v2_queue WHERE guild=? AND requester=? AND state IN ('pending','approved','active')",(guild,requester)).fetchone()[0]
            if limit is not None and n>=limit: raise ValueError('同時申請上限')
            pos=self.db.execute('SELECT coalesce(max(position),0)+1 FROM v2_queue WHERE guild=?',(guild,)).fetchone()[0]
            qid=self.db.execute("INSERT INTO v2_queue(guild,requester,subject,state,position) VALUES (?,?,?,'pending',?)",(guild,requester,subject,pos)).lastrowid
            if proxy is not None:
                self.db.execute("INSERT INTO v2_proxy_links VALUES (?,?,?)",(qid,*proxy))
            return qid
    def approve(self,guild,id=None):
        with self.tx():
            return self.db.execute("UPDATE v2_queue SET state='approved' WHERE guild=? AND state='pending' AND (? IS NULL OR id=?)",(guild,id,id)).rowcount
    def reject(self,guild,id):
        with self.tx():
            return self.db.execute("UPDATE v2_queue SET state='rejected' WHERE guild=? AND id=? AND state IN ('pending','approved')",(guild,id)).rowcount
    def cancel(self,guild,id,requester):
        with self.tx():
            return self.db.execute("UPDATE v2_queue SET state='cancelled' WHERE guild=? AND id=? AND requester=? AND state IN ('pending','approved')",(guild,id,requester)).rowcount
    def waiting(self,guild):
        return [dict(r) for r in self.db.execute("SELECT * FROM v2_queue WHERE guild=? AND state IN ('pending','approved') ORDER BY position,id",(guild,))]
    def reorder(self,guild,ids):
        with self.tx():
            current=[r['id'] for r in self.waiting(guild)]
            if len(ids)!=len(current) or set(ids)!=set(current): raise ValueError('待機一覧が変更されました')
            for pos,id in enumerate(ids,1): self.db.execute('UPDATE v2_queue SET position=? WHERE guild=? AND id=?',(pos,guild,id))
    def claim(self,guild,draw):
        """Return saved active result after restart, otherwise atomically draw once."""
        with self.tx():
            row=self.db.execute("SELECT * FROM v2_queue WHERE guild=? AND state='active'",(guild,)).fetchone()
            if row: return dict(row)
            row=self.db.execute("SELECT * FROM v2_queue WHERE guild=? AND state='approved' ORDER BY position,id LIMIT 1",(guild,)).fetchone()
            if not row: return None
            result=json.dumps(draw(dict(row)),ensure_ascii=False)
            self.db.execute("UPDATE v2_queue SET state='active',result=? WHERE id=?",(result,row['id']))
            return dict(self.db.execute('SELECT * FROM v2_queue WHERE id=?',(row['id'],)).fetchone())
    def finish(self,guild,id):
        with self.tx():
            return self.db.execute("UPDATE v2_queue SET state='done' WHERE guild=? AND id=? AND state='active'",(guild,id)).rowcount
