import os, asyncio, sqlite3, random, io, json, logging
from pathlib import Path
import discord
from discord.ext import commands
from PIL import Image, ImageDraw, ImageFont
logging.basicConfig(level=logging.INFO)
ROOT=Path(os.getenv('DATA_DIR','/data')); ROOT.mkdir(parents=True,exist_ok=True)
db=sqlite3.connect(ROOT/'omikuji.db'); db.row_factory=sqlite3.Row
with db:
 db.execute('CREATE TABLE IF NOT EXISTS draws(id INTEGER PRIMARY KEY, guild INTEGER, user INTEGER, name TEXT, result TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)')
 db.execute('CREATE TABLE IF NOT EXISTS vault(guild INTEGER PRIMARY KEY, channel INTEGER)')
 db.execute('CREATE TABLE IF NOT EXISTS requests(message INTEGER PRIMARY KEY)')
from queue_store import QueueStore
from delivery_store import DeliveryStore
from delivery_marker import pending_id, matches_delivery, is_final
queue=QueueStore(ROOT/'v2_queue.db')
delivery=DeliveryStore(queue.db)
with db:
 db.execute("CREATE TABLE IF NOT EXISTS v2_draw_links(queue_id INTEGER PRIMARY KEY, draw_id INTEGER NOT NULL)")
from fortune_rules import choose_rank, display_rank, SPECIAL
def character_label(key): return "らべあ" if key=="熊B" else key
from header_store import header as render_header
from license_store import LicenseStore
from pathlib import Path
licenses=LicenseStore(ROOT/'v2_licenses.db',int(os.environ['OWNER_ID']))
with db:
 db.execute('CREATE TABLE IF NOT EXISTS v2_settings(guild INTEGER PRIMARY KEY, character TEXT NOT NULL)')
from fortune_content import FortuneContent, recent_results, result_text
from result_image import render_result
from image_worker import render_image
content=FortuneContent()

def character(guild):
 row=db.execute('SELECT character FROM v2_settings WHERE guild=?',(guild,)).fetchone()
 return row[0] if row else 'シャチ'
from extension_store import ExtensionStore
extensions=ExtensionStore(db)
from stats_store import StatsStore
stats=StatsStore(db)
def draw(guild, forced=None, request_row=None):
 char=character(guild)
 recent=recent_results(db,queue.db,guild,request_row['requester'],request_row['id'],char) if request_row is not None else ()
 return content.draw(char,extensions.names(guild,char),forced,recent)

def header(r):
 return render_header(r,{'シャチ':'シャチ丸','熊B':'らべあ'}.get(r.get('character','シャチ'),r.get('character','シャチ')))
intents=discord.Intents.default()
intents.members=bool(os.getenv('BACKUP_KEY') and os.getenv('BACKUP_CHANNEL_ID'))
bot=commands.Bot(command_prefix='!',intents=intents); locks={}; vaultlocks={}; pending=set()
def admin(i): return bool(i.guild and isinstance(i.user,discord.Member) and licenses.is_admin(i.user.id,i.guild_id,i.guild.owner_id,[r.id for r in i.user.roles]))
async def vault(g):
 async with vaultlocks.setdefault(g.id,asyncio.Lock()):
  row=db.execute('SELECT channel FROM vault WHERE guild=?',(g.id,)).fetchone(); ch=g.get_channel(row[0]) if row else None
  if not isinstance(ch,discord.TextChannel):
   ow={g.default_role:discord.PermissionOverwrite(view_channel=False),g.me:discord.PermissionOverwrite(view_channel=True,send_messages=True,attach_files=True,read_message_history=True)}
   cat=next((c for c in g.categories if c.name=='稲盛シャチ丸神社・管理用' and not c.permissions_for(g.default_role).view_channel),None)
   if cat is None: cat=await g.create_category('稲盛シャチ丸神社・管理用',overwrites=ow)
   ch=await g.create_text_channel('おみくじ素材保管庫',category=cat,overwrites=ow)
   with db: db.execute('INSERT OR REPLACE INTO vault VALUES (?,?)',(g.id,ch.id))
  # Fail closed if any explicit non-bot grant or public visibility exists.
  if ch.permissions_for(g.default_role).view_channel or any(o.view_channel is True and target.id!=g.me.id for target,o in ch.overwrites.items()): raise RuntimeError('保管庫の閲覧権限が安全ではありません')
  return ch
