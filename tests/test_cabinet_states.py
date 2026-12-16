# -*- coding: utf-8 -*-
# runner: both
"""改橱柜方块态的唯一一处（Server/CabinetStates.apply）和放下时定朝向（OnCabinetPlaced）、规则 Shared/Rules/CabinetLook（对照表 A-193），假引擎驱动。

实机（2026-12-10，新格式 1.21.90 的 netease:block_chest）：SetBlockStates 改任何一个方块态，柜里的东西当场全掉成掉落物；先把 27 格读出来、有东西的清空、
改方块态、原样放回，同一次调用里做完，逐格一样、没有掉落物。假引擎（tests/cabinetkit.py）照这个倒东西，测的是 apply 一件不少、一件不多。
放下：引擎给的 facing_direction 2 / 3 / 4 / 5（玩家面朝南 / 北 / 东 / 西，柜门朝着他）写成 arris:facing north / south / west / east；
新格式不按 facing_direction 转模型，permutation 里也读不到它。下游加进 cabinetList 的旧格式橱柜没有这两个方块态：不动。
"""
from __future__ import print_function

import sys

import blockkit
import cabinetkit
import fakeengine
import fdtest

world = fakeengine.install()
cabinetkit.extend(world)
Look = fdtest.load("Shared.Rules.CabinetLook")
Blocks = fdtest.load("Shared.Data.Blocks")
Tags = fdtest.load("Shared.Data.Tags")
ItemTags = fdtest.load("Shared.Rules.ItemTags")
Registry = fdtest.load("Server.EventRegistry")
States = fdtest.load("Server.CabinetStates")

POS = (4, 64, -2)
PALM = "crabbersdelight:palm_cabinet"        # 下游照本包做的新格式柜，登记进方块标签 farmersdelight:cabinets/wooden


class CabinetTagPort(object):
    """引擎口：方块标签 farmersdelight:cabinets 反查多出 names（下游在自己的 netease_tags 里把柜子登记进 cabinets/wooden，
    引擎把 cabinets 里 # 引的展开以后反查得到；2026-11-26 实机：跨包、两层 # 都展开）。"""

    def __init__(self, *names):
        self.names = list(names)

    def ready(self):
        return True

    def blocksOf(self, tag):
        return self.names if tag == Tags.CABINETS else None

    def blockTagsOf(self, blockName):
        return None


def _withTag(*names):
    ItemTags.setPort("server", CabinetTagPort(*names))


def _noTag():
    for side in ItemTags.SIDES:
        ItemTags.setPort(side, None)
try:
    from StringIO import StringIO           # py2：print 的字节串、unicode 都收
except ImportError:
    from io import StringIO


def _setUp():
    world.blocks.clear()
    world.containers.clear()
    world.refuse.clear()
    del world.spawned[:]
    del world.stateWrites[:]


def _states(pos=POS):
    return world.comp("BlockState", fakeengine.LEVEL_ID).GetBlockStates(pos)


# ---------------------------------------------------------------- 纯规则

def testThePlacedFacingFollowsTheChestFacingTheEngineGives():
    assert [Look.placedStates({"facing_direction": value}) for value in (2, 3, 4, 5)] == [
        {"arris:facing": "north"}, {"arris:facing": "south"}, {"arris:facing": "west"}, {"arris:facing": "east"}], "柜门在北 / 南 / 西 / 东面"
    for states in ({"facing_direction": 0}, {"facing_direction": 1}, {"facing_direction": 6}, {}, None):
        assert Look.placedStates(states) == {}, "朝上 / 朝下、读不到：不写，留着缺省的 north（%r）" % (states,)



def testTheDoorFaceComesFromTheOwnStateOrFromTheOldAux():
    assert [Look.doorFront({"arris:facing": facing, "facing_direction": 0}, 7) for facing in Look.FACINGS] == [2, 0, 1, 3],         "本包的橱柜按 arris:facing 读（FACING_VECTORS 的下标 0 南 1 西 2 北 3 东），aux 不管"
    assert [Look.doorFront({"facing_direction": aux}, aux) for aux in range(6)] == [None, None, 2, 0, 1, 3], "旧格式的橱柜照旧按 aux 读"
    assert Look.doorFront(None, 3) == 0, "读不到方块态：按 aux"


