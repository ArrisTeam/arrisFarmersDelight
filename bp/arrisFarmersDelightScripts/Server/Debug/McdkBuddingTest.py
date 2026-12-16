# -*- coding: utf-8 -*-
"""McdkBuddingTest - 番茄苗年龄 3 那一级（arris:budding_tomatoes_age3）的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。JE 的 budding_tomatoes 年龄 0-3 四张模型，这边 2026-12-10 补了年龄 3 那一个方块（对照表 A-030，规则 Shared/Rules/CropGrowth
的番茄苗那一族、名字表 names）。新方块、新贴图要完整重启游戏以后再量。在第一个玩家脚边 +z 9 那一行、+x 2 起隔一格摆四格（下面一层湿耕地，
它下面一层石头；原来的方块记着，collect 放回去）：
    stage2   arris:budding_tomatoes_stage2   苗年龄 2：选取框该是 16 × 10 × 16 像素（JE BuddingBushBlock.SHAPE_BY_AGE[2]）
    age3     arris:budding_tomatoes_age3     苗年龄 3：16 × 14 × 16（SHAPE_BY_AGE[3]）
    tomato0  arris:budding_tomatoes_stage3   地上那株番茄藤 0 龄（对照，贴图 2026-12-10 换成了 JE 的 tomatoes_stage0）
    bone     arris:budding_tomatoes_age3     摆好以后直接调 Server/BoneMeal.ApplyBoneMeal（JE BuddingTomatoBlock：年龄 3 + 1..4 > 3，长成番茄藤 0..3 龄）
    from arrisFarmersDelightScripts.Server.Debug import McdkBuddingTest as T
    return T.mcdk_test_budding_start()      # 摆、核对摆上了没有（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）、读回、催 bone
    return T.mcdk_test_budding_collect()    # 截完图以后：放回原来的方块；not_restored 是没放回去的格子（start 没摆上、收回了的那次也有）
start 的返回：cells 里每一格的方块名、选取框（这一格里的像素，GetBlockClip）；bone 是骨粉用没用掉、之后那一格是什么；ok = stage2 / age3 的名字和选取框对、
bone 用掉了且变成 arris:budding_tomatoes_stage3..6 之一。要人看的：age3 那一格是 JE 年龄 3 的样子（比 stage2 高、叶子更密，还没有番茄），
从侧面平视和 stage2、地上 0 龄那株并排比。
2026-12-10 实机（3.10.0.467018，单机，没装前置包，完整重启后）：start ok——stage2 的选取框 16 × 10 × 16、age3 16 × 14 × 16，bone 那一格骨粉以后变成了
arris:budding_tomatoes_stage5；截图里 stage2、age3、地上 0 龄三株并排，age3 比 stage2 高。
"""
import math

from . import SceneUndo
from .. import BoneMeal
from ..Helpers.Engine import compFactory, levelId, serverApi
from ...Shared.Rules import BoardSupport
from ...Shared.Rules.CropGrowth import BUDDING_AGE3

ROW_Z = 9
STONE, FARMLAND, AIR = "minecraft:stone", "minecraft:farmland", "minecraft:air"
TOMATOES = tuple("arris:budding_tomatoes_stage%d" % stage for stage in range(3, 7))
# (项, x 偏移, 摆什么, 期望的选取框（像素）None = 只记)
CELLS = (("stage2", 2, "arris:budding_tomatoes_stage2", (0, 0, 0, 16, 10, 16)), ("age3", 4, BUDDING_AGE3, (0, 0, 0, 16, 14, 16)),
         ("tomato0", 6, "arris:budding_tomatoes_stage3", None), ("bone", 8, BUDDING_AGE3, None))
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _clip(pos, dim):
    box = BoardSupport.boxOf(compFactory.CreateBlockInfo(levelId).GetBlockClip(pos, dim), pos)
    return None if box is None else tuple(int(round(value * 16)) for value in box)


def mcdk_test_budding_start():
    """测试函数：摆四格、读回、催一格。"""
    players = serverApi.GetPlayerList()
    if not players or "budding" in _run:
        return {"case": "budding_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)) + ROW_Z)
    info = compFactory.CreateBlockInfo(levelId)
    run = {"dim": dim, "saved": [], "positions": {}}
    missing = []
    for case, dx, name, _box in CELLS:
        pos = (base[0] + dx, base[1], base[2])
        run["positions"][case] = pos
        for cell, block, aux in (((pos[0], pos[1] - 2, pos[2]), STONE, 0), ((pos[0], pos[1] - 1, pos[2]), FARMLAND, 7), (pos, name, 0)):
            run["saved"].append((cell, SceneUndo.snapshot(cell, dim)))
            info.SetBlockNew(cell, {"name": block, "aux": aux}, 0, dim)
            if _block(cell, dim)["name"] != block:
                missing.append((case, cell, block, _block(cell, dim)["name"]))
    _run["budding"] = run
    if missing:
        failed = mcdk_test_budding_collect()["not_restored"]
        return {"case": "budding_start", "ok": False, "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败；新方块要完整重启）",
                "missing": missing, "not_restored": failed}
    cells = dict((case, {"name": _block(run["positions"][case], dim)["name"], "clip": _clip(run["positions"][case], dim)}) for case, _dx, _n, _b in CELLS)
    bonePos = run["positions"]["bone"]
    used = BoneMeal.ApplyBoneMeal(playerId, {"newItemName": "minecraft:bone_meal", "newAuxValue": 0, "count": 1}, BUDDING_AGE3, bonePos, dim)
    bone = {"used": used, "after": _block(bonePos, dim)["name"]}
    shapes = all(box is None or cells[case]["clip"] == box for case, _dx, _n, box in CELLS)
    names = all(cells[case]["name"] == name for case, _dx, name, _box in CELLS if case != "bone")
    return {"case": "budding_start", "ok": shapes and names and bool(used) and bone["after"] in TOMATOES, "cells": cells, "bone": bone,
            "expect": dict((case, box) for case, _dx, _n, box in CELLS)}


def mcdk_test_budding_collect():
    """测试函数：放回原来的方块。"""
    run = _run.pop("budding", None)
    if not run:
        return {"case": "budding_collect", "ok": False, "error": "not started"}
    return {"case": "budding_collect", "ok": True, "not_restored": SceneUndo.restore(run["saved"], run["dim"])}
