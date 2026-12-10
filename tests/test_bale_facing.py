# -*- coding: utf-8 -*-
# runner: both
"""稻草捆、稻米捆放下时朝哪（Shared/Rules/BaleFacing.py、Server/Straw.py 的 OnBalePlaced，对照表 A-161）。

JE：稻草捆是原版 RotatedPillarBlock（getStateForPlacement：axis = 点的那一面的轴），稻米捆 RiceBaleBlock.getStateForPlacement：FACING = 点的那一面。
这边放下以后在 EntityPlaceBlockAfterServerEvent 里照事件的 face（被点的那一面，网易 Facing 枚举 0 下 1 上 2 北 3 南 4 西 5 东）写方块态。
"""
from __future__ import print_function

import fakeengine
import fdtest

world = fakeengine.install()
Registry = fdtest.load("Server.EventRegistry")
Straw = fdtest.load("Server.Straw")
Facing = fdtest.load("Shared.Rules.BaleFacing")

STRAW, RICE = "arris:straw_bale", "arris:rice_bale"
POS = (4, 64, 4)


def testStrawFollowsTheAxisOfTheClickedFace():
    expected = {0: "y", 1: "y", 2: "z", 3: "z", 4: "x", 5: "x"}
    for face, axis in expected.items():
        assert Facing.placedStates(STRAW, face) == {Facing.AXIS: axis}, face


def testRiceFacesTheClickedFace():
    for face, name in enumerate(("down", "up", "north", "south", "west", "east")):
        assert Facing.placedStates(RICE, face) == {Facing.FACING: name}, face


def testOtherBlocksAndOddFacesWriteNothing():
    assert Facing.placedStates("minecraft:hay_block", 1) == {} and Facing.placedStates(STRAW, 6) == {} and Facing.placedStates(RICE, None) == {}


def testTheDefaultsAreUpright():
    # 方块 JSON 里取值表的头一个是缺省：/setblock、结构放出来的，和旧存档里的（见 BaleFacing 的说明）都是竖着 / 朝上
    assert Facing.AXES[0] == "y" and Facing.FACINGS[0] == "up" and Facing.LEGACY_DIRECTIONS[0] == 0
    assert sorted(Facing.AXES) == ["x", "y", "z"] and sorted(Facing.FACINGS) == sorted(Facing.FACE_NAMES)
    # 旧存档按 val（aux）拆进新方块态时（自定义状态按名字降序从低位排）：LEGACY_DIRECTION 的名字最大，占最低的两位，旧的 0..3 全落进它
    assert Facing.LEGACY_DIRECTION > Facing.AXIS and Facing.LEGACY_DIRECTION > Facing.FACING and len(Facing.LEGACY_DIRECTIONS) == 4


def _place(name, face):
    Registry.clearAll()
    Registry.registerHandler("EntityPlaceBlockAfterServerEvent", match=Facing.BALES)(Straw.OnBalePlaced)
    world.blocks.clear()
    defaults = {Facing.AXIS: "y"} if name == STRAW else {Facing.FACING: "up"}
    defaults[Facing.LEGACY_DIRECTION] = 0
    world.setBlock(POS[0], POS[1], POS[2], name, states=dict(defaults))
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "fullName": name, "auxData": 0, "entityId": "p1", "dimensionId": 0, "face": face}
    Registry.dispatch("EntityPlaceBlockAfterServerEvent", args, name)
    return world.blocks[(0,) + POS]["states"]


def testPlacingWritesTheStateAndKeepsTheRest():
    assert _place(STRAW, 5) == {Facing.AXIS: "x", Facing.LEGACY_DIRECTION: 0}
    assert _place(STRAW, 1) == {Facing.AXIS: "y", Facing.LEGACY_DIRECTION: 0}
    assert _place(RICE, 2) == {Facing.FACING: "north", Facing.LEGACY_DIRECTION: 0}
    assert _place(RICE, 0) == {Facing.FACING: "down", Facing.LEGACY_DIRECTION: 0}


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
