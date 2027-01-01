"""Presentation only: never mutate stored draw results."""
from fortune_rules import RANKS

def visible_rank(result):
    if result.get('character') == 'なろ' and result.get('rank_key', result.get('rank')) not in RANKS[-3:]:
        return ''
    return result['rank']
