# -*- coding: utf-8 -*-
"""McdkPistonTest - 活塞推 / 拉厨锅、煎锅、炉灶、砧板、橱柜、篮子的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。JE 里带方块实体的方块活塞推不动、粘性活塞拉不走（Shared/Rules/PistonPush.py），这边在 PistonActionServerEvent 里
整个取消（Server/Pistons.py）。在第一个玩家脚下往西 40、往上 20、往北 24 格摆两排，每一套间隔 4 格，脚下一层石头，原来的方块先记下、collect 时放回去：
- 伸出那一排：朝上的活塞（aux 1）上面放一个方块，旁边放红石块通电。名单里的：厨锅（7 号成品格里一份番茄酱）、煎锅（锅里一块生牛肉）、点着 / 熄着的炉灶、
  砧板、橡木 / 红树木橱柜、竹篮、木篮；对照：石头、胡萝卜箱（JE NORMAL，没写 break_on_push）该被推走，苹果派（JE 的 CAKE 是 DESTROY，写了
  break_on_push）该被推碎：臂伸出来、上面那格空气、不掉东西（派的战利品表是空的，2026-12-09 实机如此）。最后一套是粘液块：活塞上面是粘液块，
  西边挨着一口厨锅——JE 里粘液块照推、厨锅留下，这边事件只能整个取消；看引擎把不把厨锅算进 blockList、谁动了，只记下来，不算进 ok。
- 缩回那一排（再往北 6 格）：粘性活塞通电空着伸出来，约 1.5 秒后在活塞头上面放方块（厨锅、竹篮、橡木橱柜、煎锅、点着的炉灶；对照石头），约 3 秒时撤掉红石块
  （这两步是 start 挂的定时器）。厨锅、竹篮、橱柜该留在原地（缩回事件被取消，活塞自己缩回去），煎锅、炉灶引擎本来就不拉，石头该被拉回来。
    from arrisFarmersDelightScripts.Server.Debug import McdkPistonTest as T
    return T.mcdk_test_piston_start()
    return T.mcdk_test_piston_collect()     # 约 6 秒后；太早调会说 too early，什么都不动
另挂一个记数的处理函数，排在 Server/Pistons.OnPistonAction（优先级 0）之后，看得到它取消没有。collect 返回里：
- rigs：每一套的 cells（活塞、上一格、上两格的方块名）对 expected，drops（附近的掉落物"名字 x 数量"），events / cancelled（这个活塞来了几次事件、
  其中几次被取消了），first（每种动作第一次事件 blockList 上的方块名），缩回那一排的 head_at_load（放方块时活塞头那一格，不是空气才算伸出来了）；
- contents：厨锅 7 号格、煎锅里的东西推之前 / 之后；slime：粘液块那一套；not_restored：收场没放回去的格子（SceneUndo，不影响 ok）；
- events_total / seconds / blocked_per_second：这段时间活塞事件一共几次、几秒，伸出那一排被挡住的活塞平均每个每秒几次（主会话量过约 10 次）；
- handler_registered：注册表里有没有 Server.Pistons.OnPistonAction（没有 = 游戏里跑的是旧代码，要完整重启）。
ok = 两排每一套都对（推不动的原地不动、事件全被取消，对照的被推走 / 拉回 / 推碎、事件没被取消，都没有掉落物）而且锅、煎锅里的东西还在。
"""
import time

from . import SceneUndo
from ..EventRegistry import handlerNames, registerHandler
from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity, GetBlockEntityData, GetBlockName, GetEngineTypeStr
from ..Helpers.PotContainer import RESULT_SLOT

