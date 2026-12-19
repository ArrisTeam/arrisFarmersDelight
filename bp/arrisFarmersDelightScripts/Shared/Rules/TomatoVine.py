# -*- coding: utf-8 -*-
"""TomatoVine - 绳上的番茄藤：下面撑不撑得住、没了以后绳子回不回来，摘番茄的声音（双端，纯规则）

照 JE 的 HangingTomatoBlock / TomatoBlock（FD 1.3.4）：
- canSurvive：下面是番茄（TOMATO_CROP：这边是地上那株第 3 级起，CropGrowth 的 climbFrom）或者另一节藤才撑得住
  （JE 另外要原始亮度 ≥ 8 或者看得见天：这里不管，在随机刻里判，CropTick.tooDark）；撑不住就碎掉，照常掉东西；
- onRemove / onDestroyedByPlayer：藤没了（不是换成另一节藤：长一级、摘果子都是换方块）就在原地放回一根绳子
  （配置 enableTomatoRopePermanence 缺省开）。这边只在那一格变成了空气或者水时放（被挖、被炸、下面没了、被水冲掉）；
  JE 连 /setblock 换上去的方块也拿绳子盖掉，它的说明里自己叫"技术限制"，不照搬。
"""
from .CropGrowth import FAMILIES, isFamilyBlock, lastStage, stageName
from .CropTick import ROPE, VINE_PREFIX, isVine     # noqa: F401  ROPE：放回去的就是这根绳子（服务端从这里拿）

BASE_PREFIX = "arris:budding_tomatoes_stage"
VINES = tuple(VINE_PREFIX + str(stage) for stage in range(lastStage(VINE_PREFIX) + 1))
# 藤没了以后这一格是这些时把绳子放回去
CLEARED = ("minecraft:air", "minecraft:water", "minecraft:flowing_water")
_BEARING = tuple(range(FAMILIES[BASE_PREFIX]["climbFrom"], lastStage(BASE_PREFIX) + 1))
# 摘了以后退回哪一阶（TomatoBlock.use：熟了的那一株 setValue(age, 0)）：地上那株熟番茄退回番茄的第 0 龄（番茄苗那一族第 climbFrom 级，
# arris:budding_tomatoes_stage3），绳上的熟藤退回藤的第 0 龄。玩家右键摘和新联动接口 ext.crops 的收获都按它（Server/Crops.PickTomato）
PICKED = {stageName(BASE_PREFIX, lastStage(BASE_PREFIX)): stageName(BASE_PREFIX, FAMILIES[BASE_PREFIX]["climbFrom"]),
          stageName(VINE_PREFIX, lastStage(VINE_PREFIX)): stageName(VINE_PREFIX, 0)}
# 熟了的那一节挖掉掉的（loot_tables/mature_tomato_vines.json，JE tomatoes.json 带 ropelogged 的那几支）：番茄几个到几个，另外掉一个烂番茄的概率
TOMATOES, ROTTEN_CHANCE = (1, 2), 0.05
# 摘番茄（TomatoBlock.use，java:65）：FD 的 block.tomatoes.pick_tomatoes 就是原版甜浆果丛的采摘声（FD sounds.json；采样 pick_from_bush1-2，
# 基岩版 block.sweet_berry_bush.pick 同），1.0、音调 0.8 + nextFloat() * 0.4，在方块中心放
PICK_SOUND = "block.sweet_berry_bush.pick"
PICK_VOLUME = 1.0
PICK_PITCH = (0.8, 0.4)


def pickPitch(roll):
    """摘番茄那一声的音调：roll 是 [0, 1) 的随机数。"""
    return PICK_PITCH[0] + roll * PICK_PITCH[1]


def holds(belowName):
    """一节藤下面那一格（belowName，没加载 None）撑不撑得住它。"""
    if not belowName:
        return False
    return isVine(belowName) or isFamilyBlock(belowName, BASE_PREFIX, _BEARING)


def drops(name, rng):
    """精准采集挖掉一节藤该掉的 [(物品, 个数)]：照它的战利品表掷一次（引擎不查表、掉的是藤自己），没熟的什么都不掉。rng 给 random() 和 randint(a, b)。"""
    if name != VINES[-1]:
        return []
    return [("arris:tomato", rng.randint(*TOMATOES))] + ([("arris:rotten_tomato", 1)] if rng.random() < ROTTEN_CHANCE else [])


def ropeBack(nowName):
    """一节藤被拆掉以后，那一格现在是 nowName：要不要放回一根绳子。"""
    return nowName in CLEARED
