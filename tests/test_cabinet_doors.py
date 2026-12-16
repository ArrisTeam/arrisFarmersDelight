# -*- coding: utf-8 -*-
# runner: both
"""橱柜的开门 / 关门声和开着门的样子（Shared/Rules/CabinetOpeners.py、Server/CabinetDoors.py；对照表 A-194、C-232、A-193），假引擎驱动。

JE 的 CabinetBlockEntity（ContainerOpenersCounter）：第一个人打开（0 -> 1）响开门声、OPEN 置真，最后一个人离开（-> 0）响关门声、OPEN 置假；
每 5 刻重数一遍（方块往外扩 5 格的盒子里、开着这个橱柜的玩家），离远了 / 换维度 / 下线的不算了，到 0 也响、也关上；方块被拆了不响。
声音是木桶的开 / 关声，音量 0.5、音调 nextFloat() × 0.1 + 0.9，在柜门那一面的中心（方块中心沿 FACING 走半格）。
这边客户端报开 / 关（Client/CabinetDoors.py），服务端端点 CabinetDoorReport：玩家 id 只信框架注入的，开的那一格要在他现在的维度里真是橱柜、离他不超过 8 格。
开着门的样子是本包橱柜的方块态 arris:open（经 Server/CabinetStates.apply，假引擎 tests/cabinetkit.py 照实机改方块态时把柜里的东西倒出来）；
没人开着却还开着门的随机刻里换回关门。下游加进 cabinetList 的旧格式橱柜没有这个方块态：只响声音。
"""
from __future__ import print_function

import sys
import types

import cabinetkit
import fakeengine
import fdtest

world = fakeengine.install()
cabinetkit.extend(world)
# 端点模块从 QuModLibs.Server 拿 AllowCall / InjectHttpPlayerId：离线没有引擎，换成原样返回函数的替身（端点就照 (注入的玩家 id, 数据) 直接调）
_qu = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Server")
_qu.AllowCall = _qu.InjectHttpPlayerId = lambda func: func
fdtest.load("QuModLibs")
sys.modules[fdtest.SCRIPTS + ".QuModLibs.Server"] = _qu
Rules = fdtest.load("Shared.Rules.CabinetOpeners")
Sounds = fdtest.load("Shared.Rules.JeSounds")
Placement = fdtest.load("Shared.Rules.Placement")
Doors = fdtest.load("Server.CabinetDoors")
Registry = fdtest.load("Server.EventRegistry")
Blocks = fdtest.load("Shared.Data.Blocks")
Tags = fdtest.load("Shared.Data.Tags")
ItemTags = fdtest.load("Shared.Rules.ItemTags")
Look = fdtest.load("Shared.Rules.CabinetLook")

POS = (3, 64, 3)
HERE = (0, POS)
REPEATED = []
# 本包的橱柜（2026-12-10 起新格式）：柜门那一面是方块态 arris:facing -> 声音在那一面的中心；aux 是几个方块态拼起来的，柜门不看它
FACING_DOORS = {"north": (3.5, 64.5, 3.0), "south": (3.5, 64.5, 4.0), "west": (3.0, 64.5, 3.5), "east": (4.0, 64.5, 3.5)}
CHEST = {"north": 2, "south": 3, "west": 4, "east": 5}         # 放下时引擎给的 facing_direction
# 下游加进 cabinetList 的旧格式橱柜（netease:block_chest）：aux 就是原版箱子的 facing_direction（2026-12-09 实机：玩家面朝南 / 北 / 东 / 西放出来是 2 / 3 / 4 / 5，
# 柜门在北 / 南 / 西 / 东面、朝着玩家；SetBlockNew 不给 aux 是 0，四个侧面都没有柜门）-> 声音在哪：柜门那一面的中心，0 / 1 在方块中心
DOORS = {0: (3.5, 64.5, 3.5), 1: (3.5, 64.5, 3.5), 2: (3.5, 64.5, 3.0), 3: (3.5, 64.5, 4.0), 4: (3.0, 64.5, 3.5), 5: (4.0, 64.5, 3.5)}
OLD = "mymod:old_cabinet"
PALM = "crabbersdelight:palm_cabinet"        # 下游照本包做的新格式柜（arris:facing / arris:open），登记进方块标签 farmersdelight:cabinets/wooden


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


