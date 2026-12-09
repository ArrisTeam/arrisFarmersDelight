# -*- coding: utf-8 -*-
"""McdkCabinetTest - 橱柜开门 / 关门声按人头放的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。Server/CabinetDoors.py：客户端报开 / 关（端点 CabinetDoorReport），按格子数人头，第一个人打开响开门声、
最后一个人离开响关门声，在柜门那一面的中心（对照表 A-194、C-232）。这里照客户端的样子直接调端点背后的 CabinetDoors.report（端点包着框架注入的玩家 id，不能直接调）走一遍计数和发出去的声音（给 Server/Helpers/Fx
的 Call 套一层记录，同 McdkSoundTest），第二个开着的人用一个假的玩家 id 直接记进人头（服务端读不到假玩家的位置，端点不收）。
在第一个玩家脚边 +z 29 那一行摆两个橡木橱柜（下面一层石头）：south 在 +x 3（不改状态，引擎缺省的朝向），north 在 +x 5（direction 状态改成 2）；
自定义箱子要先放空气、延后再放（官方文档），所以 start 只清场地、0.5 秒后定时放橱柜。另在 +x 8 摆一块石头，place 一步让玩家面朝东拿橱柜点它的顶面，
读引擎放出来的橱柜的 aux 和方块状态（门该朝西、朝着玩家：direction 1）。
    from arrisFarmersDelightScripts.Server.Debug import McdkCabinetTest as T
    return T.mcdk_test_cabinet_start()     # 清场地，0.5 秒后放两个橱柜
    return T.mcdk_test_cabinet_run()       # 约 1 秒后：核对橱柜摆上了；套上记录；south：玩家开 -> 假玩家开 -> 玩家关 -> 假玩家走；north：玩家开 -> 玩家关
    return T.mcdk_test_cabinet_place()     # 面朝东拿橡木橱柜 PlayerUseItemToPos 点那块石头的顶面
    return T.mcdk_test_cabinet_collect()   # 约 1 秒后：读放出来的橱柜，撤掉记录，还原
run 的返回：steps 里每一步发出去的放声调用（声音名、音量、音调、位置）和 expect；ok = 每一步对得上（音调在 0.9 ~ 1.0）。aux / states 是两个橱柜读回来的。
collect 的返回：placed（aux、states、directionOfAux 读出来的 direction）和 expect_direction（1：门朝西）；对不上就是橱柜的 aux 不是这么排的，柜门那一面放错了边。
"""
import math
import time

from .. import CabinetDoors
from ..Helpers import Fx
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, GetCarriedItem, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Rules import JeSounds
from ...Shared.Rules.Placement import directionOfAux

ROW_Z, UP, EAST_YAW, WEST = 29, 1, -90.0, 1
CABINET, STONE, AIR = "arris:oak_cabinet", "minecraft:stone", "minecraft:air"
PROBE = "mcdk-cabinet-probe"                 # 第二个开着的人：假的玩家 id，直接记进人头
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _set(pos, name, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name}, 0, dim)


def _record(sent):
    original = Fx.Call

    def call(target, endpoint, data=None, original=original):
        if endpoint == "OnPlaySound":
            sent.append(dict(data))
        return original(target, endpoint, data)

    Fx.Call = call
    return original


def _place(run):
    """定时器：start 之后 0.5 秒放两个橱柜（collect 已经还原过的不放），north 那个改成 direction 2。"""
    if run.get("done"):
        return
    for label in ("south", "north"):
        _set(run["cells"][label], CABINET, run["dim"])
    states = compFactory.CreateBlockState(levelId).GetBlockStates(run["cells"]["north"], run["dim"]) or {}
    if "direction" in states:
        states["direction"] = 2
        compFactory.CreateBlockState(levelId).SetBlockStates(run["cells"]["north"], states, run["dim"])


