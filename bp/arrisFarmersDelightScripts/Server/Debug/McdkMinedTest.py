# -*- coding: utf-8 -*-
"""McdkMinedTest - 厨锅、煎锅、派挖掉以后，刀拆南瓜、刀收稻穗以后地上有什么的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点，不进发布包。2026-12-19 第十九轮实机：精准采集一口厨锅挖出两口、一个煎锅挖出两样（引擎不查空战利品表、照样掉方块自己，脚本又掉一份：
Server/Helpers/ScriptDrops）；刀拆南瓜、刀收稻穗把地上原有的一叠一起删了（引擎造掉落物时当场并进旁边同样的一叠：Server/Helpers/MinedDrops）。
tests/test_mined_drops.py 在假引擎上都挖过，这里看真的引擎。玩家站在平地上，东边第 3 格（脚下那层和上面一格）空着，一次调用里做完，不用等：
    from arrisFarmersDelightScripts.Server.Debug import McdkMinedTest as T
    return T.mcdk_test_mined()
每一次：摆好方块、写好方块实体数据，格子里装着的、地上先躺着的也摆好，手里换成那件工具，生存模式下 PlayerDestoryBlock（和真左键一样来那三个事件），当场数周围
2 格新掉的，数完收走。工具：hand 空手、pickaxe 铁镐、silk 精准采集的铁镐，last 是耐久只剩最后一下的精准采集铁镐（挖掉这一块就坏了，这时手上已经空了），knife 铁刀。
- pot_*：厨锅，空的 / 装着 3 份番茄酱 / 改过名的，四个朝向；另有 last 一次、格子里放着 2 个胡萝卜和 3 个碗的三次。正好一口，菜、名字都在，格子里的照掉；
- pan_*：煎锅，新的 / 附魔（火焰附加 II、耐久 I）、剩 77 点、改过名的，四个朝向；另有 last 一次、煎着 3 块牛肉的三次。正好一件煎锅、没有方块物品，数据都在；
- pie_*：四种派，吃过 2 口的：空手、精准采集什么都不掉，铁刀掉 2 片；
- pumpkin / panicle：铁刀拆南瓜、收成熟的稻穗，地上先没有 / 先躺着 3 个同样的：原有的 3 个一个不少，另有 4 片南瓜片 / 1 个稻米和 1 根稻草。
返回：ok（wrong、not_restored、left 都空着）；mined 挖了几次，该是 84；wrong 是不对的 [{what, aux, tool, drops 掉的 [[物品, aux, 个数]], wanted, data 那一份带着的, wanted_data,
rest 挖完那一格不是空气的话是什么}]；not_restored 没放回去的格子；left 玩家身上没放回去的。另外两项只记：merged 是先躺着的那一叠被并过几次（该是 2，是 0 说明没量到合堆），
last 是那两次的 [换上去以后读回的耐久, 挖完手上空了没有]（该是 [0, true]，不是的话这次没量到镐坏掉的情形）。
爬绳番茄藤另外两步（绳子下一刻才放回来）：精准采集挖没熟的、熟的各一节，当场数掉的；约 1 秒后看绳子放回来没有、还原。藤自己不该掉出来：放下再挖绳子能一直刷。
    return T.mcdk_test_mined_vine()             # ok：没熟的什么都不掉，熟的 1–2 个番茄、偶尔（5%）多一个烂番茄；rows 是 [藤, 掉的]
    return T.mcdk_test_mined_vine_collect()     # ok：两格都是绳子（ropes）；not_restored 该是空的
"""
import math

from . import SceneUndo
from ..CookingPotItem import NAME_KEY
from ..Helpers.Engine import compFactory, levelId, serverApi, System, DestroyEntity, GetBlockEntityData, GetBlockName, GetCarriedItem, \
    GetEngineTypeStr, SetCarriedItem
from ..SkilletItem import STORED_KEY
from ...Shared.Data import Slicing
from ...Shared.Rules import PotItem, SkilletRules, TomatoVine

AIR, STONE, ITEM_ENTITY, SURVIVAL = "minecraft:air", "minecraft:stone", "minecraft:item", 0
POT, PAN, PAN_ITEM = PotItem.POT, SkilletRules.SKILLET_BLOCK, SkilletRules.SKILLET_ITEM
PANICLE_BLOCK, PANICLE = "arris:rice_upper_crop_stage3", "arris:rice_panicle"
SAUCE, NAME, ENCHANTS, LEFT = "arris:tomato_sauce", "自检 Mcdk", [[13, 2], [17, 1]], 77
BITES, LYING, REACH = 2, 3, 2


