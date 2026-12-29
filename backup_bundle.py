import io, json, sqlite3, tempfile, zipfile, time
from pathlib import Path
from contextlib import ExitStack, closing
from cryptography.fernet import Fernet
NAMES=('omikuji.db','v2_queue.db','v2_licenses.db')
DAY=86400

def validate_links(root, legacy=False):
 # Active draws may legitimately be between claim, link and finish.
 with ExitStack() as stack:
  main=stack.enter_context(closing(sqlite3.connect((Path(root)/NAMES[0]).resolve().as_uri()+'?mode=ro',uri=True)))
  queue=stack.enter_context(closing(sqlite3.connect((Path(root)/NAMES[1]).resolve().as_uri()+'?mode=ro',uri=True)))
  tables=lambda db: {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
  mt,qt=tables(main),tables(queue)
  if 'v2_draw_links' not in mt:
   # A pre-link archive may contain historical draws, but never completed
   # or active queue entries: their delivery cannot be reconstructed safely.
   if not legacy or 'draws' not in mt or 'v2_queue' not in qt:
    raise ValueError('unsupported legacy schema')
   if queue.execute("SELECT 1 FROM v2_queue WHERE state IN ('active','done') LIMIT 1").fetchone():
    raise ValueError('legacy queue has unresolved draw links')
   return
  if 'draws' not in mt or 'v2_queue' not in qt:
   raise ValueError('incomplete schema')
  for qid, did, guild, result in main.execute('SELECT l.queue_id,l.draw_id,d.guild,d.result FROM v2_draw_links l LEFT JOIN draws d ON d.id=l.draw_id'):
   row=queue.execute('SELECT guild,result,state FROM v2_queue WHERE id=?',(qid,)).fetchone()
   if guild is None or row is None or row[0]!=guild or row[1] is None or json.loads(row[1])!=json.loads(result) or row[2] not in ('active','done'):
    raise ValueError('draw/queue link mismatch')
  for (qid,) in queue.execute("SELECT id FROM v2_queue WHERE state='done'"):
   if main.execute('SELECT 1 FROM v2_draw_links WHERE queue_id=?',(qid,)).fetchone() is None:
    raise ValueError('completed queue missing draw link')

class Bundle:
 def __init__(self,root,owner,key):
  self.root=Path(root); self.owner=int(owner); self.cipher=Fernet(key)
 def check(self,actor):
  if int(actor)!=self.owner: raise PermissionError('owner only')
 def capture(self,actor,tmp):
  self.check(actor)
  # Called on the bot event loop: no coroutine may write between copies.
  with ExitStack() as locks:
   for name in NAMES:
    uri=(self.root/name).resolve().as_uri()+'?mode=rw'
    conn=locks.enter_context(closing(sqlite3.connect(uri,uri=True,timeout=0.05)))
    conn.execute('BEGIN IMMEDIATE')
   created=time.time()
   for name in NAMES:
    with closing(sqlite3.connect((self.root/name).resolve().as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(Path(tmp)/name)) as dst:
     src.backup(dst)
  return created
 def pack(self,actor,tmp,created):
  self.check(actor)
  for name in NAMES:
   with closing(sqlite3.connect((Path(tmp)/name).resolve().as_uri()+'?mode=ro',uri=True)) as db:
    if db.execute('pragma integrity_check').fetchall()!=[('ok',)]: raise ValueError(name)
  validate_links(tmp)
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
   for name in NAMES: z.write(Path(tmp)/name,name)
   z.writestr('manifest.json',json.dumps({'version':1,'created':created}))
  return self.cipher.encrypt(buf.getvalue())
 def snapshot(self,actor):
  with tempfile.TemporaryDirectory() as tmp:
   return self.pack(actor,tmp,self.capture(actor,tmp))
 def restore(self,actor,data):
  self.check(actor)
  with zipfile.ZipFile(io.BytesIO(self.cipher.decrypt(data))) as z:
   if sorted(z.namelist())!=sorted((*NAMES,'manifest.json')): raise ValueError('invalid bundle')
   version=json.loads(z.read('manifest.json'))['version']
   if version not in (1,2): raise ValueError('version')
   with tempfile.TemporaryDirectory(dir=self.root) as tmp:
    for name in NAMES:
     p=Path(tmp)/name; p.write_bytes(z.read(name))
     with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as db:
      if db.execute('pragma integrity_check').fetchall()!=[('ok',)]: raise ValueError(name)
    validate_links(tmp,legacy=(version==1))
    dest=Path(tempfile.mkdtemp(prefix='restore-',dir=self.root))
    for name in NAMES: (Path(tmp)/name).replace(dest/name)
    return dest
