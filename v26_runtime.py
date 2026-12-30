"""Integration wiring; Discord transport validates message ownership before mutation."""
import discord
from channel_store import ChannelStore
from channel_manager import ChannelManager
from discord_channels import DiscordChannels
from persistent_panels import Panels
from message_store import MessageStore
from message_manager import MessageManager
from recovery_manager import RecoveryManager

class MessageTransport:
 def __init__(self,bot): self.bot=bot
 async def message(self,g,c,m):
  ch=await self.bot.fetch_channel(c)
  if ch.guild.id!=g: raise PermissionError('guild mismatch')
  msg=await ch.fetch_message(m)
  if msg.author.id!=self.bot.user.id: raise PermissionError('foreign message')
  return msg
 async def delete(self,g,c,m):
  try: await (await self.message(g,c,m)).delete()
  except discord.NotFound: pass
 async def edit(self,g,c,m,text):
  await (await self.message(g,c,m)).edit(content=text,allowed_mentions=discord.AllowedMentions.none())

class Runtime:
 def __init__(self,bot,db,licenses,queue,delivery,drain,character,stats):
  self.bot,self.licenses=bot,licenses
  self.store=ChannelStore(db)
  self.channels=ChannelManager(self.store,licenses,DiscordChannels(bot,licenses))
  self.panels=Panels(bot,self.store,licenses,queue,delivery,drain,character,stats,db)
  self.messages=MessageManager(MessageStore(db),MessageTransport(bot),licenses.active)
  async def recover(g):
   row=self.store.get(g,'draw')
   if row: await drain(g,bot.get_channel(row[0]) or await bot.fetch_channel(row[0]))
  self.recovery=RecoveryManager(db,licenses,self.channels,self.panels,self.messages,recover)
  self.recovery.reconcile=lambda g:self.panels.replay.reconcile(g,lambda c,k,t:self.panels.find_replay(g,c,k,t))
  async def notify(g,job):
   row=self.store.get(g,'admin')
   if not row or not licenses.active(g): return
   ch=await bot.fetch_channel(row[0])
   if ch.guild.id!=g or not isinstance(ch,discord.TextChannel): return
   expected=self.channels.adapter.overwrites(g,"admin")
   if ch.permissions_for(ch.guild.default_role).view_channel or ch.overwrites!=expected: return
   await ch.send(f'おみくじ：自動処理停止 ({job})。管理者による確認が必要です。',allowed_mentions=discord.AllowedMentions.none())
  self.recovery.notify=notify
  bot.omikuji_runtime=self
 async def ready(self):
  if not getattr(self,'registered',False):
   self.panels.register(); self.registered=True
  self.recovery.start(lambda:[g.id for g in self.bot.guilds])
 async def result(self,g,d,c,m):
  row=self.store.get(g,'draw')
  if row and row[0]==c:
   self.messages.store.bind(g,'result',d,c,m)
   await self.messages.cleanup(g)
   await self.panels.ensure(g,move_draw=True)
