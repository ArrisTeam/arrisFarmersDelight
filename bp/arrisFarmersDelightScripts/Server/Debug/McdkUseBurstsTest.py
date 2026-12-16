# -*- coding: utf-8 -*-
"""McdkUseBurstsTest - 堆肥桶的堆肥粒子（对照表 C-121）的游戏内演示（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。粒子只能看，这里把场面摆好。
    from arrisFarmersDelightScripts.Server.Debug import McdkUseBurstsTest as T
    return T.mcdk_test_composter_fill_show()    # 玩家正南 3 格放一个堆肥桶，每 0.5 秒涨一层、冒一撮堆肥粒子，4 秒后还原那一格（看什么写在函数的说明里）
    return T.mcdk_test_composter_fill_done()    # 演完（约 4.5 秒后）：ok = 演完了；not_restored 是那一格没放回去的样子（SceneUndo，空的就是放回了）
show 摆不上时也还原那一格，返回里同样有 not_restored。
2026-12-10 主会话实机：完整重启以后 arris:composter_fill 出得来（前一次 Create 返回 0，那时加了这个粒子文件还没完整重启过），截图里堆肥面上方是绿色的小亮点。
喂狗粮 / 马饲料的星星（C-039 / C-257）原来也在这里，2026-12-10 挪进 Server/Debug/McdkFeedTest.py（连着"对准不喂、点一下喂一次"一起量）：
那天用旧的三步喂驯服的狼、马，截图里是黄色的四角星；记到的交互里 start 之后 0.07 / 0.12 秒的两条是准星对上带来的、1.9 秒那条才是点击——
就是那次量出了"对准就喂"。
"""
import math
import random

from . import SceneUndo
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
        _run["not_restored"] = SceneUndo.restore([(run["pos"], run["original"])], run["dim"])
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
    original = SceneUndo.snapshot(pos, dim)
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": "minecraft:composter", "aux": 0}, 0, dim)
    if (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") != "minecraft:composter":
        return {"case": "composter_fill_show", "ok": False, "not_placed": [pos], "not_restored": SceneUndo.restore([(pos, original)], dim)}
    _run.pop("not_restored", None)
    _run["composter"] = {"pos": pos, "dim": dim, "original": original}
    compFactory.CreateRot(playerId).SetRot((30.0, 0.0))
    _composterTick(0)
    return {"case": "composter_fill_show", "ok": True, "pos": pos, "done_after": EVERY * (ComposterRules.READY + 1) + 0.5}


def mcdk_test_composter_fill_done():
    """演完以后调：那一格放回去没有（not_restored 空的就是放回了）。还在演、没演过都是 ok 假。"""
    if _run.get("composter"):
        return {"case": "composter_fill_done", "ok": False, "error": "还在演"}
    if "not_restored" not in _run:
        return {"case": "composter_fill_done", "ok": False, "error": "先调 mcdk_test_composter_fill_show"}
    return {"case": "composter_fill_done", "ok": True, "not_restored": _run.pop("not_restored")}
