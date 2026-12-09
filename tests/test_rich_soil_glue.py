# -*- coding: utf-8 -*-
# runner: both
"""沃土 / 沃土耕地的服务端接线（Server/RichSoil）对着假引擎（farmengine）跑：锄沃土。"""
from __future__ import print_function

import fdtest
import farmengine
from farmkit import ScriptRng

LEVEL = farmengine.Level()
farmengine.install(LEVEL)

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")
BoneMeal = fdtest.load("Server.BoneMeal")
RichSoil = fdtest.load("Server.RichSoil")
MushroomColony = fdtest.load("Server.MushroomColony")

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


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