async def export(i,num):
 if not admin(i) or not licenses.active(i.guild_id): return await i.response.send_message('管理者専用です。',ephemeral=True)
 await i.response.defer(ephemeral=True,thinking=True)
 try:
  row=db.execute('SELECT * FROM draws WHERE id=? AND guild=?',(num,i.guild_id)).fetchone()
  if not row: return await i.followup.send('履歴がありません。',ephemeral=True)
  ch=await vault(i.guild); png=await render_image(header,json.loads(row['result']))
  if not admin(i) or not licenses.active(i.guild_id):
   png.close(); return await i.followup.send('権限なし',ephemeral=True)
  await ch.send(f'抽選番号 #{num} / {row["name"]}',file=discord.File(png,filename=f'omikuji_{num}.png'),allowed_mentions=discord.AllowedMentions.none())
  extensions.status(i.guild_id,num,'generated')
  await i.followup.send('保管庫に投稿しました。',ephemeral=True)
 except Exception: logging.exception('export'); await i.followup.send('生成または投稿に失敗しました。権限・フォント・ログを確認してください。',ephemeral=True)
class Result(discord.ui.View):
 def __init__(self,num):
  super().__init__(timeout=None); b=discord.ui.Button(label='ヘッダー作成（管理者）',custom_id=f'header:{num}'); b.callback=lambda i: export(i,num); self.add_item(b)
from animation import select as select_animation
from skip_store import SkipGate
skip_gate=SkipGate()
class PendingView(discord.ui.View):
 def __init__(self,guild,qid):
  super().__init__(timeout=None)
  self.add_item(discord.ui.Button(label="抽選準備中",custom_id=pending_id(guild,qid),disabled=True))
class SkipView(discord.ui.View):
 def __init__(self,guild,qid):
  super().__init__(timeout=30)
  b=discord.ui.Button(label='演出スキップ',style=discord.ButtonStyle.secondary,custom_id=f'skip:{guild}:{qid}')
  async def callback(i):
   if i.guild_id!=guild or not licenses.active(guild):
    return await i.response.send_message('操作できません。',ephemeral=True)
   if skip_gate.skip(guild,qid,i.user.id,admin(i)):
    await i.response.send_message('演出をスキップしました。',ephemeral=True)
   else:
    await i.response.send_message('操作権限がないか、演出が終了しています。',ephemeral=True)
  b.callback=callback; self.add_item(b)
