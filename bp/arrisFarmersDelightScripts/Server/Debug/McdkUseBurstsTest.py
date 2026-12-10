# -*- coding: utf-8 -*-
"""McdkUseBurstsTest - 堆肥桶的堆肥粒子（对照表 C-121）的游戏内演示（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。粒子只能看，这里把场面摆好。
    from arrisFarmersDelightScripts.Server.Debug import McdkUseBurstsTest as T
    return T.mcdk_test_composter_fill_show()    # 玩家正南 3 格放一个堆肥桶，每 0.5 秒涨一层、冒一撮堆肥粒子，4 秒后还原那一格（看什么写在函数的说明里）
喂狗粮 / 马饲料的星星（C-039 / C-257）原来也在这里，2026-12-10 挪进 Server/Debug/McdkFeedTest.py（连着"对准不喂、点一下喂一次"一起量）。
"""
import math
import random

from ..Helpers.Engine import compFactory, levelId, serverApi
from ..Helpers.Fx import ToAllPlayerBurst
from ...Shared.Rules import Composter as ComposterRules
from ...Shared.Rules import UseBursts

EVERY = 0.5
_run = {}


# ---- 堆肥桶收东西的粒子（对照表 C-121）----
def _composterTick(level):
    run = _run.get("composter")
    if run is None:
        return
    if level > ComposterRules.READY:
        compFactory.CreateBlockInfo(levelId).SetBlockNew(run["pos"], {"name": run["original"], "aux": 0}, 0, run["dim"])
        _run.pop("composter")
        return
    states = compFactory.CreateBlockState(levelId).GetBlockStates(run["pos"], run["dim"]) or {}
    states["composter_fill_level"] = level
    compFactory.CreateBlockState(levelId).SetBlockStates(run["pos"], states, run["dim"])
    ToAllPlayerBurst(run["dim"], UseBursts.COMPOSTER, UseBursts.composterPositions(run["pos"], level, random))
    compFactory.CreateGame(levelId).AddTimer(EVERY, _composterTick, level + 1)


def mcdk_test_composter_fill_show():
    """玩家正南 3 格放一个堆肥桶，每 0.5 秒涨一层（0 到 7），每层冒一撮堆肥粒子（和 Server/Storage 收东西时同一个广播、同一个位置算法），
    放完还原那一格。看什么：10 颗绿色的小十字闪点，落在堆肥面上方到桶口之间，不到半秒就没了；层数越高越贴着桶口。"""
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "composter_fill_show", "ok": False, "error": "no player"}
    if _run.get("composter"):
        return {"case": "composter_fill_show", "ok": False, "error": "上一次还在演"}
    playerId = players[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    pos = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)) + 3)
    original = (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") or "minecraft:air"
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": "minecraft:composter", "aux": 0}, 0, dim)
    if (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") != "minecraft:composter":
        return {"case": "composter_fill_show", "ok": False, "not_placed": [pos]}
    _run["composter"] = {"pos": pos, "dim": dim, "original": original}
    compFactory.CreateRot(playerId).SetRot((30.0, 0.0))
    _composterTick(0)
    return {"case": "composter_fill_show", "ok": True, "pos": pos}
