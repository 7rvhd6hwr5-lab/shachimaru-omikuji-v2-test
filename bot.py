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
queue=QueueStore(ROOT/'v2_queue.db')
delivery=DeliveryStore(queue.db)
with db:
 db.execute("CREATE TABLE IF NOT EXISTS v2_draw_links(queue_id INTEGER PRIMARY KEY, draw_id INTEGER NOT NULL)")
from fortune_rules import choose_rank, display_rank, SPECIAL
from header_store import header as render_header
from license_store import LicenseStore
from pathlib import Path
licenses=LicenseStore(ROOT/'v2_licenses.db',int(os.environ['OWNER_ID']))
with db:
 db.execute('CREATE TABLE IF NOT EXISTS v2_settings(guild INTEGER PRIMARY KEY, character TEXT NOT NULL)')
content=json.loads(Path(__file__).with_name('fortunes.json').read_text())
FIELDS=['総合運','恋愛運','金運','仕事運','健康運','推し運','ガチャ運']
BANK=[['小さな一歩が吉。','波に乗れ。調子には乗るな。','今日は無理せず進もう。'],['素直な言葉が縁を結ぶ。','返信を急かさないこと。','まずは自分を大切に。'],['財布の中身を確認せよ。','衝動買いは明日まで待て。','小さな節約が実る。'],['一つずつ片付けよう。','努力が実る。仕事も増える。','休憩も仕事のうち。'],['睡眠を大切に。','夜更かしはほどほどに。','水分を忘れずに。'],['推しとのご縁あり。','無理のない応援が吉。','コメント一つにも価値あり。'],['物欲センサーに注意。','深追いせず楽しもう。','運試しはほどほどに。']]
COLORS=['水色','白','黒','金色','紺','桃色','緑','紫','橙','銀']
ITEMS=['しゃもじ','おにぎり','湯のみ','ハンカチ','靴下','メモ帳','傘','マグカップ','時計','枕']
ORACLES=['米を食え。大抵の悩みは空腹が原因である。','焦らず、自分の波に乗れ。','今日は早く寝よ。明日の自分が感謝する。','冷蔵庫の奥を確認せよ。','小さな幸せを見逃すな。']

def character(guild):
 row=db.execute('SELECT character FROM v2_settings WHERE guild=?',(guild,)).fetchone()
 return row[0] if row else 'シャチ'
from extension_store import ExtensionStore
extensions=ExtensionStore(db)
from stats_store import StatsStore
stats=StatsStore(db)
def draw(guild, forced=None):
 char=character(guild); rank=forced or choose_rank(); shown=extensions.names(guild,char)[int(rank[-1])-1] if rank.startswith("特殊") else rank
 base={'大大吉':5,'大吉':4,'中吉':4,'小吉':3,'吉':3,'末吉':2,'凶':2,'大凶':1,'ドンマイ！！':1,'特殊1':4,'特殊2':5,'特殊3':5}[rank]
 fields=[]
 for f,b in zip(FIELDS,BANK):
  n=0 if rank=='ドンマイ！！' else max(1,min(5,base+random.choice([-1,0,0,1])))
  entries=content.get('fields',{}).get(f,{}).get(str(n),[]) if char=='シャチ' else []
  tone=random.choice(['serious','humor']); pool=[e['text'] for e in entries if e['tone']==tone]
  fields.append((f,n,random.choice(pool or b)))
 return {'rank':shown,'rank_key':rank,'character':char,'fields':fields,'color':random.choice(COLORS),'item':random.choice(ITEMS),'oracle':random.choice(ORACLES) if char=='シャチ' else '自分のペースを大切に。'}
def header(r):
 return render_header(r,{'シャチ':'シャチ丸'}.get(r.get('character','シャチ'),r.get('character','シャチ')))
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
  ch=await vault(i.guild); png=await asyncio.to_thread(header,json.loads(row['result']))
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
async def drain(guild, channel=None):
 async with locks.setdefault(guild,asyncio.Lock()):
  while licenses.active(guild):
   row=queue.claim(guild,lambda _:draw(guild))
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
   marker=f'OMIKUJI:{guild}:{qid}'
   if dest['message']:
    msg=await target.fetch_message(dest['message'])
   else:
    msg=None
    if dest['attempted']:
     async for old in target.history(limit=None,after=discord.Object(id=dest['after_id']),oldest_first=True):
      if old.author.id==bot.user.id and (marker in old.content or any(e.footer.text==marker for e in old.embeds)):
       msg=old; break
     if msg is None: raise RuntimeError('送信結果不明。重複防止のため停止しました。')
    else:
     latest=[m async for m in target.history(limit=1)]
     delivery.attempt(qid,latest[0].id if latest else target.id)
     msg=await target.send('⛩️ おみくじ抽選中…\n'+marker,allowed_mentions=discord.AllowedMentions.none())
    delivery.record(qid,msg.id)
   if not any(e.footer.text==marker for e in msg.embeds):
    with skip_gate.session(guild,qid,row['requester']) as event:
     view=SkipView(guild,qid)
     try:
      asset, seconds = select_animation(r["character"],r["rank_key"])
      await msg.edit(view=view,attachments=[discord.File(asset,filename="omikuji.gif")])
      await skip_gate.wait(event,seconds)
     finally:
      view.stop()
   e=discord.Embed(title='御神籤 '+r['rank'],description=f"{row['subject']} さん / #{num}")
   for f,n,t in r['fields']: e.add_field(name=f+' '+'★'*n+'☆'*(5-n),value=t,inline=False)
   e.add_field(name='ラッキーカラー',value=r['color']); e.add_field(name='ラッキーアイテム',value=r['item']); e.add_field(name='お告げ',value=r['oracle'],inline=False)
   e.set_footer(text=marker)
   if not any(x.footer.text==marker for x in msg.embeds):
    await msg.edit(content=None,embed=e,view=Result(num),attachments=[],allowed_mentions=discord.AllowedMentions.none())
   proxy=queue.db.execute("SELECT proxy_id,member FROM v2_proxy_links WHERE queue_id=?",(qid,)).fetchone()
   with db: stats.record(guild,num,row["requester"],r,proxy)
   queue.finish(guild,qid)
