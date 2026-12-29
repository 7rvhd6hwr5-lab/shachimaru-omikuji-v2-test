import io, json, sqlite3, tempfile, zipfile, time
from pathlib import Path
from contextlib import ExitStack, closing
from cryptography.fernet import Fernet
NAMES=('omikuji.db','v2_queue.db','v2_licenses.db')
DAY=86400
class Bundle:
 def __init__(self,root,owner,key):
  self.root=Path(root); self.owner=int(owner); self.cipher=Fernet(key)
 def check(self,actor):
  if int(actor)!=self.owner: raise PermissionError('owner only')
 def snapshot(self,actor):
  self.check(actor); buf=io.BytesIO()
  with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
   # Freeze writers in every database before copying any of them.
   # Separate read connections avoid backing up from a write transaction.
   with ExitStack() as locks:
    for name in NAMES:
     uri=(self.root/name).resolve().as_uri()+'?mode=rw'
     conn=locks.enter_context(closing(sqlite3.connect(uri,uri=True,timeout=2)))
     conn.execute('BEGIN IMMEDIATE')
    created=time.time()
    for name in NAMES:
     p=Path(tmp)/name
     with closing(sqlite3.connect((self.root/name).resolve().as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(p)) as dst:
      src.backup(dst)
      if dst.execute('pragma integrity_check').fetchall()!=[('ok',)]: raise ValueError(name)
   # Release all write locks before compression and encryption.
   for name in NAMES: z.write(Path(tmp)/name,name)
   z.writestr('manifest.json',json.dumps({'version':1,'created':created}))
  return self.cipher.encrypt(buf.getvalue())
 def restore(self,actor,data):
  self.check(actor)
  with zipfile.ZipFile(io.BytesIO(self.cipher.decrypt(data))) as z:
   if sorted(z.namelist())!=sorted((*NAMES,'manifest.json')): raise ValueError('invalid bundle')
   if json.loads(z.read('manifest.json'))['version']!=1: raise ValueError('version')
   with tempfile.TemporaryDirectory(dir=self.root) as tmp:
    for name in NAMES:
     p=Path(tmp)/name; p.write_bytes(z.read(name))
     with sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) as db:
      if db.execute('pragma integrity_check').fetchall()!=[('ok',)]: raise ValueError(name)
    dest=Path(tempfile.mkdtemp(prefix='restore-',dir=self.root))
    for name in NAMES: (Path(tmp)/name).replace(dest/name)
    return dest
