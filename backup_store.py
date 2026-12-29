"""Encrypted SQLite snapshots. Restore to staging only; stop bot before replacing live DB."""
from contextlib import closing
import sqlite3, tempfile, os, time
from pathlib import Path
from cryptography.fernet import Fernet

class BackupStore:
    def __init__(self, db_path, owner_id, key):
        self.path = Path(db_path).resolve()
        self.owner = int(owner_id)
        self.cipher = Fernet(key)
    def check_owner(self, actor):
        if int(actor) != self.owner:
            raise PermissionError('所有者専用')
    def snapshot(self, actor):
        self.check_owner(actor)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'snapshot.sqlite'
            with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro', uri=True)) as src, src, closing(sqlite3.connect(p)) as dst, dst:
                src.backup(dst)
                if dst.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                    raise ValueError('DB integrity check failed')
            return self.cipher.encrypt(p.read_bytes())
    def stage_restore(self, actor, encrypted, destination):
        self.check_owner(actor)
        dest = Path(destination).resolve()
        if dest == self.path or dest.exists():
            raise ValueError('復元先は未使用の別ファイルに限定')
        raw = self.cipher.decrypt(encrypted)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'restore.sqlite'
            p.write_bytes(raw)
            with closing(sqlite3.connect(p.as_uri()+'?mode=ro', uri=True)) as db, db:
                if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                    raise ValueError('DB integrity check failed')
            with dest.open('xb') as f:
                f.write(raw)
        return dest
    @staticmethod
    def expired(created_at, now=None):
        return (time.time() if now is None else now)-created_at >= 7*86400