def mcdk_test_cabinet_start():
    """测试函数：清场地（两格橱柜的位置先放空气），0.5 秒后定时放橱柜；约 1 秒后调 run。"""
    players = serverApi.GetPlayerList()
    if not players or "cabinet" in _run:
        return {"case": "cabinet_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)) + ROW_Z)
    cells = {"south": (base[0] + 3, base[1], base[2]), "north": (base[0] + 5, base[1], base[2]), "stone": (base[0] + 8, base[1] - 1, base[2])}
    run = {"player": playerId, "dim": dim, "cells": cells, "saved": [], "hand": GetCarriedItem(playerId, True),
           "rot": compFactory.CreateRot(playerId).GetRot(), "started": time.time()}
    for pos, name in ((cells["south"], AIR), (cells["north"], AIR), ((cells["south"][0], base[1] - 1, base[2]), STONE),
                      ((cells["north"][0], base[1] - 1, base[2]), STONE), (cells["stone"], STONE),
                      ((cells["stone"][0], base[1], base[2]), AIR)):
        run["saved"].append((pos, _block(pos, dim)))
        _set(pos, name, dim)
    _run["cabinet"] = run
    compFactory.CreateGame(levelId).AddTimer(0.5, _place, run)
    return {"case": "cabinet_start", "ok": True, "cells": cells, "run_after_seconds": 1}


def _steps(run):
    """(步骤名, 做什么, 期望 [(声音名, 位置)])。"""
    south, north = (run["dim"], run["cells"]["south"]), (run["dim"], run["cells"]["north"])
    southDoor = JeSounds.cabinetDoor(south[1], directionOfAux(_block(south[1], run["dim"])["aux"]))
    northDoor = JeSounds.cabinetDoor(north[1], directionOfAux(_block(north[1], run["dim"])["aux"]))
    player = run["player"]
    return (("player_opens_south", lambda: CabinetDoors.report(player, {"open": True, "pos": list(south[1])}), [(JeSounds.CABINET_OPEN, southDoor)]),
            ("probe_opens_south", lambda: CabinetDoors._play(CabinetDoors.openers.open(PROBE, south)), []),
            ("player_closes", lambda: CabinetDoors.report(player, {"open": False}), []),
            ("probe_leaves", lambda: CabinetDoors._play(CabinetDoors.openers.drop(PROBE)), [(JeSounds.CABINET_CLOSE, southDoor)]),
            ("player_opens_north", lambda: CabinetDoors.report(player, {"open": True, "pos": list(north[1])}), [(JeSounds.CABINET_OPEN, northDoor)]),
            ("player_closes_north", lambda: CabinetDoors.report(player, {"open": False}), [(JeSounds.CABINET_CLOSE, northDoor)]))


def mcdk_test_cabinet_run():
    """测试函数：照客户端的样子报开 / 关，记下每一步发出去的放声调用。"""
    run = _run.get("cabinet")
    if not run or run.get("ran"):
        return {"case": "cabinet_run", "ok": False, "error": "not started" if not run else "already ran"}
    missing = [label for label in ("south", "north") if _block(run["cells"][label], run["dim"])["name"] != CABINET]
    if missing:
        return {"case": "cabinet_run", "ok": False, "error": "橱柜还没摆上：等一下再调 run，或者 collect 还原", "missing": missing}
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
    states = dict((label, {"aux": _block(run["cells"][label], run["dim"])["aux"],
                           "states": compFactory.CreateBlockState(levelId).GetBlockStates(run["cells"][label], run["dim"])})
                  for label in ("south", "north"))
    return {"case": "cabinet_run", "ok": all(step["ok"] for step in results.values()), "steps": results, "cabinets": states,
            "openers_left": CabinetDoors.openers.openers()}


def mcdk_test_cabinet_place():
    """测试函数：玩家面朝东，拿橡木橱柜点那块石头的顶面；约 1 秒后调 collect。"""
    run = _run.get("cabinet")
    if not run:
        return {"case": "cabinet_place", "ok": False, "error": "not started"}
    compFactory.CreateRot(run["player"]).SetRot((30.0, EAST_YAW))
    SetCarriedItem(run["player"], {"newItemName": CABINET, "newAuxValue": 0, "count": 1})
    ResetPlayerUsedCD(run["player"])
    used = compFactory.CreateBlockInfo(run["player"]).PlayerUseItemToPos(run["cells"]["stone"], ItemPosType.CARRIED, 0, UP)
    return {"case": "cabinet_place", "ok": True, "used": used, "collect_after_seconds": 1}


def mcdk_test_cabinet_collect():
    """测试函数：读放出来的橱柜，还原场地、手上的东西、朝向。"""
    run = _run.pop("cabinet", None)
    if not run:
        return {"case": "cabinet_collect", "ok": False, "error": "not started"}
    run["done"] = True
    stone = run["cells"]["stone"]
    above = (stone[0], stone[1] + 1, stone[2])
    placed = _block(above, run["dim"])
    placed["states"] = compFactory.CreateBlockState(levelId).GetBlockStates(above, run["dim"])
    placed["direction"] = directionOfAux(placed["aux"])
    CabinetDoors.openers.clear()
    for pos, block in reversed(run["saved"]):
        compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": block["name"], "aux": block["aux"]}, 0, run["dim"])
    SetCarriedItem(run["player"], run["hand"])
    compFactory.CreateRot(run["player"]).SetRot(run["rot"])
    return {"case": "cabinet_collect", "ok": placed["name"] == CABINET and placed["direction"] == WEST, "placed": placed,
            "expect_direction": WEST, "seconds": round(time.time() - run["started"], 1)}
