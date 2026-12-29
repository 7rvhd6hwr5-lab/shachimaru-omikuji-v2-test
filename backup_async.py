import asyncio
import tempfile

async def snapshot(bundle, actor):
    # Capture on the event loop to preserve cross-database consistency.
    tmp = tempfile.TemporaryDirectory()
    try:
        created = bundle.capture(actor, tmp.name)
        def pack():
            try:
                return bundle.pack(actor, tmp.name, created)
            finally:
                tmp.cleanup()
        task = asyncio.create_task(asyncio.to_thread(pack))
    except BaseException:
        tmp.cleanup()
        raise
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        # The worker owns the directory until it finishes.
        def consume(t):
            if not t.cancelled():
                t.exception()
        task.add_done_callback(consume)
        raise
