# -*- coding: utf-8 -*-
"""McdkSkilletPlaceTest - 煎锅、派放进能替换的方块和水里（对照表 B-108；派同一条，JE 的派也是 BlockItem）的游戏内自检（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。tests/test_skillet_item.py、test_item_to_block.py、
test_replaceable.py 管规则，这里看引擎：
    from arrisFarmersDelightScripts.Server.Debug import McdkSkilletPlaceTest as T
    return T.mcdk_test_skillet_place_start()
    return T.mcdk_test_skillet_place_collect()     # 约 3 秒后；太早调说 too early，什么都不动
start：第一个玩家头顶上方 12 格、往北 3 格起一排格子（隔一格），每格下面一块泥土、四面玻璃，格子里摆好要试的东西（not_placed 是没摆上的：
区块没加载好，这时什么都不做，摆了的换回去），然后照 Server/ItemToBlock 的放法放（直接调 OnPlaceItemAsBlock，煎锅不经潜行那一道；
每一格之前清掉交互冷却、手里换上要放的东西——生存模式下放了会扣它；手里原来的东西放完换回去）：
    water       煎锅，水源格，点下面的泥土               该放进去、液体层是水（煎锅写了 netease:water_source）
    grass       煎锅，短草，点草自己（北面）              该放进草那一格（JE：点到的方块能被替换就放进它那一格）
    snow        煎锅，一层雪（height 0），点下面的泥土     该放进雪那一格
    thick_snow  煎锅，两层雪（height 1），点雪的顶面       该放到雪上面那一格，雪还在
    lava        煎锅，熔岩源，点下面的泥土               该放进去（JE 熔岩能被替换），熔岩没了
    flower      煎锅，虞美人，点下面的泥土               放不进去（花不能被替换），花还在（这一版的方块名是 minecraft:poppy：
                                                      2026-12-10 实机 minecraft:red_flower 用 SetBlockNew 放不上，start 报 not_placed）
    pie_grass   苹果派，短草，点草自己（北面）            该放进草那一格（下面的泥土撑得住它）
    pie_water   苹果派，水源格，点下面的泥土              该放进去、液体层空了（JE 的派不含水，放进去那一格的水就没了；引擎这样做没量过，
                                                      读到水就是和 JE 的出入）
放完当场读（placed：那一格的方块名；liquid：液体层；above：上面那一格）。1 秒后把 water 那一格的煎锅用 SetBlockNew 换成空气（照销毁，掉出煎锅）。
collect 返回 cells：每一格的 placed / liquid / above，water 另有 after（拆完那一格是什么）；ok 是每一格都对（water 还要拆完是水：JE 拆掉含水的方块留下水源）。
收尾：摆的方块换回原来的（换掉煎锅时它掉出自己），然后把这一排里的掉落物删掉（drops_cleared 是删了几个）；not_restored 是没放回去的格子
（SceneUndo，不影响 ok；start 没摆全、还原了的那次也有）。
2026-12-10 实机（主会话，3.10.0.467018，没装前置包）：前六格都对——水：放进去、液体层是水、拆完那一格是水；草：放进草那一格；
一层雪：放进雪那一格；两层雪：放到雪上面、雪还在；熔岩：放进去、熔岩没了；虞美人：没放、花还在。pie_grass、pie_water 是后加的，还没在游戏里跑。
"""
import math

from . import SceneUndo
from .. import ItemToBlock
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, DestroyEntity, GetEngineTypeStr
from ..Helpers.Player import ResetPlayerUsedCD

ABOVE, NORTH, GAP = 12, 3, 2
DIRT, GLASS, WATER, AIR = "minecraft:dirt", "minecraft:glass", "minecraft:water", "minecraft:air"
SKILLET_BLOCK, SKILLET_ITEM = "arris:skillet", "arris:skillet_item"
PIE_BLOCK, PIE_ITEM = "arris:apple_pie", "arris:apple_pie_item"
ITEM_ENTITY = "minecraft:item"
# (项, 手里拿什么, 格子里摆什么, 摆好以后写的方块态, 点哪儿：below 点下面的泥土 / self 点它自己, 点哪一面)
CASES = (("water", SKILLET_ITEM, WATER, None, "below", 1), ("grass", SKILLET_ITEM, "minecraft:short_grass", None, "self", 2),
         ("snow", SKILLET_ITEM, "minecraft:snow_layer", {"height": 0, "covered_bit": False}, "below", 1),
         ("thick_snow", SKILLET_ITEM, "minecraft:snow_layer", {"height": 1, "covered_bit": False}, "self", 1),
         ("lava", SKILLET_ITEM, "minecraft:lava", None, "below", 1), ("flower", SKILLET_ITEM, "minecraft:poppy", None, "below", 1),
         ("pie_grass", PIE_ITEM, "minecraft:short_grass", None, "self", 2), ("pie_water", PIE_ITEM, WATER, None, "below", 1))
BREAK_AFTER, COLLECT_AFTER = 1.0, 3.0
_run = {}


def _info(pos, dim):
    return compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}


def _name(pos, dim):
    return _info(pos, dim).get("name") or AIR


def _liquid(pos, dim):
    return (compFactory.CreateBlockInfo(levelId).GetLiquidBlock(pos, dim) or {}).get("name")


def _put(pos, name, dim, aux=0):
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": aux}, 0, dim)


def _states(pos, dim):
    return compFactory.CreateBlockState(levelId).GetBlockStates(pos, dim) or {}


