# -*- coding: utf-8 -*-
# runner: both
"""沃土 / 沃土耕地的服务端接线（Server/RichSoil）对着假引擎（farmengine）跑：锄沃土、上面压了实心方块、下面倒挂的洞穴藤蔓。规则本身在 test_rich_soil_rules 里。"""
from __future__ import print_function

import fdtest
import farmengine
from farmkit import ScriptRng

LEVEL = farmengine.Level()
farmengine.install(LEVEL)

Registry = fdtest.load("Server.EventRegistry")
BoneMeal = fdtest.load("Server.BoneMeal")
RichSoil = fdtest.load("Server.RichSoil")

RICH_SOIL, FARMLAND, MOIST = "arris:rich_soil", "arris:rich_soil_farmland", "arris:rich_soil_farmland_moist"
HOE = "minecraft:iron_hoe"
UNBREAKING = 17                                         # 附魔编号：耐久


def _fresh():
    LEVEL.__init__()
    return LEVEL


def _hold(level, player, itemName, durability=None, enchants=None):
    item = {"newItemName": itemName, "newAuxValue": 0, "count": 1}
    if durability is not None:
        item["durability"] = durability
    if enchants:
        item["enchantData"] = list(enchants)
    level.hands[player] = item
    return item


# ---------------- 锄沃土（A-131）----------------

def _hoe(level, pos=(0, 0, 0), face=1, player="p1"):
    args = {"itemDict": dict(level.hands[player]), "blockName": RICH_SOIL, "x": pos[0], "y": pos[1], "z": pos[2], "face": face,
            "dimensionId": 0, "entityId": player}
    Registry.dispatch("ItemUseOnAfterServerEvent", args, RICH_SOIL)


def testHoeingRichSoilNeedsAirAbove():
    # JE RichSoilBlock.getToolModifiedState：HOE_TILL 而且上面 isAir 才变沃土耕地；不然 HoeItem 返回 PASS，锄头不掉耐久、不响
    level = _fresh().put((0, 0, 0), RICH_SOIL).put((0, 1, 0), "arris:brown_mushroom_colony")
    level.maxDurability[HOE] = 250
    _hold(level, "p1", HOE, durability=100)
    _hoe(level)
    assert level.nameAt((0, 0, 0)) == RICH_SOIL and level.sounds == [] and level.hands["p1"]["durability"] == 100
    level.put((0, 1, 0), "minecraft:air")
    _hoe(level, face=0)                                  # 点哪一面都行（Forge 的 HoeItem 走 getToolModifiedState，不看面）
    assert level.nameAt((0, 0, 0)) == FARMLAND and level.sounds == [(0, (0.5, 0.5, 0.5), "use.gravel")]
    assert level.hands["p1"]["durability"] == 99


def testOnlyAHoeTillsRichSoil():
    level = _fresh().put((0, 0, 0), RICH_SOIL)
    _hold(level, "p1", "minecraft:iron_shovel", durability=100)
    _hoe(level)
    assert level.nameAt((0, 0, 0)) == RICH_SOIL and level.hands["p1"]["durability"] == 100


