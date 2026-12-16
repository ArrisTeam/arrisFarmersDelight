# -*- coding: utf-8 -*-
# runner: both
"""ext.devices.isHeated（Server/Helpers/Heat.IsHeatedAt，能力 heat_query）：这一格下面热不热，和厨锅 / 煎锅判自己的同一条规则
（Helpers/Heat.IsHeated：正下方是热源；或者正下方是导热方块、再往下是热源；带状态条件的热源按条件，点着才算的要点着）。这一格本身是什么方块都行；
区块没加载、入参不对是 False，不抛。view 里厨锅 / 煎锅的 heated 也是它。引擎是 deviceskit（fakeengine + skilletkit）里的假的。
"""
from __future__ import print_function

import deviceskit as K
from deviceskit import POS, devices, world

BELOW, FURTHER = (POS[0], POS[1] - 1, POS[2]), (POS[0], POS[1] - 2, POS[2])
HOPPER, STONE, MAGMA = "minecraft:hopper", "minecraft:stone", "minecraft:magma"


def _at(pos, name, states=None):
    world.setBlock(pos[0], pos[1], pos[2], name, states=states)


def testAHeatSourceRightBelowHeatsWhateverIsAbove():
    K.reset()
    _at(BELOW, MAGMA)
    assert devices.isHeated(POS, 0) is True, "这一格是空气也行"
    _at(POS, "minecraft:stone")
    assert devices.isHeated(list(POS), 0) is True, "是什么方块都行，坐标给列表也收"
    _at(BELOW, STONE)
    assert devices.isHeated(POS, 0) is False


def testAConductorPassesTheHeatOfTheBlockBelowItButNothingElseDoes():
    K.reset()
    _at(BELOW, HOPPER)
    _at(FURTHER, MAGMA)
    assert devices.isHeated(POS, 0) is True, "隔一个漏斗"
    _at(BELOW, STONE)
    assert devices.isHeated(POS, 0) is False, "隔一个不导热的方块不算"
    _at(BELOW, HOPPER)
    _at(FURTHER, HOPPER)
    _at((POS[0], POS[1] - 3, POS[2]), MAGMA)
    assert devices.isHeated(POS, 0) is False, "只往下看一格导热方块（JE 的 isHeated）"


def testASourceWithAStateMustBeLitOrMeetItsCondition():
    K.reset()
    _at(BELOW, "minecraft:campfire", {"extinguished": False})
    assert devices.isHeated(POS, 0) is True, "点着的营火"
    _at(BELOW, "minecraft:campfire", {"extinguished": True})
    assert devices.isHeated(POS, 0) is False, "熄灭的营火"
    _at(BELOW, "arris:stove_extinguish")
    assert devices.isHeated(POS, 0) is False, "熄着的炉灶"
    _at(BELOW, "arris:stove")
    assert devices.isHeated(POS, 0) is True
    _at(BELOW, "minecraft:cauldron", {"cauldron_liquid": "lava", "fill_level": 3})
    assert devices.isHeated(POS, 0) is True, "盛着熔岩的炼药锅（状态条件表）"
    _at(BELOW, "minecraft:cauldron", {"cauldron_liquid": "water", "fill_level": 3})
    assert devices.isHeated(POS, 0) is False
    _at(BELOW, HOPPER)
    _at(FURTHER, "minecraft:campfire", {"extinguished": False})
    assert devices.isHeated(POS, 0) is True, "漏斗下面点着的营火"
    _at(FURTHER, "minecraft:campfire", {"extinguished": True})
    assert devices.isHeated(POS, 0) is False


def testAnUnloadedChunkOrBadArgumentsAreNotHeated():
    K.reset()
    _at(BELOW, MAGMA)
    for pos, dim in (((1, 2), 0), ((1.5, 64, 2), 0), (POS, "0"), (None, 0), (POS, None)):
        assert devices.isHeated(pos, dim) is False, (pos, dim)
    assert devices.isHeated(POS, 1) is False, "别的维度那里是空气"
    K.unload(POS)
    assert devices.isHeated(POS, 0) is False, "区块没加载"


def testTheViewsOfThePotAndThePanAskTheSameFunction():
    K.reset()
    K.placePot(heatEnable=False)
    assert devices.view(POS, 0)["heated"] is True, "下面是岩浆块：现算，不看存着的 heatEnable"
    _at(BELOW, STONE)
    assert devices.view(POS, 0)["heated"] is False is devices.isHeated(POS, 0)
    K.reset()
    K.placePan(below=(HOPPER, None))
    _at(FURTHER, MAGMA)
    assert devices.view(POS, 0)["heated"] is True is devices.isHeated(POS, 0)


if __name__ == "__main__":
    import fdtest
    raise SystemExit(fdtest.run(globals()))
