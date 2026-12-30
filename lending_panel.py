"""Owner-only remote licensing; no draw or queue mutations."""
import time
from license_store import expiration_from_days

class LendingActions:
    def __init__(self, licenses, get_guild):
        self.licenses, self.get_guild = licenses, get_guild

    def execute(self, actor, action, guild='', value=''):
        l = self.licenses
        l.require_owner(actor)
        if action == 'audit':
            return l.audit_history(actor)
        if action == 'list':
            return l.list_licenses(actor)
        if not guild.isascii() or not guild.isdecimal() or not 0 < int(guild) < 2**64:
            raise ValueError('サーバーIDが不正です。')
        guild = str(int(guild))
        row = l.get(guild)
        if action == 'status':
            return (guild, *row) if row else None
        if action == 'authorize':
            if not self.get_guild(int(guild)):
                raise ValueError('Botが参加していません。')
            days = int(value)
            l.authorize(actor, guild, expiration_from_days(days))
        else:
            if not row: raise ValueError('未登録です。')
            if action == 'suspend':
                if value != '停止': raise ValueError('停止の確認が必要です。')
                l.suspend(actor, guild)
            elif action == 'resume': l.resume(actor, guild)
            elif action == 'extend':
                days = int(value)
                if not 1 <= days <= 36500 or row[0] is None: raise ValueError('有限期限に1〜36500日を追加してください。')
                l.extend(actor, guild, max(int(time.time()), row[0])+days*86400)
            elif action == 'role':
                g = self.get_guild(int(guild))
                if g is None: raise ValueError('Botが参加していません。')
                role = None if value == '0' else g.get_role(int(value))
                if value != '0' and (role is None or role.id == g.id or role.managed):
                    raise ValueError('対象サーバーの通常ロールを指定してください。')
                l.set_role(actor, guild, g.owner_id, None if role is None else role.id)
            else: raise ValueError('不明な操作です。')
        return (guild, *l.get(guild))


def install(bot, licenses):
    import discord
    actions = LendingActions(licenses, bot.get_guild)
    labels = {'audit':'操作履歴','list':'貸出先一覧','status':'認証状況','authorize':'新規・再認証','extend':'期限延長','role':'管理ロール指定','suspend':'遠隔停止','resume':'貸出再開','diagnose':'遠隔診断','repair':'遠隔修復'}
    def describe(row):
        if row is None: return '未登録'
        guild, expires, enabled, role = row
        state = '停止中' if not enabled else '期限切れ' if expires is not None and expires <= time.time() else '有効'
        return f'{guild} | {state} | '+('無期限' if expires is None else f'<t:{expires}:F>')+f' | ロール: {role or "なし"}'
    class Entry(discord.ui.Modal):
        def __init__(self, action, actor):
            super().__init__(title=labels[action], timeout=300)
            self.action, self.actor = action, actor
            self.guild = discord.ui.TextInput(label='対象サーバーID', max_length=20)
            self.add_item(self.guild)
            self.value = discord.ui.TextInput(label={'authorize':'日数（0=無期限）','extend':'追加日数','role':'ロールID（0=解除）','suspend':'停止 と入力して確定'}.get(action,'確認'), max_length=20)
            if action in ('authorize','extend','role','suspend'): self.add_item(self.value)
        async def on_submit(self, i):
            if i.user.id != self.actor or i.user.id != licenses.owner_id:
                return await i.response.send_message('Bot所有者専用です。', ephemeral=True)
            try:
                if self.action == 'suspend' and self.value.value != '停止': raise ValueError('停止の確認が必要です。')
                if self.action in ('diagnose','repair'):
                    raw=self.guild.value
                    if not raw.isascii() or not raw.isdecimal() or not 0<int(raw)<2**63: raise ValueError('invalid guild')
                    g=int(raw); runtime=bot.omikuji_runtime
                    await i.response.defer(ephemeral=True,thinking=True)
                    if self.action=='repair':
                        if not licenses.active(g):
                            return await i.followup.send('認証無効：先に貸出再開してください。',ephemeral=True)
                        c,p=await runtime.recovery.remote_repair(g,i.user.id)
                        return await i.followup.send(f'チャンネル修復: {c} / パネル修復: {p}',ephemeral=True)
                    lines=[describe((str(g),*licenses.get(g)) if licenses.get(g) else None)]
                    try: await runtime.channels.adapter.diagnose(g); lines.append('基本権限: OK')
                    except Exception: lines.append('基本権限不足またはBot未参加')
                    for k in ('category','draw','history','admin'):
                        row=runtime.store.get(g,k)
                        try: status='取得成功' if row and await runtime.channels.adapter.lookup(g,row[0],k) else '未登録または不存在'
                        except discord.Forbidden as exc: status=f'アクセス拒否 ({exc.code})・登録維持'
                        except Exception: status='取得失敗・登録維持'
                        lines.append(f'{k}: {status}')
                    return await i.followup.send('\n'.join(lines),ephemeral=True)
                result = actions.execute(i.user.id,self.action,self.guild.value,self.value.value)
                msg = describe(result)
            except (ValueError, PermissionError, OverflowError): msg = '操作できません。ID・期限・認証状態を確認してください。'
            await i.response.send_message(msg,ephemeral=True,allowed_mentions=discord.AllowedMentions.none())
    class Panel(discord.ui.View):
        def __init__(self, actor):
            super().__init__(timeout=600)
            self.actor = actor
            self.page = 0
            self.mode = "list"
            menu = discord.ui.Select(placeholder='貸出管理操作',options=[discord.SelectOption(label=v,value=k) for k,v in labels.items()])
            menu.callback = self.choose
            self.menu = menu
            self.add_item(menu)
        async def interaction_check(self,i):
            if i.user.id == self.actor == licenses.owner_id: return True
            await i.response.send_message('Bot所有者専用です。',ephemeral=True)
            return False
        async def choose(self,i):
            if not await self.interaction_check(i): return
            action = self.menu.values[0]
            if action in ('list','audit'):
                self.mode=action
                self.page=0
                return await self.show(i)
            await i.response.send_modal(Entry(action,self.actor))
        async def show(self,i):
            if not await self.interaction_check(i): return
            if self.mode == 'audit':
                rows=actions.execute(i.user.id,'audit')
                await i.response.edit_message(content='操作履歴（最新10件）\n'+ ('\n'.join(f'{r[0]} | {r[2]} | {r[3]} | <t:{r[4]}:F>' for r in rows) or '履歴なし'),view=self,allowed_mentions=discord.AllowedMentions.none())
                return
            rows=actions.execute(i.user.id,'list')
            pages=max(1,(len(rows)+9)//10)
            self.page=max(0,min(self.page,pages-1))
            await i.response.edit_message(content=f'貸出管理 {self.page+1}/{pages}\n'+ ('\n'.join(map(describe,rows[self.page*10:self.page*10+10])) or '登録なし'),view=self,allowed_mentions=discord.AllowedMentions.none())
        @discord.ui.button(label='前ページ')
        async def prev(self,i,button):
            if not await self.interaction_check(i): return
            self.page-=1
            await self.show(i)
        @discord.ui.button(label='次ページ')
        async def next(self,i,button):
            if not await self.interaction_check(i): return
            self.page+=1
            await self.show(i)
    @bot.tree.command(name='貸出管理',description='Bot所有者専用：貸出先の遠隔管理')
    async def panel(i:discord.Interaction):
        if i.user.id != licenses.owner_id: return await i.response.send_message('Bot所有者専用です。',ephemeral=True)
        await i.response.send_message('貸出管理：操作を選択してください。',view=Panel(i.user.id),ephemeral=True)
