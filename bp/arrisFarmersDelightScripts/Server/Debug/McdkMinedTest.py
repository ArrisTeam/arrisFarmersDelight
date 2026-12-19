# -*- coding: utf-8 -*-
"""McdkMinedTest - 挖掉以后地上有什么的游戏内自检：厨锅、煎锅、派、菌落、爬绳番茄藤、刀拆南瓜、刀收稻穗（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点，不进发布包。2026-12-19 第十九轮实机：精准采集一口厨锅挖出两口、一个煎锅挖出两样（引擎不查战利品表、照样掉方块自己，脚本又掉一份：
Server/Helpers/ScriptDrops）；刀拆南瓜、刀收稻穗从前把这一下的掉落物整单删掉，不该删的会跟着没，现在只换该换的（Server/Helpers/MinedDrops）。
tests/test_mined_drops.py 在假引擎上都挖过，这里看真的引擎。玩家站在平地上，东边第 3 格（脚下那层和上面一格）空着，一次调用里做完，不用等：
    from arrisFarmersDelightScripts.Server.Debug import McdkMinedTest as T
    return T.mcdk_test_mined()
每一次：摆好方块、写好方块实体数据，格子里装着的、地上先躺着的也摆好，手里换成那件工具，替玩家挖掉，当场数周围 2 格新掉的、收走（Server/Debug/MinedScene）。工具：
hand 空手、pickaxe 铁镐、silk 精准采集的铁镐、last 耐久只剩最后一下的精准采集铁镐（挖掉这一块就坏了，这时手上已经空了）、knife 铁刀、shears / silk_shears 剪刀 / 精准采集的剪刀。
- pot_*：厨锅，空的 / 装着 3 份番茄酱 / 改过名的，四个朝向；另有 last 一次、格子里放着 2 个胡萝卜和 3 个碗的三次。正好一口，菜、名字都在，格子里的照掉；
- pan_*：煎锅，新的 / 附魔（火焰附加 II、耐久 I）、剩 77 点、改过名的，四个朝向；另有 last 一次、煎着 3 块牛肉的三次。正好一件煎锅、没有方块物品，数据都在；
- pie_*：四种派，吃过 2 口的：空手、精准采集什么都不掉，铁刀掉 2 片；
- colony_*：两种蘑菇菌落的 8 个 arris:growth：精准采集照年龄掉蘑菇、不掉菌落自己（放下就是满龄，能一直刷）；满龄的拿两样剪刀都掉一个菌落；
- pumpkin / panicle：铁刀拆南瓜、收成熟的稻穗，地上先没有 / 先躺着 3 个同样的：原有的 3 个一个不少，另有 4 片南瓜片 / 1 个稻米和 1 根稻草。
返回：ok（wrong、not_restored、left 都空着）；mined 挖了几次，该是 104；wrong 是不对的 [{what, aux, tool, drops 掉的 [[物品, aux, 个数]], wanted, data 那一份带着的, wanted_data,
rest 挖完那一格不是空气的话是什么}]；not_restored 没放回去的格子；left 玩家身上没放回去的。另外两项只记：merged 是先躺着的那一叠被并过几次
（该是 0：引擎挖方块掉的当场不并，第二十轮实机；不是 0 的话是引擎变了，别的照样该对），last 是那两次的 [换上去以后读回的耐久, 挖完手上空了没有]
（该是 [0, true]，不是的话这次没量到镐坏掉的情形）。
爬绳番茄藤另外两步（绳子下一刻才放回来）：精准采集挖没熟的、熟的各一节，当场数掉的；约 1 秒后看绳子放回来没有、还原。藤自己不该掉出来：放下再挖绳子能一直刷。
    return T.mcdk_test_mined_vine()             # ok：没熟的什么都不掉，熟的 1–2 个番茄、偶尔（5%）多一个烂番茄；rows 是 [藤, 掉的]
    return T.mcdk_test_mined_vine_collect()     # ok：两格都是绳子（ropes）；not_restored 该是空的
"""
from . import MinedScene as Scene
from .MinedScene import AIR, stack
from ..CookingPotItem import NAME_KEY
from ..Helpers.Engine import compFactory, levelId, serverApi, System, GetBlockEntityData, GetBlockName
from ..SkilletItem import STORED_KEY
from ...Shared.Data import Slicing
from ...Shared.Rules import ColonyRules, PotItem, SkilletRules, TomatoVine

