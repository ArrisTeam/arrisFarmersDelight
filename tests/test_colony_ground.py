# -*- coding: utf-8 -*-
# runner: both
"""蘑菇菌落放得下、站得住的条件（规则 Shared/Rules/ColonyGround.py，服务端 Server/MushroomColony.py；对照表 A-110）。

JE MushroomColonyBlock.canSurvive：脚下在 #minecraft:mushroom_grow_block 里（菌丝、灰化土、两种菌岩、沃土、有机肥）什么光都行；
否则这一格的原始亮度要 < 13，并且脚下 canSustainPlant（实心渲染的整块、#minecraft:dirt、原版耕地、沃土耕地）。
放下时（ServerEntityTryPlaceBlockEvent，cancel）和邻居变了时（BlockNeighborChangedServerEvent，不行就带掉落拆掉）都问它。
亮度用引擎给的 GetBlockLightLevel（max(方块光, 天空光 − 变暗量)，不会比 JE 的原始亮度高）：只在确定太亮时才判不行。
"""
from __future__ import print_function

import fdtest
import farmengine

LEVEL = farmengine.Level()
farmengine.install(LEVEL)

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")
MushroomColony = fdtest.load("Server.MushroomColony")
Ground = fdtest.load("Shared.Rules.ColonyGround")

BROWN = "arris:brown_mushroom_colony"
SOLID = {"solid": True, "blockLightAbsorption": 15}
POS = (0, 1, 0)


def _world(ground, light=15):
    LEVEL.__init__()
    LEVEL.basic.update({"minecraft:stone": SOLID, "minecraft:glass": {"solid": False, "blockLightAbsorption": 0},
                        "minecraft:oak_leaves": {"solid": False, "blockLightAbsorption": 1},
                        "minecraft:farmland": {"solid": False, "blockLightAbsorption": 0}})
    LEVEL.put((0, 0, 0), ground)
    LEVEL.light[(0,) + POS] = light
    return LEVEL


def _place(ground, light=15):
    _world(ground, light)
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "fullName": BROWN, "auxData": 0, "dimensionId": 0, "entityId": "p1",
            "face": 1, "cancel": False}
    Registry.dispatch("ServerEntityTryPlaceBlockEvent", args, BROWN)
    return not args["cancel"]


def _neighbor(neighbor, toName):
    args = {"blockName": BROWN, "posX": POS[0], "posY": POS[1], "posZ": POS[2], "dimensionId": 0,
            "neighborPosX": neighbor[0], "neighborPosY": neighbor[1], "neighborPosZ": neighbor[2], "toBlockName": toName}
    Registry.dispatch("BlockNeighborChangedServerEvent", args, BROWN)
    return LEVEL.nameAt(POS)


def testTheRule():
    assert Ground.survives("minecraft:mycelium", False, 15) and Ground.survives("arris:organic_compost_stage2", False, 15)
    assert Ground.survives("minecraft:stone", True, 12) and not Ground.survives("minecraft:stone", True, 13)
    assert not Ground.survives("minecraft:glass", False, 0), "玻璃不是实心渲染的整块"
    assert Ground.survives("minecraft:farmland", False, 5) and Ground.survives("arris:rich_soil_farmland_moist", False, 5)
    assert Ground.survives("minecraft:dirt", False, 12) and not Ground.survives("minecraft:dirt", False, 13)


def testPlacingFollowsTheGroundAndTheLight():
    assert _place("minecraft:mycelium", 15) and _place("arris:rich_soil", 15) and _place("minecraft:podzol", 15)
    assert _place("minecraft:stone", 4) and not _place("minecraft:stone", 13), "石头上要暗处"
    assert not _place("minecraft:glass", 0) and not _place("minecraft:oak_leaves", 0)
    assert _place("minecraft:farmland", 0) and _place("minecraft:dirt", 7) and not _place("minecraft:dirt", 15)


def testAColonyStaysWhenItsGroundStillHoldsItAndFallsOtherwise():
    _world("minecraft:mycelium").put(POS, BROWN, **{"arris:growth": 7})
    LEVEL.put((0, 0, 0), "minecraft:podzol")
    assert _neighbor((0, 0, 0), "minecraft:podzol") == BROWN, "菌丝变灰化土：还在 mushroom_grow_block 里"
    LEVEL.put((0, 0, 0), "minecraft:dirt")
    assert _neighbor((0, 0, 0), "minecraft:dirt") == farmengine.AIR, "亮处的泥土站不住"
    _world("minecraft:stone", light=3).put(POS, BROWN, **{"arris:growth": 7})
    assert _neighbor((1, 1, 0), "minecraft:stone") == BROWN, "暗处的石头上，旁边变了也还在"
    LEVEL.light[(0,) + POS] = 14
    assert _neighbor((1, 1, 0), "minecraft:torch") == farmengine.AIR, "旁边变了以后这一格亮了"
    assert LEVEL.setCalls[-1][3] == 1, "带掉落拆掉（旧方块处理 1）"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
