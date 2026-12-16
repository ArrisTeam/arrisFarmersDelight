# -*- coding: utf-8 -*-
"""McdkBaleFallTest - 摔在稻草捆、稻米捆上的减伤（对照表 A-159）的游戏内自检，石头作对照（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。tests/test_bale_fall.py 管规则和 JSON，这里看引擎：
    from arrisFarmersDelightScripts.Server.Debug import McdkBaleFallTest as T
    return T.mcdk_test_bale_fall_start()
    return T.mcdk_test_bale_fall_collect()     # 约 11 秒后；太早调说 too early，什么都不动
start：第一个玩家头顶上方 30 格、往东 6 格起摆三格（稻草捆、稻米捆、石头，各隔 4 格），not_placed 是没摆上的（区块没加载好就是它）；
改成生存模式、收掉飞行、回满血，1 秒后把玩家放到第一格正上方 10 格（脚底离方块顶 10 格）摔下去，每 3 秒记一次掉了几点血、回满血、换下一格；
最后改回创造、放回原处、三格放回原来的方块。
collect 返回：damage {方块: 掉了几点血}；ok：石头掉 S 点（引擎 ceil(距离 − 3)，10 格该是 7 上下）而且大于 0，两种捆都掉 JE 的数：
摔的距离 d 满足 S = ceil(d − 3)，JE 的 ceil((d − 3) × 0.2) 落在 [ceil((S − 1) × 0.2) 的下一个整数起, ceil(S × 0.2)] 里（S = 7 时就是 2，石头的 20% 向上取整）。
另外照实列出：armor（身上的盔甲，带摔落保护的会少掉）、fall_damage（游戏规则，关了全是 0）、health_max；
not_restored：三格里没放回去的（SceneUndo，不影响 ok；start 没摆全、还原了的那次也有）。
"""
import math

from . import SceneUndo
from ..Helpers.Engine import compFactory, levelId, serverApi

FALLS = ("arris:straw_bale", "arris:rice_bale", "minecraft:stone")
HEIGHT, ABOVE, EAST, GAP = 10, 30, 6, 4
FIRST, EACH = 1.0, 3.0
_run = {}


def _enum():
    return serverApi.GetMinecraftEnum()


def _put(pos, name, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": 0}, 0, dim)


def _heal(playerId):
    attr = compFactory.CreateAttr(playerId)
    top = attr.GetAttrMaxValue(_enum().AttrType.HEALTH)
    attr.SetAttrValue(_enum().AttrType.HEALTH, top)
    return top


def _drop(k):
    """把玩家放到第 k 格正上方 HEIGHT 格，EACH 秒后记血。"""
    run = _run.get("bale")
    playerId, (x, y, z) = run["player"], run["cells"][k]
    run["before"][FALLS[k]] = _heal(playerId)
    compFactory.CreateActorMotion(playerId).SetPlayerMotion((0.0, 0.0, 0.0))
    compFactory.CreatePos(playerId).SetFootPos((x + 0.5, y + 1 + HEIGHT, z + 0.5))
    compFactory.CreateGame(levelId).AddTimer(EACH, _record, k)


def _record(k):
    run = _run.get("bale")
    playerId = run["player"]
    run["damage"][FALLS[k]] = round(run["before"][FALLS[k]] - compFactory.CreateAttr(playerId).GetAttrValue(_enum().AttrType.HEALTH), 3)
    if k + 1 < len(FALLS):
        _drop(k + 1)
        return
    _heal(playerId)
    compFactory.CreatePlayer(playerId).SetPlayerGameType(1)
    compFactory.CreatePos(playerId).SetFootPos(run["home"])
    run["not_restored"] = SceneUndo.restore(run["original"], run["dim"], inOrder=True)
    run["done"] = True


def mcdk_test_bale_fall_start():
    players = serverApi.GetPlayerList()
    playerId = players[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    home = compFactory.CreatePos(playerId).GetFootPos()
    x, y, z = int(math.floor(home[0])), int(math.floor(home[1])) + ABOVE, int(math.floor(home[2]))
    cells = [(x + EAST + GAP * k, y, z) for k in range(len(FALLS))]
    original = [(pos, SceneUndo.snapshot(pos, dim)) for pos in cells]
    notPlaced = []
    for pos, name in zip(cells, FALLS):
        _put(pos, name, dim)
        if (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") != name:
            notPlaced.append((pos, name))
    if notPlaced:
        return {"case": "bale_fall_start", "ok": False, "not_placed": notPlaced, "not_restored": SceneUndo.restore(original, dim, inOrder=True)}
    compFactory.CreatePlayer(playerId).SetPlayerGameType(0)
    compFactory.CreateFly(playerId).ChangePlayerFlyState(False)
    armor = [(item or {}).get("newItemName") for item in compFactory.CreateItem(playerId).GetPlayerAllItems(_enum().ItemPosType.ARMOR, True) or []]
    _run["bale"] = {"player": playerId, "dim": dim, "home": tuple(home), "cells": cells, "original": original, "before": {}, "damage": {},
                    "armor": armor, "done": False}
    compFactory.CreateGame(levelId).AddTimer(FIRST, _drop, 0)
    return {"case": "bale_fall_start", "ok": True, "cells": cells, "not_placed": [], "collect_after": FIRST + EACH * len(FALLS) + 1}


def mcdk_test_bale_fall_collect():
    run = _run.get("bale")
    if run is None:
        return {"case": "bale_fall", "ok": False, "error": "先调 mcdk_test_bale_fall_start"}
    if not run["done"]:
        return {"case": "bale_fall", "ok": False, "error": "too early", "damage": run["damage"]}
    _run.pop("bale")
    stone = run["damage"]["minecraft:stone"]
    low, high = int(math.floor((stone - 1) * 0.2)) + 1, int(math.ceil(stone * 0.2))
    bales = [run["damage"][name] for name in FALLS[:2]]
    rules = compFactory.CreateGame(levelId).GetGameRulesInfoServer() or {}
    return {"case": "bale_fall", "ok": stone > 0 and all(low <= value <= high for value in bales), "damage": run["damage"],
            "expected_bale": [low, high], "health_max": max(run["before"].values()), "armor": run["armor"],
            "fall_damage": (rules.get("option_info") or {}).get("fall_damage"), "not_restored": run["not_restored"]}
