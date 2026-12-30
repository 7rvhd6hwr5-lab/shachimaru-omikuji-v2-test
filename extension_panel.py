from result_image import render_result
from image_worker import render_image
from animation import select as select_animation
import asyncio,json,discord
from fortune_rules import SPECIAL,RANKS
def character_label(key): return "らべあ" if key=="熊B" else key
from fortune_content import result_text

def install(bot,db,store,queue,admin,licenses,character,draw,header,vault,stats):
 header_locks={}
 def allowed(i): return admin(i) and licenses.active(i.guild_id)
 class Modal(discord.ui.Modal):
  def __init__(self,origin,title,labels,callback):
   super().__init__(title=title); self.fn=callback; self.inputs=[]; self.guild=origin.guild_id; self.actor=origin.user.id
   for label in labels:
    x=discord.ui.TextInput(label=label,max_length=100); self.add_item(x); self.inputs.append(x)
  async def on_submit(self,i):
   if i.guild_id!=self.guild or i.user.id!=self.actor or not allowed(i): return await i.response.send_message('権限なし',ephemeral=True)
   try: await self.fn(i,*[str(x.value).strip() for x in self.inputs])
   except ValueError as e: await i.response.send_message(str(e),ephemeral=True)
 class Panel(discord.ui.View):
  def __init__(self,i):
   super().__init__(timeout=600); self.guild=i.guild_id; self.actor=i.user.id
   for label,fn in [('代理・名前',self.proxy_name),('代理・メンバー',self.proxy_member),('代理・過去ID',self.proxy_prior),('ヘッダー生成',self.headers),('配布済みにする',self.issue),('配布状況',self.status),('キャラクター',self.char),('特殊名変更',self.rename),('特殊名初期化',self.reset),('テスト抽選',self.test),('代理履歴',self.priors),('個人戦績',self.personal_stats),('代理戦績',self.proxy_stats),('サーバー戦績',self.server_stats)]:
    b=discord.ui.Button(label=label); b.callback=fn; self.add_item(b)
  async def interaction_check(self,i):
   if i.guild_id==self.guild and i.user.id==self.actor and allowed(i): return True
   await i.response.send_message('権限なし',ephemeral=True); return False
  async def submit(self,i,name,member=None,prior=None):
   key,name,member=store.proxy(i.guild_id,name,member,prior)
   qid=queue.submit(i.guild_id,i.user.id,name,None,proxy=(key,member))
   await i.response.send_message(f'代理申請 #{qid}：承認待ち',ephemeral=True)
  async def proxy_name(self,i): await i.response.send_modal(Modal(i,'代理抽選',['名前'],self.submit))
  async def proxy_prior(self,i):
   async def run(j,key): await self.submit(j,'',prior=key)
   await i.response.send_modal(Modal(i,'過去の代理対象',['代理ID'],run))
  async def proxy_member(self,i):
   v=discord.ui.View(timeout=120); s=discord.ui.UserSelect(placeholder='メンバーを選択')
   async def cb(j):
    if not await self.interaction_check(j): return
    m=s.values[0]; await self.submit(j,m.display_name,m.id)
   s.callback=cb; v.add_item(s); await i.response.send_message('対象を選択',view=v,ephemeral=True)
  async def priors(self,i):
   rows=db.execute('SELECT id,name FROM v2_proxy WHERE guild=? ORDER BY rowid DESC LIMIT 20',(i.guild_id,)).fetchall()
   await i.response.send_message(('\n'.join(f'{r[1]}: {r[0]}' for r in rows) or 'なし')[:1900],ephemeral=True,allowed_mentions=discord.AllowedMentions.none())
  async def personal_stats(self,i):
   async def run(j,uid):
    if not uid.isdecimal(): raise ValueError('DiscordユーザーIDを入力')
    await j.response.send_message(stats.format(j.guild_id,f'discord:{int(uid)}'),ephemeral=True)
   await i.response.send_modal(Modal(i,'個人戦績',['DiscordユーザーID'],run))
  async def proxy_stats(self,i):
   async def run(j,key):
    key,name,member=store.proxy(j.guild_id,'',prior=key)
    await j.response.send_message(stats.format(j.guild_id,f'discord:{member}' if member is not None else f'guest:{key}'),ephemeral=True)
   await i.response.send_modal(Modal(i,'代理戦績',['代理ID'],run))
  async def server_stats(self,i):
   await i.response.send_message(stats.format(i.guild_id),ephemeral=True)
  async def headers(self,i):
   async def run(j,ids):
    nums=list(dict.fromkeys(int(x) for x in ids.split(',')))
    if not nums or any(n<=0 for n in nums): raise ValueError('正の抽選番号を指定')
    rows=[db.execute('SELECT result FROM draws WHERE guild=? AND id=?',(j.guild_id,n)).fetchone() for n in nums]
    if any(r is None for r in rows): raise ValueError('履歴なし')
    await j.response.defer(ephemeral=True,thinking=True)
    try:
     ch=await vault(j.guild)
     count=0
     async with header_locks.setdefault(j.guild_id,asyncio.Lock()):
      for n,r in zip(nums,rows):
       if not allowed(j): break
       png=await render_image(header,json.loads(r[0]))
       if not allowed(j):
        png.close(); break
       await ch.send(f'#{n}',file=discord.File(png,filename=f'omikuji_{n}.png')); store.status(j.guild_id,n,'generated'); count+=1
     await j.followup.send(f'生成完了：{count}/{len(nums)}件',ephemeral=True)
    except Exception: await j.followup.send('生成または投稿に失敗。一部処理済みの可能性があります。',ephemeral=True)
   await i.response.send_modal(Modal(i,'ヘッダー生成',['抽選番号（カンマ区切り）'],run))
  async def issue(self,i):
   async def run(j,n): store.status(j.guild_id,int(n),'issued'); await j.response.send_message('配布済みに更新',ephemeral=True)
   await i.response.send_modal(Modal(i,'配布管理',['抽選番号'],run))
  async def status(self,i):
   rows=db.execute("SELECT d.id,coalesce(s.status,'未生成') FROM draws d LEFT JOIN v2_header_status s ON s.guild=d.guild AND s.draw_id=d.id WHERE d.guild=? ORDER BY d.id DESC LIMIT 25",(i.guild_id,)).fetchall()
   await i.response.send_message('\n'.join(f'#{r[0]} {r[1]}' for r in rows) or 'なし',ephemeral=True)
  async def char(self,i):
   v=discord.ui.View(timeout=120); s=discord.ui.Select(options=[discord.SelectOption(label=character_label(c),value=c) for c in SPECIAL])
   async def cb(j):
    if not await self.interaction_check(j): return
    with db: db.execute('INSERT OR REPLACE INTO v2_settings VALUES (?,?)',(j.guild_id,s.values[0]))
    await j.response.edit_message(content=f'{character_label(s.values[0])}に設定しました',view=None)
   s.callback=cb; v.add_item(s); await i.response.send_message('キャラクター選択',view=v,ephemeral=True)
  async def rename(self,i):
   async def run(j,a,b,c): store.rename(j.guild_id,character(j.guild_id),[a,b,c]); await j.response.send_message('変更しました',ephemeral=True)
   await i.response.send_modal(Modal(i,'特殊名変更',['特殊1','特殊2','特殊3'],run))
  async def reset(self,i): store.reset(i.guild_id,character(i.guild_id)); await i.response.send_message('初期化しました',ephemeral=True)
  async def test(self,i):
   async def run(j,rank,animation):
    if rank not in (*RANKS,'ランダム') or animation not in ('通常','昇格','復活','ランダム'): raise ValueError('指定が不正です')
    await j.response.defer(ephemeral=True,thinking=True)
    r=draw(j.guild_id,None if rank=='ランダム' else rank)
    try: asset, seconds=select_animation(r["character"],r["rank_key"],animation)
    except ValueError as e: return await j.followup.send(str(e),ephemeral=True)
    await j.followup.send('TEST / 抽選中…',file=discord.File(asset,filename="TEST.gif"),ephemeral=True)
    await asyncio.sleep(seconds)
    png=await render_image(render_result,r,j.user.display_name,None,True)
    if not allowed(j):
     png.close(); return
    await j.followup.send('TEST / 結果',file=discord.File(png,filename="TEST_result.png"),ephemeral=True)
   await i.response.send_modal(Modal(i,'テスト抽選',['結果（ランダムまたは内部ランク名）','演出（通常・昇格・復活・ランダム）'],run))
 with queue.db: queue.db.execute('CREATE TABLE IF NOT EXISTS v2_proxy_links(queue_id INTEGER PRIMARY KEY,proxy_id TEXT,member INTEGER)')
 @bot.tree.command(name='拡張管理',description='代理抽選・素材・キャラクター・テスト')
 @discord.app_commands.guild_only()
 async def extended(i:discord.Interaction):
  if not allowed(i): return await i.response.send_message('権限なし',ephemeral=True)
  await i.response.send_message('おみくじ拡張管理',view=Panel(i),ephemeral=True)
