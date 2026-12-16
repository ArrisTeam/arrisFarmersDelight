# -*- coding: utf-8 -*-
"""CropPlanting - 农夫乐事的种子种在什么地上、种成什么、作物那一格要空着还是要有水（双端，纯规则）

玩家种（Server/Crops、Server/RichSoil）和新联动接口 ext.crops 的 seedPlanting / plant（Server/ExtensionCrops）读的是同一张表：
- 引擎替种子种的三样（物品 JSON 的 minecraft:seed：卷心菜种子、番茄种子、洋葱）种在原版耕地、沃土耕地（干、湿）上，作物那一格要是空气
  （tests/test_crop_light.py 对着物品 JSON 核 SEED_CROPS 和 FARMLANDS）；
- 稻米（arris:rice）是脚本种的：点泥土类 / 耕地（RICE_GROUND：JE 的 minecraft:dirt 方块标签，FD 把沃土加了进去，再加上耕地，
  RiceBlock.mayPlaceOn）的顶面、上面一格是水源时，那一格种成稻苗（稻苗泡在水里，方块带 netease:water_source）；
- 原版种子在沃土耕地上种成一阶一个方块的沃土作物（Server/RichSoil.OnPlantOnRichFarmland）；原版耕地上照旧是原版作物，不归农夫乐事管。
水源照 JE（RiceBlock.getStateForPlacement：那一格的流体是水、amount 8，不分静水 / 流水）：基岩里是 minecraft:water 或
minecraft:flowing_water、方块状态 liquid_depth 为 0（waterSource；2026-12-10 实机：水源读回 liquid_depth 0，流水 1–7、往下落的 8 起；
正在更新的水源也可能叫 flowing_water）。liquid_depth 不是 0 的、读不到状态的都不算。野生稻放下时（Server/WildCrops，JE WildRiceBlock 同样要
amount 8）用的也是 waterSource。只管种下那一刻；稻苗活着不看水（Server/Crops.OnCropNeighborChanged：JE 的稻苗自己报满水源，
getFluidState 恒是水源）。
要看光的作物种下时原始亮度确定不到 8 种不下（CropTick.tooDark），亮度要读世界，由调用的服务端模块判。
"""
from . import FarmEdits

AIR, WATER = "air", "water"                 # 介质：作物那一格要是空气 / 水源
WATER_BLOCKS = ("minecraft:water", "minecraft:flowing_water")   # 水（静水、流水两个名字）：是不是水源看 liquid_depth
LIQUID_DEPTH = "liquid_depth"               # 水的方块状态：水源 0，流水 1–7，往下落的 8 起
FARMLANDS = ("minecraft:farmland", "arris:rich_soil_farmland_moist", "arris:rich_soil_farmland")
RICH_FARMLANDS = ("arris:rich_soil_farmland", "arris:rich_soil_farmland_moist")
# 稻米脚下：JE 的 minecraft:dirt 方块标签（FD 把沃土也加了进去）加上耕地（RiceBlock.mayPlaceOn）；稻苗活着也看它（Server/Crops）
RICE_GROUND = ("minecraft:dirt", "minecraft:grass_block", "minecraft:podzol", "minecraft:coarse_dirt", "minecraft:mycelium",
               "minecraft:dirt_with_roots", "minecraft:moss_block", "minecraft:mud", "minecraft:muddy_mangrove_roots",
               "arris:rich_soil", "minecraft:farmland", "arris:rich_soil_farmland", "arris:rich_soil_farmland_moist")
# 引擎替种子种下的作物（物品 JSON 的 minecraft:seed：crop_result、plant_at）
SEED_CROPS = {"arris:cabbage_seeds": "arris:cabbages_stage0", "arris:tomato_seeds": "arris:budding_tomatoes_stage0",
              "arris:onion": "arris:onions_stage0"}
RICE_SEED, RICE_CROP = "arris:rice", "arris:rice_stage0"
# 沃土耕地上种原版作物：种子 → 对应的沃土作物方块（第 0 阶）
RICH_SOIL_SEEDS = {
    "minecraft:wheat_seeds": "arris:rich_soil_wheat0",
    "minecraft:beetroot_seeds": "arris:rich_soil_beetroot0",
    "minecraft:potato": "arris:rich_soil_potatoes0",
    "minecraft:carrot": "arris:rich_soil_carrots0",
    "minecraft:torchflower_seeds": "arris:rich_soil_torchflower0",
    "minecraft:pumpkin_seeds": "arris:rich_soil_pumpkin_stem0",
    "minecraft:melon_seeds": "arris:rich_soil_melon_stem0",
}


def plantingOf(seedName):
    """这颗种子农夫乐事怎么种：(种成的方块, 能种的土壤, 介质)；农夫乐事不种的（原版种子在原版耕地上也不归它）是 None。"""
    if seedName in SEED_CROPS:
        return SEED_CROPS[seedName], FARMLANDS, AIR
    if seedName == RICE_SEED:
        return RICE_CROP, RICE_GROUND, WATER
    if seedName in RICH_SOIL_SEEDS:
        return RICH_SOIL_SEEDS[seedName], RICH_FARMLANDS, AIR
    return None


def cropAt(seedName, soilName):
    """这颗种子种在 soilName 上种成什么；种不了是 None。"""
    planting = plantingOf(seedName)
    return planting[0] if planting is not None and soilName in planting[1] else None


def waterSource(cellName, states):
    """这一格是满格的水源（JE：流体是水、amount 8）：名字是 minecraft:water 或 minecraft:flowing_water、方块状态（states，GetBlockStates
    读的）liquid_depth 是 0。liquid_depth 不是 0（流水、往下落的水）、读不到状态（None、没有这个键）都不算。种稻、野生稻共用。"""
    return cellName in WATER_BLOCKS and isinstance(states, dict) and states.get(LIQUID_DEPTH) == 0


def holds(medium, cellName, states=None):
    """作物那一格（cellName，方块状态 states）是不是这种介质：空气；或者水源（waterSource，要给 states）。"""
    if medium == WATER:
        return waterSource(cellName, states)
    return medium == AIR and cellName == FarmEdits.AIR
