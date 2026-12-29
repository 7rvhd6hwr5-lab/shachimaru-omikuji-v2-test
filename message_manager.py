"""Serialize display cleanup and coalesce edits. Adapter verifies ownership."""
import asyncio
class MessageManager:
 def __init__(self,store,adapter,active):
  self.store,self.adapter,self.active=store,adapter,active; self.locks={}; self.pending={}; self.tasks={}; self.last={}
 async def cleanup(self,g,now=None):
  async with self.locks.setdefault(g,asyncio.Lock()):
   for k,d,c,m in self.store.prune(g,now):
    if not self.active(g): return
    await self.adapter.delete(g,c,m)
    self.store.forget(g,k,d,m)
 async def edit(self,g,c,m,text):
  key=(g,c,m)
  async with self.locks.setdefault(g,asyncio.Lock()):
   if not self.active(g) or self.last.get(key)==text: return
   await self.adapter.edit(g,c,m,text); self.last[key]=text
 def schedule(self,g,c,m,text):
  key=(g,c,m); self.pending[key]=text
  if key not in self.tasks:
   async def run():
    try:
     while key in self.pending:
      await asyncio.sleep(1); value=self.pending.pop(key); await self.edit(*key,value)
    finally: self.tasks.pop(key,None)
   self.tasks[key]=asyncio.create_task(run())
  return self.tasks[key]