def testHoeWearFollowsItemStackHurt():
    # ItemStack.hurt：耐久魔咒每级让这一点有 nextInt(level + 1) > 0 的概率免掉；创造模式、不会坏的不扣；降到 0 以下才坏（Shared/Rules/KnifeWear）
    level = _fresh().put((0, 0, 0), RICH_SOIL)
    level.maxDurability[HOE] = 250
    _hold(level, "p1", HOE, durability=50, enchants=[(UNBREAKING, 3)])
    RichSoil.random = ScriptRng(ints=[1])               # 1 > 0：免掉
    _hoe(level)
    assert level.nameAt((0, 0, 0)) == FARMLAND and level.hands["p1"]["durability"] == 50
    level.put((0, 0, 0), RICH_SOIL)
    RichSoil.random = ScriptRng(ints=[0])               # 0：照扣
    _hoe(level)
    assert level.hands["p1"]["durability"] == 49
    level.put((0, 0, 0), RICH_SOIL)
    level.creative.add("p1")
    _hoe(level)
    assert level.nameAt((0, 0, 0)) == FARMLAND and level.hands["p1"]["durability"] == 49
    level.creative.discard("p1")
    level.put((0, 0, 0), RICH_SOIL)
    _hold(level, "p1", HOE, durability=0)
    _hoe(level)                                          # 还剩 0：这一下扣到 -1，碎了
    assert level.nameAt((0, 0, 0)) == FARMLAND and "p1" not in level.hands
    assert (0, (0.5, 0.5, 0.5), "random.break") in level.sounds
    level.put((0, 0, 0), RICH_SOIL)
    _hold(level, "p1", "arris:unbreakable_hoe", durability=0)
    _hoe(level)                                          # 引擎说最大耐久是 0：不会坏，不扣
    assert level.nameAt((0, 0, 0)) == FARMLAND and level.hands["p1"]["durability"] == 0


# ---------------- 上面压了实心方块（A-143）----------------

def _neighbor(level, pos, neighbor, toName, name=MOIST):
    args = {"blockName": name, "posX": pos[0], "posY": pos[1], "posZ": pos[2], "neighborPosX": neighbor[0], "neighborPosY": neighbor[1],
            "neighborPosZ": neighbor[2], "fromBlockName": "minecraft:air", "toBlockName": toName, "fromBlockAuxValue": 0,
            "toBlockAuxValue": 0, "dimensionId": 0}
    Registry.dispatch("BlockNeighborChangedServerEvent", args, name)


def _box(level, pos, low, high):
    level.collisions[(0,) + tuple(pos)] = {"min": [pos[i] + low[i] for i in range(3)], "max": [pos[i] + high[i] for i in range(3)]}


def testASolidBlockPutOnRichFarmlandTurnsItBackNextTick():
    # JE FarmBlock.updateShape（上面那一格变了、活不住）排一个 1 刻的 tick，tick 里再判一次 canSurvive、变回沃土
    for name in (FARMLAND, MOIST):
        level = _fresh().put((0, 0, 0), name).put((0, 1, 0), "minecraft:stone")
        _box(level, (0, 1, 0), (0, 0, 0), (1, 1, 1))
        _neighbor(level, (0, 0, 0), (0, 1, 0), "minecraft:stone", name)
        assert level.nameAt((0, 0, 0)) == name and len(level.timers) == 1          # 当场不变，等下一刻
        level.runTimers()
        assert level.nameAt((0, 0, 0)) == RICH_SOIL, name


def testCarpetsFenceGatesFruitsAndSideNeighboursLeaveItAlone():
    level = _fresh().put((0, 0, 0), MOIST).put((0, 1, 0), "minecraft:white_carpet")
    _box(level, (0, 1, 0), (0, 0, 0), (1, 0.0625, 1))
    _neighbor(level, (0, 0, 0), (0, 1, 0), "minecraft:white_carpet")
    level.put((0, 1, 0), "minecraft:pumpkin")
    _box(level, (0, 1, 0), (0, 0, 0), (1, 1, 1))
    _neighbor(level, (0, 0, 0), (0, 1, 0), "minecraft:pumpkin")
    level.runTimers()
    assert level.nameAt((0, 0, 0)) == MOIST
    level.put((1, 0, 0), "minecraft:stone")                                         # 旁边的：不管
    _neighbor(level, (0, 0, 0), (1, 0, 0), "minecraft:stone")
    level.runTimers()
    assert level.nameAt((0, 0, 0)) == MOIST and level.timers == []


