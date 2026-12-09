# -*- coding: utf-8 -*-
# runner: both
"""种下和存活要有光（Shared/Rules/CropTick.tooDark，Server/CropTicks、Crops、RichSoil、BoneMeal），对照 JE 的 canSurvive：
CropBlock（卷心菜、洋葱、沃土耕地上的原版作物、地上那株番茄）、BuddingBushBlock（番茄苗）、TomatoBlock / HangingTomatoBlock（绳上的番茄藤）、
RicePaniclesBlock（稻穗）要"原始亮度 ≥ 8 或者看得到天"（看得到天时原始亮度就是 15）；RiceBlock（稻苗）不看光，开了花的火把花
（JE 的 TORCHFLOWER，FlowerBlock）也不看。种下时判（BlockItem.place）；稻苗长穗、骨粉催出稻穗要稻穗那一格活得住（RiceBlock.tick / performBonemeal）。
JE 在邻居更新时判活不活得住，这边在随机刻判（对照表 A-005、A-044、A-050、A-062、A-064）。
亮度是估回来的原始亮度（Shared/Rules/RawLight：夜里会估高、不会估低），所以只在确定不够时才判不行。
"""
from __future__ import print_function

import io
import json
import os

import fdtest
import farmengine
from farmkit import FakeWorld, ScriptRng

LEVEL = farmengine.Level()
farmengine.install(LEVEL)

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")
CropTicks = fdtest.load("Server.CropTicks")
RichSoil = fdtest.load("Server.RichSoil")
BoneMeal = fdtest.load("Server.BoneMeal")
CropTick = fdtest.load("Shared.Rules.CropTick")
CropGrowth = fdtest.load("Shared.Rules.CropGrowth")
BoneMealRules = fdtest.load("Shared.Rules.BoneMealRules")
FarmEdits = fdtest.load("Shared.Rules.FarmEdits")

AIR, FARMLAND = "minecraft:air", "minecraft:farmland"
CABBAGE, PANICLE, RICE = "arris:cabbages_stage", "arris:rice_upper_crop_stage", "arris:rice_stage"
NOON, MIDNIGHT = 6000, 18000
POS = (0, 1, 0)


def _fresh():
    LEVEL.__init__()
    return LEVEL


# ---------------- 规则 ----------------

def testWhichCropsNeedLightToLive():
    needs = ("arris:cabbages_stage", "arris:onions_stage", "arris:budding_tomatoes_stage", "arris:tomatoes_vine_stage",
             "arris:rich_soil_wheat", "arris:rich_soil_beetroot", "arris:rich_soil_carrots", "arris:rich_soil_potatoes", PANICLE)
    for prefix in needs:
        for stage in range(CropGrowth.lastStage(prefix) + 1):
            assert CropTick.tooDark(prefix, stage, 7) and not CropTick.tooDark(prefix, stage, 8), (prefix, stage)
    for stage in range(CropGrowth.lastStage(RICE) + 1):
        assert not CropTick.tooDark(RICE, stage, 0), stage                        # RiceBlock.canSurvive 不看光
    torch = "arris:rich_soil_torchflower"
    assert CropTick.tooDark(torch, 0, 7) and CropTick.tooDark(torch, 1, 7)       # 火把花苗是 CropBlock
    assert not CropTick.tooDark(torch, 2, 0)                                     # 开了花是 FlowerBlock
    stems = ("arris:rich_soil_pumpkin_stem", "arris:rich_soil_melon_stem")        # StemBlock 是 BushBlock：不看光（test_stems_rules）
    for prefix in stems:
        assert not CropTick.tooDark(prefix, 0, 0) and not CropTick.tooDark(prefix, 7, 0), prefix
    assert sorted(set(CropGrowth.FAMILIES) - set(needs) - set((RICE, torch) + stems)) == []