POT, PAN, PAN_ITEM = PotItem.POT, SkilletRules.SKILLET_BLOCK, SkilletRules.SKILLET_ITEM
PANICLE_BLOCK, PANICLE = "arris:rice_upper_crop_stage3", "arris:rice_panicle"
SAUCE, NAME, ENCHANTS, LEFT = "arris:tomato_sauce", "自检 Mcdk", [[13, 2], [17, 1]], 77
BITES, LYING = 2, 3
THREE = ("hand", "pickaxe", "silk")
_vine = {}                      # 挖过番茄藤、还没收场的那一次


def _case(what, block, aux, tool, wanted, data=None, inside=(), lying=0, carries=None):
    """一次：wanted 是该掉的 {物品: 个数}（aux 都是 0），data 写进方块实体数据，inside 是容器格里的 [(格号, 物品)]，lying 是地上先躺着几个同样的，
    carries 是那一份该带着什么（只比写了的几样）。"""
    return {"what": what, "block": block, "aux": aux, "tool": tool, "wanted": wanted, "data": data or {}, "inside": inside, "lying": lying, "carries": carries or {}}


def _pots():
    kinds = (("pot_empty", {}, {"meal": None, "name": None}),
             ("pot_meal", {"previewItemSlot": [stack(SAUCE, 3)]}, {"meal": [SAUCE, 3], "name": None}),
             ("pot_renamed", {NAME_KEY: NAME}, {"meal": None, "name": NAME}))
    found = [_case(what, POT, aux, tool, {POT: 1}, data, carries=carries) for what, data, carries in kinds for aux in range(4) for tool in THREE]
    both = {"previewItemSlot": [stack(SAUCE, 3)], NAME_KEY: NAME}
    found.append(_case("pot_last", POT, 0, "last", {POT: 1}, both, carries={"meal": [SAUCE, 3], "name": NAME}))
    inside = ((0, stack("minecraft:carrot", 2)), (6, stack("minecraft:bowl", 3)))
    wanted = {POT: 1, "minecraft:carrot": 2, "minecraft:bowl": 3}
    return found + [_case("pot_filled", POT, 0, tool, wanted, inside=inside, carries={"meal": None, "name": None}) for tool in THREE]


def _pans(playerId):
    worn = stack(PAN_ITEM, durability=LEFT, enchantData=[tuple(row) for row in ENCHANTS])
    compFactory.CreateItem(playerId).SetCustomName(worn, NAME)
    stored, kept = {STORED_KEY: SkilletRules.storeItem(worn)}, {"durability": LEFT, "enchants": ENCHANTS, "name": NAME}
    kinds = (("pan_new", {}, {"enchants": [], "name": None}), ("pan_worn", stored, kept))
    found = [_case(what, PAN, aux, tool, {PAN_ITEM: 1}, data, carries=carries) for what, data, carries in kinds for aux in range(4) for tool in THREE]
    found.append(_case("pan_last", PAN, 0, "last", {PAN_ITEM: 1}, stored, carries=kept))
    return found + [_case("pan_cooking", PAN, 0, tool, {PAN_ITEM: 1, "minecraft:beef": 3}, {"cookingDict": stack("minecraft:beef", 3)}) for tool in THREE]


def _colonies():
    found, stateComp = [], compFactory.CreateBlockState(levelId)
    for colony, mushroom in sorted(ColonyRules.MUSHROOM_OF_COLONY.items()):
        what = "colony_" + mushroom.split(":")[1]
        for growth in range(len(ColonyRules.AGE_OF_GROWTH)):
            aux = stateComp.GetBlockAuxValueFromStates(colony, {ColonyRules.GROWTH_STATE: growth}) or 0
            found.append(_case(what, colony, aux, "silk", {mushroom: ColonyRules.mushroomsOfGrowth(growth)}))
        found += [_case(what, colony, aux, tool, {colony: 1}) for tool in ("shears", "silk_shears")]          # 满龄的：上面最后一个 growth
    return found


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


def _text(value):
    """名字换成 utf-8 的字节串再比（py2：引擎可能给 unicode）。"""
    return value.encode("utf-8") if not isinstance(value, (bytes, str)) and value is not None else value


def _carried(item, playerId):
    meal = PotItem.mealOf(_text(item.get("extraId") or "")) or {}
    return {"meal": [meal["newItemName"], meal["count"]] if meal else None, "name": _text(compFactory.CreateItem(playerId).GetCustomName(item)) or None,
            "durability": item.get("durability"), "enchants": sorted([int(kind), int(level)] for kind, level in item.get("enchantData") or ())}


