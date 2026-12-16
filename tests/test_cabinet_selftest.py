# -*- coding: utf-8 -*-
# runner: both
"""橱柜的游戏内自检（Server/Debug/McdkCabinetTest：start 摆场地、玩家放四个、/setblock 摆一个、定时器摆两个，run 放东西、一步一步开 / 关、拆一个，
collect 核对、还原；McdkCabinetRealTest 真开真关、摆样子；McdkCabinetOldTest 旧存档读回来）离线整条跑一遍：不是测橱柜本身（那在
test_cabinet_states.py、test_cabinet_doors.py），是保证自检代码没有拼写错误、场地摆在服务端肯收"开"的地方（离玩家 8 格以内）、
期望照实机写（柜门那一面的中心、放出来的朝向）、引擎照它该做的做时 ok，不照做时（东西倒出来、朝向不对）报出来。
假引擎照 2026-12-10 实机：新格式的橱柜方块态是 facing_direction + arris:facing + arris:open，SetBlockNew / /setblock 摆的 facing_direction 0、
其余缺省；PlayerUseItemToPos 拿橱柜点一块方块的顶面，上面那格放一个橱柜，facing_direction 按玩家面朝的方向（南 2、北 3、东 4、西 5），
再发 EntityPlaceBlockAfterServerEvent（Server/CabinetStates 照它写 arris:facing）；改方块态时柜里有东西就倒出来（tests/cabinetkit.py）；
SetBlockNew(空气, 1) 拆橱柜掉一个 aux 0 的橱柜和柜里的东西。
"""
from __future__ import print_function

import sys
import types

import cabinetkit
import fakeengine
import fdtest
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
cabinetkit.extend(world)
_qu = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Server")
_qu.AllowCall = _qu.InjectHttpPlayerId = lambda func: func
fdtest.load("QuModLibs")
sys.modules[fdtest.SCRIPTS + ".QuModLibs.Server"] = _qu
Placement = fdtest.load("Shared.Rules.Placement")
Registry = fdtest.load("Server.EventRegistry")
engine = sys.modules[fakeengine.ENGINE_MODULE]

CABINET, AIR = "arris:oak_cabinet", "minecraft:air"
PLACED_CHEST = {0: 2, 2: 3, 3: 4, 1: 5}        # 玩家面朝（0 南 1 西 2 北 3 东）-> 放出来的 facing_direction（2026-12-09 / 12-10 实机）
OUTWARD = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}     # 柜门那一面朝外的方向 (x, z)
LOOKING = {"north": 0, "south": 2, "west": 3, "east": 1}                          # 看着柜门时玩家面朝哪（0 南 1 西 2 北 3 东）
FLYING = set()
POSITIONS = {}                                 # 掉落物实体 id -> 位置
REPEATED = []
SCREEN = []                                    # 空手 PlayerUseItemToPos 打开的箱子界面（客户端的事）


class _Clock(object):
    def __init__(self):
        self.now = 1000.0

    def time(self):
        return self.now


CLOCK = _Clock()


