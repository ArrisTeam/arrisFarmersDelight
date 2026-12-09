# -*- coding: utf-8 -*-
# runner: both
"""方块碎屑的游戏内自检（Server/Debug/McdkCrumbsTest）离线对一遍：每一项拿着的东西、摆的方块在假引擎里真的走到那一阵碎屑上，
和自检的期望（expected）一字不差——期望写错了，游戏里报"没过"的是自检自己。碎屑本身的规则在 test_block_crumbs.py、test_food_blocks.py。
"""
from __future__ import print_function

import fakeengine
import fdtest
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
Registry = fdtest.load("Server.EventRegistry")
FoodBlocks = fdtest.load("Server.FoodBlocks")
MushroomColony = fdtest.load("Server.MushroomColony")
ColonyRules = fdtest.load("Shared.Rules.ColonyRules")
T = fdtest.load("Server.Debug.McdkCrumbsTest")
POS = (4, 64, -7)


def _handlers():
    Registry.clearAll()
    Registry.registerHandler("ServerBlockUseEvent", match=FoodBlocks.platePackagedFoodDict)(FoodBlocks.OnServePlatedFood)
    Registry.registerHandler("ServerBlockUseEvent", match=FoodBlocks.pieList)(FoodBlocks.OnEatPie)
    Registry.registerHandler("ServerBlockUseEvent", match=ColonyRules.COLONY_BLOCKS)(MushroomColony.OnMushroomColonyUse)


def _sent(case):
    """假引擎里摆上这一项的方块、手里拿上那件东西、点一下（ServerBlockUseEvent），返回发出去的碎屑。"""
    _handlers()
    del world.calls[:]
    world.players.clear()
    world.entities.clear()
    world.modAttr.clear()          # 交互冷却记在这里：上一项点过的不算
    world.timers = []
    world.addPlayer("p1", hand={"newItemName": case[4], "newAuxValue": 0, "count": 1}, creative=True)
    world.setBlock(POS[0], POS[1], POS[2], case[2], states=dict(case[7] or {}), data={"blockStatus": 0.0})
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p1", "blockName": case[2], "aux": 0}
    Registry.dispatch("ServerBlockUseEvent", args, case[2])
    return [data for target, endpoint, data in world.calls if endpoint == "PlayBlockCrumbs"]


def testEveryCaseSendsExactlyTheBurstTheSelfTestExpects():
    assert [case[0] for case in T.CASES] == ["serve", "pie_eat", "pie_cut", "colony_shears", "colony_knife"]
    for case in T.CASES:
        assert _sent(case) == [T.expected(case, POS, 0)], case[0]


def testTheExpectedTexturesAreTheOnesTheRulesPick():
    for case in T.CASES:
        growth = (case[7] or {}).get(ColonyRules.GROWTH_STATE)
        assert T.BlockCrumbs.textureOf(case[2], growth) == case[6], case[0]


def testTheSelfTestIsStillLooseWithoutAScene():
    assert T.mcdk_test_crumbs_use()["ok"] is False and T.mcdk_test_crumbs_puff()["ok"] is False
    assert T.mcdk_test_crumbs_collect()["error"] == "not started"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
