# -*- coding: utf-8 -*-
# runner: both
"""野生作物、伴生植物、砂土地面、野生稻在世界生成时认哪些方块（bp/netease_features 的 may_attach_to / may_replace，对照表 W-036、W-039、W-042）。

JE（FD 1.3.4 WildCropGeneration）全用方块标签：主作物和伴生植物"这一格是空气、脚下在标签里"（卷心菜 / 甜菜 / 沙生灌木 #minecraft:sand，
胡萝卜 / 洋葱 / 马铃薯和它们的矮草 / 绒球葱 / 蕨 #minecraft:dirt，番茄和枯萎的灌木 farmersdelight:terrain = #dirt + #sand）；
胡萝卜的砂土地面"把 #dirt 换成砂土、上面一格可替换"（BlockPredicate.replaceable = 方块的 replaceable 属性，1.20.1 正好是
minecraft:replaceable 标签的 24 个，FD 的沙生灌木照抄高草也可替换）；野生稻"这一格是水、上面一格是空气、脚下 #dirt 或 #sand、
这一格是满的水源"（WildRiceFeature + WildRiceBlock.canSurvive）。这边是名单：照 JE 1.20.1 的标签成员（+ FD 加进去的沃土、沙生灌木）
换成基岩的名字，一个不少、不多。世界生成时碰不到的（可疑的沙子、沃土、光源方块……）也照写，名单就是标签。
"""
from __future__ import print_function

import io
import json
import os

import fdtest

FEATURES = os.path.join(fdtest.BP, "netease_features")
FD_TAGS = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "generated", "resources", "data")

# JE 1.20.1 data/minecraft/tags/blocks（展开后），FD 加的成员单独列
JE_DIRT = ["minecraft:dirt", "minecraft:grass_block", "minecraft:podzol", "minecraft:coarse_dirt", "minecraft:mycelium",
           "minecraft:rooted_dirt", "minecraft:moss_block", "minecraft:mud", "minecraft:muddy_mangrove_roots"]
JE_SAND = ["minecraft:sand", "minecraft:red_sand", "minecraft:suspicious_sand"]
JE_REPLACEABLE = ["minecraft:air", "minecraft:water", "minecraft:lava", "minecraft:grass", "minecraft:fern", "minecraft:dead_bush",
                  "minecraft:seagrass", "minecraft:tall_seagrass", "minecraft:fire", "minecraft:soul_fire", "minecraft:snow",
                  "minecraft:vine", "minecraft:glow_lichen", "minecraft:light", "minecraft:tall_grass", "minecraft:large_fern",
                  "minecraft:structure_void", "minecraft:void_air", "minecraft:cave_air", "minecraft:bubble_column",
                  "minecraft:warped_roots", "minecraft:nether_sprouts", "minecraft:crimson_roots", "minecraft:hanging_roots"]
FD_ADDS = {"minecraft:dirt": ["farmersdelight:rich_soil"], "minecraft:replaceable": ["farmersdelight:sandy_shrub"]}

# JE 名字 -> 基岩名字（没写的同名；JE 的一个方块在基岩可能是几个）
JE_TO_BE = {
    "minecraft:rooted_dirt": ["minecraft:dirt_with_roots"],
    "minecraft:grass": ["minecraft:short_grass"],
    "minecraft:dead_bush": ["minecraft:deadbush"],
    "minecraft:water": ["minecraft:water", "minecraft:flowing_water"],
    "minecraft:lava": ["minecraft:lava", "minecraft:flowing_lava"],
    "minecraft:tall_seagrass": ["minecraft:seagrass"],            # 基岩的高海草是 seagrass 的一个状态
    "minecraft:snow": ["minecraft:snow_layer"],
    "minecraft:light": ["minecraft:light_block_%d" % level for level in range(16)],
    "minecraft:void_air": ["minecraft:air"],
    "minecraft:cave_air": ["minecraft:air"],
    "farmersdelight:rich_soil": ["arris:rich_soil"],
    "farmersdelight:sandy_shrub": ["arris:sandy_shrub"],
}


