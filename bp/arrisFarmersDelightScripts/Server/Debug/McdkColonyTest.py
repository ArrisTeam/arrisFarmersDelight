# -*- coding: utf-8 -*-
"""McdkColonyTest - 蘑菇菌落放下以后是几龄的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。在第一个玩家脚下往 -x 6..9 / -z 4 摆一排四格小场地（每格下面一块地面、上面一格空气；原来的方块记着，collect 换回去）：
1. item_brown / item_red：菌丝上用 CreateBlockInfo(玩家).PlayerUseItemToPos(菌丝, CARRIED, 0, 1) 拿菌落物品放一个（棕色的物品 aux 0、红色的硬给 aux 7）：
   那一格的 arris:growth 该是 7（满龄，JE MushroomColonyItem；Server/MushroomColony.OnMushroomColonyPlaced 在放置事件里改的）；
2. place_colony：菌丝上直接调 Server/MushroomColony.PlaceColony 放一个：growth 2（年龄 0；沃土把蘑菇变成菌落、玩家把蘑菇放到沃土上都走它）；
3. mushroom_on_rich_soil：沃土上拿红蘑菇 PlayerUseItemToPos（玩家把蘑菇放到沃土上：Server/Crops 在 ServerItemUseOnEvent 里换成菌落）。
   上面那一格成了菌落就该是 growth 2、不能是 7；PlayerUseItemToPos 要是没走 ServerItemUseOnEvent，那一格是原版红蘑菇（或者放不下、还是空气），
   这一项照实报 name、不算失败（exercised 是 False）。
start 放完当场读一次（seen：每格的方块名和 growth）；约 3 秒后 collect 再读一遍（看后来有没有被改回去：1、2 摆在菌丝上，不会自己长），
然后换回原来的方块。两次 PlayerUseItemToPos 之前都清一下交互冷却（Helpers.Player.ResetPlayerUsedCD）；手上的东西 start 结束前还原。
    from arrisFarmersDelightScripts.Server.Debug import McdkColonyTest as T
    return T.mcdk_test_colony_start()
    return T.mcdk_test_colony_collect()      # 约 3 秒后
"""
import time

from ..FarmWorld import FarmWorld
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, GetCarriedItem, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ..MushroomColony import PlaceColony
from ...Shared.Rules import ColonyRules

BROWN, RED = "arris:brown_mushroom_colony", "arris:red_mushroom_colony"
MYCELIUM, RICH_SOIL, AIR = "minecraft:mycelium", "arris:rich_soil", "minecraft:air"
UP = 1                                   # Facing：点地面的顶面
# 四格场地离第一个玩家的位置 (x, z)：和别的自检错开（它们多在 +x / +z；McdkBookTest、McdkAnimalsTest 在 -x 2..12 / +z 3）
CELLS = (("item_brown", (-6, -4)), ("item_red", (-7, -4)), ("place_colony", (-8, -4)), ("mushroom_on_rich_soil", (-9, -4)))
_run = {}


def _below(pos):
    return (pos[0], pos[1] - 1, pos[2])


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _set(pos, block, dim):
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, block, 0, dim)


def _look(pos, dim):
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dim) or {}
    return {"name": _block(pos, dim)["name"], "growth": states.get(ColonyRules.GROWTH_STATE)}


def _use(playerId, name, aux, ground):
    SetCarriedItem(playerId, {"newItemName": name, "newAuxValue": aux, "count": 4})
    ResetPlayerUsedCD(playerId)
    return compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(ground, ItemPosType.CARRIED, 0, UP)


def _verdict(seen):
    full = ColonyRules.PLACED_GROWTH
    young = ColonyRules.GROWTH_OF_AGE[0]
    rich = seen["mushroom_on_rich_soil"]
    checks = {"item_brown_full_grown": seen["item_brown"] == {"name": BROWN, "growth": full},
              "item_red_full_grown": seen["item_red"] == {"name": RED, "growth": full},
              "place_colony_age_zero": seen["place_colony"] == {"name": BROWN, "growth": young},
              "mushroom_on_rich_soil_age_zero": rich["name"] != RED or rich["growth"] == young}
    return {"ok": all(checks.values()), "checks": checks, "exercised": rich["name"] == RED}


def mcdk_test_colony_start():
    """测试函数：摆场地、放四个菌落、当场读；约 3 秒后调 collect。"""
    players = serverApi.GetPlayerList()
    if not players or "colony" in _run:
        return {"case": "colony_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    cells = dict((case, (int(x) + dx, int(y), int(z) + dz)) for case, (dx, dz) in CELLS)
    saved = []
    for case, pos in sorted(cells.items()):
        saved += [(_below(pos), _block(_below(pos), dim)), (pos, _block(pos, dim))]
        _set(pos, {"name": AIR}, dim)                                       # 先清上面那格，再换地面（上面的东西不会因为地面变了掉下来）
        _set(_below(pos), {"name": RICH_SOIL if case == "mushroom_on_rich_soil" else MYCELIUM}, dim)
    hand = GetCarriedItem(playerId, True)
    used = {"item_brown": _use(playerId, BROWN, 0, _below(cells["item_brown"])),
            "item_red": _use(playerId, RED, 7, _below(cells["item_red"])),
            "mushroom_on_rich_soil": _use(playerId, "minecraft:red_mushroom", 0, _below(cells["mushroom_on_rich_soil"]))}
    PlaceColony(FarmWorld(dim), cells["place_colony"], BROWN)
    SetCarriedItem(playerId, hand or {"newItemName": AIR, "count": 0})
    seen = dict((case, _look(pos, dim)) for case, pos in cells.items())
    _run["colony"] = {"cells": cells, "dim": dim, "saved": saved, "started": time.time()}
    result = {"case": "colony_start", "used": used, "seen": seen, "collect_after_seconds": 3}
    result.update(_verdict(seen))
    return result


def mcdk_test_colony_collect():
    """测试函数：过一会儿再读一遍，换回原来的方块。"""
    run = _run.pop("colony", None)
    if not run:
        return {"case": "colony_collect", "ok": False, "error": "not started"}
    dim = run["dim"]
    seen = dict((case, _look(pos, dim)) for case, pos in run["cells"].items())
    result = {"case": "colony_collect", "seen": seen, "seconds": round(time.time() - run["started"], 1)}
    result.update(_verdict(seen))
    for pos, block in reversed(run["saved"]):                               # 先换回上面那格，再换地面（菌落不会因为地面变了被打掉）
        _set(pos, {"name": block["name"], "aux": block["aux"]}, dim)
    return result
