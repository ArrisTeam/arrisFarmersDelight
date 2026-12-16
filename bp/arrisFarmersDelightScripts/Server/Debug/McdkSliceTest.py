# -*- coding: utf-8 -*-
"""McdkSliceTest - 刀切蛋糕、切派切下的那一片怎么出来、潜行拿刀切蛋糕的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。对照表 B-250、B-238、B-251（Server/KnifeSlicing.py、Server/FoodBlocks.py，位置和初速的数在 Shared/Rules/Slicing）。
一、切下的那一片（三步，中间各等约 1 秒）：在第一个玩家脚边 +z 25 那一行、+x 3 起隔两格摆（下面一层石头，原来的方块记着）：
    cake0 整个蛋糕 / cake3 吃了 3 口的蛋糕 / candle 插蜡烛的蛋糕 / pie 苹果派
    from arrisFarmersDelightScripts.Server.Debug import McdkSliceTest as T
    return T.mcdk_test_slice_start()      # 摆场地，核对摆上了没有；顺手读吃了 3 口的蛋糕的选取框（clip3）：minX 大于 0.4 就是基岩版也从西边吃起
    return T.mcdk_test_slice_cut()        # 玩家转向正南（yaw 0），手拿铁刀，PlayerUseItemToPos 依次点四格的顶面；当场读新出来的切片的位置和初速
    return T.mcdk_test_slice_collect()    # 再读一次切片的位置（看往哪边飞了），还原场地、手上的东西和朝向
    cut 的返回 slices：每一格新出来的切片 [名字, 位置, 初速]；expect 是 JE 的（蛋糕 (x + 已吃口数 × 0.1, y + 0.2, z + 0.5)、初速 (-0.05, 0, 0)；
    插蜡烛的当已吃 0 口；派在 (x + 0.5, y + 0.3, z + 0.5)、玩家面朝南所以往北飞 (0, 0.05, -0.15)），位置的 y 再加 0.125：GetPos 读的是掉落物实体的中心
    （掉落物高 0.25），生成给的是脚下（2026-12-09 实机：x、z、初速都和 JE 的一样，y 读出来蛋糕 71.325 对生成的 71.2、派 71.425 对 71.3）。
    ok = 每一格只有一片、位置差不过 0.01、初速差不过 0.01；不看 used（2026-12-09 实机：四格的 PlayerUseItemToPos 都回 False，片照样切出来了）。
    2026-12-09 实机：吃了 3 口的蛋糕的 clip3 的 minX 是 0.4375（基岩版的蛋糕也从西边吃起），四格都过了位置以外的项。
二、潜行拿刀右键蛋糕（要人投递 Shift，两步）：
    return T.mcdk_test_slice_sneak_start()   # 玩家脚边正南 2 格（+z 2）摆一个整蛋糕，手里放一把铁刀，玩家转向它（yaw 0、俯 40°）；返回 cake 坐标
    # ……投递：按住 Shift、右键一下、松开 Shift（准星要在蛋糕上）……
    return T.mcdk_test_slice_sneak_collect() # bite_counter（JE：1）、蛋糕旁新出来的切片数（JE：1）；还原
    2026-12-09 实机：拿铁刀潜行投递 Shift + 右键，bite_counter 1、掉 1 片（潜行时 ServerItemUseOnEvent 对原版蛋糕照样来）。
两个 collect（和两个 start 没摆上、还原了的那次）的返回里 not_restored 是没放回去的格子（SceneUndo，不影响 ok）。
"""
import math
import time

from . import SceneUndo
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, DestroyEntity, GetBlockEntityData, GetCarriedItem, \
    GetEngineTypeStr, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Rules import BoardSupport, Slicing

ROW_Z, UP = 25, 1
KNIFE, STONE, CAKE = "arris:iron_knife", "minecraft:stone", "minecraft:cake"
SLICES = ("arris:cake_slice", "arris:apple_pie_slice")
ITEM_CENTER = 0.125                          # GetPos 读掉落物实体的中心：比生成的位置（脚下）高半个掉落物（0.25 高），2026-12-09 实机
# (项, x 偏移, 摆的方块, 蛋糕的已吃口数（派是 None）)
CASES = (("cake0", 3, CAKE, 0), ("cake3", 6, CAKE, 3), ("candle", 9, "minecraft:candle_cake", 0), ("pie", 12, "arris:apple_pie", None))
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _set(pos, name, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name}, 0, dim)


