"""Owner-only, read-only diagnostic command. Install once before bot.run."""
import asyncio
import io
import json
from pathlib import Path
from owner_diagnostics import diagnose_owner
from diagnostic_health import inspect_health

async def collect(actor, guild, runtime, data_dir, animation_dir):
    if actor != runtime.licenses.owner_id:
        raise PermissionError('Bot所有者専用')
    report = await diagnose_owner(actor, guild, runtime)
    report['host_health'] = await asyncio.to_thread(inspect_health, actor, runtime.licenses.owner_id, data_dir, animation_dir)
    return report

def install(bot, runtime, data_dir):
    import discord
    from discord import app_commands
    @bot.tree.command(name='所有者詳細診断', description='Bot所有者専用：指定サーバーの読み取り専用診断')
    @app_commands.describe(サーバーid='対象サーバーID（省略時は現在のサーバー）')
    async def diagnostic(i: discord.Interaction, サーバーid: str = ''):
        if i.user.id != runtime.licenses.owner_id:
            return await i.response.send_message('Bot所有者専用です。', ephemeral=True)
        try:
            guild = int(サーバーid) if サーバーid else i.guild_id
            if not guild or not 0 < guild < 2**64: raise ValueError()
        except ValueError:
            return await i.response.send_message('サーバーIDが不正です。', ephemeral=True)
        await i.response.defer(ephemeral=True, thinking=True)
        try:
            report = await collect(i.user.id, guild, runtime, data_dir, Path(__file__).with_name('animations'))
            payload = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
            await i.followup.send('読み取り専用診断結果（ホスト診断は全体共通）', file=discord.File(io.BytesIO(payload), filename='diagnostic.json'), ephemeral=True)
        except Exception as exc:
            await i.followup.send('診断失敗：'+type(exc).__name__, ephemeral=True)