def testOnlyTheStatesThatDifferAreChanged():
    states = {"facing_direction": 3, "arris:facing": "south", "arris:open": 0}
    assert Look.toChange(states, {"arris:open": 1}) == {"arris:open": 1}
    assert Look.toChange(states, {"arris:open": 0}) == {}, "值一样：不改"
    assert Look.toChange(states, {"arris:open": 1, "arris:facing": "south"}) == {"arris:open": 1}
    assert Look.toChange({"facing_direction": 3}, {"arris:open": 1}) == {}, "没有这个方块态（下游的旧格式橱柜）：不改"
    assert Look.toChange(None, {"arris:open": 1}) == {} and Look.toChange(states, {}) == {}


def testTheRulesNameTheStatesAndBlocksTheJsonHas():
    blocks = blockkit.blocks()
    assert Look.CABINETS == tuple("arris:%s_cabinet" % wood for wood in blockkit.CABINET_WOODS)
    assert set(Look.CABINETS) <= set(Blocks.cabinetList), "本包的 11 种都在联动表里（表本身不动）"
    for name in Look.CABINETS:
        block = blocks[name]
        assert block["description"]["states"] == {Look.FACING: list(Look.FACINGS), Look.OPEN: list(Look.OPENS)}, name
        assert block["components"]["netease:block_chest"]["chest_capacity"] * 9 == Look.SLOTS, name
    assert Look.FACINGS[0] == "north" and Look.OPENS == (Look.CLOSED, Look.OPENED) == (0, 1), "缺省：朝北、关着（JE 的缺省状态）"


# ---------------------------------------------------------------- apply：先取出、改、原样放回

def testTheFakeEngineDumpsTheContentsLikeTheGame():
    """对照：不走 apply、直接 SetBlockStates，假引擎照实机把东西倒出来（不然下面几条测不出什么）。"""
    _setUp()
    cabinetkit.cabinet(world, POS)
    cabinetkit.fill(world, POS, cabinetkit.GOODS)
    world.comp("BlockState", fakeengine.LEVEL_ID).SetBlockStates(POS, dict(_states(), **{"arris:open": 1}))
    assert cabinetkit.slots(world, POS) == [None] * 27 and len(world.spawned) == len(cabinetkit.GOODS)


def testApplyKeepsEveryItemInItsSlotAndDropsNothing():
    _setUp()
    cabinetkit.cabinet(world, POS, facing="east", chest=5)
    cabinetkit.fill(world, POS, cabinetkit.GOODS)
    before = cabinetkit.slots(world, POS)
    assert States.apply(POS, 0, {"arris:open": 1}) is True
    assert _states() == {"facing_direction": 5, "arris:facing": "east", "arris:open": 1}, "只改了 arris:open，别的方块态原样写回"
    assert cabinetkit.slots(world, POS) == before, "附魔、耐久、名字、潜影盒里的东西：逐格一模一样"
    assert world.spawned == [], "一件都没掉出来"
    assert States.apply(POS, 0, {"arris:open": 0}) is True and cabinetkit.slots(world, POS) == before and world.spawned == []


def testAnEmptyCabinetGoesTheSameWay():
    _setUp()
    cabinetkit.cabinet(world, POS)
    assert States.apply(POS, 0, {"arris:facing": "west"}) is True and _states()["arris:facing"] == "west"
    assert cabinetkit.slots(world, POS) == [None] * 27 and world.spawned == []


def testNothingIsTouchedWhenThereIsNothingToChange():
    _setUp()
    cabinetkit.cabinet(world, POS, opened=1)
    cabinetkit.fill(world, POS, cabinetkit.GOODS)
    assert States.apply(POS, 0, {"arris:open": 1}) is False and world.stateWrites == [], "已经是开着的：不碰"
    Blocks.cabinetList.append("mymod:old_cabinet")
    try:
        cabinetkit.oldCabinet(world, (9, 64, 9), "mymod:old_cabinet", 3)
        cabinetkit.fill(world, (9, 64, 9), cabinetkit.GOODS)
        assert States.apply((9, 64, 9), 0, {"arris:open": 1}) is False and world.stateWrites == [], "下游的旧格式橱柜没有 arris:open：不碰"
    finally:
        Blocks.cabinetList.remove("mymod:old_cabinet")
    world.setBlock(7, 64, 7, "minecraft:chest", states={"facing_direction": 2, "arris:open": 0})
    assert States.apply((7, 64, 7), 0, {"arris:open": 1}) is False and world.stateWrites == [], "不是橱柜：不碰"
    assert States.apply((50, 64, 50), 0, {"arris:open": 1}) is False, "读不到方块态（没加载、空气）：不碰"
    assert world.spawned == []


