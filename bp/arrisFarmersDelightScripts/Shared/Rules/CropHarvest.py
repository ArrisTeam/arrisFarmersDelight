# -*- coding: utf-8 -*-
"""CropHarvest - 农夫乐事的作物哪一阶算熟、熟了怎么收（双端，纯规则）

新联动接口 ext.crops 的 matureState / harvest 读它（替玩家种地的模组：车万女仆的种田……）。熟不熟只看方块名（每一阶是一个方块，CropGrowth）。
收法照玩家：
- BREAK：打掉（照战利品表掉东西），收的人要的话原地种回这一族的第 0 阶——卷心菜、洋葱、沃土耕地上的小麦 / 甜菜根 / 胡萝卜 / 土豆；
- PICK：右键摘（Server/Crops.PickTomato，JE TomatoBlock.use）——地上那株熟番茄退回番茄的第 0 龄、绳上的熟番茄藤退回藤的第 0 龄，株子留着
  （TomatoVine.PICKED）；
- PANICLE：打掉熟稻穗（照战利品表掉稻穗），下半从 rice_supporting 回到成熟的稻苗（PANICLE_BASE），过一阵再长穗，不用补种
  （JE 打掉 RicePaniclesBlock 以后 RiceBlock 的 SUPPORTING 变回假；Server/Crops.OnRiceSupportingNeighborChanged）。
不收的：开了花的火把花（JE 是另一种方块 TORCHFLOWER，FlowerBlock，不是作物）、南瓜 / 西瓜茎（结的瓜是原版方块）、蘑菇菌落、野生作物
（JE 的车万女仆也不收）。
"""
from . import TomatoVine
from .CropGrowth import lastStage, stageName
from .CropTick import PANICLE_PREFIX, RICE_PREFIX, RICE_SUPPORTING

BREAK, PICK, PANICLE = "break", "pick", "panicle"
# 打掉收、能种回第 0 阶的几族（CropGrowth 的前缀）
BREAK_FAMILIES = ("arris:cabbages_stage", "arris:onions_stage", "arris:rich_soil_wheat", "arris:rich_soil_beetroot",
                  "arris:rich_soil_carrots", "arris:rich_soil_potatoes")
# 熟稻穗收了以后下半：(收之前, 收之后)
PANICLE_BASE = (RICE_SUPPORTING, stageName(RICE_PREFIX, lastStage(RICE_PREFIX)))
# 熟了的方块 → (收法, 收完换成的方块：BREAK 是种回去的第 0 阶，PICK 是摘完退回的那一阶，PANICLE 没有)
HARVESTS = dict((stageName(prefix, lastStage(prefix)), (BREAK, stageName(prefix, 0))) for prefix in BREAK_FAMILIES)
HARVESTS.update((ripe, (PICK, after)) for ripe, after in TomatoVine.PICKED.items())
HARVESTS[stageName(PANICLE_PREFIX, lastStage(PANICLE_PREFIX))] = (PANICLE, None)


def harvestOf(blockName):
    """熟了的农夫乐事作物怎么收：(收法, 收完换成的方块)；没熟、不是农夫乐事该收的作物是 None。"""
    return HARVESTS.get(blockName)
