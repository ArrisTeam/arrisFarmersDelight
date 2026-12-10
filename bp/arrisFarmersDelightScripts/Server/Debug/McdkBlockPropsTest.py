# -*- coding: utf-8 -*-
"""McdkBlockPropsTest - 方块 JSON 属性的游戏内自检：活塞、流水、放不放得进水里、选取框 / 碰撞箱、挖掘时间、拆下来物品的 aux（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。tests/test_block_push / water / shapes / tools / drops
管 JSON 照 JE 写了什么，这里看引擎拿这些 JSON 做了什么。在第一个玩家脚下往西 40、往上 20、往南 12 格起摆四排，每排脚下两层石头（沙子这种
会掉的地下面也有东西撑着），原来的方块先记下、collect 时放回去，场景里的掉落物删掉：
    from arrisFarmersDelightScripts.Server.Debug import McdkBlockPropsTest as T
    return T.mcdk_test_blockprops_start()
    return T.mcdk_test_blockprops_collect()     # 约 8 秒后；太早调会说 too early，什么都不动
start 摆好场景（not_placed：没摆上的格子，区块没加载好就是它）；1 秒后的定时器倒水、往橡木橱柜里放一个苹果、拆 aux 那一排。
会弹出掉落物的格子（活塞两边、流水的测试格、拆 aux 的那格，_chamber）六面都罩着玻璃（_walls），掉落物出不去，drops 读得全
（2026-12-09 第一次在游戏里跑时平台 3 格宽、上面敞着，弹出去的掉下平台，同一种方块被推、被冲有时读不到掉落）。
作物在等的几秒里会自己长（2026-12-09 实机：没被推的卷心菜 3 级长到了 4 级），判"还在"、"冲掉了"都按同一种方块算（_alike：名字去掉末尾的数字）。
collect 返回（ok 只算 push、water、shapes、aux 四排；drops、may_place、dig_seconds 只记下来）：
- push：横放的活塞（aux 5，臂伸向西边：2026-12-09 实机，两轮 29 个都是）两边各摆一个同样的方块、各垫着它该有的地（作物是耕地），推过去
  也站得住，碎了只能是 break_on_push。西边：breaks 的（JE PushReaction.DESTROY）该碎，moves 的（石头、JE 是 NORMAL 的地上番茄藤）该被推过去一格；
  东边该还在。side 是活塞臂出现的那边。drops 照实列出西边的掉落物（名字/aux x 数量），对着各自的战利品表看（2026-12-09 实机：作物照没熟 / 熟了的表，
  菌落按年龄，苹果派什么都不掉、也没经脚本多掉一份，盛宴照各阶段的表）。
- water：测试格东边那格倒流水（minecraft:flowing_water aux 0），水只往测试格流。washed 的（JE 被冲掉）该没了、drops 照实列出；
  stays 的该还在：稻苗、野生稻长在水里，原版蛋糕、苹果派是实心的。原版小麦是对照（该冲掉）。
- shapes：GetBlockClip（选取框）、GetBlockCollision（碰撞箱）读回来换成这一格里的像素 (x0, y0, z0, x1, y1, z1)（没给、或者体积是 0 是 None：
  2026-12-09 实机没有碰撞的沙生灌木给的是贴在格子原点、大小 0 的盒子，野生卷心菜给六个 0），和 expected（tests/test_block_shapes 的表）比。
  绳栅栏门 aux 0–3 只记下来（2026-12-09 实机：JSON 写的 0..16 × 7..9 在 aux 1 / 3 转成了 7..9 × 0..16，盒子跟着 direction 转）。
- aux：放成不是缺省方块态（aux 1–3；新格式的橱柜见 BlockPropsCases）的方块，SetBlockNew(位置, 空气, 1, 维度)（带掉落地拆）拆掉：自己的物品至少掉一个、aux 都是 0 才算过；
  橡木橱柜里先放了一个苹果（filled 是 SpawnItemToContainer 的返回），apple_dropped 看箱子里的东西还掉不掉。点着的炉灶（destroy_special）
  这样拆也掉东西（2026-12-09 实机），熄着的掉点着的。原版箱子是对照，只记下来（AUX_RECORDED；2026-12-09 实机放成 aux 3 掉 minecraft:chest/2）。
- may_place（不算进 ok）：MayPlace 问方块放进水源格、空气格行不行（官方文档：写了 netease:water_destory 的"无法摆放在水源和流水方块中"；
  2026-12-09 实机：卷心菜 0 级、帆布地毯水里不行空气行，稻苗 0 级反过来，原版小麦两个都行）。
- dig_seconds（不算进 ok）：GetDestroyTotalTime 空手、拿 JE 标签里的工具各算一次（引擎按公式算的，不是真挖）：加了 netease:tier 的
  砧板、烤鸡（斧）、两种捆（锄）拿对的工具该更快；橡木橱柜（原来就有斧）、原版干草块是对照，米袋（没有 tier）不该变快。
"""
import time

