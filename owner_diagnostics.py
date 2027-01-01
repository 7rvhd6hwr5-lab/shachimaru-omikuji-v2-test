"""Read-only owner diagnostics. No tokens, message contents or personal data."""
from thread_permissions import missing_permissions

async def diagnose_owner(actor_id, guild_id, runtime):
    if actor_id != runtime.licenses.owner_id:
        raise PermissionError('Bot所有者専用')
    guild = runtime.bot.get_guild(guild_id)
    if guild is None or guild.me is None:
        raise LookupError('対象サーバーを取得できません')
    accepting, approval = runtime.panels.core.settings(guild_id)
    report = {'guild': guild_id, 'active': runtime.licenses.active(guild_id),
              'accepting': accepting, 'approval': approval, 'channels': {}}
    for kind in ('draw', 'admin', 'history'):
        row = runtime.store.get(guild_id, kind)
        if not row:
            report['channels'][kind] = {'status': 'unregistered'}
            continue
        try:
            ch = await runtime.bot.fetch_channel(row[0])
            if ch.guild.id != guild_id:
                raise PermissionError('guild mismatch')
            p = ch.permissions_for(guild.me)
            report['channels'][kind] = {
                'status': 'checked',
                'missing': [k for k in ('view_channel','send_messages','embed_links','attach_files','read_message_history') if not getattr(p,k,False)],
                'threads': {op: list(missing_permissions(ch,guild.me,op)) for op in ('public','private','send')},
                'panel_registered': bool(runtime.panels.core.panel(guild_id,kind)),
                'everyone_view': ch.permissions_for(guild.default_role).view_channel}
        except Exception as exc:
            report['channels'][kind] = {'status':'error','error_type':type(exc).__name__}
    return report
