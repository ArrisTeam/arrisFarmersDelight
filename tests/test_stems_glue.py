# -*- coding: utf-8 -*-
# runner: both
"""沃土耕地上的南瓜茎、西瓜茎的服务端接线（Server/RichSoil 种、CropTicks 随机刻、BoneMeal、RichSoilStems 连着瓜的茎）对着假引擎（farmengine）跑。
规则本身在 test_stems_rules 里。"""
from __future__ import print_function

import fdtest
import farmengine
from farmkit import ScriptRng

LEVEL = farmengine.Level()
farmengine.install(LEVEL)

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")
CropTicks = fdtest.load("Server.CropTicks")
BoneMeal = fdtest.load("Server.BoneMeal")
RichSoil = fdtest.load("Server.RichSoil")
Farming = fdtest.load("Shared.Data.Farming")

PUMPKIN, MELON = "arris:rich_soil_pumpkin_stem", "arris:rich_soil_melon_stem"
ATTACHED_EAST = "arris:rich_soil_attached_pumpkin_stem_east"
MOIST = "arris:rich_soil_farmland_moist"


def _fresh():
    LEVEL.__init__()
    return LEVEL


def _field(level, y=0):
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            level.put((dx, y, dz), MOIST)
    return level


def _plant(level, seed, ground=MOIST, player="p1"):
    level.hands[player] = {"newItemName": seed, "newAuxValue": 0, "count": 3}
    args = {"itemDict": level.hands[player], "blockName": ground, "x": 0, "y": 0, "z": 0, "face": 1, "dimensionId": 0, "entityId": player}
    Registry.dispatch("ItemUseOnAfterServerEvent", args, ground)


def _neighbor(name, pos, neighbor, toName):
    args = {"blockName": name, "posX": pos[0], "posY": pos[1], "posZ": pos[2], "neighborPosX": neighbor[0], "neighborPosY": neighbor[1],
            "neighborPosZ": neighbor[2], "fromBlockName": "minecraft:pumpkin", "toBlockName": toName, "fromBlockAuxValue": 0,
            "toBlockAuxValue": 0, "dimensionId": 0}
    Registry.dispatch("BlockNeighborChangedServerEvent", args, name)


def _tick(name, pos=(0, 1, 0), light=15):
    args = {"fullName": name, "blockName": name, "posX": pos[0], "posY": pos[1], "posZ": pos[2], "dimensionId": 0, "brightness": light,
            "auxValue": 0}
    Registry.dispatch("BlockRandomTickServerEvent", args, name)


def testPumpkinAndMelonSeedsPlantStemsOnRichFarmlandEvenInTheDark():
    # JE：沃土耕地认 CROP 类（StemBlock.getPlantType），茎是 BushBlock，种下不看光
    for seed, stem in (("minecraft:pumpkin_seeds", PUMPKIN + "0"), ("minecraft:melon_seeds", MELON + "0")):
        for ground in (MOIST, "arris:rich_soil_farmland"):
            level = _fresh().put((0, 0, 0), ground)
            level.light[(0, 0, 1, 0)] = 0
            _plant(level, seed, ground)
            assert level.nameAt((0, 1, 0)) == stem and level.hands["p1"]["count"] == 2, (seed, ground)


def testStemsAreCropsInTheContractTable():
    # cropsDict 只加：茎一级接一级，满龄的是空字符串（结瓜不是"下一级"）；连着瓜的茎不在里面
    for prefix in (PUMPKIN, MELON):
        for stage in range(7):
            assert Farming.cropsDict[prefix + str(stage)] == prefix + str(stage + 1)
        assert Farming.cropsDict[prefix + "7"] == ""
    assert not [name for name in Farming.cropsDict if "attached" in name]


def testARandomTickOnAFullGrownStemBearsAFruit():
    level = _field(_fresh()).put((0, 1, 0), PUMPKIN + "7").put((0, 0, -1), "minecraft:dirt")
    CropTicks.random = ScriptRng(randoms=[0.0], ints=[0])
    _tick(PUMPKIN + "7")
    assert level.nameAt((0, 1, -1)) == "minecraft:pumpkin" and level.nameAt((0, 1, 0)) == "arris:rich_soil_attached_pumpkin_stem_north"


def testBoneMealOnAStemUsesTheItem():
    level = _field(_fresh()).put((0, 1, 0), MELON + "2")
    level.hands["p1"] = {"newItemName": "minecraft:bone_meal", "newAuxValue": 0, "count": 5}
    BoneMeal.random = ScriptRng(ints=[3])
    args = {"itemDict": level.hands["p1"], "blockName": MELON + "2", "x": 0, "y": 1, "z": 0, "face": 1, "dimensionId": 0,
            "entityId": "p1", "ret": False}
    Registry.dispatch("ServerItemUseOnEvent", args, MELON + "2")
    assert level.nameAt((0, 1, 0)) == MELON + "5" and level.hands["p1"]["count"] == 4
    level.put((0, 1, 0), MELON + "7")
    args["blockName"] = MELON + "7"
    Registry.dispatch("ServerItemUseOnEvent", args, MELON + "7")
    assert level.nameAt((0, 1, 0)) == MELON + "7" and level.hands["p1"]["count"] == 4, "满龄的不是合法目标"


def testTheAttachedStemFallsBackWhenTheFruitGoes():
    level = _field(_fresh()).put((0, 1, 0), ATTACHED_EAST).put((1, 1, 0), "minecraft:pumpkin")
    level.put((1, 1, 0), "minecraft:air")
    _neighbor(ATTACHED_EAST, (0, 1, 0), (1, 1, 0), "minecraft:air")
    assert level.nameAt((0, 1, 0)) == PUMPKIN + "7"
    level.put((0, 1, 0), ATTACHED_EAST)
    _neighbor(ATTACHED_EAST, (0, 1, 0), (0, 1, 1), "minecraft:air")
    assert level.nameAt((0, 1, 0)) == ATTACHED_EAST, "别的方向的邻居不管"


def testTheAttachedStemPopsWhenTheGroundGoes():
    # 连着瓜的茎是 PLAINS 类：泥土类、耕地、沃土、沃土耕地都站得住，变成别的就带掉落打掉
    level = _field(_fresh()).put((0, 1, 0), ATTACHED_EAST)
    _neighbor(ATTACHED_EAST, (0, 1, 0), (0, 0, 0), "minecraft:dirt")
    assert level.nameAt((0, 1, 0)) == ATTACHED_EAST
    _neighbor(ATTACHED_EAST, (0, 1, 0), (0, 0, 0), "minecraft:stone")
    assert level.nameAt((0, 1, 0)) == "minecraft:air" and level.setCalls[-1][3] == 1, "旧方块处理 1：照战利品表掉东西"


def testPlantingAStemIsAPlacedCrop():
    Deeds = fdtest.load("Server.Helpers.Deeds")
    seen = []
    record = lambda playerId, detail: seen.append(detail)
    Deeds.subscribe(Deeds.PLACED_BLOCK, record)
    try:
        _plant(_fresh().put((0, 0, 0), MOIST), "minecraft:pumpkin_seeds")
    finally:
        Deeds.unsubscribe(Deeds.PLACED_BLOCK, record)
    assert seen == [PUMPKIN + "0"]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