def testAnItemThatCannotGoBackIsDroppedOnTopAndLogged():
    _setUp()
    cabinetkit.cabinet(world, POS)
    cabinetkit.fill(world, POS, cabinetkit.GOODS)
    world.refuse.add((0,) + POS + (1,))
    out, saved = StringIO(), sys.stdout
    sys.stdout = out
    try:
        States.apply(POS, 0, {"arris:open": 1})
    finally:
        sys.stdout = saved
    assert world.spawned == [(cabinetkit.SWORD, 0, (POS[0] + 0.5, POS[1] + 1.0, POS[2] + 0.5))], "照原样（附魔、名字都在）掉在橱柜上面"
    assert [slot for slot, item in enumerate(cabinetkit.slots(world, POS)) if item] == [0, 13, 26], "别的格子照旧放回去了"
    assert "第 1 格" in out.getvalue() and "minecraft:diamond_sword" in out.getvalue(), "打一行日志：哪一格、什么东西：%r" % out.getvalue()



def testAnErrorHalfwayStillPutsEverythingBack():
    """清空以后中途出错（假引擎的 SetBlockStates 抛异常）：东西照样都回到柜里、一件不掉，异常照旧往外抛（事件注册表那一层接住、打出来）。"""
    _setUp()
    cabinetkit.cabinet(world, POS)
    cabinetkit.fill(world, POS, cabinetkit.GOODS)
    before, base = cabinetkit.slots(world, POS), world._BlockState

    def broken(target):
        methods = dict(base(target))

        def fail(pos, states, dim=0):
            raise RuntimeError("引擎这一下出错了")
        methods["SetBlockStates"] = fail
        return methods

    world._BlockState, raised = broken, False
    try:
        States.apply(POS, 0, {"arris:open": 1})
    except RuntimeError:
        raised = True
    finally:
        world._BlockState = base
    assert raised, "异常照旧往外抛"
    assert cabinetkit.slots(world, POS) == before and world.spawned == [], "东西都回到柜里、一件没掉"
    assert _states()["arris:open"] == 0, "方块态没改成"


# ---------------------------------------------------------------- 放下时定朝向

def _place(chest, name="arris:oak_cabinet"):
    _setUp()
    cabinetkit.cabinet(world, POS, name=name, chest=chest)
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "fullName": name, "auxData": 0, "dimensionId": 0, "entityId": "p1", "face": 1}
    Registry.dispatch("EntityPlaceBlockAfterServerEvent", args, name)
    return _states()["arris:facing"]


def testAPlacedCabinetFacesThePlayerWhoPlacedIt():
    assert [_place(chest) for chest in (2, 3, 4, 5)] == ["north", "south", "west", "east"]
    assert _place(0) == "north" and world.stateWrites == [], "facing_direction 不是 2..5：不写，留着缺省"
    assert _place(3, "arris:warped_cabinet") == "south", "十一种都是"


def testADownstreamCabinetInTheTagFacesThePlayerToo():
    """能力 cabinets：方块标签 farmersdelight:cabinets 里的下游新格式柜放下时一样照 facing_direction 写 arris:facing；不在标签里的不动。"""
    _withTag(PALM)
    try:
        assert [_place(chest, PALM) for chest in (2, 3, 4, 5)] == ["north", "south", "west", "east"]
        _setUp()
        world.setBlock(POS[0], POS[1], POS[2], "mymod:old_cabinet", states={"facing_direction": 3}, aux=3)
        Registry.dispatch("EntityPlaceBlockAfterServerEvent", {"x": POS[0], "y": POS[1], "z": POS[2], "fullName": "mymod:old_cabinet",
                                                               "dimensionId": 0}, "mymod:old_cabinet")
        assert world.stateWrites == [], "不是橱柜的（不在标签、名单里）不动"
    finally:
        _noTag()
    assert _place(3, PALM) == "north" and world.stateWrites == [], "标签里没有它（引擎口卸了）：不是橱柜，留着缺省"


def testThePlacementGoesThroughApply():
    _setUp()
    cabinetkit.cabinet(world, POS, chest=4)
    cabinetkit.fill(world, POS, {5: cabinetkit.APPLES})
    States.OnCabinetPlaced({"x": POS[0], "y": POS[1], "z": POS[2], "fullName": "arris:oak_cabinet", "dimensionId": 0})
    assert _states()["arris:facing"] == "west" and cabinetkit.slots(world, POS)[5] == cabinetkit.APPLES and world.spawned == [], \
        "空柜子也一样走取出—改—放回（就算刚放下时有东西，也不会倒出来）"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
