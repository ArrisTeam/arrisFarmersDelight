# -*- coding: utf-8 -*-
"""McdkChestLootTest - 宝箱里刀的附魔的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。两件事：
    from arrisFarmersDelightScripts.Server.Debug import McdkChestLootTest as T
    return T.mcdk_test_chest_knives()            # 同步
    return T.mcdk_test_chest_fill_start()
    return T.mcdk_test_chest_fill_collect()      # 约 5 秒后
1. mcdk_test_chest_knives：刀的附魔池（Shared/Data/ChestLoot.KNIFE_ENCHANTS）里每一种魔咒各做一把钻石刀（那种魔咒的最高级），再加一把同时带
   锋利 V 和背刺 III 的；附魔键都由 Shared/Rules/ChestLoot.enchantFields 写（原版魔咒进 enchantData、背刺进 modEnchantData）。
   一把一把发进第一个玩家背包里的同一个空格（SpawnItemToPlayerInv 指定格子），GetPlayerItem(INVENTORY, 格子, True) 读回来，
   看 enchantData / modEnchantData 和发进去的一样不一样（rows 里每一把的 same），读完 SetInvItemNum(格子, 0) 清掉。背包没有空格时报错、什么也不做。
   另一段 engineRefuses：效率 V、精准采集 I、时运 III 各一把（挖掘类魔咒：刀是 sword 型，2026-12-07 实机引擎不让带，所以不在池里），
   该是 spawned False、格子里什么也没有；三把都发不出来 engineRefusesAll 才是 True。哪天引擎放开了这里会报出来：效率、精准采集可以加回池里
   （时运照旧不加：JE 的刀明确不许）。
2. mcdk_test_chest_fill_start / collect：在第一个玩家脚下往 -x 6 / -z 7 放一个箱子，CreateBlockInfo(levelId).SetChestLootTable(箱子, 维度,
   TABLE, False)，再在箱子下面放一个漏斗（直接 GetContainerItem 读不触发生成，漏斗一抽就触发：2026-12-07 实机）。
   start 把 Server/ChestLoot.rollTable 换成一层：照常掷，这张表掷到带背刺的刀为止（最多 ROLL_TRIES 次），掷到的东西照常交给箱子，
   记下交出去的是什么。collect 还原 rollTable，读箱子 27 格和漏斗 5 格（漏斗会往自己里面抽），checks：
   - filled_once：这张表的填充只来了一次；rolled_backstabbing_knife：交出去的里面有带背刺的刀；
   - every_appended_item_arrived：交出去的每样东西都在（同名的数量加起来一样多：引擎会把一叠随机分到几格）；
   - knife_enchants_kept：刀的 enchantData / modEnchantData 和交出去的一样；vanilla_items_kept：原版掷出的东西也在。
   然后清空两个容器、把两格换回原来的方块（SceneUndo；没放回去的列在 not_restored，不影响 ok）。
   start 之后一定要调 collect（不调的话 rollTable 一直是换过的那层，重开游戏才回来）。
"""
import time

from . import SceneUndo
from .. import ChestLoot as ServerChestLoot
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType
from ...Shared.Data import ChestLoot as Data
from ...Shared.Rules import Backstabbing
from ...Shared.Rules import ChestLoot as Rules

KNIFE = "arris:diamond_knife"
# 引擎不让刀（sword 型）带的挖掘类魔咒：效率、精准采集（JE 的刀能上，引擎限制才不在池里）、时运（JE 的刀也不许）
ENGINE_REFUSES = ((15, 5), (16, 1), (18, 3))
TABLE = "loot_tables/chests/bastion_hoglin_stable.json"
ROLL_TRIES = 400
CHEST_OFFSET = (-6, -7)                 # 离第一个玩家的 (x, z)：和别的自检错开
CHEST_SLOTS, HOPPER_SLOTS = 27, 5
AIR = {"newItemName": "minecraft:air", "newAuxValue": 0, "count": 0}
_run = {}
_real = {}


def _player():
    players = serverApi.GetPlayerList()
    return players[0] if players else None


def _enchants(item):
    """物品字典的两种附魔，换成好比的样子：(原版的 ((编号, 等级), ...), 自定义的 ((名字, 等级), ...))，各自排好序。"""
    return tuple(tuple(sorted((entry[0], entry[1]) for entry in (item or {}).get(field) or ()))
                 for field in (Rules.ENCHANT_DATA, Rules.MOD_ENCHANT_DATA))


def _emptySlot(itemComp):
    items = itemComp.GetPlayerAllItems(ItemPosType.INVENTORY, False) or []
    for slot in range(len(items) - 1, -1, -1):            # 从背包最后一格往前找，不占快捷栏
        if not items[slot] or not items[slot].get("count"):
            return slot
    return None


def _sendKnife(itemComp, playerId, slot, picked):
    """发一把带 picked 这几种魔咒的刀进 slot、读回来、清掉那一格；返回一行结果。"""
    sent = dict({"newItemName": KNIFE, "newAuxValue": 0, "count": 1}, **Rules.enchantFields(picked))
    spawned = itemComp.SpawnItemToPlayerInv(sent, playerId, slot)
    got = itemComp.GetPlayerItem(ItemPosType.INVENTORY, slot, True) or {}
    itemComp.SetInvItemNum(slot, 0)
    return {"picked": picked, "spawned": spawned, "got": _enchants(got), "name": got.get("newItemName"),
            "same": got.get("newItemName") == KNIFE and _enchants(got) == _enchants(sent)}


