# -*- coding: utf-8 -*-
"""ChestLoot - 战利品箱里额外掷出的农夫乐事物品（双端，纯数据）

照 JE 的 FDChestLoot（data/farmersdelight/loot_tables/chests/fd_*.json）：JE 用战利品修饰器 add_loot_table，把下面这些表在原版箱子
的表之外再掷一次、掷出的东西加进箱子。这里的表名是基岩版原版战利品表的名字（去掉 loot_tables/ 和 .json；JE 的
shipwreck_supply 在基岩版叫 shipwrecksupply）。原版的表一个字不动，在箱子第一次被打开时由服务端追加（Server/ChestLoot.py）。

池：{"rolls": (最少, 最多), "entries": [...]}，每次抽一个条目，次数在区间里均匀取（含两端，同 JE 的 UniformGenerator）。
条目：{"item": 物品名或 None（空条目）, "weight": 权重, "count": (最少, 最多) 或 None（1 个）, "enchant": 附魔方式或 None}。
附魔方式："random" 是 JE 的 enchant_randomly（KNIFE_ENCHANTS 里均匀抽一种、等级在 1 到最高之间均匀取），"levels" 是 enchant_with_levels
20 到 39 级、treasure: true（附魔台的公式没搬：近似成一到三种互不排斥的、等级取上半，Shared/Rules/ChestLoot.enchantments）。
JE 里这几件还带 set_damage（只剩 15% 到 80% 耐久），这里掉出来的是满耐久。
"""


def _item(name, count=None, weight=1, enchant=None):
    return {"item": name, "weight": weight, "count": count, "enchant": enchant}


def _empty(weight):
    return {"item": None, "weight": weight, "count": None, "enchant": None}


def _pool(rolls, *entries):
    return {"rolls": rolls, "entries": list(entries)}


# 菜刀的附魔池。JE 表里刀的 enchant_randomly 没列 enchantments：从注册表里 isDiscoverable、canEnchant(这把刀) 的魔咒里均匀抽一个。
# Forge 1.20.1 的 canEnchant 走 KnifeItem.canApplyAtEnchantingTable：明确许锋利、亡灵杀手、节肢杀手、击退、火焰附加、抢夺，明确不许时运，
# 别的看魔咒的类别——刀是 DiggerItem（挖掘、可损坏、可消失），背刺的类别就是刀——于是还有效率、精准采集、耐久、经验修补、消失诅咒、背刺：JE 是 12 种。
# 这里少了效率、精准采集，是引擎的限制：我们的刀是 netease:weapon 的 sword 型，引擎按物品类型验魔咒，剑类物品带不了挖掘类魔咒
# （2026-12-07 实机：带这两种的刀 SpawnItemToPlayerInv 发不出来，战利品箱里魔咒被丢掉、是一把白刀；JE 的刀抽出来一定带一种，留着只会开出白刀）。
# 末地城的 enchant_with_levels 写了 treasure: true，宝藏魔咒（经验修补、消失诅咒）也在，用的是同一个池。
# (魔咒, 最高等级)：魔咒是基岩版的附魔编号（ModAPI 的 EnchantType）就写进物品的 enchantData，是名字（自定义魔咒）就写进 modEnchantData：
# 9 锋利、10 亡灵杀手、11 节肢杀手、12 击退、13 火焰附加、14 抢夺、17 耐久、26 经验修补、28 消失诅咒、
# arris:backstabbing 背刺（netease_enchants/arris_backstabbing.json，Shared/Rules/Backstabbing）
KNIFE_ENCHANTS = ((9, 5), (10, 5), (11, 5), (12, 2), (13, 2), (14, 3), (17, 3), (26, 1), (28, 1), ("arris:backstabbing", 3))
# 互斥的魔咒（JE 的 checkCompatibility）：一组里一把刀上最多一种。池里碰得到的只有锋利 / 亡灵杀手 / 节肢杀手（DamageEnchantment）；
# JE 的抢夺 / 精准采集互斥，精准采集不在池里用不着。"levels" 一次抽几种时用
KNIFE_EXCLUSIVE = ((9, 10, 11),)

CHEST_LOOT = {
    "chests/abandoned_mineshaft": [
        _pool((1, 1), _item("arris:cooking_pot"), _item("arris:skillet_item"), _empty(6)),
        _pool((1, 4), _item("arris:tomato_seeds", (2, 4)), _item("arris:cabbage_seeds", (2, 4)),
              _item("arris:rice", (2, 4)), _empty(2)),
        _pool((3, 3), _item("arris:rope", (2, 12)), _empty(2)),
    ],
    "chests/bastion_hoglin_stable": [
        _pool((1, 1), _item("arris:diamond_knife", enchant="random"),
              _item("arris:golden_knife", weight=2, enchant="random"), _empty(2)),
        _pool((1, 2), _item("arris:ham", (2, 5), weight=4), _item("arris:smoked_ham", (2, 5), weight=2), _empty(2)),
    ],
    "chests/bastion_treasure": [
        _pool((1, 1), _item("arris:diamond_knife", enchant="random"), _item("arris:diamond_knife"), _empty(6)),
    ],
    "chests/end_city_treasure": [
        _pool((1, 1), _item("arris:diamond_knife", enchant="levels"), _item("arris:iron_knife", enchant="levels"),
              _empty(6)),
    ],
    "chests/pillager_outpost": [
        _pool((1, 2), _item("arris:onion", (4, 12), weight=5), _item("arris:onion_crate", (1, 3), weight=2), _empty(2)),
    ],
    "chests/ruined_portal": [
        _pool((1, 1), _item("arris:golden_knife", enchant="random"), _empty(3)),
    ],
    "chests/shipwrecksupply": [
        _pool((1, 2), _item("arris:tomato_seeds", (2, 4), weight=6), _item("arris:cabbage_seeds", (2, 4), weight=6),
              _item("arris:onion", (2, 4), weight=6), _item("arris:rice", (2, 4), weight=6)),
        _pool((1, 3), _item("arris:rope", (4, 12), weight=2), _empty(1)),
    ],
    "chests/simple_dungeon": [
        _pool((1, 4), _item("arris:tomato_seeds", (2, 4)), _item("arris:cabbage_seeds", (2, 4)), _empty(2)),
        _pool((3, 3), _item("arris:rope", (2, 12)), _empty(2)),
    ],
    "chests/village/village_butcher": [
        _pool((1, 1), _item("arris:flint_knife"), _item("arris:iron_knife"), _empty(1)),
        _pool((1, 2), _item("arris:ham"), _item("arris:minced_beef", (2, 6), weight=3),
              _item("arris:bacon", (2, 6), weight=3), _item("arris:mutton_chops", (2, 6), weight=3), _empty(1)),
    ],
    "chests/village/village_desert_house": [
        _pool((1, 3), _item("arris:tomato_seeds", (1, 3)), _item("arris:rice", (1, 3))),
    ],
    "chests/village/village_plains_house": [
        _pool((1, 3), _item("arris:onion", (1, 3)), _item("arris:tomato_seeds", (1, 3))),
    ],
    "chests/village/village_savanna_house": [
        _pool((1, 3), _item("arris:tomato_seeds", (1, 3)), _item("arris:cabbage_seeds", (1, 3))),
    ],
    "chests/village/village_snowy_house": [
        _pool((1, 3), _item("arris:onion", (1, 3)), _item("arris:cabbage_seeds", (1, 3))),
    ],
    "chests/village/village_taiga_house": [
        _pool((1, 3), _item("arris:cabbage_seeds", (1, 3)), _item("arris:rice", (1, 3))),
    ],
}
