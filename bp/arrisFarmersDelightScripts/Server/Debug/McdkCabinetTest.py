# -*- coding: utf-8 -*-
"""McdkCabinetTest - 橱柜开门 / 关门声按人头放的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。Server/CabinetDoors.py：客户端报开 / 关（端点 CabinetDoorReport），按格子数人头，第一个人打开响开门声、
最后一个人离开响关门声，在柜门那一面的中心（对照表 A-194、C-232）。这里照客户端的样子直接调端点背后的 CabinetDoors.report（端点包着框架注入的玩家 id，不能直接调）走一遍计数和发出去的声音（给 Server/Helpers/Fx
的 Call 套一层记录，同 McdkSoundTest），第二个开着的人用一个假的玩家 id 直接记进人头（服务端读不到假玩家的位置，端点不收）。
橱柜是 netease:block_chest，没有 direction 状态：aux 就是原版箱子的 facing_direction（Shared/Rules/Placement.chestFrontOfAux；2026-12-09 实机：
玩家面朝南 / 北 / 东 / 西放出来 aux 2 / 3 / 4 / 5，柜门在北 / 南 / 西 / 东面、朝着玩家；SetBlockNew 带 aux 2..5 读回来就是它）。
在第一个玩家脚边 +z 4 那一行摆两个橡木橱柜（下面一层石头；服务端只收离玩家不超过 8 格的"开"——CabinetOpeners.stillValid，start 和 run 都核）：
door_south 在 +x 3（aux 3，柜门朝南），door_east 在 +x 5（aux 5，柜门朝东）——起初按 direction 读、放错了面的就是这两个朝向；
自定义箱子要先放空气、延后再放（官方文档），所以 start 只清场地、0.5 秒后定时放橱柜（SetBlockNew 直接带 aux）。
另在 +x 8 / 10 / 12 / 14 各摆一块石头，place 一步让玩家依次面朝南 / 北 / 东 / 西拿橡木橱柜点它们的顶面，读引擎放出来的橱柜。
    from arrisFarmersDelightScripts.Server.Debug import McdkCabinetTest as T
    return T.mcdk_test_cabinet_start()     # 清场地、摆石头（核对摆上了、离玩家够近），0.5 秒后放两个橱柜
    return T.mcdk_test_cabinet_run()       # 约 1 秒后：核对橱柜摆上了、aux 对、玩家还在 8 格以内；套上记录；
                                           # door_south：玩家开 -> 假玩家开 -> 玩家关 -> 假玩家走；door_east：玩家开 -> 玩家关
    return T.mcdk_test_cabinet_place()     # 四个朝向各拿橡木橱柜 PlayerUseItemToPos 点一块石头的顶面
    return T.mcdk_test_cabinet_collect()   # 约 1 秒后：读放出来的橱柜，撤掉记录，还原
run 的返回：steps 里每一步发出去的放声调用（声音名、位置、音量、音调）和 expect；期望的位置是写死的实机柜门那一面（aux 3 南面的中心、aux 5 东面的中心，
不经 chestFrontOfAux 算）；ok = 每一步对得上（音量 0.5、音调在 0.9 ~ 1.0）。cabinets 是两个橱柜读回来的 aux / 方块态。
collect 的返回：placed 里每个朝向放出来的方块、aux、方块态、chestFrontOfAux 读出来的柜门朝向（0 南 1 西 2 北 3 东），expect 是实机量到的 aux 和柜门朝向
（朝着玩家）；rot 是那一下点之前 SetRot 之后读回来的朝向（aux 对不上先看它：转身没生效，放出来的朝向也不会对）；ok = 四个都对得上。
"""
import math
import time

from .. import CabinetDoors
from ..Helpers import Fx
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, GetCarriedItem, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Rules import CabinetOpeners, JeSounds
from ...Shared.Rules.Placement import chestFrontOfAux

ROW_Z, UP = 4, 1
CABINET, STONE, AIR = "arris:oak_cabinet", "minecraft:stone", "minecraft:air"
PROBE = "mcdk-cabinet-probe"                 # 第二个开着的人：假的玩家 id，直接记进人头
SOUTH, WEST, NORTH, EAST = 0, 1, 2, 3       # Placement.FACING_VECTORS 的下标
# 两个摆好的橱柜：(标签, x 偏移, aux, 柜门那一面的中心相对方块原点的位置——2026-12-09 实机截图里柜门所在的那一面)
CABINETS = (("door_south", 3, 3, (0.5, 0.5, 1.0)), ("door_east", 5, 5, (1.0, 0.5, 0.5)))
# place 一步：(标签, 玩家的 yaw, 石头的 x 偏移, 实机放出来的 aux, 柜门朝哪)
PLACES = (("faces_south", 0.0, 8, 2, NORTH), ("faces_north", 180.0, 10, 3, SOUTH),
          ("faces_east", -90.0, 12, 4, WEST), ("faces_west", 90.0, 14, 5, EAST))
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _set(pos, name, dim, aux=0):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": aux}, 0, dim)


