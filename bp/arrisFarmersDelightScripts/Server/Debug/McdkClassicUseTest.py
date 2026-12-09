# -*- coding: utf-8 -*-
"""McdkClassicUseTest - 经典玩法右键煎锅 / 砧板的几处（对照表 B-117、B-121、B-165）的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。在第一个玩家脚边 +z 33 那一行、+x 3 起隔三格摆（下面一层石头，原来的方块记着，collect 放回去）：
    skillet_stone   一口煎锅：use 一步手拿石头 PlayerUseItemToPos 点它的顶面      JE：提示"不能被烹饪"后 PASS，石头放到锅上面那格（原来被 ret 拦掉）
    skillet_beef    一口煎锅：手拿 3 块生牛肉点它                                JE：3 块进锅、上面那格还是空气
    skillet_bucket  一口煎锅：手拿水桶点它                                        JE：桶只有 use，倒不出来——上面那格没有水、手里还是水桶
    skillet_cool    营火上一口煎锅，锅里一块生牛肉（start 放进去，开始煎）：use 一步把营火换成石头
                    JE：断了热进度每刻退 2（这边每秒退 2 秒），不是一下子回到满——collect 读的计时 ≈ min(起点, use 时的计时 + 2 × 隔了几秒)
    board           一块砧板，板上 5 个卷心菜：use 一步空手点它                    JE：5 个进背包（Inventory.add），不是塞进主手
三步，start 之后等约 3 秒（让 skillet_cool 煎一会儿）再 use，use 之后约 1 秒 collect：
    from arrisFarmersDelightScripts.Server.Debug import McdkClassicUseTest as T
    return T.mcdk_test_classic_use_start()
    return T.mcdk_test_classic_use_use()
    return T.mcdk_test_classic_use_collect()
use 的返回里 used 是每一下 PlayerUseItemToPos 的返回（它走不走 ServerItemUseOnEvent 没量过：skillet_stone 的石头放没放上去就是看这个）。
collect 的返回：cases 里每一项读到的和 ok；skillet_cool 带 timer_at_use / timer_now / seconds / expect；board 带 hand（主手）、slots（背包里多出卷心菜的格子号和数量）。
"""
import math
import time

from .. import Skillet
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, DestroyEntity, GetBlockEntityData, GetCarriedItem, \
    GetEngineTypeStr, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Rules import GrillBlocks

ROW_Z, UP = 33, 1
SKILLET, BOARD, STONE, AIR, CAMPFIRE = "arris:skillet", "arris:cutting_board", "minecraft:stone", "minecraft:air", "minecraft:campfire"
BEEF, CABBAGE = "minecraft:beef", "arris:cabbage"
# (项, x 偏移, 下面那格, 摆的方块, use 时手里拿什么（None 空手）)
CASES = (("skillet_stone", 3, STONE, SKILLET, ("minecraft:stone", 1)), ("skillet_beef", 6, STONE, SKILLET, (BEEF, 3)),
         ("skillet_bucket", 9, STONE, SKILLET, ("minecraft:water_bucket", 1)), ("skillet_cool", 12, CAMPFIRE, SKILLET, None),
         ("board", 15, STONE, BOARD, None))
_run = {}