OFFSET = (-40, 20, -24)
SPACING, PULL_ROW = 4, -6
LOAD_AFTER, RELEASE_AFTER, COLLECT_AFTER = 1.5, 3.0, 6.0
AIR, STONE, REDSTONE, SLIME = "minecraft:air", "minecraft:stone", "minecraft:redstone_block", "minecraft:slime"
PISTON, STICKY, ARM, UP = "minecraft:piston", "minecraft:sticky_piston", "minecraft:piston_arm_collision", 1     # UP：活塞朝上的 aux
POT, SKILLET, ITEM_ENTITY, STAYS, MOVES, BREAKS = "arris:cooking_pot", "arris:skillet", "minecraft:item", "stays", "moves", "breaks"
DISH, FOOD = {"newItemName": "arris:tomato_sauce", "newAuxValue": 0, "count": 1}, {"newItemName": "minecraft:beef", "newAuxValue": 0, "count": 1}
PUSH = (("cooking_pot", POT, STAYS), ("skillet", SKILLET, STAYS), ("stove", "arris:stove", STAYS), ("stove_unlit", "arris:stove_extinguish", STAYS),
        ("cutting_board", "arris:cutting_board", STAYS), ("oak_cabinet", "arris:oak_cabinet", STAYS),
        ("mangrove_cabinet", "arris:mangrove_cabinet", STAYS), ("bamboo_basket", "arris:basket", STAYS),
        ("wooden_basket", "arris:wooden_basket", STAYS), ("stone", STONE, MOVES), ("carrot_crate", "arris:carrot_crate", MOVES),
        ("apple_pie", "arris:apple_pie", BREAKS))
PULL = (("stone", STONE, MOVES), ("cooking_pot", POT, STAYS), ("bamboo_basket", "arris:basket", STAYS), ("oak_cabinet", "arris:oak_cabinet", STAYS),
        ("skillet", SKILLET, STAYS), ("stove", "arris:stove", STAYS))
_run = {}


def _put(pos, name, dim, aux=0):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": aux}, 0, dim)


def _rigs(base):
    """两排每一套：活塞、红石块、方块的位置；粘液块那一套另外给。"""
    x0, y, z = base
    rigs = []
    for row, cases, z0, kind, lift in (("push", PUSH, z, PISTON, 1), ("pull", PULL, z + PULL_ROW, STICKY, 2)):
        for index, (label, block, expect) in enumerate(cases):
            x = x0 + SPACING * index
            rigs.append({"label": label, "block": block, "expect": expect, "row": row, "kind": kind, "piston": (x, y, z0),
                         "power": (x + 1, y, z0), "subject": (x, y + lift, z0), "events": 0, "cancelled": 0, "first": {}})
    x = x0 + SPACING * len(PUSH)
    slime = {"label": "slime", "block": SLIME, "row": "push", "kind": PISTON, "piston": (x, y, z), "power": (x + 1, y, z),
             "subject": (x, y + 1, z), "pot": (x - 1, y + 1, z), "events": 0, "cancelled": 0, "first": {}}
    return rigs, slime


def _boxes(base):
    """两排各自占的格子范围 (最小角, 最大角)，含脚下那层石头。"""
    x0, y, z = base
    return [((x0 - 1, y - 1, z - 1), (x0 + SPACING * len(PUSH) + 2, y + 4, z + 1)),
            ((x0 - 1, y - 1, z + PULL_ROW - 1), (x0 + SPACING * (len(PULL) - 1) + 2, y + 4, z + PULL_ROW + 1))]


def _cells(box):
    low, high = box
    return [(x, y, z) for x in range(low[0], high[0] + 1) for y in range(low[1], high[1] + 1) for z in range(low[2], high[2] + 1)]


def _items(box, dim):
    low, high = box
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, (high[0] + 1, high[1] + 1, high[2] + 1), dim) or []
    return [entityId for entityId in found if GetEngineTypeStr(entityId) == ITEM_ENTITY]


def _held(pos, dim, inPot):
    """厨锅 7 号格 / 煎锅里的东西：(物品名, 数量)，空的是 None。"""
    if inPot:
        item = compFactory.CreateItem(levelId).GetContainerItem(pos, RESULT_SLOT, dim)
    else:
        data = GetBlockEntityData(dim, pos)
        item = data["cookingDict"] if data else None
    return (item.get("newItemName"), item.get("count")) if item else None