def _install():
    createItem = engine.System.CreateEngineItemEntity

    def create(item, dim, pos):
        """引擎的掉落物实体：记下位置（GetEntitiesInSquareArea 按它找）和类型。"""
        entityId = createItem(item, dim, pos)
        POSITIONS[entityId] = tuple(pos)
        world.entities[entityId] = {"type": "minecraft:item"}
        return entityId

    engine.System.CreateEngineItemEntity = create
    baseBlockInfo, baseRot, baseGame, baseItem, basePos = world._BlockInfo, world._Rot, world._Game, world._Item, world._Pos

    def _BlockInfo(target):
        methods = dict(baseBlockInfo(target))

        def setBlockNew(pos, blockDict, handling=0, dim=fakeengine.DIMENSION, *rest):
            key, name = (dim,) + tuple(pos), blockDict["name"]
            old = world.blocks.get(key)
            if name == AIR:
                if handling == 1 and old and old["name"] == CABINET:
                    engine.System.CreateEngineItemEntity({"newItemName": CABINET, "newAuxValue": 0, "count": 1}, dim, (pos[0] + 0.5, pos[1] + 0.2, pos[2] + 0.5))
                    for item in [item for item in world.containers.get(key, ()) if item]:
                        engine.System.CreateEngineItemEntity(item, dim, (pos[0] + 0.5, pos[1] + 0.2, pos[2] + 0.5))
                world.blocks.pop(key, None)
                world.containers.pop(key, None)
            elif name == CABINET:
                cabinetkit.cabinet(world, pos, chest=0, dim=dim)
            else:
                world.blocks[key] = {"name": name, "aux": blockDict.get("aux", 0), "states": {}, "data": None}
            return True

        def useItemToPos(pos, posType, slot, face):
            hand = world.players[target]["hand"]
            above = (pos[0], pos[1] + 1, pos[2])
            if not hand and world.blockName(*pos) == CABINET:
                if _atTheDoor(target, pos):
                    SCREEN.append(tuple(pos))                      # 空手点橱柜：客户端弹出箱子界面（报开由测试替客户端做）
                return True                                        # 2026-12-10 实机：站在 5 格外、背对着点，也返回 True，界面不弹
            if not hand or hand["newItemName"] != CABINET or face != 1 or world.blockName(*above) != AIR:
                return False
            yaw = (world.entities[target].get("rot") or (0.0, 0.0))[1]
            cabinetkit.cabinet(world, above, chest=PLACED_CHEST[Placement.facingOfYaw(yaw)])
            Registry.dispatch("EntityPlaceBlockAfterServerEvent", {"x": above[0], "y": above[1], "z": above[2], "fullName": CABINET,
                                                                   "dimensionId": 0, "entityId": target, "face": face}, CABINET)
            return True

        methods.update(SetBlockNew=setBlockNew, PlayerUseItemToPos=useItemToPos)
        return methods

    def _Rot(target):
        methods = dict(baseRot(target))
        methods["SetRot"] = lambda rot: world.entities[target].__setitem__("rot", tuple(rot)) or True
        return methods

    def _Pos(target):
        methods = dict(basePos(target))
        methods["SetFootPos"] = lambda pos: world.players[target].__setitem__("pos", tuple(pos)) or True
        return methods

    def _Fly(target):
        return {"IsPlayerFlying": lambda: target in FLYING,
                "ChangePlayerFlyState": lambda flying: (FLYING.add(target) if flying else FLYING.discard(target)) or True}

    def _Game(target):
        methods = dict(baseGame(target))
        methods["AddRepeatedTimer"] = lambda seconds, func, *params: REPEATED.append((seconds, func)) or len(REPEATED)
        methods["GetEntitiesInSquareArea"] = lambda entityId, low, high, dim: [
            eid for eid, pos in sorted(POSITIONS.items()) if eid not in world.destroyed and all(low[k] <= pos[k] <= high[k] for k in range(3))]
        return methods

    def _Item(target):
        methods = dict(baseItem(target))
        methods["GetDroppedItem"] = lambda entityId, getUserData=False: world.itemEntities.get(entityId)
        return methods

    def _Command(target):
        def setCommand(command, playerId=None):
            words = command.split()
            if words[0] == "/setblock" and words[4] == CABINET:
                cabinetkit.cabinet(world, tuple(int(word) for word in words[1:4]), chest=0)
                return True
            return False
        return {"SetCommand": setCommand}

    def _BlockState(target):
        methods = dict(baseState(target))
        methods.update(GetBlockStatesFromAuxValue=lambda name, aux: {"aux": aux}, GetBlockAuxValueFromStates=lambda name, states: len(states))
        return methods

    baseState = world._BlockState
    world._BlockInfo, world._Rot, world._Game, world._Item, world._Command, world._BlockState = _BlockInfo, _Rot, _Game, _Item, _Command, _BlockState
    world._Pos, world._Fly = _Pos, _Fly


def _atTheDoor(playerId, pos):
    """玩家站在柜门那一面外 1..4 格、面朝柜门（照 2026-12-10 实机：站在柜门正前方、看着它，PlayerUseItemToPos 才弹出界面）。"""
    facing = world.blocks[(0,) + tuple(pos)]["states"]["arris:facing"]
    dx, dz = OUTWARD[facing]
    foot = world.players[playerId]["pos"]
    out = (foot[0] - pos[0] - 0.5) * dx + (foot[2] - pos[2] - 0.5) * dz
    yaw = (world.entities[playerId].get("rot") or (0.0, 0.0))[1]
    return 1.0 < out <= 4.0 and Placement.facingOfYaw(yaw) == LOOKING[facing]


