"""Discord transport; never adopt channels by name."""
import discord
import logging

class DiscordChannels:
 def __init__(self,bot,licenses): self.bot,self.licenses=bot,licenses
 def guild(self,g):
  obj=self.bot.get_guild(g)
  if obj is None or obj.me is None: raise RuntimeError('guild unavailable')
  return obj
 async def diagnose(self,g):
  p=self.guild(g).me.guild_permissions
  if not all(getattr(p,k,False) for k in ('manage_channels','manage_roles','view_channel','send_messages','embed_links','attach_files','read_message_history')): raise PermissionError('Bot権限不足')
 async def lookup(self,g,c,k):
  try: obj=await self.bot.fetch_channel(c)
  except discord.NotFound: return None
  except discord.Forbidden as exc:
   logging.warning("channel inaccessible guild=%s kind=%s channel=%s code=%s; registry retained",g,k,c,exc.code)
   raise
  cls=discord.CategoryChannel if k=='category' else discord.TextChannel
  if not isinstance(obj,cls) or obj.guild.id!=g: raise ValueError('channel mismatch')
  return obj.id
 def overwrites(self,g,k):
  guild=self.guild(g); private=k=='admin'
  ow={guild.default_role:discord.PermissionOverwrite(view_channel=not private,read_message_history=not private,send_messages=False,send_messages_in_threads=False,create_public_threads=False,create_private_threads=False),guild.me:discord.PermissionOverwrite(view_channel=True,send_messages=True,embed_links=True,attach_files=True,read_message_history=True,manage_messages=guild.me.guild_permissions.manage_messages)}
  if private:
   # Do not request unrelated thread permission changes on a private channel.
   # Discord rejects overwrites for permissions the bot cannot manage.
   ow[guild.default_role]=discord.PermissionOverwrite(view_channel=False,send_messages=False)
   ow[guild.me]=discord.PermissionOverwrite(view_channel=True,send_messages=True,embed_links=True,attach_files=True,read_message_history=True)
   row=self.licenses.get(g); role=guild.get_role(int(row[2])) if row and row[2] else None
   if role and role!=guild.default_role: ow[role]=discord.PermissionOverwrite(view_channel=True,read_message_history=True,send_messages=False)
   owner=guild.get_member(self.licenses.owner_id)
   if owner and owner!=guild.me: ow[owner]=discord.PermissionOverwrite(view_channel=True,read_message_history=True,send_messages=False)
  # Discord only permits overwrites for permissions held by the bot.
  # Optional restrictions must not prevent creation on another guild.
  held=guild.me.guild_permissions
  for target,overwrite in ow.items():
   for key,value in list(overwrite):
    if value is not None and not getattr(held,key,False):
     setattr(overwrite,key,None)
     logging.info('optional overwrite omitted guild=%s kind=%s permission=%s',g,k,key)
  return ow
 async def create(self,g,k,n,p):
  guild=self.guild(g)
  if not self.licenses.active(g): raise PermissionError('inactive')
  await self.diagnose(g)
  if k=='category': obj=await guild.create_category(n,overwrites=self.overwrites(g,k))
  else:
   parent=guild.get_channel(p) or await self.bot.fetch_channel(p)
   if not isinstance(parent,discord.CategoryChannel) or parent.guild.id!=g: raise ValueError('parent mismatch')
   ow=self.overwrites(g,k)
   effective=parent.permissions_for(guild.me)
   required=('manage_channels','manage_roles','view_channel','send_messages','embed_links','attach_files','read_message_history')
   missing=[key for key in required if not getattr(effective,key,False)]
   if missing: raise PermissionError('category effective permissions missing: '+','.join(missing))
   for overwrite in ow.values():
    for key,value in list(overwrite):
     if value is not None and not getattr(effective,key,False):
      setattr(overwrite,key,None)
   logging.info('channel create guild=%s kind=%s overwrites targets=%s',g,k,len(ow))
   obj=await guild.create_text_channel(n,category=parent,overwrites=ow)
  return obj.id
 async def secure(self,g,c,k):
  if not self.licenses.active(g): raise PermissionError('inactive')
  if await self.lookup(g,c,k) is None: raise RuntimeError('missing channel')
  await self.diagnose(g)
  obj=await self.bot.fetch_channel(c); ow=self.overwrites(g,k)
  if obj.overwrites!=ow: await obj.edit(overwrites=ow)
  actual=await self.bot.fetch_channel(c)
  if k=='admin' and actual.permissions_for(actual.guild.default_role).view_channel:
   raise PermissionError('admin channel is public')
  logging.info("channel repair guild=%s kind=%s everyone_view=%s",g,k,actual.permissions_for(actual.guild.default_role).view_channel)
 async def has_children(self,g,c):
  return any(getattr(x,'category_id',None)==c for x in await self.guild(g).fetch_channels())
 async def delete(self,g,c,k):
  if self.licenses.active(g): return
  if await self.lookup(g,c,k) is not None:
   obj=await self.bot.fetch_channel(c)
   if not self.licenses.active(g): await obj.delete(reason='おみくじ貸出停止')