def _scene(origin):
    x, y, z0 = origin
    cells, scene = [], []
    for k, (label, hand, inside, states, where, face) in enumerate(CASES):
        pos = (x, y, z0 - GAP * k)
        cells.append((label, hand, inside, states, where, face, pos))
        scene += [((pos[0], y - 1, pos[2]), DIRT, 0), ((pos[0], y + 1, pos[2]), AIR, 0)]
        scene += [((pos[0] + dx, y, pos[2] + dz), GLASS, 0) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        scene.append((pos, inside, 0))
    return cells, scene


def mcdk_test_skillet_place_start():
    playerId = serverApi.GetPlayerList()[0]
    home = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    cells, scene = _scene((int(math.floor(home[0])), int(math.floor(home[1])) + ABOVE, int(math.floor(home[2])) - NORTH))
    original = [(pos, SceneUndo.snapshot(pos, dim)) for pos, _name_, _aux in scene]
    for pos, name, aux in scene:
        _put(pos, name, dim, aux)
    for cell in cells:
        states, pos = cell[3], cell[6]
        if states is not None:
            compFactory.CreateBlockState(levelId).SetBlockStates(pos, dict(_states(pos, dim), **states), dim)
    notPlaced = [(pos, name) for pos, name, _aux in scene if _name(pos, dim) != name]
    notPlaced += [(cell[6], cell[3]) for cell in cells
                  if cell[3] is not None and any(_states(cell[6], dim).get(key) != value for key, value in cell[3].items())]
    if notPlaced:
        return {"case": "skillet_place_start", "ok": False, "not_placed": notPlaced[:5], "not_restored": SceneUndo.restore(original, dim, inOrder=True)}
    item = compFactory.CreateItem(playerId)
    carried = item.GetPlayerItem(ItemPosType.CARRIED, 0, True)
    results = {}
    for label, hand, _inside, _states_, where, face, pos in cells:
        item.SetEntityItem(ItemPosType.CARRIED, {"newItemName": hand, "newAuxValue": 0, "count": 1}, 0)
        clicked = (pos[0], pos[1] - 1, pos[2]) if where == "below" else pos
        ResetPlayerUsedCD(playerId)
        ItemToBlock.OnPlaceItemAsBlock({"entityId": playerId, "itemDict": {"newItemName": hand, "newAuxValue": 0, "count": 1},
                                        "blockName": _name(clicked, dim), "x": clicked[0], "y": clicked[1], "z": clicked[2], "face": face,
                                        "dimensionId": dim, "ret": False})
        results[label] = {"placed": _name(pos, dim), "liquid": _liquid(pos, dim), "above": _name((pos[0], pos[1] + 1, pos[2]), dim)}
    item.SetEntityItem(ItemPosType.CARRIED, carried, 0)
    _run["place"] = {"dim": dim, "cells": cells, "results": results, "original": original, "broken": False}
    compFactory.CreateGame(levelId).AddTimer(BREAK_AFTER, _break)
    return {"case": "skillet_place_start", "ok": True, "results": results, "collect_after": COLLECT_AFTER}


def _break():
    run = _run.get("place")
    if run is None:
        return
    for cell in run["cells"]:
        label, pos = cell[0], cell[6]
        if label == "water" and _name(pos, run["dim"]) == SKILLET_BLOCK:
            compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": AIR, "aux": 0}, 1, run["dim"])
    run["broken"] = True


_EXPECTED = {
    "water": lambda row: row["placed"] == SKILLET_BLOCK and row["liquid"] == WATER and row.get("after") == WATER,
    "grass": lambda row: row["placed"] == SKILLET_BLOCK,
    "snow": lambda row: row["placed"] == SKILLET_BLOCK,
    "thick_snow": lambda row: row["placed"] == "minecraft:snow_layer" and row["above"] == SKILLET_BLOCK,
    "lava": lambda row: row["placed"] == SKILLET_BLOCK,
    "flower": lambda row: row["placed"] == "minecraft:poppy" and row["above"] == AIR,
    "pie_grass": lambda row: row["placed"] == PIE_BLOCK,
    "pie_water": lambda row: row["placed"] == PIE_BLOCK and row["liquid"] is None,
}


def _clearDrops(cells, dim):
    """这一排（格子、玻璃、上下各一格）里的掉落物删掉，返回删了几个。"""
    xs, ys, zs = [[cell[6][axis] for cell in cells] for axis in range(3)]
    low, high = (min(xs) - 1, min(ys) - 2, min(zs) - 1), (max(xs) + 2, max(ys) + 3, max(zs) + 2)
    found = [entityId for entityId in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, dim) or []
             if GetEngineTypeStr(entityId) == ITEM_ENTITY]
    for entityId in found:
        DestroyEntity(entityId)
    return len(found)


def mcdk_test_skillet_place_collect():
    run = _run.get("place")
    if run is None:
        return {"case": "skillet_place", "ok": False, "error": "先调 mcdk_test_skillet_place_start"}
    if not run["broken"]:
        return {"case": "skillet_place", "ok": False, "error": "too early"}
    _run.pop("place")
    dim, results = run["dim"], run["results"]
    for cell in run["cells"]:
        label, pos = cell[0], cell[6]
        if label == "water":
            results[label]["after"] = _name(pos, dim)
        results[label]["ok"] = _EXPECTED[label](results[label])
    failed = SceneUndo.restore(run["original"], dim, inOrder=True)
    cleared = _clearDrops(run["cells"], dim)
    return {"case": "skillet_place", "ok": all(row["ok"] for row in results.values()), "cells": results, "drops_cleared": cleared,
            "not_restored": failed}