from .BlockPropsCases import AUX, AUX_RECORDED, BREAKS, DIG, DROPS_AS, IN_WATER, PROBES, PUSH, SHAPES, STONE, WASHED, WATER_RIGS
from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity, GetEngineTypeStr

OFFSET, ACT_AFTER, COLLECT_AFTER = (-40, 20, 12), 1.0, 8.0
AIR, GLASS, WATER, FLOW = "minecraft:air", "minecraft:glass", "minecraft:water", "minecraft:flowing_water"
PISTON, ARM, REDSTONE, SIDEWAYS = "minecraft:piston", "minecraft:piston_arm_collision", "minecraft:redstone_block", 5
PUSHED = -1                                     # 横放的活塞 aux 5 的臂伸到 x - 1（西边，2026-12-09 实机）
APPLE = {"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 1}
_FACES = ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0))
_run = {}


def _put(pos, name, dim, aux=0, handling=0):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": aux}, handling, dim)


def _name(pos, dim):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") or AIR


def _alike(name, block):
    """同一种方块：名字去掉末尾的数字一样（卷心菜 3 级、4 级是一种；菌落各年龄本来就是一个名字）。"""
    return name.rstrip("0123456789") == block.rstrip("0123456789")


def _layout(base):
    """[{row, label, block, aux, rest, pos}] 和每排占的格子范围（含脚下两层、玻璃、红石块、上面两格）。"""
    x0, y, z = base
    probes = [(kind, block, 0, kind, ground) for kind in (AIR, WATER) for block, ground in PROBES]
    specs = (("push", PUSH, x0 + 2, 6, z), ("water", WATER_RIGS, x0, 3, z + 4), ("probes", probes, x0 + 3 * len(WATER_RIGS) + 2, 2, z + 4),
             ("shapes", SHAPES, x0, 2, z + 8), ("aux", AUX, x0, 3, z + 11))
    rigs, boxes = [], []
    for row, cases, start, step, rowZ in specs:
        rigs += [{"row": row, "label": case[0], "block": case[1], "aux": case[2], "rest": case[3:], "pos": (start + step * k, y, rowZ)}
                 for k, case in enumerate(cases)]
        boxes.append(((start - 3, y - 2, rowZ - 1), (start + step * len(cases) + 2, y + 2, rowZ + 1)))
    return rigs, boxes


def _chamber(rig):
    """掉落物会弹进去的格子：活塞两边各两格（两层高）、流水的测试格和倒水那格、拆 aux 的那格（两层高）；别的排没有。"""
    x, y, z = rig["pos"]
    if rig["row"] == "push":
        return [(x + side * k, y + h, z) for side in (-1, 1) for k in (1, 2) for h in (0, 1)]
    return {"water": [(x, y, z), (x + 1, y, z)], "aux": [(x, y, z), (x, y + 1, z)]}.get(rig["row"], [])


def _walls(rig):
    """把 _chamber 从四周和上面罩住的玻璃（下面是地；活塞那一格不罩，活塞自己挡着）。"""
    cells = set(_chamber(rig))
    keep = cells | (set([rig["pos"]]) if rig["row"] == "push" else set())
    return sorted(set((x + dx, y + dy, z + dz) for x, y, z in cells for dx, dy, dz in _FACES) - keep)


def _items(low, high, dim):
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, (high[0] + 1, high[1] + 1, high[2] + 1), dim) or []
    return [entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item"]


def _clear(run, dim):
    """记下每排范围里原来的方块（重叠的格子只记一次），清场：脚下两层石头，别的空气。"""
    seen = set()
    for (x0, y0, z0), (x1, y1, z1) in run["boxes"]:
        for pos in [(x, y, z) for y in range(y1, y0 - 1, -1) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1) if (x, y, z) not in seen]:
            seen.add(pos)
            block = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
            run["original"].append((pos, block.get("name") or AIR, block.get("aux") or 0))
            _put(pos, STONE if pos[1] <= y0 + 1 else AIR, dim)