def _stack(name, count=1, **more):
    return dict(more, newItemName=name, newAuxValue=0, count=count)


_PICKAXE, _SILK = "minecraft:iron_pickaxe", [(16, 1)]
TOOLS = {"hand": None, "pickaxe": _stack(_PICKAXE), "silk": _stack(_PICKAXE, enchantData=_SILK), "last": _stack(_PICKAXE, enchantData=_SILK, durability=0),
         "knife": _stack("arris:iron_knife")}
THREE = ("hand", "pickaxe", "silk")
_vine = {}                      # 挖过番茄藤、还没收场的那一次


def _case(what, block, aux, tool, wanted, data=None, inside=(), lying=0, carries=None):
    """一次：wanted 是该掉的 {物品: 个数}（aux 都是 0），data 写进方块实体数据，inside 是容器格里的 [(格号, 物品)]，lying 是地上先躺着几个同样的，
    carries 是那一份该带着什么（只比写了的几样）。"""
    return {"what": what, "block": block, "aux": aux, "tool": tool, "wanted": wanted, "data": data or {}, "inside": inside, "lying": lying, "carries": carries or {}}


def _pots():
    kinds = (("pot_empty", {}, {"meal": None, "name": None}),
             ("pot_meal", {"previewItemSlot": [_stack(SAUCE, 3)]}, {"meal": [SAUCE, 3], "name": None}),
             ("pot_renamed", {NAME_KEY: NAME}, {"meal": None, "name": NAME}))
    found = [_case(what, POT, aux, tool, {POT: 1}, data, carries=carries) for what, data, carries in kinds for aux in range(4) for tool in THREE]
    both = {"previewItemSlot": [_stack(SAUCE, 3)], NAME_KEY: NAME}
    found.append(_case("pot_last", POT, 0, "last", {POT: 1}, both, carries={"meal": [SAUCE, 3], "name": NAME}))
    inside = ((0, _stack("minecraft:carrot", 2)), (6, _stack("minecraft:bowl", 3)))
    wanted = {POT: 1, "minecraft:carrot": 2, "minecraft:bowl": 3}
    return found + [_case("pot_filled", POT, 0, tool, wanted, inside=inside, carries={"meal": None, "name": None}) for tool in THREE]


def _pans(playerId):
    worn = _stack(PAN_ITEM, durability=LEFT, enchantData=[tuple(row) for row in ENCHANTS])
    compFactory.CreateItem(playerId).SetCustomName(worn, NAME)
    stored, kept = {STORED_KEY: SkilletRules.storeItem(worn)}, {"durability": LEFT, "enchants": ENCHANTS, "name": NAME}
    kinds = (("pan_new", {}, {"enchants": [], "name": None}), ("pan_worn", stored, kept))
    found = [_case(what, PAN, aux, tool, {PAN_ITEM: 1}, data, carries=carries) for what, data, carries in kinds for aux in range(4) for tool in THREE]
    found.append(_case("pan_last", PAN, 0, "last", {PAN_ITEM: 1}, stored, carries=kept))
    return found + [_case("pan_cooking", PAN, 0, tool, {PAN_ITEM: 1, "minecraft:beef": 3}, {"cookingDict": _stack("minecraft:beef", 3)}) for tool in THREE]


def _others():
    found = []
    for pie, piece in sorted(Slicing.pieSliceItems.items()):
        for tool, wanted in (("hand", {}), ("silk", {}), ("knife", {piece: Slicing.PIE_BITES - BITES})):
            found.append(_case("pie_" + pie.split(":")[1], pie, 0, tool, wanted, {"blockStatus": float(BITES)}))
    for lying in (0, LYING):
        before = {Slicing.PUMPKIN: lying} if lying else {}
        found.append(_case("pumpkin", Slicing.PUMPKIN, 0, "knife", dict(before, **{Slicing.PUMPKIN_SLICE: Slicing.PUMPKIN_SLICES}), lying=lying))
        before = {PANICLE: lying} if lying else {}
        found.append(_case("panicle", PANICLE_BLOCK, 0, "knife", dict(before, **{"arris:rice": 1, "arris:straw": 1}), lying=lying))
    return found


def _text(value):                   # 名字换成 utf-8 的字节串再比（py2：引擎可能给 unicode）
    return value.encode("utf-8") if not isinstance(value, (bytes, str)) and value is not None else value