def _install():
    base = world._Game

    def _Game(target):
        methods = dict(base(target))
        methods["AddRepeatedTimer"] = lambda seconds, func, *params: REPEATED.append((seconds, func)) or len(REPEATED)
        return methods

    world._Game = _Game


_install()


def _setUp(facing="north", aux=0):
    """POS 摆一个本包的新格式橱柜（柜门朝 facing、关着、空的；aux 随便写多少都行），两个玩家。"""
    world.players.clear()
    world.entities.clear()
    world.blocks.clear()
    world.containers.clear()
    world.sounds[:] = []
    world.soundArgs[:] = []
    del world.stateWrites[:]
    del world.spawned[:]
    Doors.openers.clear()
    del Doors._timer[:]
    del REPEATED[:]
    cabinetkit.cabinet(world, POS, facing=facing, chest=CHEST[facing])
    world.blocks[(0,) + POS]["aux"] = aux
    world.addPlayer("p1", pos=(3.5, 64.0, 6.5))
    world.addPlayer("p2", pos=(1.5, 64.0, 3.5))


def _call(playerId, data):
    """端点照框架调：框架注入的玩家 id 在前（客户端报的数据里没有玩家 id）。"""
    Doors.CabinetDoorReport(playerId, data)


def _heard():
    return [(call["soundName"], call["pos"], call["volume"]) for call in world.soundArgs]


# ---------------------------------------------------------------- 纯规则

def testOnlyTheFirstOpenerAndTheLastCloserAreHeard():
    openers = Rules.Openers()
    assert openers.open("a", HERE) == [(Rules.OPEN, HERE)]
    assert openers.open("b", HERE) == [] and openers.count(HERE) == 2, "第二个人打开：不响"
    assert openers.open("a", HERE) == [] and openers.count(HERE) == 2, "同一个人重复报开：不算第二个"
    assert openers.close("a") == [] and openers.close("a") == [], "还有人开着：不响；没开着什么的关：什么都不做"
    assert openers.close("b") == [(Rules.CLOSE, HERE)] and openers.count(HERE) == 0


def testOpeningAnotherCabinetLeavesTheFirstOne():
    openers, other = Rules.Openers(), (0, (9, 64, 9))
    openers.open("a", HERE)
    assert openers.open("a", other) == [(Rules.CLOSE, HERE), (Rules.OPEN, other)]
    assert openers.drop("a") == [(Rules.CLOSE, other)] and openers.openers() == []


def testABrokenCabinetIsForgottenSilently():
    openers = Rules.Openers()
    openers.open("a", HERE)
    openers.open("b", HERE)
    openers.forget(HERE)
    assert openers.openers() == [] and openers.close("a") == []


def testReachAndValidityFollowJava():
    assert Rules.inReach((-2.0, 64.0, 3.5), POS) and Rules.inReach((9.0, 69.0, 9.0), POS), "方块那一格往外扩 5 格（含边）"
    assert not Rules.inReach((-2.1, 64.0, 3.5), POS) and not Rules.inReach((3.5, 70.1, 3.5), POS)
    assert Rules.stillValid((3.5, 64.5, 11.5), POS) and not Rules.stillValid((3.5, 64.5, 11.6), POS), "离方块中心 8 格"