def _build(run, dim):
    """摆：玻璃罩、地、活塞、水、方块，最后给活塞通电。返回没摆上的格子。"""
    failed, rigs = [], run["rigs"]
    for cell in sorted(set(cell for rig in rigs for cell in _walls(rig))):
        _put(cell, GLASS, dim)
    for rig in [rig for rig in rigs if rig["row"] in ("water", "probes")]:
        x, y, z = rig["pos"]
        if rig["row"] == "probes":
            for cell in [(x + dx, y, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1)]:
                _put(cell, GLASS, dim)
        _put((x, y - 1, z), rig["rest"][1], dim)
        _put((x, y, z), WATER if rig["label"] == WATER or rig["block"] in IN_WATER else AIR, dim)
    for rig in [rig for rig in rigs if rig["row"] == "push"]:
        x, y, z = rig["pos"]
        failed += [(x, y, z)] if not _put((x, y, z), PISTON, dim, SIDEWAYS) else []
        for side in (-1, 1):
            _put((x + side, y - 1, z), rig["rest"][1], dim)
            _put((x + 2 * side, y - 1, z), rig["rest"][1], dim)
            failed += [(x + side, y, z)] if not _put((x + side, y, z), rig["block"], dim, rig["aux"]) else []
    for rig in [rig for rig in rigs if rig["row"] in ("water", "shapes", "aux")]:
        failed += [rig["pos"]] if not _put(rig["pos"], rig["block"], dim, rig["aux"]) else []
    for rig in [rig for rig in rigs if rig["row"] == "push"]:
        x, y, z = rig["pos"]
        _put((x, y, z - 1), REDSTONE, dim)
    return failed


def _act():
    """ACT_AFTER 秒后：往测试格边上倒流水，往橡木橱柜里放一个苹果，把 aux 那一排带掉落地拆掉。"""
    run = _run.get("props")
    if run is None:
        return
    dim, rigs = run["dim"], run["rigs"]
    for rig in [rig for rig in rigs if rig["row"] == "water"]:
        x, y, z = rig["pos"]
        _put((x + 1, y, z), FLOW, dim)
    cabinet = [rig["pos"] for rig in rigs if rig["label"] == "oak_cabinet"][0]
    run["filled"] = compFactory.CreateItem(levelId).SpawnItemToContainer(dict(APPLE), 0, cabinet, dim)
    for rig in [rig for rig in rigs if rig["row"] == "aux"]:
        run["broken"][rig["label"]] = _put(rig["pos"], AIR, dim, 0, 1)
    run["acted"] = time.time()


def mcdk_test_blockprops_start():
    """测试函数：摆场景、当场核对；ACT_AFTER 秒后的定时器倒水、拆 aux 那一排。约 COLLECT_AFTER 秒后调 collect。"""
    players = serverApi.GetPlayerList()
    if not players or "props" in _run:
        return {"case": "blockprops_start", "ok": False, "error": "no player" if not players else "already running"}
    x, y, z = compFactory.CreatePos(players[0]).GetFootPos()
    if not -64 <= y <= 280:
        return {"case": "blockprops_start", "ok": False, "error": "玩家的高度读出来是 %r（区块还没加载好？）" % (y,)}
    dim = compFactory.CreateDimension(players[0]).GetEntityDimensionId()
    base = (int(x) + OFFSET[0], int(y) + OFFSET[1], int(z) + OFFSET[2])
    rigs, boxes = _layout(base)
    run = {"dim": dim, "rigs": rigs, "boxes": boxes, "original": [], "started": time.time(), "acted": None, "filled": None, "broken": {}}
    _run["props"] = run
    _clear(run, dim)
    failed = _build(run, dim)
    compFactory.CreateGame(levelId).AddTimer(ACT_AFTER, _act)
    return {"case": "blockprops_start", "ok": not failed, "base": base, "dim": dim, "not_placed": failed, "collect_after_seconds": COLLECT_AFTER}


def _drops(x0, x1, pos, dim):
    """x0..x1 这几格（同一行、地面到上面两格）里的掉落物："名字/aux x 数量"。"""
    x, y, z = pos
    itemComp = compFactory.CreateItem(levelId)
    found = [itemComp.GetDroppedItem(entityId) or {} for entityId in _items((x0, y - 1, z - 1), (x1, y + 2, z + 1), dim)]
    return sorted("%s/%s x%s" % (item.get("newItemName"), item.get("newAuxValue"), item.get("count")) for item in found)