@registerHandler("PistonActionServerEvent", priority=-1000)
def _countPistonEvent(args):
    """排在 Server/Pistons.OnPistonAction（优先级 0）之后：记下每个活塞来了几次事件、几次被取消，每种动作第一次的 blockList 上是什么。"""
    run = _run.get("piston")
    if run is None:
        return
    run["events"] += 1
    rig = run["byPiston"].get((args["dimensionId"], args["pistonX"], args["pistonY"], args["pistonZ"]))
    if rig is None:
        return
    rig["events"] += 1
    rig["cancelled"] += 1 if args["cancel"] else 0
    if args["action"] not in rig["first"]:
        rig["first"][args["action"]] = [GetBlockName(tuple(pos), args["dimensionId"]) for pos in args["blockList"]]


def _loadPull():
    run = _run.get("piston")
    if run is None:
        return
    for rig in run["rigs"]:
        if rig["row"] == "pull":
            x, y, z = rig["piston"]
            rig["head_at_load"] = GetBlockName((x, y + 1, z), run["dim"])
            _put(rig["subject"], rig["block"], run["dim"])
    run["loaded"] = time.time()


def _releasePull():
    run = _run.get("piston")
    if run is None:
        return
    for rig in run["rigs"]:
        if rig["row"] == "pull":
            _put(rig["power"], AIR, run["dim"])
    run["released"] = time.time()


def _build(run, dim):
    """记下原来的方块、清场、铺石头、摆活塞和方块、放东西进锅、通电；返回摆不上的格子（没加载的区块）。"""
    info, failed = compFactory.CreateBlockInfo(levelId), []
    for box in run["boxes"]:
        for pos in _cells(box):
            run["original"].append((pos, SceneUndo.snapshot(pos, dim)))
            _put(pos, STONE if pos[1] == box[0][1] else AIR, dim)
        for entityId in _items(box, dim):
            DestroyEntity(entityId)
    slime = run["slime"]
    for rig in run["rigs"] + [slime]:
        failed += [rig["piston"]] if not _put(rig["piston"], rig["kind"], dim, UP) else []
        if rig["row"] == "push":
            failed += [rig["subject"]] if not _put(rig["subject"], rig["block"], dim) else []
    _put(slime["pot"], POT, dim)
    compFactory.CreateItem(levelId).SpawnItemToContainer(dict(DISH), RESULT_SLOT, run["potPos"], dim)
    data = GetBlockEntityData(dim, run["skilletPos"])
    if data:
        data["cookingDict"] = dict(FOOD)
    run["contents"] = {"pot": _held(run["potPos"], dim, True), "skillet": _held(run["skilletPos"], dim, False)}
    for rig in run["rigs"] + [slime]:
        _put(rig["power"], REDSTONE, dim)
    return failed


def mcdk_test_piston_start():
    """测试函数：摆两排活塞、通电，缩回那一排的放方块、断电由定时器做。约 6 秒后调 collect。"""
    players = serverApi.GetPlayerList()
    if not players or "piston" in _run:
        return {"case": "piston_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    if not -64 <= y <= 280:
        return {"case": "piston_start", "ok": False, "error": "玩家的高度读出来是 %r（区块还没加载好？）" % (y,)}
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(x) + OFFSET[0], int(y) + OFFSET[1], int(z) + OFFSET[2])
    rigs, slime = _rigs(base)
    byLabel = dict((rig["label"], rig) for rig in rigs if rig["row"] == "push")
    run = {"dim": dim, "base": base, "rigs": rigs, "slime": slime, "boxes": _boxes(base), "original": [], "events": 0, "started": time.time(),
           "loaded": None, "released": None, "potPos": byLabel["cooking_pot"]["subject"], "skilletPos": byLabel["skillet"]["subject"],
           "byPiston": dict(((dim,) + rig["piston"], rig) for rig in rigs + [slime])}
    _run["piston"] = run
    failed = _build(run, dim)
    game = compFactory.CreateGame(levelId)
    game.AddTimer(LOAD_AFTER, _loadPull)
    game.AddTimer(RELEASE_AFTER, _releasePull)
    registered = [ident for ident in handlerNames("PistonActionServerEvent") if ident[1] == "OnPistonAction"]
    return {"case": "piston_start", "ok": not failed, "base": base, "dim": dim, "not_placed": failed, "contents": run["contents"],
            "handler_registered": bool(registered), "collect_after_seconds": COLLECT_AFTER}


