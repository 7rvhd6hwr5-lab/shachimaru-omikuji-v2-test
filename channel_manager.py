"""Transport-independent lifecycle. Adapter must verify actual Discord permissions."""
import asyncio
import logging
from channel_store import DEFAULTS
class ChannelManager:
 def __init__(self,store,licenses,adapter):
  self.store,self.licenses,self.adapter=store,licenses,adapter
  self.locks={}
 def lock(self,guild): return self.locks.setdefault(guild,asyncio.Lock())
 async def ensure(self,guild,manual=False):
  async with self.lock(guild):
   if not self.licenses.active(guild): return
   if not manual and self.store.repair(guild) not in ('channel','full'): return
   await self.adapter.diagnose(guild)
   parent=None
   failed=False
   for kind in DEFAULTS:
    try:
     if not self.licenses.active(guild): return
     row=self.store.get(guild,kind)
     channel=await self.adapter.lookup(guild,row[0],kind) if row else None
     if channel is None:
      if row and not row[1]: raise RuntimeError('manually registered channel missing')
      if kind!='category' and parent is None: raise RuntimeError('category unavailable')
      channel=await self.adapter.create(guild,kind,self.store.name(guild,kind),parent)
      self.store.bind(guild,kind,channel,True)
     if kind=='category': parent=channel
     if not self.licenses.active(guild): return
     if not row or row[1]: await self.adapter.secure(guild,channel,kind)
    except Exception:
     failed=True
     logging.exception('channel repair failed guild=%s kind=%s',guild,kind)
   if failed: raise RuntimeError('one or more channels failed')
 async def suspend_cleanup(self,guild):
  async with self.lock(guild):
   failed=False
   for kind in reversed(tuple(DEFAULTS)):
    if self.licenses.active(guild): return
    row=self.store.get(guild,kind)
    if not row or not row[1]: continue
    try:
     channel=await self.adapter.lookup(guild,row[0],kind)
     if channel is not None:
      if kind=='category' and await self.adapter.has_children(guild,channel): continue
      if self.licenses.active(guild): return
      await self.adapter.delete(guild,channel,kind)
     if not self.licenses.active(guild): self.store.forget(guild,kind,row[0])
    except Exception:
     failed=True
     logging.exception('suspend cleanup failed guild=%s kind=%s; registry retained',guild,kind)
   if failed: raise RuntimeError('one or more cleanup operations failed')
