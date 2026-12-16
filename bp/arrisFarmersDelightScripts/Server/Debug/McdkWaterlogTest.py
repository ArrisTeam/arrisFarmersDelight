# -*- coding: utf-8 -*-
"""McdkWaterlogTest - 篮子、木篮、绳子、安全网、厨锅、砧板、绳栅栏放进水里含水（对照表 A-188、A-208、A-225、B-053、B-158、A-232）的游戏内自检（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。tests/test_block_water.py 管 JSON，这里看引擎：
    from arrisFarmersDelightScripts.Server.Debug import McdkWaterlogTest as T
    return T.mcdk_test_waterlog_start()
    return T.mcdk_test_waterlog_collect()     # 约 3 秒后；太早调说 too early，什么都不动
start：第一个玩家头顶上方 12 格、往东 3 格起一排格子（隔一格），每格的四面和下面是玻璃、格子里一格水源（not_placed 是没摆上的：区块没加载好，
这时什么都不做，摆了的换回去）。每种方块三格：
    *_script   脚本 SetBlockNew 放进水源格（水稻就是这样种进水里的）
    *_engine   手里拿着方块物品，PlayerUseItemToPos 点下面那块玻璃的顶面，引擎自己放（玩家放方块走的就是这一条）；手里原来的东西放完换回去
    *_air      同 engine，只是格子里是空气（对照：放在空气里照样放得下、液体层空着）
放之前让玩家飞着停在这一排中间往南 3 格的地方（离每一格都不远；原来飞不飞记着，collect 照原样）。放完当场读（placed：那一格的方块名；
liquid：GetLiquidBlock 给的液体层方块名，没有是 None），1 秒后拆：*_script 用 SetBlockNew 换成空气（oldBlockHandling 1：照销毁，掉东西），
*_engine、*_air 让玩家拆（PlayerDestoryBlock）。
collect 返回：cells 每一格的 placed / liquid、拆完以后那一格的 after（方块名）。ok：每一格放完是那个方块、液体层是水（minecraft:water），
拆完那一格是水（JE 拆掉含水的方块留下水源）；*_air 放完液体层是空的、拆完是空气。不是的照实记。
收尾：玩家放回原处，摆的方块换回原来的，再把这一排里的掉落物删掉（drops_cleared 是删了几个：厨锅拆掉时脚本掉一口锅、砧板照战利品表掉自己，
别的也照战利品表掉）；not_restored 是没放回去的格子（SceneUndo，不影响 ok；start 没摆全、还原了的那次也有）。
2026-12-10 实机（主会话，3.10.0.467018，没装前置包）：篮子、木篮、绳子、安全网 12 格全过——脚本放、引擎放进水源格，液体层都是 minecraft:water，
拆掉那一格是水；放在空气里的液体层空着、拆完是空气。厨锅、砧板、绳栅栏的 9 格是后加的（同一天写上 netease:water_source），还没在游戏里跑。
"""
import math

from . import SceneUndo
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, DestroyEntity, GetEngineTypeStr

ABOVE, EAST, GAP, NEAR = 12, 3, 2, 3
GLASS, WATER, AIR, ITEM_ENTITY = "minecraft:glass", "minecraft:water", "minecraft:air", "minecraft:item"
BLOCKS = ("arris:basket", "arris:wooden_basket", "arris:rope", "arris:safety_net", "arris:cooking_pot", "arris:cutting_board", "arris:rope_fence")
BREAK_AFTER, COLLECT_AFTER = 1.0, 3.0
_run = {}


def _name(pos, dim):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") or AIR


def _liquid(pos, dim):
    return (compFactory.CreateBlockInfo(levelId).GetLiquidBlock(pos, dim) or {}).get("name")


def _put(pos, name, dim):
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": 0}, 0, dim)


def _cells(origin):
    """[(项, 方块, 怎么放, 位置)]"""
    x0, y, z = origin
    found = []
    for block in BLOCKS:
        for how in ("script", "engine", "air"):
            found.append(("%s_%s" % (block.split(":")[1], how), block, how, (x0 + GAP * len(found), y, z)))
    return found