def testTheJeBlocksThatLookAtTheLight():
    # 有 .refs 时对着 FD 1.3.4 的源码再核一遍：哪些类的 canSurvive 看光
    root = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "java", "vectorwing", "farmersdelight", "common", "block")
    if not os.path.isdir(root):
        return
    light = "getRawBrightness(pos, 0) >= 8 || level.canSeeSky(pos)"

    def source(name):
        with io.open(os.path.join(root, name + ".java"), encoding="utf-8") as handle:
            return handle.read()
    for name in ("BuddingBushBlock", "TomatoBlock", "RicePaniclesBlock"):
        assert light in source(name), name
    assert "getRawBrightness(pos, 0) >= 8" not in source("RiceBlock") and "canSeeSky" not in source("RiceBlock")
    override = "public boolean canSurvive("
    for name in ("CabbageBlock", "OnionBlock"):
        text = source(name)
        assert "extends CropBlock" in text and override not in text, name        # 走原版 CropBlock.canSurvive（看光）
    assert "extends TomatoBlock" in source("HangingTomatoBlock") and override not in source("HangingTomatoBlock")


def testARandomTickInTheDarkDropsTheCrop():
    world = FakeWorld().put(POS, CABBAGE + "3")
    assert CropTick.randomTick(world, CABBAGE + "3", POS, 7, ScriptRng(randoms=[0.0])) == [FarmEdits.destroy(POS)]
    assert CropTick.randomTick(world, CABBAGE + "3", POS, 8, ScriptRng(randoms=[0.0])) == []     # 活得住，但不到 9 不长
    assert CropTick.randomTick(world, "arris:tomatoes_vine_stage1", POS, 0, ScriptRng()) == [FarmEdits.destroy(POS)]
    assert CropTick.randomTick(world, PANICLE + "2", POS, 3, ScriptRng()) == [FarmEdits.destroy(POS)]
    rice = FakeWorld().put(POS, RICE + "1")
    assert FarmEdits.destroy(POS) not in CropTick.randomTick(rice, RICE + "1", POS, 0, ScriptRng(randoms=[0.0]))


def testRiceGrowsAPanicleOnlyWhereThePanicleCanLive():
    # RiceBlock.tick 的光看上面一格（≥ 6 才掷），长穗还要稻穗在那一格活得住（≥ 8）；交进来的 light 就是上面那一格的
    world = FakeWorld().put(POS, RICE + "3")
    assert CropTick.randomTick(world, RICE + "3", POS, 7, ScriptRng(randoms=[0.0])) == []
    assert CropTick.randomTick(world, RICE + "3", POS, 8, ScriptRng(randoms=[0.0])) == [
        FarmEdits.block(POS, "arris:rice_supporting"), FarmEdits.block((0, 2, 0), PANICLE + "0")]


def testBoneMealOnRiceNeedsLightForThePanicle():
    # RiceBlock.performBonemeal：长过头时稻穗放得下（canSurvive）才放；放不下骨粉照扣、什么都不长
    world = FakeWorld().put(POS, RICE + "3")
    world.light[(0, 2, 0)] = 7
    assert BoneMealRules.boneMeal(world, RICE + "3", POS, ScriptRng(ints=[4])) == (True, [])
    world.light[(0, 2, 0)] = 8
    valid, edits = BoneMealRules.boneMeal(world, RICE + "3", POS, ScriptRng(ints=[4]))
    assert valid and edits == [FarmEdits.block(POS, "arris:rice_supporting"), FarmEdits.block((0, 2, 0), PANICLE + "3")]


# ---------------- 服务端：随机刻 ----------------

def _tick(level, name, pos, light, dim=0):
    args = {"fullName": name, "blockName": name, "posX": pos[0], "posY": pos[1], "posZ": pos[2], "dimensionId": dim,
            "brightness": light, "auxValue": 0}
    Registry.dispatch("BlockRandomTickServerEvent", args, name)


def testADarkCropIsDroppedOnARandomTickInDaylight():
    level = _fresh().put((0, 0, 0), FARMLAND, moisturized_amount=7).put(POS, CABBAGE + "4")
    level.time = NOON
    _tick(level, CABBAGE + "4", POS, 7)
    assert (POS, AIR, 0, 1, True) in level.setCalls and level.nameAt(POS) == AIR        # 带掉落（旧方块处理 1）、通知邻居


