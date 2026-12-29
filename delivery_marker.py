"""Identify the bot's own delivery without putting internal IDs on screen.

Old visible markers remain readable for in-flight deliveries from Ver.2.1.
"""
def _ids(message):
    return {getattr(child, 'custom_id', None)
            for row in getattr(message, 'components', ())
            for child in getattr(row, 'children', ())}


def _legacy_marker(guild, qid):
    return f'OMIKUJI:{guild}:{qid}'


def pending_id(guild, qid):
    return f'pending:{guild}:{qid}'


def is_final(message, guild, qid, draw_id, bot_id):
    if message.author.id != bot_id:
        return False
    marker = _legacy_marker(guild, qid)
    if any(getattr(e.footer, 'text', None) == marker for e in message.embeds):
        return True
    return (f'header:{draw_id}' in _ids(message) and
            any((e.title or '').startswith(('おみくじ ', '御神籤 ')) for e in message.embeds))


def matches_delivery(message, guild, qid, draw_id, bot_id):
    if message.author.id != bot_id:
        return False
    marker = _legacy_marker(guild, qid)
    return (is_final(message, guild, qid, draw_id, bot_id) or
            marker in (message.content or '').splitlines() or
            bool(_ids(message) & {pending_id(guild, qid), f'skip:{guild}:{qid}'}))
