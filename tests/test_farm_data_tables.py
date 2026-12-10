# -*- coding: utf-8 -*-
# runner: both
"""种植相关的数据表（Shared/Data/Farming.py）：堆肥表对 JE 的 CommonSetup，野生作物的地面对 JE 的方块标签。"""
from __future__ import print_function

import io
import json
import os

import fdtest

Farming = fdtest.load("Shared.Data.Farming")
Composter = fdtest.load("Shared.Rules.Composter")

# JE CommonSetup.registerCompostables：{概率: [本模组里对应的物品标识]}（JE 物品名 → Bedrock 标识）
JE_COMPOSTABLES = {
    30: ["arris:tree_bark", "arris:straw", "arris:cabbage_seeds", "arris:tomato_seeds", "arris:rice", "arris:rice_panicle",
         "arris:sandy_shrub"],
    50: ["arris:pumpkin_slice", "arris:cabbage_leaf", "arris:kelp_roll_slice"],
    65: ["arris:cabbage", "arris:onion", "arris:tomato", "arris:wild_cabbages", "arris:wild_onions", "arris:wild_tomatoes",
         "arris:wild_carrots", "arris:wild_potatoes", "arris:wild_beetroots", "arris:wild_rice", "arris:pie_crust"],
    85: ["arris:rice_bale", "arris:sweet_berry_cookie", "arris:honey_cookie", "arris:cake_slice", "arris:apple_pie_slice",
         "arris:sweet_berry_cheesecake_slice", "arris:chocolate_pie_slice", "arris:raw_pasta", "arris:rotten_tomato",
         "arris:kelp_roll"],
    # 派的物品形态叫 *_item，填馅南瓜是厨锅做出来的整块（stuffed_pumpkin_block_stage0），菌落是方块物品
    100: ["arris:apple_pie_item", "arris:sweet_berry_cheesecake_item", "arris:chocolate_pie_item", "arris:dumplings",
          "arris:stuffed_pumpkin_block_stage0", "arris:brown_mushroom_colony", "arris:red_mushroom_colony"],
}


def _identifiers():
    found = set()
    for sub, key in (("netease_items_beh", "minecraft:item"), ("netease_blocks", "minecraft:block")):
        for root, _, files in os.walk(os.path.join(fdtest.BP, sub)):
            for name in files:
                if name.endswith(".json"):
                    with io.open(os.path.join(root, name), encoding="utf-8") as handle:
                        found.add(json.load(handle)[key]["description"]["identifier"])
    return found


def testComposterTableIsJeCommonSetup():
    expected = {}
    for percent, names in JE_COMPOSTABLES.items():
        for name in names:
            expected[(name, 0)] = percent
    assert Farming.ComposterItemDict == expected
    assert len(Farming.ComposterItemDict) == 38


def testEveryCompostableIsARealItemOrBlock():
    identifiers = _identifiers()
    for name, aux in Farming.ComposterItemDict:
        assert name in identifiers, name
        assert aux == 0


def testComposterChancesAreWholePercents():
    for percent in Farming.ComposterItemDict.values():
        assert isinstance(percent, int) and 0 < percent <= 100


def testAnItemDefinitionsCompostChanceIsTheTablesOne():
    # 右键堆肥走脚本这一张表（Server/Storage 读 ComposterItemDict，照 JE 的 CommonSetup）。物品 JSON 的 netease:compostable 是给引擎自己的
    # 堆肥桶用的（漏斗往里送，对照表 C-122）：只许写表里有的物品、写的必须是同一个概率换成引擎的写法（Composter.engineChance），
    # 不许再出两份不一样的概率（番茄种子以前写过 50，JE 是 30）。右键时引擎那份不该再收一遍：脚本在方块使用里置了 cancel，
    # 实机看 Server/Debug/McdkComposterTest.mcdk_test_composter_click
    folder = os.path.join(fdtest.BP, "netease_items_beh")
    written = 0
    for root, _, files in os.walk(folder):
        for name in files:
            if name.endswith(".json"):
                with io.open(os.path.join(root, name), encoding="utf-8") as handle:
                    item = json.load(handle)["minecraft:item"]
                chance = item.get("components", {}).get("netease:compostable")
                if chance is None:
                    continue
                key = (item["description"]["identifier"], 0)
                assert key in Farming.ComposterItemDict, name
                assert chance == Composter.engineChance(Farming.ComposterItemDict[key]), name
                written += 1
    assert written == 26, written


# JE 1.20.1：BlockTags.DIRT = dirt、grass_block、podzol、coarse_dirt、mycelium、rooted_dirt、moss_block、mud、muddy_mangrove_roots，
# FD 再把 rich_soil 加进去；BlockTags.SAND = sand、red_sand、suspicious_sand
JE_DIRT_AND_SAND = ["minecraft:dirt", "minecraft:grass_block", "minecraft:podzol", "minecraft:coarse_dirt", "minecraft:mycelium",
                    "minecraft:dirt_with_roots", "minecraft:moss_block", "minecraft:mud", "minecraft:muddy_mangrove_roots",
                    "arris:rich_soil", "minecraft:sand", "minecraft:red_sand", "minecraft:suspicious_sand"]
# 六种野生作物（FlowerBlock，Forge 的 PLAINS 植物）放下和存活走 canSustainPlant：上面两个标签之外，原版耕地（Block.canSustainPlant 的 PLAINS 分支）
# 和沃土耕地（RichSoilFarmlandBlock：CROP、PLAINS）也认；沃土耕地在 Bedrock 是干、湿两个方块（对照表 A-082）
FARMLANDS = ["minecraft:farmland", "arris:rich_soil_farmland", "arris:rich_soil_farmland_moist"]


def testWildCropsStandWhereJesCanSustainPlantSaysSo():
    for plant in ("beetroots", "carrots", "cabbages", "onions", "tomatoes", "potatoes"):
        ground = Farming.WildCropDict["arris:wild_" + plant]
        assert sorted(ground) == sorted(JE_DIRT_AND_SAND + FARMLANDS) and len(ground) == len(set(ground)), (plant, ground)
    # 每种持有自己的一份拷贝
    grounds = [Farming.WildCropDict["arris:wild_" + p] for p in ("beetroots", "carrots", "cabbages")]
    assert grounds[0] is not grounds[1] and grounds[1] is not grounds[2]


def testWildRiceOnlyOnTheDirtAndSandTags():
    # JE WildRiceBlock.canSurvive：canSustainPlant 之外还要它自己的 mayPlaceOn（#dirt 或 #sand），耕地、沃土耕地都不行（对照表 A-095）
    ground = Farming.WildCropDict["arris:wild_rice"]
    assert sorted(ground) == sorted(JE_DIRT_AND_SAND) and len(ground) == len(set(ground)), ground


def testSandyShrubOnlyOnSand():
    assert sorted(Farming.WildCropDict["arris:sandy_shrub"]) == ["minecraft:red_sand", "minecraft:sand"]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