def _foot(playerId):
    return compFactory.CreatePos(playerId).GetFootPos()


def _tooFar(run):
    """离玩家（脚下）超过 8 格的橱柜：服务端不收这样的"开"。"""
    foot = _foot(run["player"])
    return [label for label, _x, _aux, _door in CABINETS if foot is None or not CabinetOpeners.stillValid(foot, run["cells"][label])]


def _record(sent):
    original = Fx.Call

    def call(target, endpoint, data=None, original=original):
        if endpoint == "OnPlaySound":
            sent.append(dict(data))
        return original(target, endpoint, data)

    Fx.Call = call
    return original


def _place(run):
    """定时器：start 之后 0.5 秒放两个橱柜，直接带 aux（collect 已经还原过的不放）。"""
    if run.get("done"):
        return
    for label, _x, aux, _door in CABINETS:
        _set(run["cells"][label], CABINET, run["dim"], aux)


def _restore(run):
    for pos, block in reversed(run["saved"]):
        _set(pos, block["name"], run["dim"], block["aux"])
    SetCarriedItem(run["player"], run["hand"])
    compFactory.CreateRot(run["player"]).SetRot(run["rot"])


def mcdk_test_cabinet_start():
    """测试函数：清场地、摆石头（核对摆上了、离玩家够近），0.5 秒后定时放橱柜；约 1 秒后调 run。"""
    players = serverApi.GetPlayerList()
    if not players or "cabinet" in _run:
        return {"case": "cabinet_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = _foot(playerId)
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)) + ROW_Z)
    cells = dict((label, (base[0] + dx, base[1], base[2])) for label, dx, _aux, _door in CABINETS)
    cells.update((label, (base[0] + dx, base[1] - 1, base[2])) for label, _yaw, dx, _aux, _door in PLACES)
    run = {"player": playerId, "dim": dim, "cells": cells, "saved": [], "hand": GetCarriedItem(playerId, True),
           "rot": compFactory.CreateRot(playerId).GetRot(), "started": time.time()}
    # 每一列先记上面那格、再记下面那格：还原时倒着放，下面先回来（上面原来是火把这类要靠着的东西也放得回去）
    layout = []
    for label, _dx, _aux, _door in CABINETS:
        cell = cells[label]
        layout += [(cell, AIR), ((cell[0], cell[1] - 1, cell[2]), STONE)]
    for label, _yaw, _dx, _aux, _door in PLACES:
        stone = cells[label]
        layout += [((stone[0], stone[1] + 1, stone[2]), AIR), (stone, STONE)]
    missing = []
    for pos, name in layout:
        run["saved"].append((pos, _block(pos, dim)))
        _set(pos, name, dim)
        if _block(pos, dim)["name"] != name:
            missing.append((pos, name, _block(pos, dim)["name"]))
    _run["cabinet"] = run
    far = _tooFar(run)
    if missing or far:
        run["done"] = True
        _restore(_run.pop("cabinet"))
        return {"case": "cabinet_start", "ok": False, "missing": missing, "too_far": far,
                "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）" if missing else "橱柜离玩家超过 8 格，服务端不收这样的开"}
    compFactory.CreateGame(levelId).AddTimer(0.5, _place, run)
    return {"case": "cabinet_start", "ok": True, "cells": cells, "run_after_seconds": 1}


def _steps(run):
    """(步骤名, 做什么, 期望 [(声音名, 位置)])。"""
    places = dict((label, (run["dim"], run["cells"][label])) for label, _x, _aux, _door in CABINETS)
    doors = dict((label, tuple(run["cells"][label][axis] + door[axis] for axis in range(3))) for label, _x, _aux, door in CABINETS)
    south, east, player = places["door_south"], places["door_east"], run["player"]
    return (("player_opens_door_south", lambda: CabinetDoors.report(player, {"open": True, "pos": list(south[1])}),
             [(JeSounds.CABINET_OPEN, doors["door_south"])]),
            ("probe_opens_door_south", lambda: CabinetDoors._doors(CabinetDoors.openers.open(PROBE, south)), []),
            ("player_closes", lambda: CabinetDoors.report(player, {"open": False}), []),
            ("probe_leaves", lambda: CabinetDoors._doors(CabinetDoors.openers.drop(PROBE)), [(JeSounds.CABINET_CLOSE, doors["door_south"])]),
            ("player_opens_door_east", lambda: CabinetDoors.report(player, {"open": True, "pos": list(east[1])}),
             [(JeSounds.CABINET_OPEN, doors["door_east"])]),
            ("player_closes_door_east", lambda: CabinetDoors.report(player, {"open": False}), [(JeSounds.CABINET_CLOSE, doors["door_east"])]))