async def drain(guild, channel=None, recovery_only=False):
 async with locks.setdefault(guild,asyncio.Lock()):
  while licenses.active(guild):
   if recovery_only:
    row=queue.db.execute("SELECT * FROM v2_queue WHERE guild=? AND state='active'",(guild,)).fetchone()
   else:
    row=queue.claim(guild,lambda request_row:draw(guild,request_row=request_row))
   if not row: return
   r=json.loads(row['result']); qid=row['id']
   with db:
    link=db.execute('SELECT draw_id FROM v2_draw_links WHERE queue_id=?',(qid,)).fetchone()
    if link: num=link[0]
    else:
     num=db.execute('INSERT INTO draws(guild,user,name,result) VALUES (?,?,?,?)',(guild,row['requester'],row['subject'],row['result'])).lastrowid
     db.execute('INSERT INTO v2_draw_links VALUES (?,?)',(qid,num))
   dest=delivery.get(qid)
   if not dest:
    if channel is None: raise RuntimeError('旧申請の投稿先が未設定です。管理者が抽選承認を実行してください。')
    delivery.bind(qid,channel.id); dest=delivery.get(qid)
   target=bot.get_channel(dest['channel']) or await bot.fetch_channel(dest['channel'])
   if target.guild.id!=guild: raise RuntimeError('投稿先サーバー不一致')
   if dest['message']:
    msg=await target.fetch_message(dest['message'])
   else:
    msg=None
    if dest['attempted']:
     async for old in target.history(limit=None,after=discord.Object(id=dest['after_id']),oldest_first=True):
      if matches_delivery(old,guild,qid,num,bot.user.id):
       msg=old; break
     if msg is None: raise RuntimeError('送信結果不明。重複防止のため停止しました。')
    else:
     latest=[m async for m in target.history(limit=1)]
     if not licenses.active(guild): return
     delivery.attempt(qid,latest[0].id if latest else target.id)
     msg=await target.send('⛩️ おみくじ抽選中…',view=PendingView(guild,qid),allowed_mentions=discord.AllowedMentions.none())
    delivery.record(qid,msg.id)
   if not matches_delivery(msg,guild,qid,num,bot.user.id): raise RuntimeError("投稿済みメッセージの識別に失敗しました")
   if not is_final(msg,guild,qid,num,bot.user.id):
    with skip_gate.session(guild,qid,row['requester']) as event:
     view=SkipView(guild,qid)
     try:
      if not licenses.active(guild): return
      asset, seconds = select_animation(r["character"],r["rank_key"])
      await msg.edit(content='⛩️ おみくじ抽選中…',view=view,attachments=[discord.File(asset,filename="omikuji.gif")])
      await skip_gate.wait(event,seconds)
     finally:
      view.stop()
   if not is_final(msg,guild,qid,num,bot.user.id):
    png=await render_image(render_result,r,row['subject'],num)
    if not licenses.active(guild):
     png.close(); return
    filename=f'result_{num}.png'
    e=discord.Embed(title='おみくじ 結果')
    if r.get('character')=='熊B': e.description='らべあのお告げ'
    e.set_image(url=f'attachment://{filename}')
    await msg.edit(content=None,embed=e,view=Result(num),attachments=[discord.File(png,filename=filename)],allowed_mentions=discord.AllowedMentions.none())
   proxy=queue.db.execute("SELECT proxy_id,member FROM v2_proxy_links WHERE queue_id=?",(qid,)).fetchone()
   with db: stats.record(guild,num,row["requester"],r,proxy)
   queue.finish(guild,qid)
   if globals().get("runtime") is not None:
    try: await runtime.result(guild,num,target.id,msg.id)
    except Exception: logging.exception("v26 result maintenance")
   if recovery_only: return
@bot.tree.command(name='おみくじ',description='抽選を申請する')
@discord.app_commands.guild_only()
async def request(i:discord.Interaction):
 if not licenses.active(i.guild_id): return await i.response.send_message('未認証または期限切れです。',ephemeral=True)
 accepting,approval=runtime.panels.core.settings(i.guild_id)
 if not accepting: return await i.response.send_message('受付停止中です。',ephemeral=True)
 try: qid=queue.submit(i.guild_id,i.user.id,i.user.display_name,None if admin(i) else 1)
 except ValueError: return await i.response.send_message('同時申請上限です。',ephemeral=True)
 if not approval:
  row=runtime.store.get(i.guild_id,'draw')
  if row:
   delivery.approve(i.guild_id,qid,row[0])
   runtime.panels.start(i.guild_id,bot.get_channel(row[0]))
  else:
   await i.response.send_message(f'抽選申請 #{qid}：投稿先未設定のため承認待ちです。',ephemeral=True)
   await runtime.panels.ensure(i.guild_id)
   return
 await i.response.send_message(f'抽選申請 #{qid}：'+('管理者の承認待ちです。' if approval else '受付完了'),ephemeral=True,allowed_mentions=discord.AllowedMentions.none())
 await runtime.panels.ensure(i.guild_id)
@bot.tree.command(name='待機状況',description='抽選待機列を確認する')
@discord.app_commands.guild_only()
async def waiting(i:discord.Interaction):
 if not licenses.active(i.guild_id): return await i.response.send_message('未認証または期限切れです。',ephemeral=True)
 rows=queue.waiting(i.guild_id)
 await i.response.send_message(('\n'.join(f"#{r['id']} {r['subject']} {r['state']}" for r in rows)[:1900] or '待機なし'),ephemeral=True,allowed_mentions=discord.AllowedMentions.none())