def testTheDoorIsOnTheFrontSide():
    assert Sounds.CABINET_CLOSE == "block.barrel.close" and Sounds.CABINET_OPEN == "block.barrel.open" and Sounds.CABINET_VOLUME == 0.5
    assert Sounds.cabinetDoor(POS, 0) == (3.5, 64.5, 4.0) and Sounds.cabinetDoor(POS, 2) == (3.5, 64.5, 3.0), "0 南 2 北"
    assert Sounds.cabinetDoor(POS, 1) == (3.0, 64.5, 3.5) and Sounds.cabinetDoor(POS, 3) == (4.0, 64.5, 3.5), "1 西 3 东"
    assert Sounds.cabinetDoor(POS, None) == (3.5, 64.5, 3.5), "侧面没有柜门：方块中心"


def testTheChestFacingDirectionSaysWhichSideTheDoorIsOn():
    """aux（facing_direction 0 下 1 上 2 北 3 南 4 西 5 东）-> 柜门朝哪（FACING_VECTORS 的下标 0 南 1 西 2 北 3 东）；不是 directionOfAux 那一套。"""
    assert [Placement.chestFrontOfAux(aux) for aux in range(6)] == [None, None, 2, 0, 1, 3]
    assert Placement.chestFrontOfAux(6) is None and Placement.chestFrontOfAux(None) is None
    assert dict((aux, Sounds.cabinetDoor(POS, Placement.chestFrontOfAux(aux))) for aux in DOORS) == DOORS


# ---------------------------------------------------------------- 端点

def testEachFacingIsHeardAtItsOwnDoor():
    for facing, door in sorted(FACING_DOORS.items()):
        _setUp(facing=facing, aux=7)                  # aux 写一个对不上的：本包的橱柜柜门只看 arris:facing
        _call("p1", {"open": True, "pos": list(POS)})
        _call("p1", {"open": False})
        assert _heard() == [("block.barrel.open", door, 0.5), ("block.barrel.close", door, 0.5)], (facing, _heard())


def testAnOldFormatCabinetIsStillHeardAtTheDoorItsAuxSays():
    Blocks.cabinetList.append(OLD)
    try:
        for aux, door in sorted(DOORS.items()):
            _setUp()
            cabinetkit.oldCabinet(world, POS, OLD, aux)
            _call("p1", {"open": True, "pos": list(POS)})
            _call("p1", {"open": False})
            assert _heard() == [("block.barrel.open", door, 0.5), ("block.barrel.close", door, 0.5)], (aux, _heard())
    finally:
        Blocks.cabinetList.remove(OLD)


def testTheFirstOpenAndTheLastCloseAreHeardAtTheDoor():
    _setUp(facing="south")
    _call("p1", {"open": True, "pos": list(POS)})
    _call("p2", {"open": True, "pos": list(POS)})
    _call("p1", {"open": False})
    assert _heard() == [("block.barrel.open", (3.5, 64.5, 4.0), 0.5)], "第一个人打开：门朝南（arris:facing south），在南面的中心"
    _call("p2", {"open": False})
    assert _heard()[-1] == ("block.barrel.close", (3.5, 64.5, 4.0), 0.5) and len(_heard()) == 2, "最后一个人关上：关门声"
    assert all(0.9 <= call["pitch"] <= 1.0 for call in world.soundArgs)
    assert REPEATED and REPEATED[0][0] == Rules.RECHECK_SECONDS, "有人开着就开始每 0.25 秒重数"


def testReportsThatAreNotAboutANearbyCabinetAreIgnored():
    _setUp()
    for data in ({"open": True, "pos": [3, 64]}, {"open": True, "pos": [3.0, 64, 3]}, {"open": True, "pos": [True, 64, 3]},
                 {"open": True, "pos": "3,64,3"}, {"open": "yes", "pos": list(POS)}, {"open": True}, "open", None):
        _call("p1", data)
    world.setBlock(7, 64, 3, "minecraft:chest")
    _call("p1", {"open": True, "pos": [7, 64, 3]})
    world.setBlock(3, 64, 30, "arris:oak_cabinet")
    _call("p1", {"open": True, "pos": [3, 64, 30]})
    assert _heard() == [] and Doors.openers.openers() == [], "坐标不对、不是橱柜、离得超过 8 格：都不算"
    _call(None, {"open": True, "pos": list(POS)})
    assert Doors.openers.openers() == []


