# -*- coding: utf-8 -*-
"""Stems - 沃土耕地上的南瓜茎、西瓜茎：满龄以后结瓜、连着瓜的茎、瓜没了变回满龄的茎（双端，纯规则）

JE 1.20.1 的 StemBlock / AttachedStemBlock（瓜是 StemGrownBlock：南瓜、西瓜）：
- 茎 8 个年龄，每次随机刻原始亮度 ≥ 9 时按 CropBlock.getGrowthSpeed 的公式掷一次（和小麦同一个，CropTick.cropSpeed；同种作物是这一种茎）：
  没满龄长一龄；满龄的在四个水平方向里随机挑一个（Direction.Plane.HORIZONTAL.getRandomDirection：北、东、南、西各 1/4），
  那一格是空气、它下面那一格养得了瓜（Block.canSustainPlant 对 PLAINS 类：#minecraft:dirt、耕地，FD 的沃土、沃土耕地也认），
  就在那一格放瓜、茎换成朝着瓜的"连着瓜的茎"。挑中的方向放不下就这一刻什么都不做（不再挑别的方向）。
- 茎是 BushBlock，不是 CropBlock：种下、活着都不看光（只有长要光）。
- 骨粉：没满龄才是合法目标，年龄 + nextInt(2, 5) 封顶 7；长到 7 当场再跑一次随机刻（performBonemeal → randomTick：看光、掷公式、结瓜），
  这一次是 JE 的一次随机刻，概率用 JE 的（不换算成 Bedrock 的随机刻）。
- 连着瓜的茎（AttachedStemBlock.updateShape）：朝着的那一格不再是这种瓜，就变回满龄的茎；它是 PLAINS 类（没覆盖 getPlantType），
  脚下照 BushBlock.canSurvive 看 canSustainPlant：#minecraft:dirt、耕地、沃土、沃土耕地都站得住（和瓜的地面一样）。
这边连着瓜的茎是四个方块（arris:rich_soil_attached_<瓜>_stem_<朝向>，朝向是瓜在哪边），不是方块态（模型、选取框各朝向一份，tools/gen_stems.py）。
"""
from . import FarmEdits

HORIZONTAL = ("north", "east", "south", "west")                # JE Direction.Plane.HORIZONTAL 的先后
OFFSETS = {"north": (0, -1), "east": (1, 0), "south": (0, 1), "west": (-1, 0)}
LAST_AGE = 7
# 茎这一族的方块名前缀 -> (瓜, 连着瓜的茎的名字前缀)
STEMS = {
    "arris:rich_soil_pumpkin_stem": ("minecraft:pumpkin", "arris:rich_soil_attached_pumpkin_stem_"),
    "arris:rich_soil_melon_stem": ("minecraft:melon_block", "arris:rich_soil_attached_melon_stem_"),
}
# 连着瓜的茎 -> (茎这一族的前缀, 瓜在哪边)
ATTACHED = dict((attached + facing, (prefix, facing)) for prefix, (_fruit, attached) in STEMS.items() for facing in HORIZONTAL)
ATTACHED_BLOCKS = tuple(sorted(ATTACHED))
# 瓜结得下去的地面 = 连着瓜的茎站得住的地面（JE 的 PLAINS 类）：原版 1.20.1 的 #minecraft:dirt（基岩版的名字：缠根泥土是 dirt_with_roots）、
# 耕地，FD 往 #dirt 里加的沃土，RichSoilFarmlandBlock.canSustainPlant 认 PLAINS 的沃土耕地（干、湿两个方块）
PLAINS_GROUND = frozenset(("minecraft:dirt", "minecraft:grass_block", "minecraft:podzol", "minecraft:coarse_dirt", "minecraft:mycelium",
                           "minecraft:dirt_with_roots", "minecraft:moss_block", "minecraft:mud", "minecraft:muddy_mangrove_roots",
                           "minecraft:farmland", "arris:rich_soil", "arris:rich_soil_farmland", "arris:rich_soil_farmland_moist"))


def isStem(prefix):
    return prefix in STEMS


def offset(pos, facing):
    dx, dz = OFFSETS[facing]
    return (pos[0] + dx, pos[1], pos[2] + dz)


def fruitEdits(world, prefix, pos, rnd):
    """满龄的茎这一刻掷成了（StemBlock.randomTick 的 else 那一支）：挑一个方向，放得下就结瓜。返回修改（放不下是空的）。"""
    facing = HORIZONTAL[rnd.randint(0, len(HORIZONTAL) - 1)]
    target = offset(pos, facing)
    if world.nameAt(target) != FarmEdits.AIR or world.nameAt(FarmEdits.below(target)) not in PLAINS_GROUND:
        return []
    fruit, attached = STEMS[prefix]
    return [FarmEdits.block(target, fruit), FarmEdits.block(pos, attached + facing)]


def detachedEdits(name, pos, neighborPos, neighborName):
    """连着瓜的茎 name 在 pos，旁边 neighborPos 变成了 neighborName：朝着的那一格不再是瓜就变回满龄的茎（返回修改），别的不管。"""
    prefix, facing = ATTACHED[name]
    if tuple(neighborPos) != offset(pos, facing) or neighborName == STEMS[prefix][0]:
        return []
    return [FarmEdits.block(pos, prefix + str(LAST_AGE))]
