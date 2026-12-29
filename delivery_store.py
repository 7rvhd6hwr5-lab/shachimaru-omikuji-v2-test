class DeliveryStore:
    def __init__(self, db):
        self.db=db
        db.execute('CREATE TABLE IF NOT EXISTS v2_delivery(qid INTEGER PRIMARY KEY, channel INTEGER NOT NULL, message INTEGER, attempted INTEGER DEFAULT 0, after_id INTEGER)')
    def get(self,qid):
        return self.db.execute('SELECT * FROM v2_delivery WHERE qid=?',(qid,)).fetchone()
    def bind(self,qid,channel):
        self.db.execute('INSERT OR IGNORE INTO v2_delivery(qid,channel) VALUES (?,?)',(qid,channel))
    def approve(self,guild,qid,channel):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            rows=self.db.execute("SELECT id FROM v2_queue WHERE guild=? AND state IN ('pending','approved','active') AND (? IS NULL OR id=?)",(guild,qid,qid)).fetchall()
            for row in rows: self.bind(row[0],channel)
            n=self.db.execute("UPDATE v2_queue SET state='approved' WHERE guild=? AND state='pending' AND (? IS NULL OR id=?)",(guild,qid,qid)).rowcount
            self.db.execute('COMMIT'); return n
        except BaseException:
            self.db.execute('ROLLBACK'); raise
    def attempt(self,qid,after_id):
        if self.db.execute('UPDATE v2_delivery SET attempted=1,after_id=? WHERE qid=? AND attempted=0',(after_id,qid)).rowcount!=1: raise RuntimeError('already attempted')
    def record(self,qid,message):
        if self.db.execute('UPDATE v2_delivery SET message=? WHERE qid=? AND (message IS NULL OR message=?)',(message,qid,message)).rowcount!=1: raise RuntimeError('message conflict')
