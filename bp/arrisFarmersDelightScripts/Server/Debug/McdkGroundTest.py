# -*- coding: utf-8 -*-
"""McdkGroundTest - 野生作物、野生稻、蘑菇菌落放得下放不下的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。对照表 A-082、A-095、A-110（Server/WildCrops.py、Server/MushroomColony.py）。在第一个玩家脚下往 -x 5..23 / -z 7..9
摆一排小场地（原来的方块记着，collect 换回去），白天调（菌落的"亮处"一格靠露天的天空光）：
    from arrisFarmersDelightScripts.Server.Debug import McdkGroundTest as T
    return T.mcdk_test_ground_start()       # 摆场地；当场拿野生胡萝卜点沃土耕地、拿野生稻点水源 / 流水下面的泥土，当场读
    return T.mcdk_test_ground_collect()     # 约 3 秒后（封死的石盒里引擎要先把光算好）：拿菌落物品点三格，当场读，换回原来的方块
start 返回 scene（每格摆没摆上：离玩家 5 个区块以外、进世界头几秒写方块会悄悄失败）、water（两格水的 GetBlockNew / GetBlockStates：
液体深度是不是 liquid_depth，水源是不是 0），basic（几种方块 GetBlockBasicInfo 的 solid、blockLightAbsorption：菌落认"实心渲染的整块"靠它）。
算过的标准（checks）：沃土耕地上的野生胡萝卜放下了；水源里的野生稻放下了、流水（liquid_depth 3）里的没放；collect 里：暗处石头上的菌落放下了，
露天石头上的、暗处玻璃上的没放；light 是三格当时 GetBlockLightLevel 读到的数（暗处要 < 13，露天要 ≥ 13，不是的话那一项不算数，exercised 是 False）。
"""
import time

from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, GetCarriedItem, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD

AIR, STONE, GLASS, DIRT = "minecraft:air", "minecraft:stone", "minecraft:glass", "minecraft:dirt"
UP = 1
COLONY = "arris:brown_mushroom_colony"
BASIC = (STONE, GLASS, "minecraft:oak_leaves", "minecraft:farmland", "minecraft:mud", "minecraft:crafting_table", "minecraft:slime",
         "arris:rich_soil", "arris:carrot_crate", "arris:rich_soil_farmland")
# 每格：离第一个玩家的 x 偏移；z 偏移都是 -8
CELLS = (("carrots_rich_farmland", -6), ("rice_source", -8), ("rice_flowing", -10), ("colony_stone_dark", -14),
         ("colony_stone_open", -18), ("colony_glass_dark", -22))
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _set(pos, block, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, block, 0, dim)