def _items(area, dim):
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, area[0], area[1], dim) or []
    return set(entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item")


def _slices(entityIds):
    found = []
    for entityId in sorted(entityIds):
        item = compFactory.CreateItem(levelId).GetDroppedItem(entityId) or {}
        name = item.get("newItemName") or item.get("itemName")
        if name in SLICES:
            found.append([name, compFactory.CreatePos(entityId).GetPos(), compFactory.CreateActorMotion(entityId).GetMotion(), entityId])
    return found


def _player():
    players = serverApi.GetPlayerList()
    if not players:
        return None, None, None
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    return playerId, (int(math.floor(x)), int(math.floor(y)), int(math.floor(z))), compFactory.CreateDimension(playerId).GetEntityDimensionId()


def _save(run, pos, name):
    run["saved"].append((pos, SceneUndo.snapshot(pos, run["dim"])))
    _set(pos, name, run["dim"])
    return _block(pos, run["dim"])["name"] == name


def _restore(run):
    """放回原来的方块（SceneUndo）、手上的东西和朝向，删掉新掉的东西；返回没放回去的格子。"""
    failed = SceneUndo.restore(run["saved"], run["dim"])
    SetCarriedItem(run["player"], run["hand"])
    compFactory.CreateRot(run["player"]).SetRot(run["rot"])
    for entityId in _items(run["area"], run["dim"]) - run["items"]:
        DestroyEntity(entityId)
    return failed


def _expect(case, pos):
    """[GetPos 该读到的位置, 初速]：JE 生成在哪、初速多少（Shared/Rules/Slicing），位置的 y 加 ITEM_CENTER。"""
    if case[3] is None:
        offset, motion = Slicing.pieSliceDrop(0)                  # 玩家面朝南（Placement.facingOfYaw(0) == 0）
    else:
        offset, motion = Slicing.cakeSliceDrop(case[3])
    at = [pos[axis] + offset[axis] for axis in range(3)]
    return [at[0], at[1] + ITEM_CENTER, at[2]], list(motion)


def _close(got, want, tolerance=0.01):
    return got is not None and all(abs(a - b) <= tolerance for a, b in zip(got, want))


def mcdk_test_slice_start():
    """测试函数：摆四格，核对摆上了没有，读吃了 3 口的蛋糕的选取框；约 1 秒后调 cut。"""
    playerId, base, dim = _player()
    if playerId is None or "slice" in _run:
        return {"case": "slice_start", "ok": False, "error": "no player" if playerId is None else "already running"}
    row = (base[0], base[1], base[2] + ROW_Z)
    run = {"player": playerId, "dim": dim, "hand": GetCarriedItem(playerId, True), "rot": compFactory.CreateRot(playerId).GetRot(),
           "saved": [], "cells": {}, "area": ((row[0], row[1] - 2, row[2] - 3), (row[0] + 16, row[1] + 3, row[2] + 3)), "started": time.time()}
    run["items"] = _items(run["area"], dim)
    missing = []
    for case in CASES:
        pos = (row[0] + case[1], row[1], row[2])
        run["cells"][case[0]] = pos
        if not (_save(run, (pos[0], pos[1] - 1, pos[2]), STONE) and _save(run, pos, case[2])):
            missing.append((case[0], pos, _block(pos, dim)["name"]))
        elif case[3]:
            compFactory.CreateBlockState(levelId).SetBlockStates(pos, {"bite_counter": case[3]}, dim)
        elif case[3] is None and GetBlockEntityData(dim, pos):
            GetBlockEntityData(dim, pos)["blockStatus"] = 0.0
    _run["slice"] = run
    if missing:
        failed = _restore(_run.pop("slice"))
        return {"case": "slice_start", "ok": False, "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）", "missing": missing,
                "not_restored": failed}
    cake3 = run["cells"]["cake3"]
    clip = BoardSupport.boxOf(compFactory.CreateBlockInfo(levelId).GetBlockClip(cake3, dim), cake3)
    states = compFactory.CreateBlockState(levelId).GetBlockStates(cake3, dim)
    return {"case": "slice_start", "ok": True, "cells": run["cells"], "clip3": list(clip) if clip else clip, "states3": states, "cut_after_seconds": 1}


def mcdk_test_slice_cut():
    """测试函数：转向正南、拿铁刀点四格的顶面，当场读新出来的切片；约 1 秒后调 collect。"""
    run = _run.get("slice")
    if not run or run.get("cut"):
        return {"case": "slice_cut", "ok": False, "error": "not started" if not run else "already cut"}
    run["cut"] = {}
    compFactory.CreateRot(run["player"]).SetRot((30.0, 0.0))
    results, ok = {}, True
    for case in CASES:
        pos = run["cells"][case[0]]
        SetCarriedItem(run["player"], {"newItemName": KNIFE, "newAuxValue": 0, "count": 1})
        ResetPlayerUsedCD(run["player"])
        before = _items(run["area"], run["dim"])
        used = compFactory.CreateBlockInfo(run["player"]).PlayerUseItemToPos(pos, ItemPosType.CARRIED, 0, UP)
        slices = _slices(_items(run["area"], run["dim"]) - before)
        run["cut"][case[0]] = [entry[3] for entry in slices]
        wantPos, wantMotion = _expect(case, pos)
        good = len(slices) == 1 and _close(slices[0][1], wantPos) and _close(slices[0][2], wantMotion)
        ok = ok and good
        results[case[0]] = {"used": used, "slices": [entry[:3] for entry in slices], "expect": [wantPos, wantMotion], "ok": good}
    return {"case": "slice_cut", "ok": ok, "cases": results, "collect_after_seconds": 1}


def mcdk_test_slice_collect():
    """测试函数：再读一次切片的位置（往哪边飞了），还原场地、手上的东西、朝向。"""
    run = _run.pop("slice", None)
    if not run:
        return {"case": "slice_collect", "ok": False, "error": "not started"}
    later = {}
    for label, entityIds in (run.get("cut") or {}).items():
        later[label] = [compFactory.CreatePos(entityId).GetPos() for entityId in entityIds]
    failed = _restore(run)
    return {"case": "slice_collect", "ok": True, "positions": later, "seconds": round(time.time() - run["started"], 1), "not_restored": failed}


def mcdk_test_slice_sneak_start():
    """测试函数：正南 2 格摆整蛋糕、手里放铁刀、转向它；之后要人投递 Shift + 右键。"""
    playerId, base, dim = _player()
    if playerId is None or "sneak" in _run:
        return {"case": "slice_sneak_start", "ok": False, "error": "no player" if playerId is None else "already running"}
    cake = (base[0], base[1], base[2] + 2)
    run = {"player": playerId, "dim": dim, "hand": GetCarriedItem(playerId, True), "rot": compFactory.CreateRot(playerId).GetRot(),
           "saved": [], "area": ((cake[0] - 2, cake[1] - 1, cake[2] - 2), (cake[0] + 2, cake[1] + 2, cake[2] + 2)), "cake": cake}
    run["items"] = _items(run["area"], dim)
    built = _save(run, (cake[0], cake[1] - 1, cake[2]), STONE) and _save(run, cake, CAKE)
    _run["sneak"] = run
    if not built:
        return {"case": "slice_sneak_start", "ok": False, "error": "场景没摆上", "not_restored": _restore(_run.pop("sneak"))}
    SetCarriedItem(playerId, {"newItemName": KNIFE, "newAuxValue": 0, "count": 1})
    compFactory.CreateRot(playerId).SetRot((40.0, 0.0))
    return {"case": "slice_sneak_start", "ok": True, "cake": cake, "next": "按住 Shift、右键一下、松开 Shift，然后调 mcdk_test_slice_sneak_collect"}


def mcdk_test_slice_sneak_collect():
    """测试函数：读蛋糕的已吃口数和新出来的切片，还原。"""
    run = _run.pop("sneak", None)
    if not run:
        return {"case": "slice_sneak_collect", "ok": False, "error": "not started"}
    states = compFactory.CreateBlockState(levelId).GetBlockStates(run["cake"], run["dim"]) or {}
    slices = _slices(_items(run["area"], run["dim"]) - run["items"])
    result = {"case": "slice_sneak_collect", "ok": states.get("bite_counter") == 1 and len(slices) == 1, "bite_counter": states.get("bite_counter"),
              "slices": [entry[:3] for entry in slices], "block": _block(run["cake"], run["dim"])}
    result["not_restored"] = _restore(run)
    return result
