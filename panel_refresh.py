"""Refresh panels after a drain, including failed drains; no queue mutations."""
import asyncio
import logging

async def refresh_after_drain(drain, ensure, guild, channel):
    try:
        await drain(guild, channel)
    finally:
        try:
            await ensure(guild, strict=True)
        except Exception:
            logging.exception('panel refresh failed guild=%s', guild)