@bot.tree.command(name='抽選承認',description='管理者専用：番号0で一括承認')
@discord.app_commands.guild_only()
async def approve_queue(i:discord.Interaction,番号:int=0):
 if not admin(i) or not licenses.active(i.guild_id): return await i.response.send_message('権限または認証がありません。',ephemeral=True)
 row=runtime.store.get(i.guild_id,'draw')
 target=bot.get_channel(row[0]) if row else i.channel
 if target is None: return await i.response.send_message('投稿先がありません。',ephemeral=True)
 n=delivery.approve(i.guild_id,番号 or None,target.id)
 await i.response.send_message(f'{n}件承認。確定済み抽選も再開します。',ephemeral=True)
 try: await drain(i.guild_id,target)
 except Exception: logging.exception('queue drain'); await i.followup.send('抽選中断。再度抽選承認を実行してください。',ephemeral=True)
 finally: await runtime.panels.ensure(i.guild_id)
@bot.tree.command(name='抽選復旧',description='管理者専用：確定済み抽選を再開（再抽選なし）')
@discord.app_commands.guild_only()
async def retry_draw(i:discord.Interaction):
 if not admin(i) or not licenses.active(i.guild_id): return await i.response.send_message('権限なし',ephemeral=True)
 await i.response.defer(ephemeral=True)
 if locks.setdefault(i.guild_id,asyncio.Lock()).locked(): return await i.followup.send('抽選処理中です。',ephemeral=True)
 row=queue.db.execute("SELECT id FROM v2_queue WHERE guild=? AND state='active'",(i.guild_id,)).fetchone()
 if not row: return await i.followup.send('復旧対象なし',ephemeral=True)
 try:
  await drain(i.guild_id,recovery_only=True)
  await i.followup.send('復旧処理終了。待機状況を確認してください。',ephemeral=True)
 except Exception:
  logging.exception('manual recovery')
  await i.followup.send('復旧停止。投稿先・閲覧権限を確認してください。送信結果不明の場合は再送しません。',ephemeral=True)
 finally: await runtime.panels.ensure(i.guild_id)
@bot.tree.command(name='申請取消',description='自分の未実行申請を取り消す')
@discord.app_commands.guild_only()
async def cancel_queue(i:discord.Interaction,番号:int):
 if not licenses.active(i.guild_id): return await i.response.send_message('未認証または期限切れです。',ephemeral=True)
 n=queue.cancel(i.guild_id,番号,i.user.id)
 await i.response.send_message('取消しました。' if n else '取消できません。',ephemeral=True)
 if n: await runtime.panels.ensure(i.guild_id)
@bot.tree.command(name='抽選却下',description='管理者専用：申請を却下する')
@discord.app_commands.guild_only()
async def reject_queue(i:discord.Interaction,番号:int):
 if not admin(i): return await i.response.send_message('管理者専用です。',ephemeral=True)
 n=queue.reject(i.guild_id,番号)
 await i.response.send_message('却下しました。' if n else '却下できません。',ephemeral=True)
 if n: await runtime.panels.ensure(i.guild_id)
@bot.tree.command(name='素材再出力',description='抽選番号からヘッダーを生成')
@discord.app_commands.guild_only()
async def reprint(i:discord.Interaction,番号:int): await export(i,番号)
@bot.tree.command(name='抽選履歴',description='直近の抽選番号を確認')
@discord.app_commands.guild_only()
async def history(i:discord.Interaction):
 if not admin(i): return await i.response.send_message('管理者専用です。',ephemeral=True)
 rows=db.execute('SELECT * FROM draws WHERE guild=? ORDER BY id DESC LIMIT 10',(i.guild_id,)).fetchall(); await i.response.send_message('\n'.join(f'#{r["id"]} {r["name"]} {json.loads(r["result"])["rank"]}' for r in rows)[:1900] or '履歴なし',ephemeral=True,allowed_mentions=discord.AllowedMentions.none())
@bot.tree.command(name='認証',description='Bot所有者専用：このサーバーを認証')
@discord.app_commands.guild_only()
async def authorize(i:discord.Interaction, 日数:int=0):
 if i.user.id!=licenses.owner_id: return await i.response.send_message('Bot所有者専用です。',ephemeral=True)
 from license_store import expiration_from_days
 try: expires=expiration_from_days(日数)
 except ValueError as e: return await i.response.send_message(str(e),ephemeral=True)
 licenses.authorize(i.user.id,i.guild_id,expires)
 await i.response.send_message('認証しました。',ephemeral=True)
 await runtime.recovery.tick(i.guild_id,manual=True)