def testAtNightTheEstimateIsTooHighToDropAnything():
    # 夜里完全黑的格子估成 11：活得住（JE 不行，要等白天的随机刻才掉）
    level = _fresh().put((0, 0, 0), FARMLAND, moisturized_amount=7).put(POS, CABBAGE + "4")
    level.time = MIDNIGHT
    CropTicks.random = ScriptRng(randoms=[0.99])
    _tick(level, CABBAGE + "4", POS, 0)
    assert level.nameAt(POS) == CABBAGE + "4" and not level.setCalls


def testRiceInTheDarkIsNotDropped():
    level = _fresh().put(POS, RICE + "1")
    level.light[(0, 0, 2, 0)] = 0
    CropTicks.random = ScriptRng(randoms=[0.0])
    _tick(level, RICE + "1", POS, 0)
    assert level.nameAt(POS) == RICE + "1"


# ---------------- 服务端：种下 ----------------

def _useSeeds(level, item, ground, face=1, player="p1"):
    level.put((0, 0, 0), ground)
    args = {"itemDict": {"newItemName": item, "newAuxValue": 0, "count": 3}, "blockName": ground, "x": 0, "y": 0, "z": 0, "face": face,
            "dimensionId": 0, "entityId": player, "ret": False}
    Registry.dispatch("ServerItemUseOnEvent", args, ground)
    return args["ret"]


def testSeedsAreNotPlantedWhereTheCropCannotLive():
    for item in ("arris:cabbage_seeds", "arris:tomato_seeds", "arris:onion"):
        for ground in (FARMLAND, "arris:rich_soil_farmland", "arris:rich_soil_farmland_moist"):
            level = _fresh()
            level.light[(0, 0, 1, 0)] = 7
            assert _useSeeds(level, item, ground) is True, (item, ground)        # 取消这次使用：引擎不种、种子不扣
            level.light[(0, 0, 1, 0)] = 8
            assert _useSeeds(level, item, ground) is False, (item, ground)


def testOnlyThePlantingClickIsCancelled():
    level = _fresh()
    level.light[(0, 0, 1, 0)] = 0
    assert _useSeeds(level, "arris:cabbage_seeds", FARMLAND, face=2) is False          # 点侧面：引擎本来就不种
    assert _useSeeds(level, "arris:cabbage_seeds", "minecraft:dirt") is False          # 泥土上种不了
    level.put((0, 1, 0), "minecraft:stone")
    assert _useSeeds(level, "arris:cabbage_seeds", FARMLAND) is False                  # 上面不是空气
    level = _fresh()
    level.light[(0, 0, 1, 0)] = 0
    level.time = MIDNIGHT                                                              # 夜里估成 11：放行
    assert _useSeeds(level, "arris:cabbage_seeds", FARMLAND) is False


def testTheSeedTableMatchesTheItemFiles():
    for item, crop in Crops.SEED_CROPS.items():
        path = os.path.join(fdtest.BP, "netease_items_beh", item.replace("arris:", "arris_") + ".json")
        with io.open(path, encoding="utf-8") as handle:
            seed = json.load(handle)["minecraft:item"]["components"]["minecraft:seed"]
        assert seed["crop_result"] == crop, item
        assert sorted(seed["plant_at"]) == sorted(Crops.SEED_GROUND), item


def testVanillaSeedsOnRichFarmlandNeedLightToo():
    for light, planted in ((7, False), (8, True)):
        level = _fresh().put((0, 0, 0), "arris:rich_soil_farmland")
        level.light[(0, 0, 1, 0)] = light
        args = {"itemDict": {"newItemName": "minecraft:wheat_seeds", "newAuxValue": 0, "count": 3}, "blockName": "arris:rich_soil_farmland",
                "x": 0, "y": 0, "z": 0, "face": 1, "dimensionId": 0, "entityId": "p1"}
        Registry.dispatch("ItemUseOnAfterServerEvent", args, "arris:rich_soil_farmland")
        assert (level.nameAt((0, 1, 0)) == "arris:rich_soil_wheat0") == planted, light
        assert args["itemDict"]["count"] == (2 if planted else 3), light


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
