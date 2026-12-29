"""Shared per-event-loop image concurrency limit; cancellation does not release a running slot."""
import asyncio
from weakref import WeakKeyDictionary
_limits = WeakKeyDictionary()
async def render_image(fn, *args):
    loop = asyncio.get_running_loop()
    # One bot event loop in production. Keep semaphore local to that loop.
    limit = _limits.get(loop)
    if limit is None:
        limit = _limits[loop] = asyncio.Semaphore(2)
    # Cancellation while waiting must not enqueue abandoned work.
    await limit.acquire()
    async def run():
        try:
            return await asyncio.to_thread(fn, *args)
        finally:
            limit.release()
    task = asyncio.create_task(run())
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        def discard(t):
            if not t.cancelled():
                try:
                    result=t.result()
                    if hasattr(result,'close'): result.close()
                except Exception: pass
        task.add_done_callback(discard)
        raise
