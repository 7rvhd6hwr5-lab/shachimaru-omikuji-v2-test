"""Read-only effective permission diagnostics for Discord thread operations."""
REQUIRED = {
    'public': ('view_channel', 'send_messages', 'create_public_threads'),
    'private': ('view_channel', 'send_messages', 'create_private_threads'),
    'send': ('view_channel', 'send_messages_in_threads'),
}

def missing_permissions(channel, member, operation):
    if operation not in REQUIRED:
        raise ValueError('unknown thread operation')
    if channel.guild.id != member.guild.id:
        raise PermissionError('guild mismatch')
    permissions = channel.permissions_for(member)
    return tuple(key for key in REQUIRED[operation] if not getattr(permissions, key, False))

def require_permissions(channel, member, operation):
    missing = missing_permissions(channel, member, operation)
    if missing:
        raise PermissionError('thread permissions missing: ' + ', '.join(missing))