def _scene(cells):
    scene = []
    for _label, _block, how, (x, y, z) in cells:
        scene += [((x, y - 1, z), GLASS)] + [((x + dx, y, z + dz), GLASS) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        scene.append(((x, y, z), AIR if how == "air" else WATER))
    return scene


def mcdk_test_waterlog_start():
    playerId = serverApi.GetPlayerList()[0]
    home = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    cells = _cells((int(math.floor(home[0])) + EAST, int(math.floor(home[1])) + ABOVE, int(math.floor(home[2]))))
    scene = _scene(cells)
    original = [(pos, SceneUndo.snapshot(pos, dim)) for pos, _wanted in scene]
    for pos, name in scene:
        _put(pos, name, dim)
    notPlaced = [(pos, name) for pos, name in scene if _name(pos, dim) != name]
    if notPlaced:
        return {"case": "waterlog_start", "ok": False, "not_placed": notPlaced[:5], "not_restored": SceneUndo.restore(original, dim, inOrder=True)}
    flying = compFactory.CreateFly(playerId).IsPlayerFlying() is True
    compFactory.CreateFly(playerId).ChangePlayerFlyState(True)
    middle = cells[len(cells) // 2][3]
    compFactory.CreatePos(playerId).SetFootPos((middle[0] + 0.5, middle[1] + 1, middle[2] + NEAR + 0.5))
    item = compFactory.CreateItem(playerId)
    carried = item.GetPlayerItem(ItemPosType.CARRIED, 0, True)
    results = {}
    for label, block, how, pos in cells:
        if how == "script":
            _put(pos, block, dim)
        else:                                                   # engine、air：引擎自己放
            item.SetEntityItem(ItemPosType.CARRIED, {"newItemName": block, "newAuxValue": 0, "count": 1}, 0)
            compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos((pos[0], pos[1] - 1, pos[2]), ItemPosType.CARRIED, 0, 1)
        results[label] = {"placed": _name(pos, dim), "liquid": _liquid(pos, dim)}
    item.SetEntityItem(ItemPosType.CARRIED, carried, 0)
    _run["water"] = {"player": playerId, "dim": dim, "home": tuple(home), "flying": flying, "cells": cells, "results": results,
                     "original": original, "broken": False}
    compFactory.CreateGame(levelId).AddTimer(BREAK_AFTER, _break)
    return {"case": "waterlog_start", "ok": True, "results": results, "collect_after": COLLECT_AFTER}


def _break():
    run = _run.get("water")
    if run is None:
        return
    for _label, _block, how, pos in run["cells"]:
        if how == "script":
            compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": AIR, "aux": 0}, 1, run["dim"])
        else:
            compFactory.CreateBlockInfo(run["player"]).PlayerDestoryBlock(pos, 0, False)
    run["broken"] = True


def _clearDrops(cells, dim):
    """这一排（格子、玻璃、上下各一格）里的掉落物删掉，返回删了几个。"""
    xs, ys, zs = [[cell[3][axis] for cell in cells] for axis in range(3)]
    low, high = (min(xs) - 1, min(ys) - 2, min(zs) - 1), (max(xs) + 2, max(ys) + 3, max(zs) + 2)
    found = [entityId for entityId in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, dim) or []
             if GetEngineTypeStr(entityId) == ITEM_ENTITY]
    for entityId in found:
        DestroyEntity(entityId)
    return len(found)


def mcdk_test_waterlog_collect():
    run = _run.get("water")
    if run is None:
        return {"case": "waterlog", "ok": False, "error": "先调 mcdk_test_waterlog_start"}
    if not run["broken"]:
        return {"case": "waterlog", "ok": False, "error": "too early"}
    _run.pop("water")
    dim, results = run["dim"], run["results"]
    for label, block, how, pos in run["cells"]:
        row = results[label]
        row["after"] = _name(pos, dim)
        if how == "air":
            row["ok"] = row["placed"] == block and row["liquid"] is None and row["after"] == AIR
        else:
            row["ok"] = row["placed"] == block and row["liquid"] == WATER and row["after"] == WATER
    compFactory.CreatePos(run["player"]).SetFootPos(run["home"])
    compFactory.CreateFly(run["player"]).ChangePlayerFlyState(run["flying"])
    failed = SceneUndo.restore(run["original"], dim, inOrder=True)
    cleared = _clearDrops(run["cells"], dim)
    return {"case": "waterlog", "ok": all(row["ok"] for row in results.values()), "cells": results, "drops_cleared": cleared,
            "not_restored": failed}