def testRecheckDropsWhoLeftWentFarOrChangedDimensionAndForgetsABrokenCabinet():
    _setUp()
    _call("p1", {"open": True, "pos": list(POS)})
    Doors.recheck()
    assert Doors.openers.count(HERE) == 1, "还在旁边：照算"
    world.players["p1"]["pos"] = (3.5, 64.0, 20.0)
    Doors.recheck()
    assert Doors.openers.count(HERE) == 0 and _heard()[-1][0] == "block.barrel.close", "走远了：不算了，到 0 响关门声"
    _call("p1", {"open": True, "pos": [3, 64, 3]})
    world.players["p1"]["pos"] = (3.5, 64.0, 6.5)
    del world.soundArgs[:]
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:air")
    Doors.recheck()
    assert Doors.openers.openers() == [] and _heard() == [], "橱柜被拆了：不算了，不响"


def testAPlayerLeavingClosesWhatHeHadOpen():
    _setUp()
    _call("p1", {"open": True, "pos": list(POS)})
    Registry.dispatch("DelServerPlayerEvent", {"id": "p1"})
    assert Doors.openers.openers() == [] and [name for name, _pos, _volume in _heard()] == ["block.barrel.open", "block.barrel.close"]


# ---------------------------------------------------------------- 开着门的样子（对照表 A-193）

def _setUpCabinet(facing="south", opened=0):
    """本包的新格式橱柜，开没开着门照 opened，里面放着几样东西；返回放进去以后的 27 格。"""
    _setUp(facing=facing)
    world.blocks[(0,) + POS]["states"]["arris:open"] = opened
    cabinetkit.fill(world, POS, cabinetkit.GOODS)
    return cabinetkit.slots(world, POS)


def _opened():
    return world.blocks[(0,) + POS]["states"]["arris:open"]


def _tick():
    args = {"posX": POS[0], "posY": POS[1], "posZ": POS[2], "dimensionId": 0, "fullName": "arris:oak_cabinet", "brightness": 15}
    Registry.dispatch("BlockRandomTickServerEvent", args, "arris:oak_cabinet")


def testTheFirstOpenerOpensTheDoorAndTheLastOneShutsIt():
    before = _setUpCabinet()
    _call("p1", {"open": True, "pos": list(POS)})
    assert _opened() == 1 and len(world.stateWrites) == 1, "第一个人打开：换成开着门的样子"
    _call("p2", {"open": True, "pos": list(POS)})
    _call("p1", {"open": False})
    assert _opened() == 1 and len(world.stateWrites) == 1, "还有人开着：不动"
    _call("p2", {"open": False})
    assert _opened() == 0 and len(world.stateWrites) == 2, "最后一个人离开：换回关着门的"
    assert cabinetkit.slots(world, POS) == before and world.spawned == [], "换了两回样子，柜里的东西一件不少、一件不多"
    assert [name for name, _pos, _volume in _heard()] == ["block.barrel.open", "block.barrel.close"], "声音照旧：开、关各一声"


def testWalkingAwayOrLeavingTheGameShutsTheDoorToo():
    before = _setUpCabinet()
    _call("p1", {"open": True, "pos": list(POS)})
    world.players["p1"]["pos"] = (3.5, 64.0, 20.0)
    Doors.recheck()
    assert _opened() == 0, "重数时走远了：人头到 0，关上"
    world.players["p1"]["pos"] = (3.5, 64.0, 6.5)
    _call("p1", {"open": True, "pos": list(POS)})
    assert _opened() == 1
    Registry.dispatch("DelServerPlayerEvent", {"id": "p1"})
    assert _opened() == 0 and cabinetkit.slots(world, POS) == before and world.spawned == [], "下线：关上"


def testABrokenCabinetIsLeftAlone():
    _setUpCabinet()
    _call("p1", {"open": True, "pos": list(POS)})
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:air")
    del world.stateWrites[:]
    Doors.recheck()
    assert world.stateWrites == [] and Doors.openers.openers() == [], "橱柜被拆了：不算了、不响，也不去改方块态"


