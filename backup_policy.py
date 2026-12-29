from datetime import timedelta
DAY=86400
MARK='omikuji-backup-v1'
def private_channel(guild, channel, owner, bot_id):
    if guild.owner_id != owner or not guild.chunked:
        return False
    if any(channel.permissions_for(m).view_channel for m in guild.members if m.id not in (owner,bot_id)):
        return False
    # Reject roles that could grant access to future members, including managed roles.
    allowed_roles={r.id for m in guild.members if m.id==bot_id for r in m.roles}
    for role in guild.roles:
        if channel.permissions_for(role).view_channel:
            if role.id not in allowed_roles or role.is_default() or not role.managed or not role.is_bot_managed():
                return False
    return True

def backup_message(m, bot_id):
    return m.author.id==bot_id and m.content==MARK and len(m.attachments)==1 and m.attachments[0].filename=='omikuji.enc'

def cutoff(now):
    return now-timedelta(days=7)
