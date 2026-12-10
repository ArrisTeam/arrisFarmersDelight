# -*- coding: utf-8 -*-
# runner: both
"""稻草捆、稻米捆放下时朝哪（Shared/Rules/BaleFacing.py、Server/Straw.py 的 OnBalePlaced，对照表 A-161）。

JE：稻草捆是原版 RotatedPillarBlock（getStateForPlacement：axis = 点的那一面的轴），稻米捆 RiceBaleBlock.getStateForPlacement：FACING = 点的那一面。
这边放下以后在 EntityPlaceBlockAfterServerEvent 里照事件的 face（被点的那一面，网易 Facing 枚举 0 下 1 上 2 北 3 南 4 西 5 东）写方块态。
"""
from __future__ import print_function

import blockkit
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


def _layout(states):
    """方块 JSON 的 description.states 照引擎的排法排进 aux：名字降序从低位排，每个占 ceil(log2(取值数)) 位。
    [(名字, 取值表, 从第几位起, 几位)]。榻榻米（2026-11-18：aux = 朝向 + 8 × 配对）、这两种捆（2026-12-10：横着 x 是 4、朝北是 8，
    旧存档的 aux 0..3 读成竖着 / 朝上 + legacy 0..3）实机量的都是这样。"""
    found, shift = [], 0
    for name in sorted(states, reverse=True):
        bits = max(1, (len(states[name]) - 1).bit_length())
        found.append((name, list(states[name]), shift, bits))
        shift += bits
    return found


def _decode(states, aux):
    return dict((name, values[(aux >> shift) & ((1 << bits) - 1)]) for name, values, shift, bits in _layout(states))


def _encode(states, wanted):
    return sum(values.index(wanted[name]) << shift for name, values, shift, _bits in _layout(states))


def testOldSavesStayUprightThroughTheLegacyState():
    """旧存档的捆是 aux 0..3（改之前的 face_directional），引擎读档按 aux 拆进新方块态（2026-12-10 实机：mcdk_test_bale_old_read 读到
    legacy_direction 0, 1, 2, 3, 0, 1, 2, 3，8 块都竖着 / 朝上）。arris:legacy_direction 接住这两位，所以它不能去掉：要在、四个值（两位）、
    名字排在最后（名字降序排第一个 = 占最低两位）；去掉或者排到前面，旧的 aux 1..3 就落进 arris:axis / arris:facing，旧捆躺倒、侧过去。"""
    for block, state, upright in ((STRAW, Facing.AXIS, "y"), (RICE, Facing.FACING, "up")):
        states = blockkit.description(block)["states"]
        assert states.get(Facing.LEGACY_DIRECTION) == [0, 1, 2, 3], "%s：旧存档的 aux 0..3 靠它接住，不能去掉" % block
        assert sorted(states)[-1] == Facing.LEGACY_DIRECTION, "%s：它的名字要排在最后（占 aux 最低两位）：%r" % (block, sorted(states))
        for aux in range(4):
            assert _decode(states, aux) == {state: upright, Facing.LEGACY_DIRECTION: aux}, (block, aux, _decode(states, aux))
    # 同一套排法对上实机的 GetBlockAuxValueFromStates：稻草捆横着 x 是 4、稻米捆朝北是 8
    assert _encode(blockkit.description(STRAW)["states"], {Facing.AXIS: "x", Facing.LEGACY_DIRECTION: 0}) == 4
    assert _encode(blockkit.description(RICE)["states"], {Facing.FACING: "north", Facing.LEGACY_DIRECTION: 0}) == 8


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
