import asyncio, io, logging, os, datetime
from backup_async import snapshot
import discord
from backup_bundle import Bundle, DAY
from backup_policy import private_channel, backup_message, cutoff, MARK
def install(bot,root,owner):
 key=os.getenv('BACKUP_KEY'); cid=os.getenv('BACKUP_CHANNEL_ID')
 if not key or not cid:
  logging.warning('Backup disabled: BACKUP_KEY / BACKUP_CHANNEL_ID missing'); return
 bundle=Bundle(root,owner,key.encode()); lock=asyncio.Lock()
 async def channel():
  ch=await bot.fetch_channel(int(cid))
  if not isinstance(ch,discord.TextChannel) or ch.guild.owner_id!=owner: raise PermissionError('backup channel must be in owner guild')
  if not ch.guild.chunked: await ch.guild.chunk(cache=True)
  if not private_channel(ch.guild,ch,owner,bot.user.id): raise PermissionError('backup channel visibility cannot be verified')
  return ch
 async def tick():
  async with lock:
   ch=await channel(); now=datetime.datetime.now(datetime.timezone.utc); latest=None
   # Recent history is bounded by time and stops at the first valid backup.
   async for m in ch.history(limit=None,after=cutoff(now),oldest_first=False):
    if backup_message(m,bot.user.id):
     latest=(now-m.created_at).total_seconds(); break
   if latest is None or latest>=DAY:
    data=await snapshot(bundle,owner)
    ch=await channel()
    await ch.send(MARK,file=discord.File(io.BytesIO(data),filename='omikuji.enc'))
   # Retention sweep is paginated and limited to once per day, not every tick.
   if not getattr(bot,'backup_pruned_at',None) or (now-bot.backup_pruned_at).total_seconds()>=DAY:
    async for m in ch.history(limit=None,before=cutoff(now)):
     if backup_message(m,bot.user.id): await m.delete()
    bot.backup_pruned_at=now
 async def notify_failure():
  try:
   user=await bot.fetch_user(owner)
   await user.send('おみくじBotのバックアップに失敗しました。設定・権限・ログを確認してください。')
  except Exception: logging.exception('backup failure notification failed')
 async def loop():
  notified=False
  while not bot.is_closed():
   try:
    await tick(); notified=False
   except Exception:
    logging.exception('backup failed')
    if not notified:
     await notify_failure(); notified=True
   await asyncio.sleep(300)
 @bot.listen('on_ready')
 async def start_backup():
  if not getattr(bot,'backup_task',None) or bot.backup_task.done(): bot.backup_task=asyncio.create_task(loop())
 @bot.tree.command(name='バックアップ復元',description='所有者専用：復元候補を作成（稼働DBは変更しない）')
 async def restore(i:discord.Interaction,投稿id:str):
  if i.user.id!=owner: return await i.response.send_message('所有者専用',ephemeral=True)
  await i.response.defer(ephemeral=True)
  try:
   async with lock:
    ch=await channel(); m=await ch.fetch_message(int(投稿id))
    if not backup_message(m,bot.user.id): raise ValueError('invalid message')
    dest=await asyncio.to_thread(bundle.restore,owner,await m.attachments[0].read())
   await i.followup.send(f'復元候補を作成: {dest.name}。停止後に手動切替が必要です。',ephemeral=True)
  except Exception:
   logging.exception('restore failed'); await i.followup.send('復元失敗。ログを確認してください。',ephemeral=True)
