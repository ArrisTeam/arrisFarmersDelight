# -*- coding: utf-8 -*-
"""McdkPotNameTest - 改了名的厨锅 / 橱柜 / 篮子放下再拆、名字留不留的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。JE（对照表 B-084、A-185、A-197）：放下时把物品的名字给方块实体，界面标题用它，拆下来的物品带着名字（战利品表
copy_name）。厨锅照做（Server/CookingPotItem：放置前读手里那口锅的名字，方块实体建好时记进 customName，拆的时候 SetCustomName 写回掉出来的锅；
界面标题 CookingPotHost.titleOf）；橱柜、篮子还是引擎 + 战利品表掉，这里只量。在第一个玩家东边 3 格（脚下那层）摆三块石头，玩家主手先后换成
改了名的厨锅、橡木橱柜、竹篮，各用 PlayerUseItemToPos 对着石头的上面用一下（替玩家用手里的东西，引擎的放置照走），放好读一遍，
再 SetBlockNew(位置, 空气, 1, 维度) 带掉落地拆；主手原来的东西放回去：
    from arrisFarmersDelightScripts.Server.Debug import McdkPotNameTest as T
    return T.mcdk_test_pot_name_start()
    return T.mcdk_test_pot_name_collect()     # 约 1 秒后；太早调会说 too early
start 返回每样 placed（放下去那格是不是它）、used（PlayerUseItemToPos 的返回）、set_name（SetCustomName 的返回）。collect 返回每样：
- name_read：GetCustomName 读主手那件给的（官方接口，返回什么类型没量过，原样记下）；
- block_name：厨锅是方块实体数据的 customName；橱柜、篮子是 GetBlockTileEntityWholeCustomData（方块实体的自定义数据，看引擎自己存没存名字）；
- title：厨锅界面的标题（titleOf 按这口锅给的，改过名是 [名字]）；
- drops：拆下来附近的掉落物 [物品名, GetCustomName]（GetDroppedItem 带 userData 读）。
ok 只算厨锅：block_name、title 是名字，掉出来的那口锅叫这个名字。橱柜、篮子的 drops 照实记（2026-12-07 实机：拆下来不带名字）。
界面标题要人看：改了名的橱柜、篮子放下打开，标题是不是名字（引擎自己会不会把物品的名字给箱子的方块实体没量过）。
"""
import time

from ..CookingPotHost import titleOf
from ...dolorContainer.Std.Block.Server import blockKey
from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity, GetBlockEntityData, GetBlockName, GetCarriedItem, \
    GetEngineTypeStr, SetCarriedItem

NAME = "测试锅 Mcdk"
CARRIED, UP, COLLECT_AFTER = 2, 1, 1.0
AIR, STONE, ITEM_ENTITY = "minecraft:air", "minecraft:stone", "minecraft:item"
CASES = (("cooking_pot", "arris:cooking_pot", 0), ("oak_cabinet", "arris:oak_cabinet", 2), ("basket", "arris:basket", -2))
_run = {}


def _text(value):
    """名字换成 utf-8 的字节串再比（py2：引擎可能给 unicode）。"""
    return value.encode("utf-8") if not isinstance(value, (bytes, str)) and value is not None else value


def _put(pos, name, dim, handling=0):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": 0}, handling, dim)


def _drops(pos, dim, playerId):
    """pos 附近的掉落物：[[物品名, 名字, 实体 id]]。"""
    x, y, z = pos
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, (x - 1, y - 1, z - 1), (x + 2, y + 3, z + 2), dim) or []
    out = []
    for entityId in found:
        if GetEngineTypeStr(entityId) == ITEM_ENTITY:
            item = compFactory.CreateItem(levelId).GetDroppedItem(entityId, True) or {}
            out.append([item.get("newItemName"), _text(compFactory.CreateItem(playerId).GetCustomName(item)) if item else None, entityId])
    return out


