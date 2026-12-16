# -*- coding: utf-8 -*-
"""McdkDevicesTest - 设备接口 ext.devices 的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。在第一个玩家脚边 +z 6 那一行、+x 2 起隔三格摆四台设备（下面一层是热源或石头，上面一格清成空气，原来的方块记着，clean 放回去）：
    pot      厨锅，下面岩浆块          board    砧板，下面石头
    skillet  煎锅，下面岩浆块          stove    炉灶，下面石头
执行者是一个盔甲架（minecraft:armor_stand：活着、不会走开），摆在这一行前面一格的正中，离每台设备都不到 7 格。三步：
    from arrisFarmersDelightScripts.Server.Debug import McdkDevicesTest as T
    return T.mcdk_test_devices_start()      # 摆好、逐个动作做一遍并核对（放料、切菜、原因码、simulate、view、isHeated、门）；约 12 秒后调 collect
    return T.mcdk_test_devices_collect()    # 取番茄酱（经验）、煎锅煎出来了、炉灶在烤；之后调 clean
    return T.mcdk_test_devices_clean()      # 拆掉四台设备、放回原来的方块、删执行者和这一片新掉出来的东西
每一步返回 {"case", "ok", "checks": {项: {"ok", ...读到的}}}，ok 是全部项都过。番茄酱每份 5 秒，两份要 10 秒；煎锅一件 6 秒；炉灶一件 30 秒，collect 时还在烤。
board_recipes：同一样原料按工具分两条砧板配方（能力 cutting_by_tool）时砧板的 view 两条都列——主包自己的配方里没有这种，现场用 ext.recipes 给卷心菜
登记一条镐切的（id mcdktest:cutting/cabbage_by_pickaxe），读完就删。
"""
import math
import time

from ..Helpers.Engine import compFactory, levelId, serverApi, System, DestroyEntity, GetBlockEntityData, GetEngineTypeStr
from ...Api.ExtensionApi.Facade import getExtensionApi

ROW_Z, FIRST_X, GAP = 6, 2, 3
STONE, MAGMA, AIR = "minecraft:stone", "minecraft:magma", "minecraft:air"
DEVICES = (("pot", "arris:cooking_pot", MAGMA), ("board", "arris:cutting_board", STONE), ("skillet", "arris:skillet", MAGMA),
           ("stove", "arris:stove", STONE))
TOMATO, BOWL, SAUCE, CABBAGE, BEEF, KNIFE = "arris:tomato", "minecraft:bowl", "arris:tomato_sauce", "arris:cabbage", "minecraft:beef", "arris:iron_knife"
PICKAXE_ID = "mcdktest:cutting/cabbage_by_pickaxe"     # board_recipes 现场登记的第二条：卷心菜用镐切（主包那条是刀切，工具不重）
PICKAXE_CABBAGE = {"type": "farmersdelight:cutting", "ingredients": [{"item": CABBAGE}], "tool": {"tag": "minecraft:pickaxes"},
                   "result": [{"item": "arris:cabbage_leaf", "count": 1}]}
_run = {}