def mcdk_test_chest_knives():
    """测试函数：池里每一种魔咒各做一把刀，发进背包再读回来；引擎不让刀带的三种各发一把，该发不出来。"""
    playerId = _player()
    if playerId is None:
        return {"case": "chest_knives", "ok": False, "error": "no player"}
    itemComp = compFactory.CreateItem(playerId)
    slot = _emptySlot(itemComp)
    if slot is None:
        return {"case": "chest_knives", "ok": False, "error": "背包没有空格"}
    sets = [[entry] for entry in Data.KNIFE_ENCHANTS] + [[(9, 5), (Backstabbing.ENCHANT, Backstabbing.MAX_LEVEL)]]
    rows = [_sendKnife(itemComp, playerId, slot, picked) for picked in sets]
    refused = [_sendKnife(itemComp, playerId, slot, [entry]) for entry in ENGINE_REFUSES]
    refusedAll = all(row["spawned"] is False and row["name"] is None for row in refused)
    left = itemComp.GetPlayerItem(ItemPosType.INVENTORY, slot, True)
    return {"case": "chest_knives", "ok": all(row["same"] for row in rows) and refusedAll and not left, "slot": slot, "rows": rows,
            "engineRefuses": refused, "engineRefusesAll": refusedAll, "slotClearedAfter": not left}


def _copy(items):
    return [dict((key, list(value) if isinstance(value, list) else value) for key, value in item.items()) for item in items]


def _rollForTheTest(key):
    items = _real["rollTable"](key)
    run = _run.get("fill")
    if run is None or key != Rules.tableKey(TABLE):
        return items
    tries = 1
    while not any(Backstabbing.levelOf(item) for item in items) and tries < ROLL_TRIES:
        items, tries = _real["rollTable"](key), tries + 1
    run["handed"].append({"tries": tries, "items": _copy(items)})
    return items


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def mcdk_test_chest_fill_start():
    """测试函数：放箱子、设战利品表、放漏斗；约 5 秒后调 collect（一定要调：它把 rollTable 还原）。"""
    playerId = _player()
    if playerId is None or "fill" in _run:
        return {"case": "chest_fill_start", "ok": False, "error": "no player" if playerId is None else "already running"}
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    chest = (int(x) + CHEST_OFFSET[0], int(y), int(z) + CHEST_OFFSET[1])
    hopper = (chest[0], chest[1] - 1, chest[2])
    _run["fill"] = {"chest": chest, "hopper": hopper, "dim": dim, "saved": [(chest, SceneUndo.snapshot(chest, dim)), (hopper, SceneUndo.snapshot(hopper, dim))],
                    "handed": [], "started": time.time()}
    if "rollTable" not in _real:
        _real["rollTable"] = ServerChestLoot.rollTable
    ServerChestLoot.rollTable = _rollForTheTest
    info = compFactory.CreateBlockInfo(levelId)
    info.SetBlockNew(chest, {"name": "minecraft:chest", "aux": 2}, 0, dim)
    lootSet = info.SetChestLootTable(chest, dim, TABLE, False)
    info.SetBlockNew(hopper, {"name": "minecraft:hopper", "aux": 0}, 0, dim)
    return {"case": "chest_fill_start", "ok": bool(lootSet), "chest": chest, "lootTableSet": lootSet, "collect_after_seconds": 5}


def _contents(pos, slots, dim):
    itemComp = compFactory.CreateItem(levelId)
    found = [itemComp.GetContainerItem(pos, slot, dim, True) for slot in range(slots)]
    return [item for item in found if item and item.get("count")]


def _counts(items):
    counts = {}
    for item in items:
        counts[item["newItemName"]] = counts.get(item["newItemName"], 0) + item["count"]
    return counts


def _isOurs(item):
    return item["newItemName"].startswith("arris:")


def mcdk_test_chest_fill_collect():
    """测试函数：还原 rollTable，读箱子和漏斗，核对追加的东西和刀的附魔，然后清空、换回原来的方块。"""
    run = _run.pop("fill", None)
    if not run:
        return {"case": "chest_fill", "ok": False, "error": "not started"}
    ServerChestLoot.rollTable = _real.pop("rollTable")
    dim = run["dim"]
    found = _contents(run["chest"], CHEST_SLOTS, dim) + _contents(run["hopper"], HOPPER_SLOTS, dim)
    handed = run["handed"][0]["items"] if run["handed"] else []
    knives = [item for item in found if _isOurs(item) and item["newItemName"].endswith("_knife")]
    checks = {"filled_once": len(run["handed"]) == 1,
              "rolled_backstabbing_knife": any(Backstabbing.levelOf(item) for item in handed),
              "every_appended_item_arrived": bool(handed) and _counts(handed) == _counts([item for item in found if _isOurs(item)]),
              "knife_enchants_kept": sorted(_enchants(item) for item in knives) == sorted(
                  _enchants(item) for item in handed if item["newItemName"].endswith("_knife")),
              "vanilla_items_kept": any(not _isOurs(item) for item in found)}
    itemComp = compFactory.CreateItem(levelId)
    for pos, slots in ((run["chest"], CHEST_SLOTS), (run["hopper"], HOPPER_SLOTS)):
        for slot in range(slots):
            itemComp.SpawnItemToContainer(dict(AIR), slot, pos, dim)
    failed = SceneUndo.restore(run["saved"], dim, inOrder=True)
    return {"case": "chest_fill", "ok": all(checks.values()), "checks": checks, "tries": [fill["tries"] for fill in run["handed"]],
            "handed": [(item["newItemName"], item["count"], _enchants(item)) for item in handed],
            "found": [(item["newItemName"], item["count"], _enchants(item)) for item in found],
            "seconds": round(time.time() - run["started"], 1), "not_restored": failed}