@bot.tree.command(name='おみくじ',description='抽選を申請する')
@discord.app_commands.guild_only()
async def request(i:discord.Interaction):
 if not licenses.active(i.guild_id): return await i.response.send_message('未認証または期限切れです。',ephemeral=True)
 try: qid=queue.submit(i.guild_id,i.user.id,i.user.display_name,None if admin(i) else 1)
 except ValueError: return await i.response.send_message('同時申請上限です。',ephemeral=True)
 await i.response.send_message(f'抽選申請 #{qid}：管理者の承認待ちです。',allowed_mentions=discord.AllowedMentions.none())
@bot.tree.command(name='待機状況',description='抽選待機列を確認する')
@discord.app_commands.guild_only()
async def waiting(i:discord.Interaction):
 rows=queue.waiting(i.guild_id)
 await i.response.send_message(('\n'.join(f"#{r['id']} {r['subject']} {r['state']}" for r in rows)[:1900] or '待機なし'),ephemeral=True,allowed_mentions=discord.AllowedMentions.none())
@bot.tree.command(name='抽選承認',description='管理者専用：番号0で一括承認')
@discord.app_commands.guild_only()
async def approve_queue(i:discord.Interaction,番号:int=0):
 if not admin(i) or not licenses.active(i.guild_id): return await i.response.send_message('権限または認証がありません。',ephemeral=True)
 n=delivery.approve(i.guild_id,番号 or None,i.channel_id)
 await i.response.send_message(f'{n}件承認。確定済み抽選も再開します。',ephemeral=True)
 try: await drain(i.guild_id,i.channel)
 except Exception: logging.exception('queue drain'); await i.followup.send('抽選中断。再度抽選承認を実行してください。',ephemeral=True)
@bot.tree.command(name='申請取消',description='自分の未実行申請を取り消す')
@discord.app_commands.guild_only()
async def cancel_queue(i:discord.Interaction,番号:int):
 n=queue.cancel(i.guild_id,番号,i.user.id)
 await i.response.send_message('取消しました。' if n else '取消できません。',ephemeral=True)
@bot.tree.command(name='抽選却下',description='管理者専用：申請を却下する')
@discord.app_commands.guild_only()
async def reject_queue(i:discord.Interaction,番号:int):
 if not admin(i): return await i.response.send_message('管理者専用です。',ephemeral=True)
 n=queue.reject(i.guild_id,番号)
 await i.response.send_message('却下しました。' if n else '却下できません。',ephemeral=True)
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
 if 日数<0: return await i.response.send_message('日数は0以上です。',ephemeral=True)
 import time
 licenses.authorize(i.user.id,i.guild_id,int(time.time())+日数*86400 if 日数 else None)
 await i.response.send_message('認証しました。',ephemeral=True)
@bot.tree.command(name='キャラクター',description='キャラクターを設定')
@discord.app_commands.guild_only()
async def set_character(i:discord.Interaction, 名前:str):
 if not admin(i): return await i.response.send_message('管理者専用です。',ephemeral=True)
 if 名前 not in SPECIAL: return await i.response.send_message('シャチ・魔王・熊A・熊Bから指定してください。',ephemeral=True)
 with db: db.execute('INSERT OR REPLACE INTO v2_settings VALUES (?,?)',(i.guild_id,名前))
 await i.response.send_message('設定しました。',ephemeral=True)
async def recover(guild):
 try: await drain(guild)
 except Exception: logging.exception("自動復旧停止 guild=%s",guild)
@bot.event
async def on_ready():
 if not getattr(bot,'synced',False):
  logging.info('legacy stats migration: %s',stats.migrate_legacy(queue.db))
  await bot.tree.sync(); bot.synced=True
  for row in db.execute('SELECT id FROM draws'): bot.add_view(Result(row[0]))
 for g in bot.guilds:
  if not licenses.active(g.id): continue
  try: await vault(g)
  except Exception: logging.exception('vault setup')
  asyncio.create_task(recover(g.id))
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
if __name__=='__main__': bot.run(os.environ['DISCORD_TOKEN'])
