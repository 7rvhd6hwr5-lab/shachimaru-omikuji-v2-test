"""Confirmed v2 probabilities; integer weights avoid rounding drift."""
import random
RANKS=('大大吉','大吉','中吉','小吉','吉','末吉','凶','大凶','ドンマイ！！','特殊1','特殊2','特殊3')
WEIGHTS=(6,26,32,32,30,22,16,8,4,14,7,3)
SPECIAL={'シャチ':('鯱吉','大漁吉','黄金鯱吉'),'魔王':('魔王吉','魔力覚醒吉','魔王降臨吉'),'熊A':('熊吉','蜂蜜吉','黄金熊吉'),'熊B':('我に感謝吉','我を崇めよ吉','我が世界の中心吉'),'なろ':('期待のいちご吉','奇跡のいちご吉','語り継がれるいちご吉')}
assert sum(WEIGHTS)==200
assert sum(WEIGHTS[-3:])==24

def choose_rank(rng=random):
    return rng.choices(RANKS, weights=WEIGHTS, k=1)[0]

def display_rank(rank, character):
    return SPECIAL[character][int(rank[-1])-1] if rank.startswith('特殊') else rank