def _carried(item, playerId):
    meal = PotItem.mealOf(_text(item.get("extraId") or "")) or {}
    return {"meal": [meal["newItemName"], meal["count"]] if meal else None, "name": _text(compFactory.CreateItem(playerId).GetCustomName(item)) or None,
            "durability": item.get("durability"), "enchants": sorted([int(kind), int(level)] for kind, level in item.get("enchantData") or ())}


def _fallen(run):
    """周围 REACH 格里这次掉的：[(实体, 物品)]；开始之前就在的、收走了的不算。"""
    low, high = tuple(value - REACH for value in run["pos"]), tuple(value + REACH + 1 for value in run["pos"])
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, run["dim"]) or []
    return [(entityId, compFactory.CreateItem(levelId).GetDroppedItem(entityId, True) or {}) for entityId in found
            if GetEngineTypeStr(entityId) == ITEM_ENTITY and entityId not in run["known"]]


def _sweep(run):
    fallen = _fallen(run)
    for entityId, _item in fallen:
        DestroyEntity(entityId)
        run["known"].add(entityId)
    return fallen


def _put(run, name, aux=0, up=0):
    x, y, z = run["pos"]
    compFactory.CreateBlockInfo(levelId).SetBlockNew((x, y + up, z), {"name": name, "aux": aux}, 0, run["dim"])


def _prepare(run, case):
    """摆好这一块、写好它的数据、放好格子里的和地上先躺着的；返回先躺着的那一叠的实体（没有是 None）。"""
    _put(run, case["block"], case["aux"])
    data = GetBlockEntityData(run["dim"], run["pos"]) if case["data"] else None
    for key, value in case["data"].items():
        data[key] = value
    for slot, item in case["inside"]:
        compFactory.CreateItem(levelId).SpawnItemToContainer(dict(item), slot, run["pos"], run["dim"])
    if not case["lying"]:
        return None
    item = _stack(PANICLE if case["block"] == PANICLE_BLOCK else case["block"], case["lying"])
    return System.CreateEngineItemEntity(item, run["dim"], tuple(value + 0.5 for value in run["pos"]))


def _counted(fallen):               # 掉的东西按物品合起来：[[物品, aux, 个数]]，排好序
    total = {}
    for _entityId, item in fallen:
        key = (item.get("newItemName"), item.get("newAuxValue") or 0)
        total[key] = total.get(key, 0) + (item.get("count") or 0)
    return sorted([name, aux, count] for (name, aux), count in total.items())


def _mine(run, case):
    """挖一次；返回和该有的不一样的那一行，都对是 None。"""
    playerId, tool = run["player"], TOOLS[case["tool"]]
    lying = _prepare(run, case)
    SetCarriedItem(playerId, dict(tool) if tool else None)
    durability = (GetCarriedItem(playerId, True) or {}).get("durability") if case["tool"] == "last" else None
    compFactory.CreateBlockInfo(playerId).PlayerDestoryBlock(run["pos"], 0, False)
    if case["tool"] == "last":
        run["last"].append([durability, GetCarriedItem(playerId, True) is None])
    rest, fallen = GetBlockName(run["pos"], run["dim"]), _sweep(run)
    run["merged"] += bool(lying) and lying not in [entityId for entityId, _item in fallen]
    drops = _counted(fallen)
    wanted = sorted([name, 0, count] for name, count in case["wanted"].items())
    data = [_carried(item, playerId) for _entityId, item in fallen if item.get("newItemName") in (POT, PAN_ITEM)] if case["carries"] else []
    carries = [dict((key, row[key]) for key in case["carries"]) for row in data]
    if rest != AIR:
        _put(run, AIR)
        _sweep(run)
    if rest == AIR and drops == wanted and carries == ([case["carries"]] if case["carries"] else []):
        return None
    return {"what": case["what"], "aux": case["aux"], "tool": case["tool"], "drops": drops, "wanted": wanted, "data": data, "wanted_data": case["carries"], "rest": rest}


def _restoreScene(run):
    """收掉掉落物、方块放回；返回没放回去的格子。"""
    _sweep(run)
    failed = SceneUndo.restore(run["saved"], run["dim"])
    _sweep(run)
    return failed


