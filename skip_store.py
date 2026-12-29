import asyncio
from contextlib import contextmanager

class SkipGate:
    def __init__(self):
        self.active = {}
    @contextmanager
    def session(self, guild, qid, requester):
        key = (guild, qid)
        if key in self.active:
            raise RuntimeError('duplicate animation')
        event = asyncio.Event()
        self.active[key] = (requester, event)
        try:
            yield event
        finally:
            self.active.pop(key, None)
    def skip(self, guild, qid, actor, is_admin=False):
        entry = self.active.get((guild, qid))
        if entry is None or (actor != entry[0] and not is_admin) or entry[1].is_set():
            return False
        entry[1].set()
        return True
    @staticmethod
    async def wait(event, seconds):
        try:
            await asyncio.wait_for(event.wait(), timeout=seconds)
            return True
        except TimeoutError:
            return False