def _place(run, label, block, dz):
    """主手换成改了名的 block，对着石头的上面用一下；返回这一样的记录。"""
    playerId, dim, (x, y, z) = run["player"], run["dim"], run["origin"]
    ground, pos = (x + 3, y - 1, z + dz), (x + 3, y, z + dz)
    for cell in (ground, pos, (pos[0], pos[1] + 1, pos[2])):
        old = compFactory.CreateBlockInfo(levelId).GetBlockNew(cell, dim) or {}
        run["original"].append((cell, old.get("name") or AIR, old.get("aux") or 0))
    _put(ground, STONE, dim)
    _put(pos, AIR, dim)
    _put((pos[0], pos[1] + 1, pos[2]), AIR, dim)
    item = {"newItemName": block, "newAuxValue": 0, "count": 1}
    named = compFactory.CreateItem(playerId).SetCustomName(item, NAME)
    SetCarriedItem(playerId, item)
    held = GetCarriedItem(playerId, True)
    used = compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(ground, CARRIED, 0, UP)
    row = {"label": label, "block": block, "pos": pos, "set_name": named, "used": used, "placed": GetBlockName(pos, dim) == block,
           "name_read": _text(compFactory.CreateItem(playerId).GetCustomName(held)) if held else None}
    if block == "arris:cooking_pot":
        data = GetBlockEntityData(dim, pos)
        row["block_name"] = _text(data["customName"]) if data else None
        row["title"] = titleOf(blockKey(dim, pos))
    else:
        row["block_name"] = compFactory.CreateBlockInfo(levelId).GetBlockTileEntityWholeCustomData(pos, dim)
    return row


def mcdk_test_pot_name_start():
    """测试函数：三样各放一个、读完带掉落地拆掉（主手原来的东西放回去）。约 1 秒后调 collect。"""
    players = serverApi.GetPlayerList()
    if not players or "name" in _run:
        return {"case": "pot_name_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    if not -64 <= y <= 280:
        return {"case": "pot_name_start", "ok": False, "error": "玩家的高度读出来是 %r（区块还没加载好？）" % (y,)}
    run = {"player": playerId, "dim": compFactory.CreateDimension(playerId).GetEntityDimensionId(), "origin": (int(x), int(y + 0.001), int(z)),
           "original": [], "started": time.time(), "hand": GetCarriedItem(playerId, True)}
    _run["name"] = run
    run["rows"] = [_place(run, label, block, dz) for label, block, dz in CASES]
    SetCarriedItem(playerId, run["hand"] or {})
    for row in run["rows"]:
        if row["placed"]:
            _put(row["pos"], AIR, run["dim"], 1)
    rows = [dict((key, row[key]) for key in ("label", "placed", "used", "set_name")) for row in run["rows"]]
    return {"case": "pot_name_start", "ok": all(row["placed"] for row in run["rows"]), "rows": rows, "collect_after_seconds": COLLECT_AFTER}


def mcdk_test_pot_name_collect():
    """测试函数：读拆下来的掉落物、删掉、放回原来的方块。"""
    run = _run.get("name")
    if run is None:
        return {"case": "pot_name_collect", "ok": False, "error": "not started"}
    if time.time() - run["started"] < COLLECT_AFTER:
        return {"case": "pot_name_collect", "ok": False, "error": "too early"}
    del _run["name"]
    for row in run["rows"]:
        drops = _drops(row["pos"], run["dim"], run["player"])
        row["drops"] = [entry[:2] for entry in drops]
        for entry in drops:
            DestroyEntity(entry[2])
    for pos, name, aux in sorted(run["original"], key=lambda entry: -entry[0][1]):
        compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": aux}, 0, run["dim"])
    pot = run["rows"][0]
    ok = pot["block_name"] == NAME and pot["title"] == [NAME] and [NAME] == [name for item, name in pot["drops"] if item == pot["block"]]
    return {"case": "pot_name_collect", "ok": ok, "rows": run["rows"]}