def _restorePlayer(run):
    """玩家手里的 / 游戏模式 / 飞着放回；返回没放回去的。"""
    playerId, fly = run["player"], compFactory.CreateFly(run["player"])
    SetCarriedItem(playerId, run["hand"])
    compFactory.CreatePlayer(playerId).SetPlayerGameType(run["mode"])
    if run["flying"]:
        fly.ChangePlayerFlyState(True)
    now, hand = GetCarriedItem(playerId, True) or {}, run["hand"] or {}
    back = (("主手", (now.get("newItemName"), now.get("count")) == (hand.get("newItemName"), hand.get("count"))),
            ("游戏模式", compFactory.CreateGame(levelId).GetPlayerGameType(playerId) == run["mode"]),
            ("本来飞着", not run["flying"] or fly.IsPlayerFlying() is True))
    return [what for what, same in back if not same]


def _begin(playerId, rows=(0,)):
    """场地：玩家东边 3 格、脚下那一层，rows 是往南第几格各挖一处（下面垫石头、上面空一格）。记下原样，玩家切到生存。"""
    foot, dim = compFactory.CreatePos(playerId).GetFootPos(), compFactory.CreateDimension(playerId).GetEntityDimensionId()
    pos = (int(math.floor(foot[0])) + 3, int(math.floor(foot[1] + 0.1)), int(math.floor(foot[2])))
    run = {"player": playerId, "dim": dim, "pos": pos, "known": set(), "merged": 0, "last": [], "hand": GetCarriedItem(playerId, True),
           "mode": compFactory.CreateGame(levelId).GetPlayerGameType(playerId), "flying": compFactory.CreateFly(playerId).IsPlayerFlying() is True}
    run["spots"] = [(pos[0], pos[1], pos[2] + south) for south in rows]
    run["saved"] = [(cell, SceneUndo.snapshot(cell, dim)) for x, y, z in run["spots"] for cell in ((x, y - 1, z), (x, y, z), (x, y + 1, z))]
    for spot in run["spots"]:
        run["pos"] = spot
        run["known"].update(entityId for entityId, _item in _fallen(run))
        for up, name in ((1, AIR), (0, AIR), (-1, STONE)):
            _put(run, name, up=up)
    compFactory.CreatePlayer(playerId).SetPlayerGameType(SURVIVAL)
    return run


def mcdk_test_mined():
    """测试函数：厨锅、煎锅、派、南瓜、稻穗各挖一遍，数掉了几份、数据在不在；一次调完。"""
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "mined", "ok": False, "error": "no player"}
    cases, run = _pots() + _pans(players[0]) + _others(), _begin(players[0])
    try:
        wrong = [row for row in (_mine(run, case) for case in cases) if row]
    finally:
        failed, left = _restoreScene(run), _restorePlayer(run)
    return {"case": "mined", "ok": not wrong and not failed and not left, "mined": len(cases), "wrong": wrong, "not_restored": failed, "left": left,
            "merged": run["merged"], "last": run["last"]}


def mcdk_test_mined_vine():
    """测试函数：精准采集挖没熟的、熟的爬绳番茄藤各一节，当场数掉的；约 1 秒后调 mcdk_test_mined_vine_collect。"""
    players = serverApi.GetPlayerList()
    if not players or _vine:
        return {"case": "mined_vine", "ok": False, "error": "no player" if not players else "上一次还没 collect"}
    run, rows = _begin(players[0], (0, 2)), []
    _vine["run"] = run
    try:
        for spot, vine in zip(run["spots"], (TomatoVine.VINES[0], TomatoVine.VINES[-1])):
            run["pos"] = spot
            _put(run, vine)
            SetCarriedItem(run["player"], dict(TOOLS["silk"]))
            compFactory.CreateBlockInfo(run["player"]).PlayerDestoryBlock(spot, 0, False)
            rows.append([vine, _counted(_sweep(run))])
    finally:
        left = _restorePlayer(run)
    ripe = dict((name, count) for name, _aux, count in rows[1][1])
    ok = rows[0][1] == [] and 1 <= ripe.pop("arris:tomato", 0) <= 2 and ripe in ({}, {"arris:rotten_tomato": 1})
    return {"case": "mined_vine", "ok": ok and not left, "rows": rows, "left": left}


def mcdk_test_mined_vine_collect():
    """测试函数：两格都放回绳子没有；场地还原。"""
    run = _vine.pop("run", None)
    if run is None:
        return {"case": "mined_vine_collect", "ok": False, "error": "先调 mcdk_test_mined_vine()"}
    ropes = [GetBlockName(spot, run["dim"]) for spot in run["spots"]]
    failed = _restoreScene(run)
    return {"case": "mined_vine_collect", "ok": ropes == [TomatoVine.ROPE] * 2 and not failed, "ropes": ropes, "not_restored": failed}