def _push(rig, dim):
    (x, y, z), block, expect = rig["pos"], rig["block"], rig["rest"][0]
    sides = dict((side, [_name((x + side, y, z), dim), _name((x + 2 * side, y, z), dim)]) for side in (-1, 1))
    arms = [side for side in (-1, 1) if sides[side][0] == ARM]
    pushed, other = sides[PUSHED], sides[-PUSHED]
    moved = pushed[1] == AIR if expect == BREAKS else _alike(pushed[1], block)
    return {"label": rig["label"], "block": block, "expect": expect, "cells": sides, "side": {-1: "west", 1: "east"}[arms[0]] if arms else None,
            "drops": _drops(min(x + PUSHED, x + 2 * PUSHED), max(x + PUSHED, x + 2 * PUSHED), rig["pos"], dim),
            "ok": pushed[0] == ARM and moved and _alike(other[0], block) and other[1] == AIR}


def _water(rig, dim):
    (x, y, z), block, expect = rig["pos"], rig["block"], rig["rest"][0]
    now = _name((x, y, z), dim)
    return {"label": rig["label"], "block": block, "expect": expect, "now": now, "drops": _drops(x, x + 1, rig["pos"], dim),
            "ok": not _alike(now, block) if expect == WASHED else _alike(now, block)}


def _pixels(box, pos):
    """接口给的盒子（世界坐标）换成这一格里的像素；没给、或者体积是 0（没有碰撞）是 None。"""
    if not box or any(box["max"][axis] <= box["min"][axis] for axis in range(3)):
        return None
    return tuple(int(round((value - pos[axis % 3]) * 16)) for axis, value in enumerate(list(box["min"]) + list(box["max"])))


def _shape(rig, dim):
    info, pos = compFactory.CreateBlockInfo(levelId), rig["pos"]
    found = {"clip": _pixels(info.GetBlockClip(pos, dim), pos), "collision": _pixels(info.GetBlockCollision(pos, dim), pos)}
    result = dict(found, label=rig["label"], block=rig["block"], aux=rig["aux"])
    if rig["rest"][0] is not None:
        expected = {"clip": rig["rest"][0], "collision": rig["rest"][1]}
        result.update(expected=expected, ok=found == expected)
    return result


def _aux(rig, run):
    (x, y, z), block = rig["pos"], rig["block"]
    drops = _drops(x - 1, x + 1, rig["pos"], run["dim"])
    own = [drop for drop in drops if drop.startswith(DROPS_AS.get(block, block) + "/")]
    result = {"label": rig["label"], "block": block, "placed_aux": rig["aux"], "broken": run["broken"].get(rig["label"]), "drops": drops}
    if block not in AUX_RECORDED:
        result["ok"] = bool(own) and all(drop.split("/")[1].startswith("0 ") for drop in own)
    if rig["label"] == "oak_cabinet":
        result.update(filled=run["filled"], apple_dropped=any(drop.startswith("minecraft:apple/") for drop in drops))
    return result


def _restore(run, dim):
    for pos, name, aux in run["original"]:
        _put(pos, name, dim, aux)
    for low, high in run["boxes"]:
        for entityId in _items(low, high, dim):
            DestroyEntity(entityId)


def mcdk_test_blockprops_collect():
    """测试函数：读四排、问 MayPlace 和挖掘时间，然后把场景还原。"""
    run = _run.get("props")
    if run is None:
        return {"case": "blockprops_collect", "ok": False, "error": "not started"}
    if run["acted"] is None or time.time() - run["started"] < COLLECT_AFTER:
        return {"case": "blockprops_collect", "ok": False, "error": "too early", "seconds": round(time.time() - run["started"], 1)}
    del _run["props"]
    dim, rigs, info = run["dim"], run["rigs"], compFactory.CreateBlockInfo(levelId)
    read = {"push": _push, "water": _water, "shapes": _shape}
    result = dict((row, [read[row](rig, dim) for rig in rigs if rig["row"] == row]) for row in read)
    result["aux"] = [_aux(rig, run) for rig in rigs if rig["row"] == "aux"]
    up, mayPlace = serverApi.GetMinecraftEnum().Facing.Up, {}
    for rig in [rig for rig in rigs if rig["row"] == "probes"]:
        mayPlace.setdefault(rig["block"], {})["in_" + rig["label"].split(":")[1]] = info.MayPlace(rig["block"], rig["pos"], up, dim)
    result.update(may_place=mayPlace, case="blockprops_collect", seconds=round(time.time() - run["started"], 1),
                  dig_seconds=dict((block, [info.GetDestroyTotalTime(block, None, None), info.GetDestroyTotalTime(block, tool, None)])
                                   for block, tool in DIG),
                  ok=all(rig.get("ok", True) for row in ("push", "water", "shapes", "aux") for rig in result[row]))
    _restore(run, dim)
    return result