def _drops(pos, dim):
    """这一套附近（活塞那一列左右各一格、往东到间隔为止，脚下那层到上面四格）的掉落物。"""
    x, y, z = pos
    itemComp = compFactory.CreateItem(levelId)
    found = [itemComp.GetDroppedItem(entityId) or {} for entityId in _items(((x - 1, y - 1, z - 1), (x + 2, y + 4, z + 1)), dim)]
    return sorted("%s x%s" % (item.get("newItemName"), item.get("count")) for item in found)


def _verdict(rig, dim):
    x, y, z = rig["piston"]
    cells = [GetBlockName((x, y + dy, z), dim) for dy in (0, 1, 2)]
    block, push = rig["block"], rig["row"] == "push"
    if push:
        expected = {STAYS: [PISTON, block, AIR], MOVES: [PISTON, ARM, block], BREAKS: [PISTON, ARM, AIR]}[rig["expect"]]
    else:
        expected = [STICKY, AIR, block] if rig["expect"] == STAYS else [STICKY, block, AIR]
    drops = _drops(rig["piston"], dim)
    checks = {"cells": cells == expected, "no_drops": not drops}
    if push:
        checks["events"] = rig["events"] > 0 and rig["cancelled"] == (rig["events"] if rig["expect"] == STAYS else 0)
    else:
        checks["head_was_out"] = rig.get("head_at_load") not in (None, AIR)
    result = dict((key, rig.get(key)) for key in ("label", "row", "block", "expect", "events", "cancelled", "first", "head_at_load"))
    result.update(cells=cells, expected=expected, drops=drops, checks=checks, ok=all(checks.values()))
    return result


def _slimeResult(slime, dim):
    x, y, z = slime["piston"]
    px, py, pz = slime["pot"]
    return {"slime_moved": GetBlockName((x, y + 2, z), dim) == SLIME, "pot_in_place": GetBlockName(slime["pot"], dim) == POT,
            "pot_moved_up": GetBlockName((px, py + 1, pz), dim) == POT, "events": slime["events"], "cancelled": slime["cancelled"],
            "first": slime["first"], "drops": _drops(slime["piston"], dim)}


def _restore(run, dim):
    """清掉锅、煎锅里的东西（不然拆的时候掉出来），记下的原方块从上往下放回去，再删掉场景里的掉落物；返回没放回去的格子。"""
    compFactory.CreateItem(levelId).SpawnItemToContainer({}, RESULT_SLOT, run["potPos"], dim)
    data = GetBlockEntityData(dim, run["skilletPos"])
    if data:
        data["cookingDict"] = None
    failed = SceneUndo.restore(sorted(run["original"], key=lambda entry: -entry[0][1]), dim, inOrder=True)       # 从上往下
    for box in run["boxes"]:
        for entityId in _items(box, dim):
            DestroyEntity(entityId)
    return failed


def mcdk_test_piston_collect():
    """测试函数：读两排每一套、锅和煎锅里的东西、事件次数，然后把场景还原。"""
    run = _run.get("piston")
    if run is None:
        return {"case": "piston_collect", "ok": False, "error": "not started"}
    now = time.time()
    if run["released"] is None or now - run["released"] < 2.0:
        return {"case": "piston_collect", "ok": False, "error": "too early", "seconds": round(now - run["started"], 1)}
    del _run["piston"]
    dim, seconds = run["dim"], now - run["started"]
    rigs = [_verdict(rig, dim) for rig in run["rigs"]]
    after = {"pot": _held(run["potPos"], dim, True), "skillet": _held(run["skilletPos"], dim, False)}
    contents = {"before": run["contents"], "after": after, "ok": bool(after["pot"] and after["skillet"]) and after == run["contents"]}
    blocked = [rig for rig in run["rigs"] if rig["row"] == "push" and rig["expect"] == STAYS]
    result = {"case": "piston_collect", "ok": all(rig["ok"] for rig in rigs) and contents["ok"], "rigs": rigs, "contents": contents,
              "slime": _slimeResult(run["slime"], dim), "events_total": run["events"], "seconds": round(seconds, 1),
              "blocked_per_second": round(sum(rig["events"] for rig in blocked) / float(len(blocked)) / seconds, 1)}
    result["not_restored"] = _restore(run, dim)
    return result
