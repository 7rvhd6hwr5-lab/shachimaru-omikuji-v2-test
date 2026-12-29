"""Fail closed before opening the production DB for schema updates."""
import os, sys, tempfile, sqlite3
from pathlib import Path
from contextlib import closing
from backup_bundle import Bundle, NAMES

def prepare(root, owner, key):
    root=Path(root)
    for name in NAMES:
        p=root/name
        if not p.is_file() or p.stat().st_size==0: raise RuntimeError('Existing database missing: '+name)
        with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise RuntimeError('Database integrity failure: '+name)
    bundle=Bundle(root,owner,key)
    # Preserve the first pre-upgrade snapshot across restarts.
    dest=root/'before-v26.enc'
    if not dest.exists():
        data=bundle.snapshot(owner)
        fd,tmp=tempfile.mkstemp(prefix='.before-v26-',dir=root)
        try:
            with os.fdopen(fd,'wb') as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
            os.link(tmp,dest)
        finally: os.unlink(tmp)
    # Validate the encrypted archive without touching live databases.
    import shutil
    restored=bundle.restore(owner,dest.read_bytes())
    shutil.rmtree(restored)
    return dest

if __name__=='__main__':
    root=os.environ['DATA_DIR']
    if Path(root).resolve()!=Path('/data/release55'): raise RuntimeError('Unexpected production DATA_DIR; refusing upgrade')
    prepare(root,int(os.environ['OWNER_ID']),os.environ['BACKUP_KEY'].encode())
    print('Pre-upgrade backup and integrity check OK',flush=True)
    os.execv(sys.executable,[sys.executable,'-u','bot.py'])
