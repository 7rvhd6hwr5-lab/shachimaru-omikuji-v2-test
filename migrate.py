"""Offline migration. Stop the bot first; never run against a live writer."""
from contextlib import closing
import argparse, json, sqlite3
from pathlib import Path

def migrate(source, destination):
    source, destination = Path(source), Path(destination)
    if not source.is_file(): raise FileNotFoundError(source)
    if source.resolve() == destination.resolve(): raise ValueError('Use a separate destination')
    with destination.open('xb'): pass
    try:
        with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro', uri=True)) as src, closing(sqlite3.connect(destination)) as db, db:
            src.backup(db)
            db.execute('BEGIN IMMEDIATE')
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'licenses' in tables:
                cols={r[1] for r in db.execute('PRAGMA table_info(licenses)')}
                if cols=={'guild','theme'}:
                    db.execute('ALTER TABLE licenses RENAME TO legacy_theme_licenses')
                elif cols!={'guild','expires','enabled','role'}: raise ValueError('Unknown licenses schema')
            db.execute('CREATE TABLE IF NOT EXISTS licenses(guild TEXT PRIMARY KEY, expires INTEGER, enabled INTEGER NOT NULL, role TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS v2_themes(guild INTEGER PRIMARY KEY, theme TEXT NOT NULL)')
            if 'legacy_theme_licenses' in tables or ('licenses' in tables and cols=={'guild','theme'}):
                db.execute('INSERT OR IGNORE INTO v2_themes SELECT guild,theme FROM legacy_theme_licenses')
                # Old licenses lack expiration information: require owner reauthorization.
                db.execute('INSERT OR IGNORE INTO licenses SELECT CAST(guild AS TEXT),NULL,0,NULL FROM legacy_theme_licenses')
            db.execute('CREATE TABLE IF NOT EXISTS v2_subjects(guild INTEGER NOT NULL, subject TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL, PRIMARY KEY(guild,subject))')
            db.execute('CREATE TABLE IF NOT EXISTS v2_history(guild INTEGER NOT NULL, draw_id TEXT NOT NULL, subject TEXT NOT NULL, character TEXT NOT NULL, rank TEXT NOT NULL, payload TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(guild,draw_id))')
            count=0
            if 'draws' in tables:
                for id,guild,user,name,result,created in db.execute('SELECT id,guild,user,name,result,created FROM draws ORDER BY id'):
                    p=json.loads(result); rank=p['rank']; char=p.get('theme','シャチ'); subject=f'discord:{user}' if user else f'legacy:{id}'
                    db.execute('INSERT INTO v2_subjects VALUES(?,?,?,?) ON CONFLICT(guild,subject) DO UPDATE SET name=excluded.name',(guild,subject,name or '不明','discord' if user else 'guest'))
                    count+=db.execute('INSERT OR IGNORE INTO v2_history VALUES(?,?,?,?,?,?,?)',(guild,f'legacy:{id}',subject,char,rank,result,created)).rowcount
            if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('Integrity check failed')
            db.commit()
        return count
    except BaseException:
        destination.unlink(missing_ok=True); raise

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('source'); p.add_argument('destination'); a=p.parse_args(); print('Imported:',migrate(a.source,a.destination))
