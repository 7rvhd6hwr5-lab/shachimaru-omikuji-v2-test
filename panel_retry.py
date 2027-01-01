"""Bounded retries for individual idempotent panel edits, never message sends."""
import asyncio
import logging

async def retry_edit(edit, *, active, sleep=asyncio.sleep):
    for attempt in range(3):
        if not active():
            raise PermissionError('license inactive')
        try:
            return await edit()
        except Exception as exc:
            status = getattr(exc, 'status', None)
            transient = status in (429, 500, 502, 503, 504) or isinstance(exc, (TimeoutError, ConnectionError))
            if not transient or attempt == 2:
                raise
            logging.warning('panel edit retry attempt=%s status=%s', attempt+1, status)
            await sleep(2**attempt)