def testTheCheckLooksAtTheWorldWhenTheTickComes():
    # 放下又马上拿走（或者活塞推过去还在动）：下一刻上面已经不实心了，不变
    level = _fresh().put((0, 0, 0), MOIST).put((0, 1, 0), "minecraft:stone")
    _box(level, (0, 1, 0), (0, 0, 0), (1, 1, 1))
    _neighbor(level, (0, 0, 0), (0, 1, 0), "minecraft:stone")
    level.put((0, 1, 0), "minecraft:air")
    level.collisions.clear()
    level.runTimers()
    assert level.nameAt((0, 0, 0)) == MOIST


# ---------------- 下面倒挂的洞穴藤蔓（A-129 / C-295）----------------

VINES, BODY, HEAD = "minecraft:cave_vines", "minecraft:cave_vines_body_with_berries", "minecraft:cave_vines_head_with_berries"
AGE = "growing_plant_age"


def _tick(name, pos=(0, 0, 0)):
    args = {"fullName": name, "blockName": name, "posX": pos[0], "posY": pos[1], "posZ": pos[2], "dimensionId": 0, "brightness": 15,
            "auxValue": 0}
    Registry.dispatch("BlockRandomTickServerEvent", args, name)


def _roll(value, *ints):
    rnd = ScriptRng(randoms=[value], ints=list(ints))
    RichSoil.random = rnd
    BoneMeal.random = rnd


def testRichSoilGivesTheCaveVineBelowBerries():
    # JE RichSoilBlock.tryBoostingPlantsAboveAndBelow：掷一次 0.2；上面的催不了（空气）就看下面：planted_from_below 的催一次（只冒粒子）
    level = _fresh().put((0, 0, 0), RICH_SOIL).put((0, -1, 0), VINES, **{AGE: 5})
    _roll(0.0)
    _tick(RICH_SOIL)
    assert level.nameAt((0, -1, 0)) == HEAD and level.statesAt((0, -1, 0))[AGE] == 5
    assert level.particles == [(0.5, -0.5, 0.5)] and level.sounds == []
    level = _fresh().put((0, 0, 0), RICH_SOIL).put((0, -1, 0), VINES, **{AGE: 3}).put((0, -2, 0), VINES, **{AGE: 4})
    _tick(RICH_SOIL)
    assert level.nameAt((0, -1, 0)) == BODY and level.statesAt((0, -1, 0))[AGE] == 3 and level.nameAt((0, -2, 0)) == VINES


def testTheVineBelowWaitsWhenThePlantAboveGrewOrTheRollFailed():
    level = _fresh().put((0, 0, 0), RICH_SOIL).put((0, 1, 0), "arris:cabbages_stage0").put((0, -1, 0), VINES, **{AGE: 1})
    _roll(0.0, 2)
    _tick(RICH_SOIL)
    assert level.nameAt((0, 1, 0)) == "arris:cabbages_stage2" and level.nameAt((0, -1, 0)) == VINES     # 上面催了就不看下面
    level = _fresh().put((0, 0, 0), RICH_SOIL).put((0, -1, 0), VINES, **{AGE: 1})
    _roll(0.99)
    _tick(RICH_SOIL)
    assert level.nameAt((0, -1, 0)) == VINES and level.particles == []
    level = _fresh().put((0, 0, 0), RICH_SOIL).put((0, -1, 0), HEAD, **{AGE: 1})
    _roll(0.0)
    _tick(RICH_SOIL)
    assert level.nameAt((0, -1, 0)) == HEAD and level.particles == []                                     # 已经结了果：不是合法目标
    level = _fresh().put((0, 0, 0), RICH_SOIL).put((0, 1, 0), VINES, **{AGE: 1})
    _tick(RICH_SOIL)
    assert level.nameAt((0, 1, 0)) == VINES                                                                # 上面的倒挂植物不催


def testMoistRichFarmlandBoostsTheVineBelowToo():
    level = _fresh().put((0, 0, 0), MOIST).put((0, -1, 0), VINES, **{AGE: 2})
    level.water = set([(0, 2, 0, 0)])
    _roll(0.0)
    _tick(MOIST)
    assert level.nameAt((0, -1, 0)) == HEAD and level.statesAt((0, -1, 0))[AGE] == 2


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
