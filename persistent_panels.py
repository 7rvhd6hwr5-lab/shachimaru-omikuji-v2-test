"""Persistent Discord views; legacy command callbacks remain available."""
import asyncio, logging, time
import discord
from panel_core import PanelCore
from panel_refresh import refresh_after_drain
from panel_retry import retry_edit
from replay_guard import ReplayGuard
from replay_service import ReplayService
from image_worker import render_image
from result_image import render_result
import json
from datetime import datetime, timezone

class Panels:
 def __init__(self,bot,store,licenses,queue,delivery,drain,character,stats,db):
  self.bot,self.store,self.licenses,self.queue,self.delivery,self.drain,self.character,self.stats,self.db=bot,store,licenses,queue,delivery,drain,character,stats,db
  panel=self
  class QueueButton(discord.ui.DynamicItem[discord.ui.Button],template=r'v26:draw:(approve|reject):([0-9]+)'):
   def __init__(self,action,qid,row=None):
    self.action,self.qid=action,int(qid)
    super().__init__(discord.ui.Button(label=f'#{qid} '+('承認' if action=='approve' else '却下'),custom_id=f'v26:draw:{action}:{qid}',style=discord.ButtonStyle.success if action=='approve' else discord.ButtonStyle.danger,row=row))
   @classmethod
   async def from_custom_id(cls,interaction,item,match): return cls(match[1],int(match[2]))
   async def callback(self,interaction): await panel.individual(interaction,self.action,self.qid)
  self.QueueButton=QueueButton
  self.replay=ReplayService(db,licenses.active); self.guard=ReplayGuard(db); self.core=PanelCore(store,licenses); self.locks={}; self.tasks=set(); self.cleaned_pins={}
 def text(self,g,k):
  accepting,approval=self.core.settings(g); rows=self.queue.waiting(g)
  active=self.queue.db.execute("SELECT subject FROM v2_queue WHERE guild=? AND state='active'",(g,)).fetchone()
  if k=='history': return '📜 **おみくじ記録帳**\n過去の運勢・戦績を確認できます。'
  pending=[r for r in rows if r['state']=='pending']
  extra=('\n**承認待ち（最大5件）**\n'+'\n'.join(f"#{r['id']} {discord.utils.escape_markdown(str(r['subject']).replace(chr(10),' ')[:80])}" for r in pending[:5])) if k=='draw' and pending else ''
  if k=='draw' and len(pending)>3: extra+='\n※4・5件目の操作は「待機状況」から'
  return ('⛩️ **おみくじ処**' if k=='draw' else '⚙️ **おみくじ管理本部**')+f'\n受付：{"受付中" if accepting else "停止中"} / 承認制：{"ON" if approval else "OFF"}\n待機：{len(rows)}件 / 承認待ち：{sum(r["state"]=="pending" for r in rows)}件\n抽選中：{active[0] if active else "なし"}'+extra
 def view(self,k,g=None):
  v=discord.ui.View(timeout=None)
  options={'draw':[('回す','request'),('予約する','reserve'),('待機状況','waiting'),('申請取消','cancel'),('一括承認','all')],'admin':[('先頭承認','first'),('一括承認','all'),('受付停止・再開','accepting'),('認証制切替','approval'),('待機列管理','legacy_admin'),('拡張管理','legacy_extension'),('投稿予約解除','release')],'history':[('自分の履歴','own'),('最新の抽選','latest'),('履歴検索','search'),('履歴画像を公開','replay'),('自分の戦績','stats'),('サーバー戦績','server')]}[k]
  for index,(label,a) in enumerate(options):
   b=discord.ui.Button(label=label,custom_id=f'v26:{k}:{a}',row=(0 if index<2 else 1) if k=='draw' else None,style=discord.ButtonStyle.success if a=='request' else discord.ButtonStyle.primary if a=='reserve' else discord.ButtonStyle.secondary)
   async def cb(i,action=a): await self.action(i,k,action)
   b.callback=cb; v.add_item(b)
  if k=='draw' and g is not None:
   for index,r in enumerate([r for r in self.queue.waiting(g) if r['state']=='pending'][:3]):
    for a in ('approve','reject'): v.add_item(self.QueueButton(a,r['id'],row=index+2))
  return v
 def register(self):
  self.bot.add_dynamic_items(self.QueueButton)
  for k in ('draw','admin','history'): self.bot.add_view(self.view(k))
 async def ensure(self,g,move_draw=False,strict=False):
  async with self.locks.setdefault(g,asyncio.Lock()):
   failed=False
   for k in ('draw','admin','history'):
    try:
     if not self.licenses.active(g): return
     row=self.store.get(g,k)
     if not row:
      if k=='admin': raise RuntimeError('admin channel not registered')
      continue
     ch=await self.bot.fetch_channel(row[0]); old=self.core.panel(g,k); msg=None
     if ch.guild.id!=g: raise ValueError('guild mismatch')
     if old and old[0]==ch.id:
      try: msg=await ch.fetch_message(old[1])
      except discord.NotFound: pass
     if msg and msg.author.id!=self.bot.user.id: raise ValueError('foreign message')
     if not self.licenses.active(g): return
     if k=='admin':
      if ch.permissions_for(ch.guild.default_role).view_channel: raise PermissionError('admin channel is public')
      license_row=self.licenses.get(g)
      allowed={ch.guild.me.id,self.licenses.owner_id,ch.guild.owner_id}
      if license_row and license_row[2]: allowed.add(int(license_row[2]))
      if any(target.id not in allowed and overwrite.view_channel is True for target,overwrite in ch.overwrites.items()):
       raise PermissionError('admin channel has unexpected view grants')
     content=self.text(g,k); view=self.view(k,g)
     if msg is None or (k=='draw' and move_draw) or self.guard.pending(g,"panel",f"{k}:{ch.id}:{old[1] if old else 0}"):
      previous=msg
      key=f"{k}:{ch.id}:{old[1] if old else 0}"
      fresh=self.guard.reserve(g,"panel",key)
      marker,created=self.guard.pending(g,"panel",key)
      if not marker: raise RuntimeError("旧投稿予約：管理者確認が必要")
      found=None
      if not fresh:
       found=await self.find_replay(g,ch.id,marker,created)
       if found is None and time.time()-created<60: raise RuntimeError('投稿確認待ち')
      if found is not None:
       msg=await ch.fetch_message(found)
      else:
       if not self.licenses.active(g): return
       try:
        msg=await ch.send(content+'\n'+marker,view=view,allowed_mentions=discord.AllowedMentions.none())
       except discord.HTTPException as exc:
        if exc.status in (400,403,404): self.guard.clear(g,'panel',key)
        raise
      if msg.author.id!=self.bot.user.id or not self.licenses.active(g): raise PermissionError('panel ownership or license')
      self.core.bind(g,k,ch.id,msg.id)
      self.guard.clear(g,"panel",key)
      if previous is not None and previous.id!=msg.id:
       try: await previous.delete()
       except discord.NotFound: pass
      # Strip the recovery marker only after the durable binding.
      await retry_edit(lambda: msg.edit(content=content,view=view,allowed_mentions=discord.AllowedMentions.none()),active=lambda:self.licenses.active(g))
     else:
      expected=[(b.custom_id,b.label,b.style) for b in (getattr(x,"item",x) for x in view.children)]
      actual=[(getattr(b,'custom_id',None),getattr(b,'label',None),getattr(b,'style',None)) for r in msg.components for b in r.children]
      expected_rows=[[b.custom_id for b in (getattr(x,'item',x) for x in view.children) if b.row==n] for n in range(5)] if k=='draw' else None
      actual_rows=[[getattr(b,'custom_id',None) for b in r.children] for r in msg.components]
      if msg.content!=content or actual!=expected or (expected_rows is not None and actual_rows!=[r for r in expected_rows if r]): await retry_edit(lambda: msg.edit(content=content,view=view,allowed_mentions=discord.AllowedMentions.none()),active=lambda:self.licenses.active(g))
     if k=='draw' and not msg.pinned and self.licenses.active(g):
      try: await msg.pin(reason='おみくじ操作パネル')
      except discord.HTTPException: logging.warning('おみくじパネルのピン留め失敗 guild=%s',g,exc_info=True)
     if k=='draw' and self.cleaned_pins.get(g)!=msg.id:
      if await self.clean_pin_notice(ch,msg.id): self.cleaned_pins[g]=msg.id
    except Exception:
     logging.exception('panel repair failed guild=%s kind=%s',g,k)
     failed=True
   if failed and strict: raise RuntimeError('one or more panels failed')
   return not failed
 async def clean_pin_notice(self,ch,message_id):
  # Delete only the system notice for this bot's own panel, never user posts.
  try:
   async for notice in ch.history(limit=20):
    if (notice.type==discord.MessageType.pins_add and notice.author.id==self.bot.user.id
        and notice.reference and notice.reference.message_id==message_id):
     try: await notice.delete()
     except discord.NotFound: pass
     return True
  except discord.HTTPException: logging.warning('pin notice cleanup failed',exc_info=True)
  return False
 def start(self,g,ch):
  async def run():
   try: await refresh_after_drain(self.drain,self.ensure,g,ch)
   except Exception: logging.exception('v26 drain')
  t=asyncio.create_task(run()); self.tasks.add(t); t.add_done_callback(self.tasks.discard)
 async def find_replay(self,g,c,marker,created):
  ch=await self.bot.fetch_channel(c)
  if ch.guild.id!=g: raise PermissionError('guild mismatch')
  async for msg in ch.history(limit=None,after=datetime.fromtimestamp(created-5,timezone.utc)):
   if msg.author.id==self.bot.user.id and msg.content.endswith('\n'+marker): return msg.id
  return None
 def draw_admin(self,i):
  return bool(i.guild and i.message and self.core.allowed(i.guild_id,'draw',i.channel_id,i.message.id,i.user.id,i.guild.owner_id,[r.id for r in getattr(i.user,'roles',[])]) and self.licenses.is_admin(i.user.id,i.guild_id,i.guild.owner_id,[r.id for r in getattr(i.user,'roles',[])]))
 async def individual(self,i,a,qid,source=None):
  g=i.guild_id
  async def reply(s): await i.response.send_message(s,ephemeral=True)
  def pending(): return any(r['id']==qid and r['state']=='pending' for r in self.queue.waiting(g))
  source=source or i
  def authorized(j):
   return j.guild_id==g and j.user.id==source.user.id and self.core.allowed(g,'draw',source.channel_id,source.message.id,j.user.id,j.guild.owner_id,[r.id for r in getattr(j.user,'roles',[])]) and self.licenses.is_admin(j.user.id,g,j.guild.owner_id,[r.id for r in getattr(j.user,'roles',[])])
  if not authorized(i): return await reply('操作権限がありません。')
  if not pending(): return await reply('対象はすでに処理されています。')
  if a=='approve':
   n=self.delivery.approve(g,qid,i.channel_id)
   await reply(f'#{qid}：{n}件承認')
   if n: self.start(g,i.channel)
   await self.ensure(g)
   return
  actor=i.user.id; view=discord.ui.View(timeout=60)
  b=discord.ui.Button(label=f'#{qid} を却下する',style=discord.ButtonStyle.danger)
  async def confirm(j):
   if j.user.id!=actor or j.guild_id!=g or not authorized(j) or not pending():
    return await j.response.send_message('権限なし、または処理済みです。',ephemeral=True)
   n=self.queue.reject(g,qid)
   await j.response.edit_message(content=f'#{qid}：{n}件却下',view=None)
   await self.ensure(g)
  b.callback=confirm; view.add_item(b)
  await i.response.send_message(f'#{qid} を却下しますか？',view=view,ephemeral=True)
 async def action(self,i,k,a):
  g=i.guild_id
  async def reply(s): await i.response.send_message(s,ephemeral=True,allowed_mentions=discord.AllowedMentions.none())
  if not i.guild or not i.message or not self.core.allowed(g,k,i.channel_id,i.message.id,i.user.id,i.guild.owner_id,[r.id for r in getattr(i.user,'roles',[])]): return await reply('操作権限がありません。')
  if a in ('request','reserve'):
   accepting,approval=self.core.settings(g)
   if not accepting: return await reply('受付停止中です。')
   isadmin=self.licenses.is_admin(i.user.id,g,i.guild.owner_id,[r.id for r in i.user.roles])
   try: q=self.queue.submit(g,i.user.id,i.user.display_name,None if isadmin else 1)
   except ValueError: return await reply('同時申請上限です。')
   if not approval: self.delivery.approve(g,q,i.channel_id)
   await reply(('予約' if a=='reserve' else '抽選申請')+f' #{q}'+('：承認待ち' if approval else '：受付完了'))
   if not approval: self.start(g,i.channel)
  elif a=='waiting':
   rows=self.queue.waiting(g); own=[str(n+1) for n,r in enumerate(rows) if r['requester']==i.user.id]
   content=f'待機 {len(rows)}件 / 自分の順番：'+(','.join(own) or 'なし')+'\n'+'\n'.join(f"#{r['id']} {r['subject']} {r['state']}" for r in rows[:5])
   if self.draw_admin(i):
    pending=[r for r in rows if r['state']=='pending'][:5]
    if pending:
     view=discord.ui.View(timeout=60)
     for index,r in enumerate(pending):
      for action in ('approve','reject'):
       qid=r['id']; b=discord.ui.Button(label=f'#{qid} '+('承認' if action=='approve' else '却下'),style=discord.ButtonStyle.success if action=='approve' else discord.ButtonStyle.danger,row=index)
       async def cb(j,a=action,q=qid): await self.individual(j,a,q,source=i)
       b.callback=cb; view.add_item(b)
     return await i.response.send_message(content,view=view,ephemeral=True,allowed_mentions=discord.AllowedMentions.none())
   return await reply(content)
  elif a=='cancel':
   rows=[r for r in self.queue.waiting(g) if r['requester']==i.user.id]
   if len(rows)!=1: return await reply('対象が複数またはありません。番号指定の /申請取消 を利用してください。')
   self.queue.cancel(g,rows[0]['id'],i.user.id); await reply('取消しました。')
  elif a in ('first','all'):
   if k=='draw' and not self.draw_admin(i): return await reply('操作権限がありません。')
   row=self.store.get(g,'draw'); ch=self.bot.get_channel(row[0]) if row else None
   if not ch: return await reply('投稿先がありません。')
   pending=[r for r in self.queue.waiting(g) if r['state']=='pending']
   if not pending: return await reply('承認待ちなし')
   n=self.delivery.approve(g,pending[0]['id'] if a=='first' else None,ch.id); await reply(f'{n}件承認'); self.start(g,ch)
  elif a=='accepting': self.core.toggle(g,a); await reply('受付設定を変更しました。')
  elif a=='approval':
   view=discord.ui.View(timeout=60); b=discord.ui.Button(label='変更する',style=discord.ButtonStyle.danger); actor=i.user.id; before=self.core.settings(g)[1]
   async def confirm(j):
    if j.user.id!=actor or j.guild_id!=g or not self.licenses.is_admin(actor,g,j.guild.owner_id,[r.id for r in j.user.roles]) or self.core.settings(g)[1]!=before: return await j.response.send_message('操作期限切れまたは権限なし',ephemeral=True)
    self.core.toggle(g,'approval'); await j.response.edit_message(content='変更しました。既存の承認待ちは維持します。',view=None); await self.ensure(g)
   b.callback=confirm; view.add_item(b); return await i.response.send_message('承認制を変更しますか？',view=view,ephemeral=True)
  elif a in ('legacy_admin','legacy_extension'):
   command=self.bot.tree.get_command('管理画面' if a=='legacy_admin' else '拡張管理')
   if command is None: return await reply('管理機能が利用できません。')
   return await command.callback(i)
  elif a=='release':
   panel=self
   class Release(discord.ui.Modal,title='投稿予約解除'):
    kind=discord.ui.TextInput(label='対象（draw / history / admin）',max_length=7)
    confirmation=discord.ui.TextInput(label='解除 と入力',max_length=2)
    async def on_submit(self,j):
     def authorized():
      return j.guild_id==g and j.user.id==i.user.id and panel.core.allowed(g,'admin',i.channel_id,i.message.id,j.user.id,j.guild.owner_id,[r.id for r in j.user.roles])
     if not authorized() or self.confirmation.value!='解除': return await j.response.send_message('権限または確認が不足しています。',ephemeral=True)
     await j.response.defer(ephemeral=True)
     try:
      async with panel.locks.setdefault(g,asyncio.Lock()):
       k=self.kind.value
       if k not in ('draw','history','admin'): raise ValueError('invalid kind')
       row=panel.store.get(g,k); old=panel.core.panel(g,k)
       if not row: raise ValueError('channel missing')
       c=row[0]; key=f'{k}:{c}:{old[1] if old else 0}'
       released=await panel.guard.release(g,'panel',key,authorized,lambda marker,created:panel.find_replay(g,c,marker,created),True)
      await j.followup.send('予約解除済み。手動修復を実行してください。' if released else '対象予約なし',ephemeral=True)
     except Exception: await j.followup.send('解除できません。既存投稿・権限・通信状態を確認してください。',ephemeral=True)
   return await i.response.send_modal(Release())
  elif a=='replay':
   panel=self
   class Replay(discord.ui.Modal,title='履歴画像を公開'):
    number=discord.ui.TextInput(label='抽選番号',max_length=18)
    async def on_submit(self,j):
     if j.guild_id!=g or j.user.id!=i.user.id or not panel.licenses.active(g): return await j.response.send_message('権限なし',ephemeral=True)
     await j.response.defer(ephemeral=True)
     try:
      d=int(self.number.value); row=panel.store.get(g,'history')
      if not row: raise ValueError('履歴チャンネルなし')
      ch=await panel.bot.fetch_channel(row[0])
      if ch.guild.id!=g: raise PermissionError('guild mismatch')
      async def send(r,marker):
       png=await render_image(render_result,json.loads(r[2]),r[1],r[0])
       try:
        if not panel.licenses.active(g): raise PermissionError('inactive')
        if not HistorySearch(panel.db).search(g,j.user.id,admin=panel.licenses.is_admin(j.user.id,g,j.guild.owner_id,[x.id for x in j.user.roles]),draw=d): raise PermissionError('権限なし')
        msg=await ch.send(f'おみくじ 結果 #{d}\n'+marker,file=discord.File(png,filename='omikuji.png'),allowed_mentions=discord.AllowedMentions.none()); return msg.id
       finally: png.close()
      from history_search import HistorySearch
      m=await panel.replay.publish(g,j.user.id,d,ch.id,panel.licenses.is_admin(j.user.id,g,j.guild.owner_id,[x.id for x in j.user.roles]),send,lambda c,k,t:panel.find_replay(g,c,k,t))
      await j.followup.send(f'公開済み：https://discord.com/channels/{g}/{ch.id}/{m}',ephemeral=True)
     except Exception: await j.followup.send('公開できません。権限・番号・投稿状態を確認してください。',ephemeral=True)
   return await i.response.send_modal(Replay())
  elif a=='search':
   from history_search import HistorySearch
   panel=self
   class Search(discord.ui.Modal,title='履歴検索'):
    name=discord.ui.TextInput(label='名前（部分一致）',required=False,max_length=100)
    number=discord.ui.TextInput(label='抽選番号',required=False,max_length=18)
    rank=discord.ui.TextInput(label='吉凶（内部区分）',required=False,max_length=30)
    period=discord.ui.TextInput(label='期間（日数：7、30など）',required=False,max_length=4)
    async def on_submit(self,j):
     if j.user.id!=i.user.id or j.guild_id!=g or not panel.licenses.active(g): return await j.response.send_message('権限なし',ephemeral=True)
     try: number=int(self.number.value) if self.number.value else None
     except ValueError: return await j.response.send_message('番号が不正です',ephemeral=True)
     from datetime import datetime,timedelta,timezone
     try:
      days=int(self.period.value) if self.period.value else None
      if days is not None and not 1<=days<=3650: raise ValueError()
     except ValueError: return await j.response.send_message('期間が不正です',ephemeral=True)
     start=(datetime.now(timezone.utc)-timedelta(days=days)).strftime('%Y-%m-%d %H:%M:%S') if days else None
     filters=dict(name=self.name.value or None,draw=number,rank=self.rank.value or None,start=start)
     page=0
     def authorized(x): return x.guild_id==g and x.user.id==i.user.id and panel.licenses.active(g)
     def rows(x): return HistorySearch(panel.db).search(g,x.user.id,admin=panel.licenses.is_admin(x.user.id,g,x.guild.owner_id,[r.id for r in x.user.roles]),page=page,**filters)
     def content(rr): return ('\n'.join(f'#{r[0]} {r[1]} {json.loads(r[2])["rank"]}' for r in rr) or '履歴なし')[:1850]+f'\nページ {page+1}'
     view=discord.ui.View(timeout=300)
     for label,delta in [('前へ',-1),('次へ',1)]:
      button=discord.ui.Button(label=label)
      async def turn(x,step=delta):
       nonlocal page
       if not authorized(x): return await x.response.send_message('権限なし',ephemeral=True)
       old=page; page=max(0,page+step); rr=rows(x)
       if not rr and page>old: page=old; rr=rows(x)
       await x.response.edit_message(content=content(rr),view=view,allowed_mentions=discord.AllowedMentions.none())
      button.callback=turn; view.add_item(button)
     await j.response.send_message(content(rows(j)),view=view,ephemeral=True,allowed_mentions=discord.AllowedMentions.none())
   return await i.response.send_modal(Search())
  elif a in ('own','latest'):
   from history_search import HistorySearch
   rows=HistorySearch(self.db).search(g,i.user.id,latest=a=='latest')
   return await reply('\n'.join(f'#{r[0]} {r[1]} {json.loads(r[2])["rank"]}' for r in rows) or '履歴なし')
  elif a in ('stats','server'): return await reply(self.stats.format(g,f'discord:{i.user.id}') if a=='stats' else self.stats.format(g))
  else: return await reply('未対応操作')
  await self.ensure(g)
