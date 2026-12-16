# -*- coding: utf-8 -*-
"""McdkComposterTest - 原版堆肥桶收农夫乐事的东西：漏斗往里送（对照表 C-122）、右键一下只收一件（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。
一、漏斗（两步，中间等约 6 秒）：
    from arrisFarmersDelightScripts.Server.Debug import McdkComposterTest as T
    return T.mcdk_test_composter_hopper_start()     # 摆场地、核对摆上了没有、往漏斗里放东西
    return T.mcdk_test_composter_hopper_collect()   # 约 6 秒后：读三个堆肥桶的层数、漏斗里还剩几个，还原场地
    第一个玩家头顶上方 30 格摆一排三个空堆肥桶，各自正上方一个朝下的漏斗，漏斗里放 8 个：卷心菜（物品 JSON 写了 netease:compostable）、
    小麦种子（原版的，对照）、野生胡萝卜（方块物品，没有物品 JSON，写不了这个键）。没摆全（方块没放上、漏斗里读不到放进去的）就还原、直接返回 ok False。
    collect 返回每一格：hopper_left（漏斗里还剩几个）、level（堆肥桶的层数）；not_restored：收场没放回去的格子（SceneUndo，不影响 ok；
    start 没摆全、还原了的那次也有）。
    算过的标准（ok）：卷心菜、小麦种子两格漏斗里都少了、堆肥桶都涨了（漏斗每 0.4 秒送一件，6 秒能送完）。野生胡萝卜那格只记不算
    （送不进去、一直 8 个、0 层：引擎的堆肥桶只认物品组件 / 写死的表 / 旧格式的 netease:compostable，见 docs/ARCHITECTURE.md）。
    2026-12-10 主会话实机：ok。卷心菜那格漏斗 8 -> 0、堆肥桶到了 8 层（满、能取）；小麦种子 8 -> 0、1 层；野生胡萝卜 8 个一个没少、0 层（和推断的一样）。
二、右键一下只收一件（一步，当场做完）：
    return T.mcdk_test_composter_click()
    玩家东边 3 格、头顶上方 30 格放一个 1 层的堆肥桶，手里换成 8 个卷心菜，当场切到生存，PlayerUseItemToPos 点 6 下堆肥桶的顶面
    （每下之前清掉交互冷却），每下记手里少了几个、层数涨了几层，点完切回原来的模式、手里的东西换回去、还原那一格。
    卷心菜的物品 JSON 写了 netease:compostable 以后，引擎自己的堆肥桶也认它了：脚本（Server/Storage.py）在方块使用里置了 cancel，
    引擎的那一份就不该再收——收了就是一下扣两个、可能一下涨两层。
    返回 steps [(手里少了几个, 层数涨了几层)]；ok：每下都正好少 1 个、涨 0 或 1 层（到 7 层就不收了，之后的每下少 0 个、涨 0 层也算对）。
    not_restored 同上（那一格没放回去才有东西，不影响 ok）。
    2026-12-10 主会话实机：ok。6 下每下正好少 1 个，层数涨 [0, 1, 0, 0, 1, 0]；返回里的 used 全是 False（PlayerUseItemToPos 返回 False），
    脚本的处理照跑（ServerBlockUseEvent 照来）。
"""
import math

from . import SceneUndo
from ..Helpers.Engine import compFactory, levelId, serverApi, GetCarriedItem, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD

ABOVE = 30
COMPOSTER, HOPPER = "minecraft:composter", "minecraft:hopper"
FILL = "composter_fill_level"
HOPPER_DOWN = 0                        # 漏斗的 aux：facing_direction 0 朝下
CASES = (("cabbage", "arris:cabbage"), ("wheat_seeds", "minecraft:wheat_seeds"), ("wild_carrots", "arris:wild_carrots"))
COUNT, CLICKS, HOPPER_SLOTS = 8, 6, 5
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name") or "minecraft:air", "aux": info.get("aux") or 0}


def _put(pos, name, aux, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": aux}, 0, dim)


def _level(pos, dim):
    return (compFactory.CreateBlockState(levelId).GetBlockStates(pos, dim) or {}).get(FILL)


def _setLevel(pos, level, dim):
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dim) or {}
    states[FILL] = level
    return compFactory.CreateBlockState(levelId).SetBlockStates(pos, states, dim)


def _left(pos, dim):
    item = compFactory.CreateItem(levelId)
    return sum((item.GetContainerItem(pos, slot, dim) or {}).get("count", 0) for slot in range(HOPPER_SLOTS))


