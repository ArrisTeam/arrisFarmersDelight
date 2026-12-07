# -*- coding: utf-8 -*-
"""CutMaterials - 砧板上被切的东西是什么材质、它破坏 / 被敲时什么声音，几条配方自带的切声（双端，纯规则）

FD 的切声（CuttingBoardBlockEntity.playProcessingSound，java:152-168）和 HoD 站点的材质声（BoardBehavior.material，1489-1500）问的都是方块的声音类型：
被切的是方块物品（BlockItem）就是它自己的方块的（block.defaultBlockState().getSoundType()），不是就看切出来的第一件方块物品，都没有是木头。
材质名就是基岩版原版 sounds.json 的 block_sounds 的键（原版方块在 blocks.json 里写的 sound 也是它），BREAK / HIT 是那一项 events 的
break / hit 的声音名（3.10 原版 sounds.json）。名字到材质（JE 的 SoundType；原版 1.20.1 Blocks.java、BlockSetType / WoodType，FD 的 ModBlocks）：
    竹 / 樱花 / 绯红 + 诡异 的门、活板门、告示牌、栅栏、栅栏门、压力板、按钮、木板、FD 的橱柜  bamboo_wood / cherry_wood / nether_wood（BlockSetType / WoodType）
    悬挂式告示牌（WoodType.hangingSignSoundType）  hanging_sign，竹 / 樱花 / 下界木的各是 *_hanging_sign；别的木头都是 wood
    紫水晶块 amethyst_block、深板岩 deepslate、下界砖块 nether_brick、漏斗 metal、TNT grass、黏土 / 沙砾 gravel、石头 / 砖块 / 石英块 stone
    竹篮（JE 的 bamboo_basket，这边 arris:basket）bamboo_wood、木篮 wood（FD ModBlocks.java:50-53）
名字认不出的（别的模组追加的配方）按名字里的词猜，再认不出是木头（JE material() 的缺省）。
FD 配方里写了 sound 的 25 条：削皮的 21 条 item.axe.strip（本包的配方表没有 sound 这个字段，削皮由 stroke 是 strip 认出来），
拆运输 / 漏斗 / TNT 矿车的 3 条 block.metal.break（FD 1.3.4 的 salvaging/*_minecart.json；第 4 条动力矿车基岩版没有）——
JE 的 block.metal.break 用的就是 dig/stone1-4 这四段采样（原版 1.20.1 sounds.json），基岩版 dig.stone 同，FD 给的是 1.0 / 1.0（不是金属方块被挖时的音调）。
"""
MATERIALS = ("wood", "bamboo_wood", "cherry_wood", "nether_wood", "hanging_sign", "bamboo_wood_hanging_sign", "cherry_wood_hanging_sign",
             "nether_wood_hanging_sign", "amethyst_block", "deepslate", "nether_brick", "metal", "stone", "gravel", "sand", "snow", "cloth", "grass")
BREAK = {"wood": "dig.wood", "bamboo_wood": "break.bamboo_wood", "cherry_wood": "break.cherry_wood", "nether_wood": "break.nether_wood",
         "hanging_sign": "break.hanging_sign", "bamboo_wood_hanging_sign": "break.bamboo_wood_hanging_sign",
         "cherry_wood_hanging_sign": "break.cherry_wood_hanging_sign", "nether_wood_hanging_sign": "break.nether_wood_hanging_sign",
         "amethyst_block": "break.amethyst_block", "deepslate": "dig.deepslate", "nether_brick": "dig.nether_brick", "metal": "dig.stone",
         "stone": "dig.stone", "gravel": "dig.gravel", "sand": "dig.sand", "snow": "dig.snow", "cloth": "dig.cloth", "grass": "dig.grass"}
HIT = {"wood": "hit.wood", "bamboo_wood": "hit.bamboo_wood", "cherry_wood": "hit.cherry_wood", "nether_wood": "hit.nether_wood",
       "hanging_sign": "step.hanging_sign", "bamboo_wood_hanging_sign": "step.bamboo_wood_hanging_sign",
       "cherry_wood_hanging_sign": "step.cherry_wood_hanging_sign", "nether_wood_hanging_sign": "step.nether_wood_hanging_sign",
       "amethyst_block": "hit.amethyst_block", "deepslate": "hit.deepslate", "nether_brick": "hit.nether_brick", "metal": "hit.stone",
       "stone": "hit.stone", "gravel": "hit.gravel", "sand": "hit.sand", "snow": "hit.snow", "cloth": "hit.cloth", "grass": "hit.grass"}