def _item(name, count=1, **extra):
    found = {"newItemName": name, "newAuxValue": 0, "count": count}
    found.update(extra)
    return found


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _items(area, dim):
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, area[0], area[1], dim) or []
    return set(entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item")


def _check(checks, name, ok, **seen):
    seen["ok"] = bool(ok)
    checks[name] = seen
    return ok


def _devices():
    return getExtensionApi("server").devices


def _build(run):
    """摆四台设备（下面一层、上面一格也摆），返回没摆上的格子。"""
    missing = []
    for index, (label, name, below) in enumerate(DEVICES):
        base = run["base"]
        pos = (base[0] + FIRST_X + GAP * index, base[1], base[2] + ROW_Z)
        run["cells"][label] = pos
        for cell, block in (((pos[0], pos[1] + 1, pos[2]), AIR), ((pos[0], pos[1] - 1, pos[2]), below), (pos, name)):
            run["saved"].append((cell, _block(cell, run["dim"])))
            compFactory.CreateBlockInfo(levelId).SetBlockNew(cell, {"name": block}, 0, run["dim"])
            if _block(cell, run["dim"])["name"] != block:
                missing.append((label, cell, block, _block(cell, run["dim"])["name"]))
    return missing


def _startChecks(run):
    devices, maid, dim, cells, checks = _devices(), run["maid"], run["dim"], run["cells"], {}
    ext = getExtensionApi("server")
    _check(checks, "capabilities", all(ext.hasCapability(name) for name in ("device_state_query", "device_intents", "heat_query")))
    blocks = devices.blocks()
    _check(checks, "blocks", blocks and "arris:stove_extinguish" in blocks["stove"], blocks=blocks)
    heated = (devices.isHeated(cells["pot"], dim), devices.isHeated(cells["board"], dim))
    _check(checks, "is_heated", heated == (True, False), got=heated)
    pot = cells["pot"]
    puts = [devices.insert(maid, pot, dim, "pot.ingredient", item=_item(TOMATO, 2), count=2) for _ in range(2)]
    puts.append(devices.insert(maid, pot, dim, "pot.container", item=_item(BOWL, 2), count=2))
    view = devices.view(pot, dim) or {}
    cooking = view.get("cooking") or {}
    _check(checks, "pot_insert", [answer["moved"] for answer in puts] == [2, 2, 2] and (cooking.get("result") or {}).get("newItemName") == SAUCE,
           answers=puts, cooking=cooking, heated=view.get("heated"))
    sim = devices.insert(maid, pot, dim, "pot.ingredient", item=_item(BEEF), simulate=True)
    _check(checks, "pot_simulate", sim["ok"] and (devices.view(pot, dim) or {}).get("inputs", [None] * 3)[2] is None, answer=sim)
    board = cells["board"]
    put = devices.insert(maid, board, dim, "board.item", item=_item(CABBAGE, 2), count=2)
    refused = devices.insert(maid, board, dim, "board.item", item=_item("minecraft:stick"))
    cut = devices.operate(maid, board, dim, "board.cut", item=_item(KNIFE, durability=200))
    wrongTool = devices.operate(maid, board, dim, "board.cut", item=_item("minecraft:stick"))
    left = ((devices.view(board, dim) or {}).get("item") or {}).get("count")
    _check(checks, "board", put["moved"] == 2 and refused["error"] == "no_recipe" and cut["ok"] and cut["result"] == "cut"
           and [(i["newItemName"], i["count"]) for i in cut["items"]] == [("arris:cabbage_leaf", 2)] and left == 1
           and wrongTool["error"] == "need_tool" and bool(wrongTool["said"]),
           put=put, refused=refused, cut=cut, wrong_tool=wrongTool, left=left)
    pan = cells["skillet"]
    fried = devices.insert(maid, pan, dim, "skillet.item", item=_item(BEEF, 2), count=2)
    stick = devices.insert(maid, pan, dim, "skillet.item", item=_item("minecraft:stick"))
    panView = devices.view(pan, dim) or {}
    _check(checks, "skillet", fried["moved"] == 2 and stick["error"] == "wrong_item" and (panView.get("result") or {}).get("newItemName")
           == "minecraft:cooked_beef", fried=fried, stick=stick, view=panView)
    stove = cells["stove"]
    grill = devices.insert(maid, stove, dim, "stove.item", item=_item(BEEF, 3), count=3)
    _check(checks, "stove", grill["moved"] == 3 and (devices.view(stove, dim) or {}).get("free") == 3, answer=grill, view=devices.view(stove, dim))
    _boardRecipesCheck(run, checks)
    _gateChecks(run, checks)
    return checks


def _boardRecipesCheck(run, checks):
    """砧板上还剩 1 个卷心菜（上面切过一刀）：现场登记一条镐切的（主包那条是刀切），view 的 recipes 两条都列、recipe 还是第一条（主包的），
    读完删掉那条、再看只剩主包的。"""
    recipes, board, dim = getExtensionApi("server").recipes, run["cells"]["board"], run["dim"]
    added = recipes.registerFromJson(PICKAXE_CABBAGE, PICKAXE_ID)
    try:
        view = _devices().view(board, dim) or {}
    finally:
        removed = recipes.removeRecipe(PICKAXE_ID) if added.get("ok") else {}
    ids = [one.get("id") for one in view.get("recipes") or ()]
    after = [one.get("id") for one in (_devices().view(board, dim) or {}).get("recipes") or ()]
    _check(checks, "board_recipes", added.get("ok") and len(ids) == 2 and ids[1] == PICKAXE_ID and (view.get("recipe") or {}).get("id") == ids[0]
           and after == ids[:1] and removed.get("ok"), added=added, ids=ids, after=after, removed=removed)


def _gateChecks(run, checks):
    """denied（不存在的实体）、too_far（把盔甲架挪到 10 格外再挪回来）、bad_action、bad_args。"""
    devices, maid, dim, pot = _devices(), run["maid"], run["dim"], run["cells"]["pot"]
    ghost = devices.insert("-1", pot, dim, "pot.ingredient", item=_item(TOMATO))
    wrong = devices.insert(maid, pot, dim, "board.item", item=_item(TOMATO))
    bad = devices.insert(maid, pot, dim, "pot.ingredient", item=_item(TOMATO), count=0)
    where = compFactory.CreatePos(maid).GetFootPos()
    compFactory.CreatePos(maid).SetFootPos((where[0], where[1], where[2] - 10))
    far = devices.insert(maid, pot, dim, "pot.ingredient", item=_item(TOMATO))
    compFactory.CreatePos(maid).SetFootPos(where)
    _check(checks, "gates", (ghost["error"], wrong["error"], bad["error"], far["error"]) == ("denied", "bad_action", "bad_args", "too_far"),
           got=(ghost["error"], wrong["error"], bad["error"], far["error"]))


def mcdk_test_devices_start():
    """测试函数：摆四台设备和执行者，逐个动作做一遍；约 12 秒后调 collect。"""
    players = serverApi.GetPlayerList()
    if not players or "devices" in _run:
        return {"case": "devices_start", "ok": False, "error": "no player" if not players else "already running"}
    x, y, z = compFactory.CreatePos(players[0]).GetFootPos()
    dim = compFactory.CreateDimension(players[0]).GetEntityDimensionId()
    base = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)))
    run = _run["devices"] = {"dim": dim, "base": base, "cells": {}, "saved": [], "started": time.time(),
                             "area": ((base[0], base[1] - 2, base[2] + ROW_Z - 3), (base[0] + FIRST_X + GAP * 4, base[1] + 3, base[2] + ROW_Z + 3))}
    run["items"] = _items(run["area"], dim)
    missing = _build(run)
    run["maid"] = System.CreateEngineEntityByTypeStr("minecraft:armor_stand", (base[0] + FIRST_X + GAP * 1.5 + 0.5, base[1], base[2] + ROW_Z - 1.5),
                                                     (0, 0), dim)
    if missing or not run["maid"]:
        return dict(mcdk_test_devices_clean(), case="devices_start", ok=False, missing=missing, maid=run["maid"],
                    error="场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）")
    checks = _startChecks(run)
    return {"case": "devices_start", "ok": all(check["ok"] for check in checks.values()), "checks": checks, "cells": run["cells"],
            "collect_after_seconds": 12}