def _scene(cell, pos, dim):
    """这一格的场地：[(坐标, 方块)]；石盒是地面、四面墙和顶（中间那格留空气）。"""
    x, y, z = pos
    below = (x, y - 1, z)
    if cell == "carrots_rich_farmland":
        return [(below, {"name": "arris:rich_soil_farmland"}), (pos, {"name": AIR})]
    if cell.startswith("rice_"):
        water = {"name": "minecraft:water", "aux": 0} if cell == "rice_source" else {"name": "minecraft:flowing_water", "aux": 3}
        return [(below, {"name": DIRT}), (pos, water), ((x, y + 1, z), {"name": AIR})]
    floor = GLASS if cell == "colony_glass_dark" else STONE
    blocks = [(below, {"name": floor}), (pos, {"name": AIR})]
    if cell.endswith("_dark"):
        blocks += [((x + dx, y, z + dz), {"name": STONE}) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        blocks.append(((x, y + 1, z), {"name": STONE}))
    return blocks


def _use(playerId, item, ground):
    SetCarriedItem(playerId, {"newItemName": item, "newAuxValue": 0, "count": 4})
    ResetPlayerUsedCD(playerId)
    return compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(ground, ItemPosType.CARRIED, 0, UP)


def _below(pos):
    return (pos[0], pos[1] - 1, pos[2])


def mcdk_test_ground_start():
    """测试函数：摆场地、放野生胡萝卜和野生稻、读水和方块基本信息；约 3 秒后调 collect。"""
    players = serverApi.GetPlayerList()
    if not players or "ground" in _run:
        return {"case": "ground_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    cells = dict((cell, (int(x) + dx, int(y), int(z) - 8)) for cell, dx in CELLS)
    saved, scene = [], {}
    for cell, pos in sorted(cells.items()):
        blocks = _scene(cell, pos, dim)
        saved += [(where, _block(where, dim)) for where, _new in blocks]
        for where, new in blocks:
            _set(where, new, dim)
        scene[cell] = all(_block(where, dim)["name"] == new["name"] for where, new in blocks)
    hand = GetCarriedItem(playerId, True)
    used = {"carrots_rich_farmland": _use(playerId, "arris:wild_carrots", _below(cells["carrots_rich_farmland"]))}
    states = compFactory.CreateBlockState(levelId)
    water = dict((cell, {"block": _block(cells[cell], dim), "states": states.GetBlockStates(cells[cell], dim)})
                 for cell in ("rice_source", "rice_flowing"))
    for cell in ("rice_source", "rice_flowing"):
        used[cell] = _use(playerId, "arris:wild_rice", _below(cells[cell]))
    SetCarriedItem(playerId, hand or {"newItemName": AIR, "count": 0})
    seen = dict((cell, _block(cells[cell], dim)["name"]) for cell in ("carrots_rich_farmland", "rice_source", "rice_flowing"))
    info = compFactory.CreateBlockInfo(levelId)
    basic = dict((name, dict((key, (info.GetBlockBasicInfo(name) or {}).get(key)) for key in ("solid", "blockLightAbsorption")))
                 for name in BASIC)
    _run["ground"] = {"cells": cells, "dim": dim, "saved": saved, "player": playerId, "started": time.time()}
    checks = {"carrots_on_rich_farmland": seen["carrots_rich_farmland"] == "arris:wild_carrots",
              "rice_in_source": seen["rice_source"] == "arris:wild_rice", "no_rice_in_flowing": seen["rice_flowing"] != "arris:wild_rice"}
    return {"case": "ground_start", "ok": all(scene.values()) and all(checks.values()), "scene": scene, "checks": checks, "used": used,
            "seen": seen, "water": water, "basic": basic, "collect_after_seconds": 3}


def mcdk_test_ground_collect():
    """测试函数：拿菌落物品点三格（暗处石头、露天石头、暗处玻璃），当场读，换回原来的方块。"""
    run = _run.pop("ground", None)
    if not run:
        return {"case": "ground_collect", "ok": False, "error": "not started"}
    dim, cells, playerId = run["dim"], run["cells"], run["player"]
    hand = GetCarriedItem(playerId, True)
    info = compFactory.CreateBlockInfo(levelId)
    colonies = ("colony_stone_dark", "colony_stone_open", "colony_glass_dark")
    light = dict((cell, info.GetBlockLightLevel(cells[cell], dim)) for cell in colonies)
    used = dict((cell, _use(playerId, COLONY, _below(cells[cell]))) for cell in colonies)
    SetCarriedItem(playerId, hand or {"newItemName": AIR, "count": 0})
    seen = dict((cell, _block(cells[cell], dim)["name"]) for cell in colonies)
    checks = {"colony_on_dark_stone": seen["colony_stone_dark"] == COLONY, "no_colony_on_open_stone": seen["colony_stone_open"] != COLONY,
              "no_colony_on_dark_glass": seen["colony_glass_dark"] != COLONY}
    exercised = light["colony_stone_dark"] < 13 and light["colony_glass_dark"] < 13 and light["colony_stone_open"] >= 13
    for pos, block in reversed(run["saved"]):
        _set(pos, {"name": block["name"], "aux": block["aux"]}, dim)
    return {"case": "ground_collect", "ok": all(checks.values()), "exercised": exercised, "checks": checks, "light": light,
            "used": used, "seen": seen, "seconds": round(time.time() - run["started"], 1)}