METAL_BREAK = "dig.stone"
# 配方自带声音的那几条（不算削皮）：被切的东西 -> (声音名, 音量, 音调)；FD 的 playProcessingSound 第一支，排在剪刀、刀之前
RECIPE_SOUNDS = {
    "minecraft:chest_minecart": (METAL_BREAK, 1.0, 1.0),          # FD salvaging/chest_minecart.json:16 "sound": "minecraft:block.metal.break"
    "minecraft:hopper_minecart": (METAL_BREAK, 1.0, 1.0),         # salvaging/hopper_minecart.json
    "minecraft:tnt_minecart": (METAL_BREAK, 1.0, 1.0),            # salvaging/tnt_minecart.json
}

# JE 的"再来一声材质破坏声"和"方块的破坏声"问的是 worked.getItem() instanceof BlockItem（BoardBehavior:1428、CuttingBoardBlockEntity.playProcessingSound）。
# 基岩版门、告示牌、悬挂式告示牌的 itemType 不是 block（3.10 实机问过：wooden_door / oak_sign / oak_hanging_sign 都是 ''），可它们在 JE 里是 BlockItem
# （DoubleHighBlockItem / SignItem / HangingSignItem）。砧板能切的东西里这样的只有这三种（蛋糕和三种派在 JE 也是 BlockItem、基岩版也不是 block，
# 可它们只有刀切、刀切不响材质破坏声，用不着）：按名字认，后缀 _door / _sign（悬挂式告示牌的名字也以 _sign 结尾）。
BLOCK_ITEM_SUFFIXES = ("_door", "_sign")
# 船、筏、矿车在 JE 里不是方块物品：看"切出来的第一件方块物品"时跳过它们（运输船拆出来的是船和箱子：材质是箱子的木头）
_NOT_BLOCKS = ("boat", "raft", "minecart")
# 名字里的词认不出来的几样
_NAMED = {"arris:basket": "bamboo_wood", "arris:wooden_basket": "wood", "minecraft:nether_brick": "nether_brick",
          "minecraft:hopper": "metal", "minecraft:tnt": "grass", "minecraft:chest": "wood", "minecraft:clay": "gravel"}
# 木头家具的木种（名字里有这个词）：BlockSetType / WoodType 的声音类型；悬挂式告示牌另是 hangingSignSoundType
_WOODS = (("bamboo", "bamboo_wood"), ("cherry", "cherry_wood"), ("crimson", "nether_wood"), ("warped", "nether_wood"))
_HANGING = {None: "hanging_sign", "bamboo_wood": "bamboo_wood_hanging_sign", "cherry_wood": "cherry_wood_hanging_sign",
            "nether_wood": "nether_wood_hanging_sign"}
# 按名字里的词猜（先到先得）：黏土按砂砾算（JE 的 clay 就是砂砾的声音）
_WORDS = (
    ("amethyst_block", ("amethyst",)),
    ("deepslate", ("deepslate",)),
    ("gravel", ("gravel", "clay")),
    ("sand", ("sand",)),
    ("snow", ("snow",)),
    ("cloth", ("wool", "carpet", "leather", "saddle", "canvas", "bed")),
    ("grass", ("grass", "dirt", "moss", "leaves", "wild", "flower", "tulip", "orchid", "melon", "pumpkin", "mushroom")),
    ("stone", ("stone", "cobble", "brick", "quartz", "ore", "andesite", "diorite", "granite", "blackstone", "tuff",
               "obsidian", "basalt", "concrete", "terracotta", "furnace")),
)


def _text(value):
    return value if isinstance(value, (str, type(u""))) else ""


def _words(name):
    return set(_text(name).split(":")[-1].split("_"))


def isBlockItem(itemName, block):
    """被切的东西在 JE 里是不是 BlockItem：基岩版的物品类型是 block（block），或是门 / 告示牌（BLOCK_ITEM_SUFFIXES）。"""
    return bool(block) or _text(itemName).split(":")[-1].endswith(BLOCK_ITEM_SUFFIXES)


def _guess(name):
    """名字认得出的材质；认不出是 None。"""
    if _text(name) in _NAMED:
        return _NAMED[name]
    words = _words(name)
    family = next((material for word, material in _WOODS if word in words), None)
    if "hanging" in words and "sign" in words:
        return _HANGING[family]
    if "nether" in words and "brick" in words:
        return "nether_brick"
    for material, keys in _WORDS:
        if any(key in words or (len(key) > 4 and any(key in word for word in words)) for key in keys):
            return material
    return family


def materialOf(itemName, yields=(), block=True):
    """被切的东西的材质：方块物品（block 真）看它自己；不是方块物品看切出来的第一件方块物品（船、筏、矿车跳过），都认不出是木头。"""
    if block:
        return _guess(itemName) or "wood"
    for name in yields or ():
        if _text(name) and not _words(name) & set(_NOT_BLOCKS):
            return _guess(name) or "wood"
    return "wood"


def recipeSound(itemName):
    """配方自带的切声 (声音名, 音量, 音调)（削皮之外的那几条），没有是 None。"""
    return RECIPE_SOUNDS.get(_text(itemName))