def _clearHopper(pos, dim):
    item = compFactory.CreateItem(levelId)
    for slot in range(HOPPER_SLOTS):
        item.SpawnItemToContainer({}, slot, pos, dim)


def _restore(original, dim):
    return SceneUndo.restore(original, dim, inOrder=True)


def _origin(playerId):
    home = compFactory.CreatePos(playerId).GetFootPos()
    return int(math.floor(home[0])), int(math.floor(home[1])) + ABOVE, int(math.floor(home[2]))


def mcdk_test_composter_hopper_start():
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "composter_hopper_start", "ok": False, "error": "no player"}
    playerId = players[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    x, y, z = _origin(playerId)
    cells = [((x + 2 + 3 * k, y, z + 3), (x + 2 + 3 * k, y + 1, z + 3)) for k in range(len(CASES))]
    original = [(pos, SceneUndo.snapshot(pos, dim)) for pair in cells for pos in pair]
    problems = []
    for (key, itemName), (composter, hopper) in zip(CASES, cells):
        _put(composter, COMPOSTER, 0, dim)
        _put(hopper, HOPPER, HOPPER_DOWN, dim)
        if _block(composter, dim)["name"] != COMPOSTER or _block(hopper, dim)["name"] != HOPPER or _level(composter, dim) != 0:
            problems.append((key, "blocks"))
            continue
        compFactory.CreateItem(levelId).SpawnItemToContainer({"itemName": itemName, "auxValue": 0, "count": COUNT}, 0, hopper, dim)
        if _left(hopper, dim) == 0:
            problems.append((key, "hopper"))
    if problems:
        for composter, hopper in cells:
            _clearHopper(hopper, dim)
        return {"case": "composter_hopper_start", "ok": False, "not_placed": problems, "not_restored": _restore(original, dim)}
    _run["hopper"] = {"dim": dim, "cells": cells, "original": original}
    return {"case": "composter_hopper_start", "ok": True, "cells": cells, "collect_after": 6}


def mcdk_test_composter_hopper_collect():
    run = _run.pop("hopper", None)
    if run is None:
        return {"case": "composter_hopper", "ok": False, "error": "先调 mcdk_test_composter_hopper_start"}
    dim, result = run["dim"], {}
    for (key, itemName), (composter, hopper) in zip(CASES, run["cells"]):
        result[key] = {"hopper_left": _left(hopper, dim), "level": _level(composter, dim)}
        _clearHopper(hopper, dim)
    failed = _restore(run["original"], dim)
    fed = [key for key in ("cabbage", "wheat_seeds") if result[key]["hopper_left"] < COUNT and (result[key]["level"] or 0) > 0]
    return {"case": "composter_hopper", "ok": len(fed) == 2, "cells": result, "not_restored": failed}


def mcdk_test_composter_click():
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "composter_click", "ok": False, "error": "no player"}
    playerId = players[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    x, y, z = _origin(playerId)
    pos = (x + 3, y, z)
    original = SceneUndo.snapshot(pos, dim)
    _put(pos, COMPOSTER, 0, dim)
    _setLevel(pos, 1, dim)
    if _block(pos, dim)["name"] != COMPOSTER or _level(pos, dim) != 1:
        return {"case": "composter_click", "ok": False, "not_placed": [pos], "not_restored": _restore([(pos, original)], dim)}
    hand = GetCarriedItem(playerId, True)
    game = compFactory.CreateGame(levelId)
    mode = game.GetPlayerGameType(playerId)
    SetCarriedItem(playerId, {"newItemName": "arris:cabbage", "newAuxValue": 0, "count": COUNT})
    steps, used = [], []
    compFactory.CreatePlayer(playerId).SetPlayerGameType(0)
    try:
        for _ in range(CLICKS):
            ResetPlayerUsedCD(playerId)
            count, level = (GetCarriedItem(playerId) or {}).get("count", 0), _level(pos, dim)
            used.append(compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(pos, serverApi.GetMinecraftEnum().ItemPosType.CARRIED, 0, 1))
            steps.append((count - (GetCarriedItem(playerId) or {}).get("count", 0), _level(pos, dim) - level, level))
    finally:
        compFactory.CreatePlayer(playerId).SetPlayerGameType(mode)
        ResetPlayerUsedCD(playerId)
        SetCarriedItem(playerId, hand or {"newItemName": "minecraft:air", "count": 0})
        failed = _restore([(pos, original)], dim)
    ok = all((took == 1 and rose in (0, 1)) if before < 7 else (took == 0 and rose == 0) for took, rose, before in steps)
    return {"case": "composter_click", "ok": ok, "steps": [step[:2] for step in steps], "used": used, "not_restored": failed}
