# -*- coding: utf-8 -*-
# runner: both
"""种植的几张名单并上 JE 农夫乐事自己的方块标签（名单原样留着，不在名单里的再看标签；Shared/Rules/ItemTags.blockListed）。

锁的事：名单里的照旧；不在名单里、带了标签的方块也算——
  farmersdelight:compost_activators        有机肥周围的催化剂（Server/OrganicCompost）
  farmersdelight:unaffected_by_rich_soil   沃土不催熟的植物（Server/BoneMeal.BoostPlant）
  farmersdelight:mushroom_colony_growable_on   蘑菇菌落在上面才长（Server/MushroomColony）
对着假引擎跑（tests/farmengine.py），标签由假口答；概率的数和 test_farm_server_glue 里的同一套。
"""
from __future__ import print_function

import fdtest
import farmengine
from farmkit import ScriptRng

LEVEL = farmengine.Level()
farmengine.install(LEVEL)

Registry = fdtest.load("Server.EventRegistry")
OrganicCompost = fdtest.load("Server.OrganicCompost")
BoneMeal = fdtest.load("Server.BoneMeal")
RichSoil = fdtest.load("Server.RichSoil")
MushroomColony = fdtest.load("Server.MushroomColony")
Tags = fdtest.load("Shared.Data.Tags")
ItemTags = fdtest.load("Shared.Rules.ItemTags")

TICK = "BlockRandomTickServerEvent"


class BlockTagPort(object):
    """只答方块标签的反查：members = {标签: [方块名]}。"""

    def __init__(self, members):
        self.members = members

    def ready(self):
        return True

    def blocksOf(self, tag):
        return self.members.get(tag)

    def blockTagsOf(self, blockName):
        return None


def _tagged(tag, *names):
    ItemTags.setPort("server", BlockTagPort({tag: list(names)}))


def _reset():
    for side in ItemTags.SIDES:
        ItemTags.setPort(side, None)


def _fresh():
    LEVEL.__init__()
    _reset()
    return LEVEL


def _tick(name, pos):
    args = {"fullName": name, "blockName": name, "posX": pos[0], "posY": pos[1], "posZ": pos[2], "dimensionId": 0,
            "brightness": 15, "auxValue": 0}
    Registry.dispatch(TICK, args, name)


def _random(value, *modules, **kwargs):
    rnd = ScriptRng(randoms=[value], ints=kwargs.get("ints", ()))
    for module in modules:
        module.random = rnd


def testATaggedBlockActivatesTheCompost():
    """JE：3×3×3 里每有一个催化剂，堆沤的概率 +2%。盖住的有机肥只有自己一个催化剂时 JE 0.07 → Bedrock 0.07 × 1.28 / 2 ≈ 0.045，
    再多一个 0.09 → ≈ 0.057（× 3 / 2.35 是随机刻的换算，/ 2 是 Bedrock 一个方块合 JE 的两档）。"""
    for tagged, advances in ((False, False), (True, True)):
        level = _fresh().put((0, 1, 0), "arris:organic_compost_stage3")
        level.fill("minecraft:stone", (-1, 4, -1), (1, 4, 1))
        level.put((1, 1, 0), "mymod:compost_starter")
        if tagged:
            _tagged(Tags.COMPOST_ACTIVATORS, "mymod:compost_starter")
        _random(0.05, OrganicCompost)
        _tick("arris:organic_compost_stage3", (0, 1, 0))
        assert (level.nameAt((0, 1, 0)) == "arris:rich_soil") == advances, tagged
    _reset()


def testRichSoilLeavesATaggedPlantAlone():
    """JE：沃土 / 沃土耕地不催熟 unaffected_by_rich_soil 里的植物。湿的沃土耕地上的卷心菜平时会被催熟，登记进这个标签就不会。"""
    for tagged in (False, True):
        level = _fresh().put((0, 0, 0), "arris:rich_soil_farmland_moist").put((0, 1, 0), "arris:cabbages_stage0")
        level.water = set([(0, 1, 0, 0)])
        if tagged:
            _tagged(Tags.UNAFFECTED_BY_RICH_SOIL, "arris:cabbages_stage0")
        _random(0.0, RichSoil, BoneMeal, ints=[2])
        _tick("arris:rich_soil_farmland_moist", (0, 0, 0))
        assert (level.nameAt((0, 1, 0)) == "arris:cabbages_stage0") == tagged, tagged
    _reset()


def testAColonyGrowsOnATaggedGround():
    """JE：菌落只在 mushroom_colony_growable_on 上长（这边的名单只有沃土）。菌丝登记进这个标签，菌丝上的菌落也长（25% × 3 / 2.35 ≈ 0.32）。"""
    for tagged in (False, True):
        level = _fresh().put((0, 0, 0), "minecraft:mycelium").put((0, 1, 0), "arris:brown_mushroom_colony", **{"arris:growth": 2})
        if tagged:
            _tagged(Tags.MUSHROOM_COLONY_GROWABLE_ON, "minecraft:mycelium")
        _random(0.3, MushroomColony)
        _tick("arris:brown_mushroom_colony", (0, 1, 0))
        assert level.statesAt((0, 1, 0))["arris:growth"] == (4 if tagged else 2), tagged
    _reset()


def testAColonyStandsInTheLightOnATaggedGround():
    """JE canSurvive：脚下在原版标签 mushroom_grow_block 里，什么光都站得住。别的模组的土登记进同名的标签，亮处的菌落不掉；没登记的（不是实心整块）掉。"""
    for tagged in (False, True):
        level = _fresh().put((0, 0, 0), "mymod:compost").put((0, 1, 0), "arris:brown_mushroom_colony", **{"arris:growth": 2})
        level.light[(0, 0, 1, 0)] = 15
        if tagged:
            _tagged(Tags.MUSHROOM_GROW_BLOCK, "mymod:compost")
        Registry.dispatch("BlockNeighborChangedServerEvent", {"blockName": "arris:brown_mushroom_colony", "posX": 0, "posY": 1, "posZ": 0, "dimensionId": 0,
                                                              "neighborPosX": 1, "neighborPosY": 1, "neighborPosZ": 0, "toBlockName": "minecraft:torch"},
                          "arris:brown_mushroom_colony")
        assert (level.nameAt((0, 1, 0)) == "arris:brown_mushroom_colony") == tagged, tagged
    _reset()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