def _item(name, count=1):
    return {"newItemName": name, "newAuxValue": 0, "count": count}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _items(area, dim):
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, area[0], area[1], dim) or []
    return set(entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item")


def _inventory(playerId):
    return compFactory.CreateItem(playerId).GetPlayerAllItems(ItemPosType.INVENTORY, False) or []


def mcdk_test_classic_use_start():
    """测试函数：摆一排，skillet_cool 的锅里放一块生牛肉开始煎、砧板上放 5 个卷心菜；约 3 秒后调 use。"""
    players = serverApi.GetPlayerList()
    if not players or "classic" in _run:
        return {"case": "classic_use_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)) + ROW_Z)
    run = {"player": playerId, "dim": dim, "hand": GetCarriedItem(playerId, True), "cells": {}, "saved": [], "started": time.time(),
           "area": ((base[0], base[1] - 2, base[2] - 3), (base[0] + 18, base[1] + 3, base[2] + 3))}
    run["items"] = _items(run["area"], dim)
    missing = []
    for case in CASES:
        pos = (base[0] + case[1], base[1], base[2])
        run["cells"][case[0]] = pos
        for cell, name in (((pos[0], pos[1] + 1, pos[2]), AIR), ((pos[0], pos[1] - 1, pos[2]), case[2]), (pos, case[3])):
            run["saved"].append((cell, _block(cell, dim)))
            compFactory.CreateBlockInfo(levelId).SetBlockNew(cell, {"name": name}, 0, dim)
            if _block(cell, dim)["name"] != name:
                missing.append((case[0], cell, name, _block(cell, dim)["name"]))
        data = GetBlockEntityData(dim, pos)
        if case[0] == "skillet_cool" and data:
            data["cookingDict"] = _item(BEEF)
            data["cookTimer"] = Skillet._timerStart(data)
        elif case[0] == "board" and data:
            data["cuttingDict"] = _item(CABBAGE, 5)
    _run["classic"] = run
    if missing:
        _restore(_run.pop("classic"))
        return {"case": "classic_use_start", "ok": False, "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）", "missing": missing}
    return {"case": "classic_use_start", "ok": True, "cells": run["cells"], "use_after_seconds": 3}


def mcdk_test_classic_use_use():
    """测试函数：拿掉 skillet_cool 下面的营火，依次拿东西点各格；约 1 秒后调 collect。"""
    run = _run.get("classic")
    if not run or run.get("used"):
        return {"case": "classic_use_use", "ok": False, "error": "not started" if not run else "already used"}
    dim, playerId = run["dim"], run["player"]
    cool = GetBlockEntityData(dim, run["cells"]["skillet_cool"])
    run["timer_at_use"], run["used_at"] = (cool["cookTimer"] if cool else None), time.time()
    run["heated_at_use"] = cool["heatEnable"] if cool else None
    below = run["cells"]["skillet_cool"]
    compFactory.CreateBlockInfo(levelId).SetBlockNew((below[0], below[1] - 1, below[2]), {"name": STONE}, 0, dim)
    run["inventory_before"] = _inventory(playerId)
    used = {}
    for case in CASES:
        if case[0] == "skillet_cool":
            continue
        SetCarriedItem(playerId, _item(*case[4]) if case[4] else None)
        ResetPlayerUsedCD(playerId)
        used[case[0]] = compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(run["cells"][case[0]], ItemPosType.CARRIED, 0, UP)
        run.setdefault("hands", {})[case[0]] = GetCarriedItem(playerId)
    run["used"] = used
    return {"case": "classic_use_use", "ok": True, "used": used, "timer_at_use": run["timer_at_use"], "heated_at_use": run["heated_at_use"],
            "collect_after_seconds": 1}


def _restore(run):
    for pos, block in reversed(run["saved"]):
        compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": block["name"], "aux": block["aux"]}, 0, run["dim"])
    SetCarriedItem(run["player"], run["hand"])
    for entityId in _items(run["area"], run["dim"]) - run["items"]:
        DestroyEntity(entityId)


def _gained(before, after, name):
    """背包里这种东西多出来的格子：[(格号, 多了几个)]。"""
    gained = []
    for index, item in enumerate(after):
        had = before[index] if index < len(before) else None
        now = item["count"] if item and item.get("newItemName") == name else 0
        was = had["count"] if had and had.get("newItemName") == name else 0
        if now > was:
            gained.append((index, now - was))
    return gained


def mcdk_test_classic_use_collect():
    """测试函数：读各格，还原场地和手上的东西（背包里拿到的卷心菜不收回）。"""
    run = _run.pop("classic", None)
    if not run or not run.get("used"):
        if run:
            _restore(run)
        return {"case": "classic_use_collect", "ok": False, "error": "not started" if not run else "use 没调过，已还原"}
    dim, cells, hands = run["dim"], run["cells"], run.get("hands", {})
    above = lambda label: _block((cells[label][0], cells[label][1] + 1, cells[label][2]), dim)["name"]
    beefPan = (GetBlockEntityData(dim, cells["skillet_beef"]) or {"cookingDict": None})["cookingDict"]
    cool = GetBlockEntityData(dim, cells["skillet_cool"])
    seconds = time.time() - run["used_at"]
    start = Skillet._timerStart(cool) if cool else None
    expect = GrillBlocks.cooledTimer(run["timer_at_use"] - 1.0, seconds, start - 1.0) + 1.0 if cool and run["timer_at_use"] else None
    board = GetBlockEntityData(dim, cells["board"])
    cases = {
        "skillet_stone": {"above": above("skillet_stone"), "ok": above("skillet_stone") == STONE},
        "skillet_beef": {"above": above("skillet_beef"), "pan": beefPan, "ok": above("skillet_beef") == AIR and bool(beefPan) and beefPan["count"] == 3},
        "skillet_bucket": {"above": above("skillet_bucket"), "hand": hands.get("skillet_bucket"),
                           "ok": above("skillet_bucket") == AIR and (hands.get("skillet_bucket") or {}).get("newItemName") == "minecraft:water_bucket"},
        "skillet_cool": {"timer_at_use": run["timer_at_use"], "heated_at_use": run["heated_at_use"], "timer_now": cool["cookTimer"] if cool else None,
                         "heated_now": cool["heatEnable"] if cool else None, "seconds": round(seconds, 2), "expect": expect,
                         "ok": bool(cool) and expect is not None and abs(cool["cookTimer"] - expect) <= 0.6},
        "board": {"left": board["cuttingDict"] if board else None, "hand": hands.get("board"),
                  "slots": _gained(run["inventory_before"], _inventory(run["player"]), CABBAGE)},
    }
    cases["board"]["ok"] = not cases["board"]["left"] and not cases["board"]["hand"] and sum(count for _i, count in cases["board"]["slots"]) == 5
    result = {"case": "classic_use_collect", "ok": all(case["ok"] for case in cases.values()), "cases": cases, "used": run["used"]}
    _restore(run)
    return result
