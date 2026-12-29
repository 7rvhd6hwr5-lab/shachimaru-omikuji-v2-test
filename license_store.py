"""Guild licensing and delegated administration. Discord adapter must enforce checks on every action."""
import sqlite3
import time

class LicenseStore:
    def __init__(self, path, owner_id):
        self.owner_id = int(owner_id)
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS licenses(guild TEXT PRIMARY KEY, expires INTEGER, enabled INTEGER NOT NULL, role TEXT)')
        self.db.commit()

    def require_owner(self, actor):
        if int(actor) != self.owner_id:
            raise PermissionError('Bot owner only')

    def authorize(self, actor, guild, expires=None):
        self.require_owner(actor)
        if expires is not None and int(expires) <= time.time():
            raise ValueError('Expiration must be in the future')
        with self.db:
            self.db.execute('INSERT INTO licenses VALUES(?,?,1,NULL) ON CONFLICT(guild) DO UPDATE SET expires=excluded.expires, enabled=1', (str(guild), expires))

    def suspend(self, actor, guild):
        self.require_owner(actor)
        with self.db:
            self.db.execute('UPDATE licenses SET enabled=0 WHERE guild=?', (str(guild),))

    def extend(self, actor, guild, expires):
        self.require_owner(actor)
        row = self.get(guild)
        if not row or row[0] is None or int(expires) <= max(time.time(), row[0]):
            raise ValueError('New expiration must extend existing finite license')
        with self.db:
            self.db.execute('UPDATE licenses SET expires=? WHERE guild=?', (int(expires), str(guild)))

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
        with self.db:
            self.db.execute('UPDATE licenses SET role=? WHERE guild=?', (None if role is None else str(role), str(guild)))

    def is_admin(self, actor, guild, guild_owner, roles=()):
        if not self.active(guild):
            return False
        row = self.get(guild)
        return int(actor) in (self.owner_id, int(guild_owner)) or (row[2] is not None and row[2] in {str(r) for r in roles})