async def character_options(i:discord.Interaction,current:str):
 return [discord.app_commands.Choice(name=character_label(c),value=c) for c in SPECIAL
         if c != '熊A' and (current in c or current in character_label(c))]

@bot.tree.command(name='キャラクター',description='キャラクターを設定')
@discord.app_commands.guild_only()
@discord.app_commands.describe(名前='シャチ・魔王・らべあ・なろ')
@discord.app_commands.autocomplete(名前=character_options)
async def set_character(i:discord.Interaction, 名前:str):
 if not admin(i): return await i.response.send_message('管理者専用です。',ephemeral=True)
 名前=名前.strip()
 if 名前=='らべあ': 名前='熊B'
 if 名前 not in SPECIAL or 名前=='熊A': return await i.response.send_message('シャチ・魔王・らべあ・なろから指定してください。',ephemeral=True)
 with db: db.execute('INSERT OR REPLACE INTO v2_settings VALUES (?,?)',(i.guild_id,名前))
 await i.response.send_message(f'{character_label(名前)}に設定しました。',ephemeral=True)

async def recover(guild):
 try: await drain(guild)
 except Exception: logging.exception("自動復旧停止 guild=%s",guild)
@bot.event
async def on_ready():
 if not getattr(bot,'synced',False):
  logging.info('legacy stats migration: %s',stats.migrate_legacy(queue.db))
  await bot.tree.sync()
  for row in db.execute('SELECT id FROM draws'): bot.add_view(Result(row[0]))
  bot.synced=True
 for g in bot.guilds:
  if not licenses.active(g.id): continue
  try: await vault(g)
  except Exception: logging.exception('vault setup')
 await runtime.ready()
@bot.event
async def on_guild_channel_delete(channel):
 g=channel.guild.id
 if licenses.active(g) and runtime.store.repair(g) in ('channel','full') and any((row:=runtime.store.get(g,k)) and row[0]==channel.id for k in ('category','draw','admin','history')):
  runtime.recovery.reset(g,'repair')
  await runtime.recovery.tick(g)
@bot.event
async def on_guild_join(g):
 if not licenses.active(g.id): return
 try: await vault(g)
 except Exception: logging.exception('vault setup')
from admin_panel import install
install(bot,queue,delivery,licenses,drain)
from extension_panel import install as install_extension
install_extension(bot,db,extensions,queue,admin,licenses,character,draw,header,vault,stats)
@bot.tree.command(name='個人戦績',description='自分の抽選戦績を確認')
@discord.app_commands.guild_only()
async def personal_stats(i:discord.Interaction):
 if not licenses.active(i.guild_id): return await i.response.send_message('未認証',ephemeral=True)
 await i.response.send_message(stats.format(i.guild_id,f'discord:{i.user.id}'),ephemeral=True)
@bot.tree.command(name='代理戦績',description='管理者専用：代理IDの戦績')
@discord.app_commands.guild_only()
async def proxy_stats(i:discord.Interaction,代理id:str):
 if not admin(i) or not licenses.active(i.guild_id): return await i.response.send_message('権限なし',ephemeral=True)
 try: key,name,member=extensions.proxy(i.guild_id,'',prior=代理id)
 except ValueError: return await i.response.send_message('対象なし',ephemeral=True)
 await i.response.send_message(stats.format(i.guild_id,f'discord:{member}' if member is not None else f'guest:{key}'),ephemeral=True)
@bot.tree.command(name='サーバー戦績',description='管理者専用：サーバー全体の戦績')
@discord.app_commands.guild_only()
async def server_stats(i:discord.Interaction):
 if not admin(i) or not licenses.active(i.guild_id): return await i.response.send_message('権限なし',ephemeral=True)
 await i.response.send_message(stats.format(i.guild_id),ephemeral=True)
from backup_panel import install as install_backup
install_backup(bot,ROOT,licenses.owner_id)
from lending_panel import install as install_lending
install_lending(bot,licenses)
from v26_runtime import Runtime
runtime=Runtime(bot,db,licenses,queue,delivery,drain,character,stats)
from owner_diagnostic_command import install as install_owner_diagnostic
install_owner_diagnostic(bot,runtime,ROOT)
if __name__=='__main__':
 try: bot.run(os.environ['DISCORD_TOKEN'])
 finally:
  for connection in (db,queue.db,licenses.db): connection.close()
