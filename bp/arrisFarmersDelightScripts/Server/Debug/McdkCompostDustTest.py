# -*- coding: utf-8 -*-
"""McdkCompostDustTest - 有机肥顶上冒菌丝的游戏内自检：摆场地（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。JE 的 OrganicCompostBlock.animateTick（对照表 A-155）：客户端动画刻轮到有机肥时 1/10 的机会在顶上冒一颗菌丝。
这边是方块 JSON 的 netease:block_animate_random_tick（trigger_rate 0.1）+ 客户端 Client/CompostDust.py。客户端那一半（数事件、截图用的一阵）在
Client/Debug/McdkCompostDustTest.py；这里只在第一个玩家脚边 +x 2..6、-z 3..7 铺一块 5 × 5 的有机肥（四个阶段轮着铺，下面一层石头），collect 换回去：
    from arrisFarmersDelightScripts.Server.Debug import McdkCompostDustTest as T
    return T.mcdk_test_compost_dust_start()      # 铺场地，核对铺上了没有（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）
    # ……客户端：Client.Debug.McdkCompostDustTest 的 listen，等 20 秒，read；截图……
    return T.mcdk_test_compost_dust_collect()    # 换回原来的方块；not_restored 是没换回去的格子（start 没铺上、收回了的那次也有）
2026-12-10 实机（3.10.0.467018，单机，没装前置包，完整重启后）：start 铺上了 25 格；客户端 read 在 22.2 秒里记到 92 条，读数见那边的文件头。
"""
import math

from . import SceneUndo
from ..Helpers.Engine import compFactory, levelId, serverApi
from ...Shared.Rules.CompostRules import COMPOST_STAGES

STONE = "minecraft:stone"
XS, ZS = range(2, 7), range(-7, -2)
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def mcdk_test_compost_dust_start():
    """测试函数：铺 5 × 5 的有机肥。"""
    players = serverApi.GetPlayerList()
    if not players or "dust" in _run:
        return {"case": "compost_dust_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    foot = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)))
    run = {"dim": dim, "saved": [], "cells": []}
    info = compFactory.CreateBlockInfo(levelId)
    missing = []
    for index, (dx, dz) in enumerate((dx, dz) for dx in XS for dz in ZS):
        pos = (foot[0] + dx, foot[1], foot[2] + dz)
        name = COMPOST_STAGES[index % len(COMPOST_STAGES)]
        for cell, block in (((pos[0], pos[1] - 1, pos[2]), STONE), (pos, name)):
            run["saved"].append((cell, SceneUndo.snapshot(cell, dim)))
            info.SetBlockNew(cell, {"name": block}, 0, dim)
            if _block(cell, dim)["name"] != block:
                missing.append((cell, block, _block(cell, dim)["name"]))
        run["cells"].append(pos)
    _run["dust"] = run
    if missing:
        failed = mcdk_test_compost_dust_collect()["not_restored"]
        return {"case": "compost_dust_start", "ok": False, "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）", "missing": missing,
                "not_restored": failed}
    return {"case": "compost_dust_start", "ok": True, "cells": len(run["cells"]), "corner": run["cells"][0]}


def mcdk_test_compost_dust_collect():
    """测试函数：换回原来的方块。"""
    run = _run.pop("dust", None)
    if not run:
        return {"case": "compost_dust_collect", "ok": False, "error": "not started"}
    return {"case": "compost_dust_collect", "ok": True, "not_restored": SceneUndo.restore(run["saved"], run["dim"])}
