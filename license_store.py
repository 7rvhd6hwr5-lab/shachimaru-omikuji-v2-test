"""Guild licensing and delegated administration. Discord adapter must enforce checks on every action."""
import sqlite3
import time
import json

MAX_LICENSE_DAYS = 36500

def expiration_from_days(days):
    if type(days) is not int or not 0 <= days <= MAX_LICENSE_DAYS:
        raise ValueError('日数は0〜36500です。')
    return int(time.time()) + days * 86400 if days else None

class LicenseStore:
    def __init__(self, path, owner_id):
        self.owner_id = int(owner_id)
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS licenses(guild TEXT PRIMARY KEY, expires INTEGER, enabled INTEGER NOT NULL, role TEXT)')
        self.db.execute("CREATE TABLE IF NOT EXISTS license_audit(id INTEGER PRIMARY KEY, actor TEXT NOT NULL, guild TEXT NOT NULL, action TEXT NOT NULL, before_json TEXT, after_json TEXT, created INTEGER NOT NULL)")
        self.db.commit()

    def _audit(self, actor, guild, action, before):
        self.db.execute('INSERT INTO license_audit(actor,guild,action,before_json,after_json,created) VALUES(?,?,?,?,?,?)', (str(actor),str(guild),action,json.dumps(before),json.dumps(self.get(guild)),int(time.time())))

    def audit_history(self, actor, limit=10, offset=0):
        self.require_owner(actor)
        return self.db.execute('SELECT id,actor,guild,action,created FROM license_audit ORDER BY id DESC LIMIT ? OFFSET ?', (min(10,max(1,int(limit))),max(0,int(offset)))).fetchall()

    def require_owner(self, actor):
        if int(actor) != self.owner_id:
            raise PermissionError('Bot owner only')

    def authorize(self, actor, guild, expires=None):
        self.require_owner(actor)
        if expires is not None and int(expires) <= time.time():
            raise ValueError('Expiration must be in the future')
        before = self.get(guild)
        with self.db:
            self.db.execute('INSERT INTO licenses VALUES(?,?,1,NULL) ON CONFLICT(guild) DO UPDATE SET expires=excluded.expires, enabled=1', (str(guild), expires))
            self._audit(actor, guild, 'authorize', before)

    def suspend(self, actor, guild):
        self.require_owner(actor)
        before = self.get(guild)
        with self.db:
            self.db.execute('UPDATE licenses SET enabled=0 WHERE guild=?', (str(guild),))
            self._audit(actor, guild, 'suspend', before)

    def extend(self, actor, guild, expires):
        self.require_owner(actor)
        row = self.get(guild)
        if not row or row[0] is None or int(expires) <= max(time.time(), row[0]):
            raise ValueError('New expiration must extend existing finite license')
        before = self.get(guild)
        with self.db:
            self.db.execute('UPDATE licenses SET expires=? WHERE guild=?', (int(expires), str(guild)))
            self._audit(actor, guild, 'extend', before)

    def get(self, guild):
        return self.db.execute('SELECT expires,enabled,role FROM licenses WHERE guild=?', (str(guild),)).fetchone()

    def active(self, guild, now=None):
        row = self.get(guild)
        return bool(row and row[1] and (row[0] is None or row[0] > (time.time() if now is None else now)))

    def set_role(self, actor, guild, guild_owner, role):
        if int(actor) not in (self.owner_id, int(guild_owner)) or not self.active(guild):
            raise PermissionError('Not authorized')
        if role is not None and str(role) == str(guild):
            raise ValueError('Everyone role prohibited')
        before = self.get(guild)
        with self.db:
            self.db.execute('UPDATE licenses SET role=? WHERE guild=?', (None if role is None else str(role), str(guild)))
            self._audit(actor, guild, 'set_role', before)

    def is_admin(self, actor, guild, guild_owner, roles=()):
        if not self.active(guild):
            return False
        row = self.get(guild)
        return int(actor) in (self.owner_id, int(guild_owner)) or (row[2] is not None and row[2] in {str(r) for r in roles})

    def list_licenses(self, actor):
        self.require_owner(actor)
        return self.db.execute('SELECT guild,expires,enabled,role FROM licenses ORDER BY guild').fetchall()

    def resume(self, actor, guild):
        self.require_owner(actor)
        row = self.get(guild)
        if not row or (row[0] is not None and row[0] <= time.time()):
            raise ValueError('Valid expiration required')
        before = self.get(guild)
        with self.db:
            self.db.execute('UPDATE licenses SET enabled=1 WHERE guild=?', (str(guild),))
            self._audit(actor, guild, 'resume', before)