def _be(names):
    found = []
    for name in names:
        for one in JE_TO_BE.get(name, [name]):
            if one not in found:
                found.append(one)
    return found


DIRT = _be(JE_DIRT + FD_ADDS["minecraft:dirt"])
SAND = _be(JE_SAND)
TERRAIN = DIRT + SAND
REPLACEABLE = _be(JE_REPLACEABLE + FD_ADDS["minecraft:replaceable"])

# 地物 -> 它脚下认的标签（JE WildCropGeneration 里每个 plantPlacedFeature 的 blocksToPlaceOn）
BOTTOMS = {
    "wild_cabbages": SAND, "wild_beetroots": SAND, "sandy_shrub": SAND,
    "wild_carrots": DIRT, "wild_onions": DIRT, "wild_potatoes": DIRT,
    "companion_short_grass": DIRT, "companion_allium": DIRT, "companion_fern": DIRT,
    "wild_tomatoes": TERRAIN, "companion_dead_bush": TERRAIN,
    "wild_rice": TERRAIN,
    "brown_mushroom_colony": ["minecraft:mycelium"], "red_mushroom_colony": ["minecraft:mycelium"],
    "companion_brown_mushroom": ["minecraft:mycelium"], "companion_red_mushroom": ["minecraft:mycelium"],
}


def _feature(name):
    with io.open(os.path.join(FEATURES, name + "_feature.json"), encoding="utf-8") as handle:
        return json.load(handle)["minecraft:single_block_feature"]


def _names(entries):
    return [entry["name"] if isinstance(entry, dict) else entry for entry in entries]


def testTheFdTagAdditionsAreTheOnesInTheJeData():
    if not os.path.isdir(FD_TAGS):
        print("跳过：没有 JE 的数据（.refs/FarmersDelight）")
        return
    for tag, members in sorted(FD_ADDS.items()):
        namespace, path = tag.split(":")
        with io.open(os.path.join(FD_TAGS, namespace, "tags", "blocks", path + ".json"), encoding="utf-8") as handle:
            assert json.load(handle)["values"] == members, tag
    with io.open(os.path.join(FD_TAGS, "farmersdelight", "tags", "blocks", "terrain.json"), encoding="utf-8") as handle:
        assert json.load(handle)["values"] == ["#minecraft:dirt", "#minecraft:sand"]


def testEachPlantStandsOnItsJeTag():
    wrong = []
    for name, ground in sorted(BOTTOMS.items()):
        bottom = _names(_feature(name)["may_attach_to"]["bottom"])
        if sorted(bottom) != sorted(ground) or len(bottom) != len(set(bottom)):
            wrong.append((name, sorted(set(ground) - set(bottom)), sorted(set(bottom) - set(ground))))
    assert not wrong, wrong


def testPlantsGoIntoAirExceptWildRice():
    for name in BOTTOMS:
        feature = _feature(name)
        if name != "wild_rice":
            assert _names(feature["may_replace"]) == ["minecraft:air"], name


def testTheCoarseDirtFloorReplacesDirtUnderAReplaceableBlock():
    floor = _feature("floor_coarse_dirt")
    assert floor["places_block"] == {"name": "minecraft:coarse_dirt"}
    assert sorted(_names(floor["may_replace"])) == sorted(DIRT)
    top = _names(floor["may_attach_to"]["top"])
    assert sorted(top) == sorted(REPLACEABLE) and len(top) == len(set(top)), (sorted(set(REPLACEABLE) - set(top)), sorted(set(top) - set(REPLACEABLE)))


def testWildRiceTakesOnlyAFullWaterSourceWithAirAbove():
    # JE：这一格是 Blocks.WATER（静水、流水都是它），canSurvive 再要水量 8；基岩的水源是 liquid_depth 0（流水 1–7，往下落的 8 起）
    rice = _feature("wild_rice")
    assert rice["may_replace"] == [{"name": "minecraft:water", "states": {"liquid_depth": 0}},
                                   {"name": "minecraft:flowing_water", "states": {"liquid_depth": 0}}]
    assert rice["may_attach_to"]["top"] == ["minecraft:air"]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
