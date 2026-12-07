# -*- coding: utf-8 -*-
"""ChestLoot - 战利品箱额外掉落的掷骰（双端，纯规则；随机源由调用方传入，离线可复现）"""
import random

from ..Data import ChestLoot as Data

_NAMESPACE_SEPARATOR = ":"
ENCHANT_DATA = "enchantData"            # 原版魔咒：[(附魔编号, 等级)]
MOD_ENCHANT_DATA = "modEnchantData"     # 自定义魔咒：[(魔咒名, 等级)]


def tableKey(lootTablePath):
    """引擎事件给的战利品表路径 -> CHEST_LOOT 的键：
    "loot_tables/chests/village/village_plains_house.json" -> "chests/village/village_plains_house"。
    路径可能带包名前缀（"pack:loot_tables/..."）、反斜杠或大写，都先抹平。"""
    path = (lootTablePath or "").replace("\\", "/").lower().rsplit(_NAMESPACE_SEPARATOR, 1)[-1]
    if path.endswith(".json"):
        path = path[:-len(".json")]
    marker = "loot_tables/"
    if marker in path:
        path = path.split(marker, 1)[1]
    return path


def pickEntry(entries, rand):
    """按权重从条目里抽一个。"""
    total = sum(entry["weight"] for entry in entries)
    point = rand.randint(1, total)
    for entry in entries:
        point -= entry["weight"]
        if point <= 0:
            return entry
    return entries[-1]


def compatible(enchant, chosen):
    """JE 的 isCompatibleWith：和已经抽到的哪一种在同一个互斥组里（Data.KNIFE_EXCLUSIVE）就不行。"""
    for group in Data.KNIFE_EXCLUSIVE:
        if enchant in group and any(other in group for other in chosen):
            return False
    return True


def enchantments(kind, rand):
    """附魔方式 -> [(魔咒, 等级)]，魔咒是附魔编号或自定义魔咒名（Data.KNIFE_ENCHANTS）。
    "random"：池里均匀抽一种，等级在 1 到最高之间均匀取（JE enchant_randomly）；
    "levels"：1 到 3 种，等级偏高（对 JE enchant_with_levels 20-39 的近似：附魔台公式本身没搬）。抽到一种就把和它互斥的从池里拿掉
    （JE selectEnchantment 的 filterCompatibleEnchantments），不会出 JE 里上不到同一把刀上的组合。"""
    pool = list(Data.KNIFE_ENCHANTS)
    wanted = 1
    if kind == "levels":
        wanted = 1 + (rand.random() < 0.5) + (rand.random() < 0.25)
    result = []
    while pool and len(result) < wanted:
        enchant, maxLevel = pool.pop(rand.randint(0, len(pool) - 1))
        low = 1 if kind == "random" else (maxLevel + 1) // 2
        result.append((enchant, rand.randint(low, maxLevel)))
        chosen = [picked for picked, _level in result]
        pool = [entry for entry in pool if compatible(entry[0], chosen)]
    return result


def enchantFields(picked):
    """[(魔咒, 等级)] -> 物品字典里的附魔键：附魔编号（原版魔咒）进 enchantData，名字（自定义魔咒，背刺）进 modEnchantData；没有的键不写。"""
    fields = {}
    for enchant, level in picked:
        fields.setdefault(ENCHANT_DATA if isinstance(enchant, int) else MOD_ENCHANT_DATA, []).append((enchant, level))
    return fields


def rollPool(pool, rand):
    items = []
    for _ in range(rand.randint(pool["rolls"][0], pool["rolls"][1])):
        entry = pickEntry(pool["entries"], rand)
        if entry["item"] is None:
            continue
        count = entry["count"]
        itemDict = {"newItemName": entry["item"], "newAuxValue": 0,
                    "count": rand.randint(count[0], count[1]) if count else 1}
        if entry["enchant"]:
            itemDict.update(enchantFields(enchantments(entry["enchant"], rand)))
        items.append(itemDict)
    return items


def rollTable(key, rand=random):
    """键对应的追加表掷一次 -> 物品字典列表；这个键没有追加表返回 []。"""
    items = []
    for pool in Data.CHEST_LOOT.get(key, ()):
        items.extend(rollPool(pool, rand))
    return items