def _prepare(run, case):
    """摆好这一块、写好它的数据、放好格子里的和地上先躺着的；返回先躺着的那一叠的实体（没有是 None）。"""
    Scene.put(run, case["block"], case["aux"])
    data = GetBlockEntityData(run["dim"], run["pos"]) if case["data"] else None
    for key, value in case["data"].items():
        data[key] = value
    for slot, item in case["inside"]:
        compFactory.CreateItem(levelId).SpawnItemToContainer(dict(item), slot, run["pos"], run["dim"])
    if not case["lying"]:
        return None
    item = stack(PANICLE if case["block"] == PANICLE_BLOCK else case["block"], case["lying"])
    return System.CreateEngineItemEntity(item, run["dim"], tuple(value + 0.5 for value in run["pos"]))


def _mine(run, case):
    """挖一次；返回 (和该有的不一样的那一行，都对是 None；先躺着的那一叠被并过没有)。"""
    lying, fallen = _prepare(run, case), Scene.dig(run, case["tool"])
    rest, drops = GetBlockName(run["pos"], run["dim"]), Scene.counted(fallen)
    merged = bool(lying) and lying not in [entityId for entityId, _item in fallen]
    wanted = sorted([name, 0, count] for name, count in case["wanted"].items())
    data = [_carried(item, run["player"]) for _entityId, item in fallen if item.get("newItemName") in (POT, PAN_ITEM)] if case["carries"] else []
    carries = [dict((key, row[key]) for key in case["carries"]) for row in data]
    if rest != AIR:
        Scene.put(run, AIR)
        Scene.sweep(run)
    if rest == AIR and drops == wanted and carries == ([case["carries"]] if case["carries"] else []):
        return None, merged
    return {"what": case["what"], "aux": case["aux"], "tool": case["tool"], "drops": drops, "wanted": wanted, "data": data, "wanted_data": case["carries"],
            "rest": rest}, merged


def mcdk_test_mined():
    """测试函数：厨锅、煎锅、派、菌落、南瓜、稻穗各挖一遍，数掉了几份、数据在不在；一次调完。"""
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "mined", "ok": False, "error": "no player"}
    cases, run = _pots() + _pans(players[0]) + _colonies() + _others(), Scene.begin(players[0])
    try:
        rows = [_mine(run, case) for case in cases]
    finally:
        failed, left = Scene.restoreScene(run), Scene.restorePlayer(run)
    wrong = [row for row, _merged in rows if row]
    return {"case": "mined", "ok": not wrong and not failed and not left, "mined": len(rows), "wrong": wrong, "not_restored": failed, "left": left,
            "merged": sum(merged for _row, merged in rows), "last": run["last"]}


def mcdk_test_mined_vine():
    """测试函数：精准采集挖没熟的、熟的爬绳番茄藤各一节，当场数掉的；约 1 秒后调 mcdk_test_mined_vine_collect。"""
    players = serverApi.GetPlayerList()
    if not players or _vine:
        return {"case": "mined_vine", "ok": False, "error": "no player" if not players else "上一次还没 collect"}
    run, rows = Scene.begin(players[0], (0, 2)), []
    _vine["run"] = run
    try:
        for spot, vine in zip(run["spots"], (TomatoVine.VINES[0], TomatoVine.VINES[-1])):
            run["pos"] = spot
            Scene.put(run, vine)
            rows.append([vine, Scene.counted(Scene.dig(run, "silk"))])
    finally:
        left = Scene.restorePlayer(run)
    ripe = dict((name, count) for name, _aux, count in rows[1][1])
    ok = rows[0][1] == [] and 1 <= ripe.pop("arris:tomato", 0) <= 2 and ripe in ({}, {"arris:rotten_tomato": 1})
    return {"case": "mined_vine", "ok": ok and not left, "rows": rows, "left": left}


def mcdk_test_mined_vine_collect():
    """测试函数：两格都放回绳子没有；场地还原。"""
    run = _vine.pop("run", None)
    if run is None:
        return {"case": "mined_vine_collect", "ok": False, "error": "先调 mcdk_test_mined_vine()"}
    ropes = [GetBlockName(spot, run["dim"]) for spot in run["spots"]]
    failed = Scene.restoreScene(run)
    return {"case": "mined_vine_collect", "ok": ropes == [TomatoVine.ROPE] * 2 and not failed, "ropes": ropes, "not_restored": failed}