def mcdk_test_cabinet_run():
    """测试函数：照客户端的样子报开 / 关，记下每一步发出去的放声调用。"""
    run = _run.get("cabinet")
    if not run or run.get("ran"):
        return {"case": "cabinet_run", "ok": False, "error": "not started" if not run else "already ran"}
    cabinets = dict((label, dict(_block(run["cells"][label], run["dim"]),
                                 states=compFactory.CreateBlockState(levelId).GetBlockStates(run["cells"][label], run["dim"])))
                    for label, _x, _aux, _door in CABINETS)
    wrong = [label for label, _x, aux, _door in CABINETS if cabinets[label]["name"] != CABINET or cabinets[label]["aux"] != aux]
    if wrong:
        return {"case": "cabinet_run", "ok": False, "error": "橱柜还没摆上（或 aux 没带上）：等一下再调 run，或者 collect 还原",
                "wrong": wrong, "cabinets": cabinets}
    far = _tooFar(run)
    if far:
        return {"case": "cabinet_run", "ok": False, "error": "玩家走开了：橱柜离他超过 8 格，服务端不收这样的开", "too_far": far}
    run["ran"] = True
    sent, results = [], {}
    original = _record(sent)
    try:
        for label, action, expect in _steps(run):
            del sent[:]
            action()
            got = [(call["soundName"], tuple(call["pos"]), call.get("volume"), call.get("pitch")) for call in sent]
            fits = len(got) == len(expect) and all(g[0] == e[0] and g[1] == tuple(e[1]) and g[2] == JeSounds.CABINET_VOLUME
                                                   and 0.9 <= g[3] <= 1.0 for g, e in zip(got, expect))
            results[label] = {"sent": got, "expect": expect, "ok": fits}
    finally:
        Fx.Call = original
    return {"case": "cabinet_run", "ok": all(step["ok"] for step in results.values()), "steps": results, "cabinets": cabinets,
            "openers_left": CabinetDoors.openers.openers()}


def mcdk_test_cabinet_place():
    """测试函数：玩家依次面朝南 / 北 / 东 / 西，拿橡木橱柜点那四块石头的顶面；约 1 秒后调 collect。"""
    run = _run.get("cabinet")
    if not run or run.get("placed"):
        return {"case": "cabinet_place", "ok": False, "error": "not started" if not run else "already placed"}
    run["placed"] = {}
    for label, yaw, _dx, _aux, _door in PLACES:
        compFactory.CreateRot(run["player"]).SetRot((30.0, yaw))
        rot = compFactory.CreateRot(run["player"]).GetRot()
        SetCarriedItem(run["player"], {"newItemName": CABINET, "newAuxValue": 0, "count": 1})
        ResetPlayerUsedCD(run["player"])
        used = compFactory.CreateBlockInfo(run["player"]).PlayerUseItemToPos(run["cells"][label], ItemPosType.CARRIED, 0, UP)
        run["placed"][label] = {"rot": rot, "used": used}
    return {"case": "cabinet_place", "ok": True, "placed": run["placed"], "collect_after_seconds": 1}


def mcdk_test_cabinet_collect():
    """测试函数：读放出来的橱柜，还原场地、手上的东西、朝向。"""
    run = _run.pop("cabinet", None)
    if not run:
        return {"case": "cabinet_collect", "ok": False, "error": "not started"}
    run["done"] = True
    placed, ok = {}, bool(run.get("placed"))
    for label, _yaw, _dx, aux, door in PLACES:
        stone = run["cells"][label]
        above = (stone[0], stone[1] + 1, stone[2])
        got = _block(above, run["dim"])
        got.update(states=compFactory.CreateBlockState(levelId).GetBlockStates(above, run["dim"]), door=chestFrontOfAux(got["aux"]),
                   expect={"aux": aux, "door": door}, **(run.get("placed") or {}).get(label, {}))
        got["ok"] = got["name"] == CABINET and got["aux"] == aux and got["door"] == door
        ok = ok and got["ok"]
        placed[label] = got
    CabinetDoors.openers.clear()
    _restore(run)
    return {"case": "cabinet_collect", "ok": ok, "placed": placed, "seconds": round(time.time() - run["started"], 1)}
