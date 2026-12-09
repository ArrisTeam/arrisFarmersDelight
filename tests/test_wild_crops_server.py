# -*- coding: utf-8 -*-
# runner: both
"""野生作物的放置和存活（Server/WildCrops.py，地面表 Shared/Data/Farming.WildCropDict；对照表 A-082、A-095）对着假引擎跑一遍。

- 六种野生作物（JE WildCropBlock，canSustainPlant）：沃土耕地（干、湿）上也放得下、站得住；石头上不行，脚下变成石头就掉。
- 野生稻（JE WildRiceBlock）：脚下只认 #dirt / #sand（耕地不行），这一格要是满的水源（liquid_depth 0，流水不行），上面一格要是空气。
"""
from __future__ import print_function

import fdtest
import farmengine

LEVEL = farmengine.Level()
farmengine.install(LEVEL)

Registry = fdtest.load("Server.EventRegistry")
WildCrops = fdtest.load("Server.WildCrops")

UP = 1                  # 点地面的顶面：放在上面一格


def _use(item, ground, groundPos=(0, 0, 0), face=UP):
    """拿 item 对 groundPos 那格的顶面用；返回这一下有没有被取消（ret）。"""
    args = {"itemDict": {"newItemName": item, "newAuxValue": 0, "count": 1}, "x": groundPos[0], "y": groundPos[1], "z": groundPos[2],
            "face": face, "dimensionId": 0, "blockName": ground, "entityId": "p1"}
    Registry.dispatch("ServerItemUseOnEvent", args, ground)
    return bool(args.get("ret"))


def _below(crop, pos, toName):
    args = {"blockName": crop, "posX": pos[0], "posY": pos[1], "posZ": pos[2], "dimensionId": 0,
            "neighborPosX": pos[0], "neighborPosY": pos[1] - 1, "neighborPosZ": pos[2], "toBlockName": toName}
    Registry.dispatch("BlockNeighborChangedServerEvent", args, crop)


def testWildCropsGoOnRichSoilFarmlandButNotOnStone():
    for ground in ("arris:rich_soil_farmland", "arris:rich_soil_farmland_moist", "minecraft:farmland", "minecraft:suspicious_sand"):
        LEVEL.__init__()
        LEVEL.put((0, 0, 0), ground)
        assert not _use("arris:wild_carrots", ground), ground
    LEVEL.__init__()
    LEVEL.put((0, 0, 0), "minecraft:stone")
    assert _use("arris:wild_carrots", "minecraft:stone")


def testAWildCropOnRichSoilFarmlandStaysWhenItTurnsMoistAndFallsOnStone():
    LEVEL.__init__()
    LEVEL.put((0, 0, 0), "arris:rich_soil_farmland_moist").put((0, 1, 0), "arris:wild_onions")
    _below("arris:wild_onions", (0, 1, 0), "arris:rich_soil_farmland_moist")
    _below("arris:wild_onions", (0, 1, 0), "arris:rich_soil_farmland")
    assert LEVEL.nameAt((0, 1, 0)) == "arris:wild_onions"
    _below("arris:wild_onions", (0, 1, 0), "minecraft:stone")
    assert LEVEL.nameAt((0, 1, 0)) == farmengine.AIR


def _rice(ground, water="minecraft:water", depth=0, above=farmengine.AIR):
    LEVEL.__init__()
    LEVEL.put((0, 0, 0), ground).put((0, 2, 0), above)
    if water:
        LEVEL.put((0, 1, 0), water, liquid_depth=depth)
    return _use("arris:wild_rice", ground)


def testWildRiceNeedsAFullWaterSourceOnDirtOrSandWithAirAbove():
    assert not _rice("minecraft:dirt") and not _rice("minecraft:sand") and not _rice("arris:rich_soil")
    assert not _rice("minecraft:mud", water="minecraft:flowing_water", depth=0)        # 正在更新的水源也是水源
    assert _rice("minecraft:dirt", depth=3), "流水"
    assert _rice("minecraft:dirt", water="minecraft:flowing_water", depth=8), "往下落的水"
    assert _rice("minecraft:dirt", water=None), "空气里"
    assert _rice("minecraft:farmland") and _rice("arris:rich_soil_farmland_moist"), "耕地不行（JE 只认 dirt / sand 标签）"
    assert _rice("minecraft:dirt", above="minecraft:stone"), "上面不是空气"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
