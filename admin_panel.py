import asyncio, logging
import discord
from admin_store import AdminActions

def install(bot, queue, delivery, licenses, drain):
    actions=AdminActions(queue,delivery,licenses)
    class Panel(discord.ui.View):
        def __init__(self, guild, actor, channel, page=0, selected=None):
            super().__init__(timeout=600)
            self.guild,self.actor,self.channel=guild,actor,channel
            self.page,self.selected=page,selected
            rows=queue.waiting(guild)
            self.page=min(max(0,page),max(0,(len(rows)-1)//25))
            subset=rows[self.page*25:self.page*25+25]
            if subset:
                menu=discord.ui.Select(placeholder='対象の申請を選択',row=0,options=[discord.SelectOption(label=f"#{r['id']} {r['subject']}"[:100],value=str(r['id']),description='承認待ち' if r['state']=='pending' else '抽選待機中',default=r['id']==selected) for r in subset])
                async def select(i):
                    await self.refresh(i,selected=int(menu.values[0]))
                menu.callback=select; self.add_item(menu)
            for label,action,row in [('個別承認','approve',1),('一括承認','all',1),('却下','reject',1),('順番↑','up',2),('順番↓','down',2),('抽選再開','resume',2),('更新','refresh',3),('前ページ','prev',3),('次ページ','next',3)]:
                b=discord.ui.Button(label=label,row=row,style=discord.ButtonStyle.danger if action=='reject' else discord.ButtonStyle.secondary,disabled=(action in ('approve','reject','up','down') and selected is None) or (action=='prev' and self.page==0) or (action=='next' and (self.page+1)*25>=len(rows)))
                async def callback(i,a=action): await self.act(i,a)
                b.callback=callback; self.add_item(b)
        async def interaction_check(self,i):
            if i.guild_id==self.guild and i.user.id==self.actor and isinstance(i.user,discord.Member) and licenses.is_admin(i.user.id,i.guild_id,i.guild.owner_id,[r.id for r in i.user.roles]): return True
            await i.response.send_message('操作権限がありません。',ephemeral=True); return False
        def text(self):
            rows=queue.waiting(self.guild)
            pending=sum(r['state']=='pending' for r in rows)
            return f'⛩️ おみくじ管理画面\n承認待ち：{pending}件 / 抽選待機：{len(rows)-pending}件\nページ：{self.page+1} / {max(1,(len(rows)+24)//25)}\n選択：{self.selected or "なし"}\n新規承認の投稿先：<#{self.channel.id}>'
        async def refresh(self,i,selected=None,page=None,note=''):
            v=Panel(self.guild,self.actor,self.channel,self.page if page is None else page,selected)
            await i.response.edit_message(content=v.text()+('\n'+note if note else ''),view=v,allowed_mentions=discord.AllowedMentions.none())
        async def act(self,i,a):
            if a in ('prev','next'): return await self.refresh(i,page=self.page+(-1 if a=='prev' else 1))
            try:
                n=actions.execute(self.guild,i.user.id,i.guild.owner_id,[r.id for r in i.user.roles],a,self.selected,self.channel.id)
            except (ValueError,PermissionError) as e: return await self.refresh(i,note=str(e))
            await self.refresh(i,selected=self.selected if a in ('up','down') else None,note='更新しました。' if a=='refresh' else '再開を要求しました。' if a=='resume' else f'処理：{n}件')
            if a in ('approve','all','resume'):
                try: await drain(self.guild,self.channel)
                except Exception:
                    logging.exception('管理画面からの抽選停止')
                    await i.followup.send('抽選が停止しました。ログを確認してください。',ephemeral=True)
    @bot.tree.command(name='管理画面',description='管理者専用の抽選管理パネル')
    @discord.app_commands.guild_only()
    async def panel(i:discord.Interaction):
        if not isinstance(i.user,discord.Member) or not licenses.is_admin(i.user.id,i.guild_id,i.guild.owner_id,[r.id for r in i.user.roles]):
            return await i.response.send_message('管理者専用です。',ephemeral=True)
        if not isinstance(i.channel,discord.TextChannel): return await i.response.send_message('テキストチャンネルで開いてください。',ephemeral=True)
        v=Panel(i.guild_id,i.user.id,i.channel)
        await i.response.send_message(v.text(),view=v,ephemeral=True,allowed_mentions=discord.AllowedMentions.none())