_install()
T = fdtest.load("Server.Debug.McdkCabinetTest")
T.time = CLOCK
R = fdtest.load("Server.Debug.McdkCabinetRealTest")
Old = fdtest.load("Server.Debug.McdkCabinetOldTest")
Doors = fdtest.load("Server.CabinetDoors")
HAND = {"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 3}


def _setUp():
    world.reset()
    world.containers.clear()
    POSITIONS.clear()
    FLYING.clear()
    del SCREEN[:]
    T._run.clear()
    Doors.openers.clear()
    world.setBlock(-2, 63, 4, "minecraft:dirt")               # 场地里原来的方块：还原时要放回去
    world.setBlock(4, 64, 4, "minecraft:torch", states={"torch_facing_direction": "top"}, aux=5)   # 还原按方块状态（SceneUndo），不按 aux
    world.addPlayer("p1", hand=dict(HAND), pos=(0.5, 64.0, 0.5))
    world.entities["p1"]["rot"] = (10.0, 45.0)


def _startAndRun():
    started = T.mcdk_test_cabinet_start()
    assert started["ok"], started
    world.runTimers()                                          # 0.5 秒后摆 SetBlockNew 的两个
    CLOCK.now += 1.0
    return T.mcdk_test_cabinet_run()


def _collect(after=1.0):
    CLOCK.now += after
    return T.mcdk_test_cabinet_collect()


def testTheWholeRunPassesWhenTheEngineDoesWhatTheGameDid():
    _setUp()
    ran = _startAndRun()
    assert ran["ok"], dict((name, step) for name, step in ran["steps"].items() if not step["ok"]) or ran["placed"]
    assert dict((label, row["states"]["arris:facing"]) for label, row in ran["placed"].items()) == {
        "faces_south": "north", "faces_north": "south", "faces_east": "west", "faces_west": "east",
        "command": "north", "scripted": "north", "broken": "north"}, "柜门朝着放的人；命令、脚本摆的是缺省的朝北"
    steps = ran["steps"]
    assert [sound[:2] for sound in steps["player_opens_door_south"]["sent"]] == [("block.barrel.open", (-1.5, 64.5, 5.0))], "柜门朝南：南面的中心"
    assert [sound[:2] for sound in steps["player_closes_door_east"]["sent"]] == [("block.barrel.close", (5.0, 64.5, 4.5))], "柜门朝东：东面的中心"
    assert [sound[:2] for sound in steps["player_opens_command"]["sent"]] == [("block.barrel.open", (-1.5, 64.5, 6.0))], "缺省朝北：北面的中心"
    assert steps["player_closes"]["open"] == 1 and steps["probe_leaves"]["open"] == 0, "两个人开着：最后一个走才关上"
    assert steps["random_tick_while_open"]["open"] == 1 and steps["random_tick_closes_it"]["open"] == 0
    assert all(step["changed"] == {} and step["drops"] == [] for step in steps.values())
    assert ran["openers_left"] == [] and ran["broke"] is True
    early = _collect(0.5)
    assert not early["ok"] and early["error"] == "too early" and T._run, "拆的那个的掉落物还没落定：什么都不动"
    collected = _collect()
    assert collected["ok"], collected
    assert collected["broken_drops"] == sorted([[CABINET, 0, 1], ["minecraft:apple", 0, 64], ["minecraft:diamond_sword", 0, 1],
                                               ["arris:cabbage", 0, 16], ["minecraft:oak_log", 0, 1], ["minecraft:potion", 4, 1]])
    assert collected["strays"] == []
    assert world.blockName(-2, 63, 4) == "minecraft:dirt" and world.blockName(-2, 64, 4) == AIR, "场地还原"
    assert world.blockName(4, 64, 4) == "minecraft:torch" and world.blocks[(0, 4, 64, 4)]["states"] == {"torch_facing_direction": "top"}
    assert world.blockName(4, 63, 4) == AIR and collected["not_restored"] == [], "按方块状态放回；往空气写空气不算没放回"
    assert world.players["p1"]["hand"] == HAND and world.entities["p1"]["rot"] == (10.0, 45.0)
    assert [eid for eid in POSITIONS if eid not in world.destroyed] == [], "场地里新出来的掉落物都删了"
    assert T._run == {}


def testContentsDumpedByAStateChangeAreReportedNotPassed():
    _setUp()
    T.mcdk_test_cabinet_start()
    world.runTimers()
    real = sys.modules[fdtest.SCRIPTS + ".Server.CabinetStates"].apply

    def careless(pos, dim, wanted):
        """不取出就改：照实机东西倒出来。"""
        states = world.comp("BlockState", fakeengine.LEVEL_ID).GetBlockStates(pos, dim)
        world.comp("BlockState", fakeengine.LEVEL_ID).SetBlockStates(pos, dict(states, **wanted), dim)
        return True

    module = sys.modules[fdtest.SCRIPTS + ".Server.CabinetStates"]
    module.apply = careless
    try:
        ran = T.mcdk_test_cabinet_run()
    finally:
        module.apply = real
    assert not ran["ok"] and not ran["steps"]["player_opens_door_south"]["ok"], "东西倒出来了：那一步不算过"
    assert ran["steps"]["player_opens_door_south"]["changed"] and ran["steps"]["player_opens_door_south"]["drops"]
    assert not _collect()["ok"]


def testAWrongFacingIsReportedNotPassed():
    _setUp()
    T.mcdk_test_cabinet_start()
    world.runTimers()
    cell = T._run["cabinet"]["cells"]["faces_east"]
    world.blocks[(0,) + cell]["states"]["arris:facing"] = "north"      # 放下时没写对朝向
    ran = T.mcdk_test_cabinet_run()
    assert not ran["ok"] and not ran["placed"]["faces_east"]["ok"] and ran["placed"]["faces_west"]["ok"]
    _collect()


def testRunRefusesBeforeTheTimerAndWhenThePlayerWalkedAway():
    _setUp()
    T.mcdk_test_cabinet_start()
    early = T.mcdk_test_cabinet_run()
    assert not early["ok"] and early["absent"] == ["scripted", "broken"], "定时器还没摆 SetBlockNew 的两个"
    world.runTimers()
    world.players["p1"]["pos"] = (0.5, 64.0, -10.0)
    away = T.mcdk_test_cabinet_run()
    assert not away["ok"] and away["too_far"], away
    world.players["p1"]["pos"] = (0.5, 64.0, 0.5)
    assert T.mcdk_test_cabinet_run()["ok"]
    _collect()


def testTheRealOpenAndCloseSteps():
    _setUp()
    _startAndRun()
    opened = R.mcdk_test_cabinet_real_open()
    assert opened["ok"] and SCREEN == [T._run["cabinet"]["cells"]["faces_west"]], "站到柜门正前方看着它点，界面才弹：%r" % opened
    assert world.players["p1"]["pos"] == (7.5, 64, 4.5) and world.entities["p1"]["rot"] == (25.0, 90.0),         "faces_west 的柜门朝东（东面在 x 5）：站在外面 2.5 格、朝西、俯 25°"
    assert "p1" in FLYING and world.players["p1"]["hand"] == HAND, "飞着（柜门前面没垫地面），手里的东西放回去了"
    Doors.report("p1", {"open": True, "pos": list(SCREEN[0])})            # 客户端的 ClientChestOpenEvent 报开（Client/CabinetDoors）
    checked = R.mcdk_test_cabinet_real_check()
    assert checked["ok"] and checked["open"] == 1 and checked["opener"], checked
    Doors.report("p1", {"open": False})                                   # 投递 Esc：客户端报关
    assert world.players["p1"]["pos"] == (7.5, 64, 4.5), "界面开着时玩家还站在柜门前面（离远了界面就关了）"
    closed = R.mcdk_test_cabinet_real_closed()
    assert closed["ok"] and closed["open"] == 0 and not closed["opener"], closed
    assert world.players["p1"]["pos"] == (0.5, 64.0, 0.5) and world.entities["p1"]["rot"] == (10.0, 45.0) and "p1" not in FLYING,         "real_closed 读完把玩家放回原处、原来的朝向、原来不飞"
    posed = R.mcdk_test_cabinet_pose(1)
    assert posed["ok"] and all(posed["changed"].values()) and posed["doors"]["faces_west"] == "east"
    assert all(world.blocks[(0,) + cell]["states"]["arris:open"] == 1 for cell in posed["cells"].values())
    assert all(R.mcdk_test_cabinet_pose(0)["changed"].values())
    assert _collect()["ok"]


def testCollectPutsThePlayerBackIfRealClosedWasSkipped():
    _setUp()
    _startAndRun()
    R.mcdk_test_cabinet_real_open()
    assert world.players["p1"]["pos"] != (0.5, 64.0, 0.5)
    Doors.report("p1", {"open": False})
    assert _collect()["ok"]
    assert world.players["p1"]["pos"] == (0.5, 64.0, 0.5) and world.entities["p1"]["rot"] == (10.0, 45.0) and "p1" not in FLYING


def testTheOldSaveReadClosesWhatReadsOpenAndKeepsTheApples():
    _setUp()
    cells = [(2 + 2 * k, 69, 3) for k in range(4)]
    for k, cell in enumerate(cells):                                      # 换版本以后读成的样子（照按位拆 aux 推的：旧的 3 / 5 读成开着门）
        cabinetkit.cabinet(world, cell, facing=("south", "south", "west", "west")[k], opened=k % 2, chest=0)
        cabinetkit.fill(world, cell, {k: {"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 10 + k}})
    read = Old.mcdk_test_cabinet_old_read(0, 64, 0)
    assert read["ok"] and read["ok_after_tick"], read
    assert [row["states"]["arris:open"] for row in read["cells"]] == [0, 1, 0, 1]
    assert [row["states"]["arris:open"] for row in read["after_tick"]] == [0, 0, 0, 0] and [row["apples"] for row in read["after_tick"]] == [10, 11, 12, 13]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
