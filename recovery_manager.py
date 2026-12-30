"""Persistent bounded repair scheduling; transport callbacks are injected."""
import asyncio
import logging
import time

class RecoveryManager:
    DELAYS = (10, 30, 60)
    def __init__(self, db, licenses, channels, panels, messages, recover, clock=time.time):
        self.db, self.licenses, self.channels, self.panels = db, licenses, channels, panels
        self.messages, self.recover, self.clock = messages, recover, clock
        self.locks = {}; self.task = None; self.previous_active = {}
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS v26_repair (guild INTEGER, job TEXT, failures INTEGER NOT NULL, due REAL NOT NULL, PRIMARY KEY(guild,job))')
    def state(self, g, job):
        return self.db.execute('SELECT failures,due FROM v26_repair WHERE guild=? AND job=?',(g,job)).fetchone() or (0,0)
    def reset(self,g,job):
        with self.db: self.db.execute('DELETE FROM v26_repair WHERE guild=? AND job=?',(g,job))
    async def run_job(self,g,job,fn,manual=False,interval=0):
        if manual: self.reset(g,job)
        failures,due=self.state(g,job)
        if failures>=3 or due>self.clock(): return False
        try:
            await fn()
        except Exception as exc:
            failures+=1
            delay=max(self.DELAYS[failures-1],float(getattr(exc,'retry_after',0) or 0))
            with self.db: self.db.execute('INSERT OR REPLACE INTO v26_repair VALUES(?,?,?,?)',(g,job,failures,self.clock()+delay))
            logging.exception('repair failed guild=%s job=%s attempt=%s',g,job,failures)
            if failures==3 and getattr(self,'notify',None):
                try: await self.notify(g,job)
                except Exception: logging.exception('repair notification failed')
            return False
        with self.db: self.db.execute('INSERT OR REPLACE INTO v26_repair VALUES(?,?,0,?)',(g,job,self.clock()+interval))
        return True
    async def tick(self,g,manual=False):
        async with self.locks.setdefault(g,asyncio.Lock()):
            active = self.licenses.active(g)
            previous = self.previous_active.get(g)
            self.previous_active[g] = active
            if active and (previous is False or self.state(g,'suspend') != (0,0)):
                for job in ('repair','panels','suspend','draw','cleanup','reconcile'): self.reset(g,job)
            if not active:
                await self.run_job(g,'suspend',lambda:self.channels.suspend_cleanup(g),manual,60)
                return
            self.reset(g,'suspend')
            mode=self.channels.store.repair(g)
            async def repair():
                if manual or mode in ('channel','full'): await self.channels.ensure(g,manual=manual)
            async def repair_panels():
                if self.licenses.active(g): await self.panels.ensure(g,strict=True)
            if manual or mode in ('channel','full'): await self.run_job(g,'repair',repair,manual,600)
            if manual or mode in ('panel','channel','full'): await self.run_job(g,'panels',repair_panels,manual,600)
            if not self.licenses.active(g): return
            if getattr(self,'reconcile',None): await self.run_job(g,'reconcile',lambda:self.reconcile(g),manual,60)
            await self.run_job(g,'cleanup',lambda:self.messages.cleanup(g),manual,60)
            if self.licenses.active(g): await self.run_job(g,'draw',lambda:self.recover(g),manual,60)
    async def remote_repair(self,g,actor):
        self.licenses.require_owner(actor)
        async with self.locks.setdefault(g,asyncio.Lock()):
            if not self.licenses.active(g): raise PermissionError('認証無効')
            self.reset(g,'suspend')
            channels=await self.run_job(g,'repair',lambda:self.channels.ensure(g,manual=True),True,600)
            panels=await self.run_job(g,'panels',lambda:self.panels.ensure(g,strict=True),True,600) if self.licenses.active(g) else False
            return channels,panels
    def start(self,guild_ids):
        if self.task and not self.task.done(): return self.task
        async def loop():
            for g in set(guild_ids()):
                if self.licenses.active(g):
                    self.reset(g,'repair'); self.reset(g,'panels')
            while True:
                await asyncio.gather(*(self.tick(g) for g in set(guild_ids())),return_exceptions=True)
                await asyncio.sleep(10)
        self.task=asyncio.create_task(loop()); return self.task
    async def stop(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
            self.task=None