def testADownstreamOldFormatCabinetOnlyGetsTheSounds():
    _setUp()
    Blocks.cabinetList.append(OLD)
    try:
        cabinetkit.oldCabinet(world, POS, OLD, 3)
        _call("p1", {"open": True, "pos": list(POS)})
        _call("p1", {"open": False})
    finally:
        Blocks.cabinetList.remove(OLD)
    assert world.stateWrites == [], "旧格式的没有 arris:open：方块态不动"
    assert [name for name, _pos, _volume in _heard()] == ["block.barrel.open", "block.barrel.close"], "声音照响"


def testARandomTickShutsADoorNobodyHasOpen():
    before = _setUpCabinet(opened=1)
    _tick()
    assert _opened() == 0, "存档里留着开门的样子、人头里没人：换回关门"
    assert cabinetkit.slots(world, POS) == before and world.spawned == [] and _heard() == [], "东西都在、不响"
    _tick()
    assert len(world.stateWrites) == 1, "已经关着：不再动"


def _tickOn(name):
    args = {"posX": POS[0], "posY": POS[1], "posZ": POS[2], "dimensionId": 0, "fullName": name, "brightness": 15}
    Registry.dispatch("BlockRandomTickServerEvent", args, name)


def _setUpPalm(opened=0):
    """POS 摆下游的新格式柜（柜门朝南、开没开着照 opened），里面放着几样东西；返回放进去以后的 27 格。"""
    _setUp()
    cabinetkit.cabinet(world, POS, name=PALM, facing="south", opened=opened, chest=CHEST["south"])
    cabinetkit.fill(world, POS, cabinetkit.GOODS)
    return cabinetkit.slots(world, POS)


def testADownstreamCabinetInTheTagOpensAndShutsLikeOurs():
    """能力 cabinets：方块标签 farmersdelight:cabinets 里的下游柜子带 arris:facing / arris:open 的，和本包的一样：响声音（在柜门那一面）、换开门的样子、
    东西一件不少；随机刻里没人开着的关上。"""
    before = _setUpPalm()
    _withTag(PALM)
    try:
        assert Look.isCabinet(PALM) and not Look.isCabinet("crabbersdelight:palm_planks")
        _call("p1", {"open": True, "pos": list(POS)})
        assert _opened() == 1 and len(world.stateWrites) == 1, "第一个人打开：换成开着门的样子"
        _call("p1", {"open": False})
        assert _opened() == 0 and len(world.stateWrites) == 2, "最后一个人离开：换回关门"
        assert [(name, pos) for name, pos, _volume in _heard()] == [("block.barrel.open", FACING_DOORS["south"]),
                                                                    ("block.barrel.close", FACING_DOORS["south"])]
        assert cabinetkit.slots(world, POS) == before and world.spawned == [], "取出—改—放回：一件不少、没有掉落物"
        world.blocks[(0,) + POS]["states"]["arris:open"] = 1
        _tickOn(PALM)
        assert _opened() == 0 and cabinetkit.slots(world, POS) == before, "随机刻：没人开着的关上"
    finally:
        _noTag()


def testWithoutTheTagADownstreamCabinetIsLeftAlone():
    """没登记进标签（也不在 cabinetList 里）的下游柜子不是橱柜：报了也不算、不响，随机刻不动它。"""
    _setUpPalm(opened=1)
    _noTag()
    assert not Look.isCabinet(PALM)
    _call("p1", {"open": True, "pos": list(POS)})
    _tickOn(PALM)
    assert _heard() == [] and world.stateWrites == [] and Doors.openers.openers() == []


def testARandomTickLeavesAnOpenedCabinetOpen():
    _setUpCabinet()
    _call("p1", {"open": True, "pos": list(POS)})
    _tick()
    assert _opened() == 1 and len(world.stateWrites) == 1, "有人开着：不动"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
