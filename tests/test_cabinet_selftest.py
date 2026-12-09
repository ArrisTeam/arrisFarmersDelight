# -*- coding: utf-8 -*-
# runner: both
"""橱柜开 / 关声的游戏内自检（Server/Debug/McdkCabinetTest：start 清场地、定时放两个橱柜，run 照客户端的样子报开 / 关，place 四个朝向各放一个，
collect 核对、还原）离线整条跑一遍：不是测橱柜本身（那在 test_cabinet_doors.py），是保证自检代码没有拼写错误、场地摆在服务端肯收"开"的地方
（离玩家 8 格以内：2026-12-09 主会话实机，原来那排在 +z 29，玩家开 / 关的三步一声都没发）、橱柜直接带 aux 放（橱柜没有 direction 状态，
改 direction 的写法读回来两个都是 facing_direction 0）、期望的声音位置和放出来的朝向照实机写。
假引擎照 2026-12-09 实机：SetBlockNew 带 aux 读回来就是它，橱柜的方块态是 {facing_direction: aux}；PlayerUseItemToPos 拿橱柜点一块方块的顶面，
上面那格放一个橱柜，aux 按玩家面朝的方向：南 2、北 3、东 4、西 5（柜门朝着玩家）。
"""
from __future__ import print_function

import sys
import types

import fakeengine
import fdtest
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
_qu = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Server")
_qu.AllowCall = _qu.InjectHttpPlayerId = lambda func: func
fdtest.load("QuModLibs")
sys.modules[fdtest.SCRIPTS + ".QuModLibs.Server"] = _qu
Placement = fdtest.load("Shared.Rules.Placement")

CABINET = "arris:oak_cabinet"
PLACED_AUX = {0: 2, 2: 3, 3: 4, 1: 5}          # 玩家面朝（0 南 1 西 2 北 3 东）-> 放出来的 aux（2026-12-09 实机）
REPEATED = []


def _install():
    baseBlockInfo, baseRot, baseGame = world._BlockInfo, world._Rot, world._Game

    def _BlockInfo(target):
        methods = dict(baseBlockInfo(target))

        def setBlockNew(pos, blockDict, handling=0, dim=fakeengine.DIMENSION, *rest):
            key, aux = (dim,) + tuple(pos), blockDict.get("aux", 0)
            if blockDict["name"] == "minecraft:air":
                world.blocks.pop(key, None)
            else:
                states = {"facing_direction": aux} if blockDict["name"] == CABINET else {}
                world.blocks[key] = {"name": blockDict["name"], "aux": aux, "states": states, "data": None}
            return True

        def useItemToPos(pos, posType, slot, face):
            hand = world.players[target]["hand"]
            if not hand or hand["newItemName"] != CABINET or face != 1:
                return False
            yaw = (world.entities[target].get("rot") or (0.0, 0.0))[1]
            setBlockNew((pos[0], pos[1] + 1, pos[2]), {"name": CABINET, "aux": PLACED_AUX[Placement.facingOfYaw(yaw)]})
            return True

        methods.update(SetBlockNew=setBlockNew, PlayerUseItemToPos=useItemToPos)
        return methods

    def _Rot(target):
        methods = dict(baseRot(target))
        methods["SetRot"] = lambda rot: world.entities[target].__setitem__("rot", tuple(rot)) or True
        return methods

    def _Game(target):
        methods = dict(baseGame(target))
        methods["AddRepeatedTimer"] = lambda seconds, func, *params: REPEATED.append((seconds, func)) or len(REPEATED)
        return methods

    world._BlockInfo, world._Rot, world._Game = _BlockInfo, _Rot, _Game


_install()
T = fdtest.load("Server.Debug.McdkCabinetTest")
Doors = fdtest.load("Server.CabinetDoors")
HAND = {"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 3}


def _setUp():
    world.reset()
    T._run.clear()
    Doors.openers.clear()
    world.setBlock(3, 63, 4, "minecraft:dirt")                 # 场地里原来的方块：还原时要放回去
    world.setBlock(8, 64, 4, "minecraft:torch", aux=5)
    world.addPlayer("p1", hand=dict(HAND), pos=(0.5, 64.0, 0.5))
    world.entities["p1"]["rot"] = (10.0, 45.0)


def testTheWholeRunPassesWhereTheGameShowedTheDoorsAndPutsEverythingBack():
    _setUp()
    started = T.mcdk_test_cabinet_start()
    assert started["ok"], started
    assert started["cells"]["door_south"] == (3, 64, 4) and started["cells"]["door_east"] == (5, 64, 4), "+z 4 那一行，离玩家 8 格以内"
    world.runTimers()                                          # 0.5 秒后放橱柜
    ran = T.mcdk_test_cabinet_run()
    assert ran["ok"], ran
    assert [ran["cabinets"][label]["aux"] for label in ("door_south", "door_east")] == [3, 5]
    steps = ran["steps"]
    assert [sound[:2] for sound in steps["player_opens_door_south"]["sent"]] == [("block.barrel.open", (3.5, 64.5, 5.0))], "aux 3：南面的中心"
    assert [sound[:2] for sound in steps["player_closes_door_east"]["sent"]] == [("block.barrel.close", (6.0, 64.5, 4.5))], "aux 5：东面的中心"
    assert steps["probe_opens_door_south"]["sent"] == [] and steps["player_closes"]["sent"] == [] and ran["openers_left"] == []
    placed = T.mcdk_test_cabinet_place()
    assert placed["ok"] and len(placed["placed"]) == 4, placed
    collected = T.mcdk_test_cabinet_collect()
    assert collected["ok"], collected
    got = dict((label, (row["aux"], row["door"])) for label, row in collected["placed"].items())
    assert got == {"faces_south": (2, 2), "faces_north": (3, 0), "faces_east": (4, 1), "faces_west": (5, 3)}, got
    assert world.blockName(3, 63, 4) == "minecraft:dirt" and world.blockName(3, 64, 4) == "minecraft:air", "场地还原"
    assert world.blockName(8, 64, 4) == "minecraft:torch" and world.blockAux(8, 64, 4) == 5 and world.blockName(8, 63, 4) == "minecraft:air"
    assert world.players["p1"]["hand"] == HAND and world.entities["p1"]["rot"] == (10.0, 45.0)


def testAWrongFacingIsReportedNotPassed():
    _setUp()
    T.mcdk_test_cabinet_start()
    world.runTimers()
    T.mcdk_test_cabinet_run()
    T.mcdk_test_cabinet_place()
    world.blocks[(0, 12, 64, 4)]["aux"] = 5                    # faces_east 那一个放成了别的朝向
    collected = T.mcdk_test_cabinet_collect()
    assert not collected["ok"] and not collected["placed"]["faces_east"]["ok"] and collected["placed"]["faces_west"]["ok"]


def testRunRefusesWhenTheCabinetsAreNotThereYetOrThePlayerWalkedAway():
    _setUp()
    T.mcdk_test_cabinet_start()
    early = T.mcdk_test_cabinet_run()
    assert not early["ok"] and early["wrong"] == ["door_south", "door_east"], "定时器还没放橱柜"
    world.runTimers()
    world.players["p1"]["pos"] = (0.5, 64.0, -10.0)
    away = T.mcdk_test_cabinet_run()
    assert not away["ok"] and away["too_far"] == ["door_south", "door_east"], away
    world.players["p1"]["pos"] = (0.5, 64.0, 0.5)
    assert T.mcdk_test_cabinet_run()["ok"]
    T.mcdk_test_cabinet_collect()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