def mcdk_test_devices_collect():
    """测试函数：取锅里的番茄酱（两份、带经验）、煎锅煎出来了、炉灶上三件还在烤；之后调 clean。"""
    run = _run.get("devices")
    if not run:
        return {"case": "devices_collect", "ok": False, "error": "not started"}
    devices, maid, dim, cells, checks = _devices(), run["maid"], run["dim"], run["cells"], {}
    seconds = round(time.time() - run["started"], 1)
    peek = devices.extract(maid, cells["pot"], dim, "pot.output", simulate=True)
    taken = devices.extract(maid, cells["pot"], dim, "pot.output")
    again = devices.extract(maid, cells["pot"], dim, "pot.output")
    _check(checks, "pot_output", taken["ok"] and [(i["newItemName"], i["count"]) for i in taken["items"]] == [(SAUCE, 2)]
           and taken["experience"] in (0.0, 1.0) and abs(peek["experience"] - 0.7) < 1e-6 and again["error"] == "empty",
           simulate=peek, taken=taken, again=again, seconds=seconds)
    pan = devices.view(cells["skillet"], dim) or {}
    cooked = [entityId for entityId in _items(run["area"], dim) - run["items"]
              if (compFactory.CreateItem(levelId).GetDroppedItem(entityId) or {}).get("newItemName") == "minecraft:cooked_beef"]
    _check(checks, "skillet_fried", (pan.get("item") is None or pan["item"]["count"] < 2) and cooked, view=pan, cooked=len(cooked))
    stove = devices.view(cells["stove"], dim) or {}
    remaining = [slot["remaining"] for slot in stove.get("slots", []) if slot["item"]]
    _check(checks, "stove_grilling", len(remaining) == 3 and all(0 < value < 30 for value in remaining), remaining=remaining)
    return {"case": "devices_collect", "ok": all(check["ok"] for check in checks.values()), "checks": checks}


def mcdk_test_devices_clean():
    """测试函数：清空四台设备（不让拆的时候掉东西）、放回原来的方块、删执行者和这一片新掉出来的东西。"""
    run = _run.pop("devices", None)
    if not run:
        return {"case": "devices_clean", "ok": False, "error": "not started"}
    dim = run["dim"]
    for label, pos in run["cells"].items():
        data = GetBlockEntityData(dim, pos)
        if data and label == "board":
            data["cuttingDict"] = None
        elif data and label == "skillet":
            data["cookingDict"] = None
        elif data and label == "stove":
            for index in range(6):
                data[str(index)] = {"itemDict": None, "cookTimer": 30}
        elif label == "pot":
            for slot in range(9):
                compFactory.CreateItem(levelId).SpawnItemToContainer({}, slot, pos, dim)
    for pos, block in reversed(run["saved"]):
        compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": block["name"], "aux": block["aux"]}, 0, dim)
    if run.get("maid"):
        DestroyEntity(run["maid"])
    dropped = _items(run["area"], dim) - run["items"]
    for entityId in dropped:
        DestroyEntity(entityId)
    return {"case": "devices_clean", "ok": True, "restored": len(run["saved"]), "removed_items": len(dropped)}
