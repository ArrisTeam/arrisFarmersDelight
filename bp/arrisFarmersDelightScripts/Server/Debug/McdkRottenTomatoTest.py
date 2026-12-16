# -*- coding: utf-8 -*-
"""McdkRottenTomatoTest - 烂番茄打中玩家 / 生物的击退（对照表 C-086）、发射器射不射得出烂番茄（C-090）的游戏内自检（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。
一、击退：规则在 Shared/Rules/RottenTomato.knocksBack，接线在 Server/Tools.OnRottenTomatoKnock（DamageEvent 里把打中玩家的 knock 关掉）。
两步，中间等约 2 秒：
    from arrisFarmersDelightScripts.Server.Debug import McdkRottenTomatoTest as T
    return T.mcdk_test_tomato_knock_start()     # 摆场地、核对摆上了没有；1 秒后两发烂番茄（一发打玩家、一发打猪），再过 1 秒记位置、全部还原
    return T.mcdk_test_tomato_knock_collect()   # 约 2.5 秒后：交回结果；太早调说 too early，什么都不动
start：第一个玩家头顶上方 30 格摆一条 11 × 3 的石头地面（原来的方块记着），玩家放到地面西头（x + 2.5），切到生存（1 秒后的那一步里当场切回原来的模式），
地面东头（x + 7.5）生成一头猪；没摆全（石头没放上、猪没生成）就还原、直接返回 ok False 和 not_placed。
1 秒后：各从目标西边 2 格朝正东（+x）射一发烂番茄（CreateProjectileEntity，力量 1.5；打玩家那发的射手是猪，打猪那发的射手是玩家），
记下射之前两个目标的位置；再过 0.8 秒记位置、把玩家改回原来的模式、放回原处，删猪、还原地面。
另外排在 Tools.OnRottenTomatoKnock 后面（优先级 -100）挂一个只记不改的 DamageEvent 探针：打中的是谁、投射物是什么、处理完以后的 knock。
collect 返回：moved {player, pig: 水平挪了几格}、damage_events [(目标类型, 投射物类型, knock)]。
算过的标准（ok）：探针记到打中玩家、打中猪各一次（投射物都是 arris:rotten_tomato），玩家那次 knock 是 False、猪那次是 True；
玩家水平挪动不到 0.05 格，猪挪了 0.2 格以上（JE 的 knockback 0.4；猪自己走 0.8 秒挪不了这么多，读数照实列出）。
2026-12-10 主会话实机（3.10.0.467018，没装前置包）：过——探针 [猪, arris:rotten_tomato, True]、[玩家, arris:rotten_tomato, False]，
玩家挪 0.0 格、猪挪 1.781 格。
二、发射器（C-090 没改，量的是现在的样子；两步，中间等约 3.5 秒）：
    return T.mcdk_test_tomato_dispense_start()     # 摆两台朝上的发射器（aux 1），各装 4 个烂番茄 / 雪球（原版的对照），核对摆上了、装上了
    return T.mcdk_test_tomato_dispense_collect()   # 约 3.5 秒后：交回结果；太早调说 too early
start：第一个玩家头顶上方 30 格、往南 6 格起摆，0.5 秒后在两台北边各放一块红石块（激活一次），再过 2.5 秒读发射器里剩几个、删掉吐出来的掉落物、
清空发射器、还原场地。另挂一个只记不改的 AddEntityServerEvent 探针：发射器 3 格以内新出来的实体（类型、掉落物的物品名、id）。
collect 返回：added {tomato, snowball: [(类型, 物品名, id)]}、left（各剩几个）、tomato_shot（出来了 arris:rotten_tomato 投掷物）、
tomato_dropped（出来的是装着烂番茄的掉落物）。ok 只看对照：雪球那台射出了 minecraft:snowball、剩 3 个（场景和读法是对的）；
烂番茄那台照推断是 tomato_dropped（旧格式物品没有 minecraft:projectile，发射器原样吐出来），读数照实交回，不算进 ok。
2026-12-10 主会话实机：雪球那台射出 minecraft:snowball、剩 3 个；烂番茄那台吐出来的是装着 arris:rotten_tomato 的掉落物
（tomato_dropped True、tomato_shot False），和推断一样。
两个 collect（和两个 start 没摆全、还原了的那次）的返回里 not_restored 是没放回去的格子（SceneUndo，不影响 ok）。
"""
import math

from . import SceneUndo
from ..EventRegistry import registerHandler
from ..Helpers.Engine import compFactory, levelId, serverApi, System, DestroyEntity, GetEngineTypeStr
from ...Shared.Rules import RottenTomato

ABOVE, LENGTH, WIDTH = 30, 11, 3
PLAYER_X, PIG_X, ROW_Z = 2.5, 7.5, 1.5
SHOOT_FROM, POWER = 2.0, 1.5
FIRE_AFTER, SETTLE = 1.0, 0.8
STONE, PIG = "minecraft:stone", "minecraft:pig"
_run = {}


@registerHandler("DamageEvent", priority=-100)
def _noteTomatoHits(args):
    # 只记、不改：排在 Tools.OnRottenTomatoKnock（优先级 0）后面，读的是它处理完的 knock
    run = _run.get("knock")
    projectileId = args.get("projectileId")
    if run is None or run["done"] or not projectileId or projectileId in ("-1", -1):
        return
    run["events"].append((GetEngineTypeStr(args.get("entityId")), GetEngineTypeStr(projectileId), args.get("knock")))


def _put(pos, name, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": 0}, 0, dim)


def _name(pos, dim):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") or "minecraft:air"


def _restore(run):
    return SceneUndo.restore(run["original"], run["dim"], inOrder=True)


def _shoot(spawnerId, target, height):
    x, y, z = target
    param = {"position": (x - SHOOT_FROM, y + height, z), "direction": (1.0, 0.0, 0.0), "power": POWER}
    return compFactory.CreateProjectile(levelId).CreateProjectileEntity(spawnerId, RottenTomato.ITEM, param)


def _fire():
    run = _run.get("knock")
    playerId, pigId = run["player"], run["pig"]
    run["before"] = {"player": compFactory.CreatePos(playerId).GetFootPos(), "pig": compFactory.CreatePos(pigId).GetFootPos()}
    run["shots"] = {"player": _shoot(pigId, run["before"]["player"], 1.2), "pig": _shoot(playerId, run["before"]["pig"], 0.5)}
    compFactory.CreateGame(levelId).AddTimer(SETTLE, _finish)


def _finish():
    run = _run.get("knock")
    playerId, pigId = run["player"], run["pig"]
    run["after"] = {"player": compFactory.CreatePos(playerId).GetFootPos(), "pig": compFactory.CreatePos(pigId).GetFootPos()}
    compFactory.CreatePlayer(playerId).SetPlayerGameType(run["mode"])
    compFactory.CreatePos(playerId).SetFootPos(run["home"])
    DestroyEntity(pigId)
    run["not_restored"] = _restore(run)
    run["done"] = True


def mcdk_test_tomato_knock_start():
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "tomato_knock_start", "ok": False, "error": "no player"}
    playerId = players[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    home = tuple(compFactory.CreatePos(playerId).GetFootPos())
    x, y, z = int(math.floor(home[0])), int(math.floor(home[1])) + ABOVE, int(math.floor(home[2]))
    cells = [(x + dx, y, z + dz) for dx in range(LENGTH) for dz in range(WIDTH)]
    original = [(pos, SceneUndo.snapshot(pos, dim)) for pos in cells]
    run = {"player": playerId, "dim": dim, "home": home, "original": original, "mode": compFactory.CreateGame(levelId).GetPlayerGameType(playerId),
           "events": [], "done": False}
    notPlaced = []
    for pos in cells:
        _put(pos, STONE, dim)
        if _name(pos, dim) != STONE:
            notPlaced.append(pos)
    pigId = System.CreateEngineEntityByTypeStr(PIG, (x + PIG_X, y + 1.0, z + ROW_Z), (0.0, 0.0), dim) if not notPlaced else None
    if notPlaced or not pigId:
        return {"case": "tomato_knock_start", "ok": False, "not_placed": notPlaced[:5] + (["pig"] if not notPlaced else []), "not_restored": _restore(run)}
    run["pig"] = pigId
    compFactory.CreatePos(playerId).SetFootPos((x + PLAYER_X, y + 1.0, z + ROW_Z))
    compFactory.CreatePlayer(playerId).SetPlayerGameType(0)
    _run["knock"] = run
    compFactory.CreateGame(levelId).AddTimer(FIRE_AFTER, _fire)
    return {"case": "tomato_knock_start", "ok": True, "floor": (x, y, z), "collect_after": FIRE_AFTER + SETTLE + 0.7}


def _moved(before, after):
    if not before or not after:
        return None
    return round(math.hypot(after[0] - before[0], after[2] - before[2]), 3)


def mcdk_test_tomato_knock_collect():
    run = _run.get("knock")
    if run is None:
        return {"case": "tomato_knock", "ok": False, "error": "先调 mcdk_test_tomato_knock_start"}
    if not run["done"]:
        return {"case": "tomato_knock", "ok": False, "error": "too early"}
    _run.pop("knock")
    moved = dict((who, _moved(run["before"].get(who), run["after"].get(who))) for who in ("player", "pig"))
    hits = dict((target, knock) for target, projectile, knock in run["events"] if projectile == RottenTomato.ITEM)
    ok = (hits.get(RottenTomato.PLAYER) is False and hits.get(PIG) is True and moved["player"] is not None and moved["player"] < 0.05
          and moved["pig"] is not None and moved["pig"] > 0.2)
    return {"case": "tomato_knock", "ok": ok, "moved": moved, "damage_events": run["events"], "shots": run["shots"],
            "before": run["before"], "after": run["after"], "not_restored": run["not_restored"]}


# ---- 发射器（对照表 C-090）----
DISPENSER, REDSTONE = "minecraft:dispenser", "minecraft:redstone_block"
DISPENSER_UP = 1                               # 发射器的 aux：facing_direction 1 朝上
DISPENSE_CASES = (("tomato", RottenTomato.ITEM), ("snowball", "minecraft:snowball"))
LOADED, POWER_AFTER, WATCH, NEAR = 4, 0.5, 2.5, 3.0
DISPENSER_SLOTS = 9


@registerHandler("AddEntityServerEvent", priority=-100)
def _noteDispensed(args):
    # 只记：发射器旁边 3 格里新出来的实体（投掷物、掉落物）
    run = _run.get("dispense")
    if run is None or run["done"] or args.get("dimensionId") != run["dim"]:
        return
    pos = (args.get("posX"), args.get("posY"), args.get("posZ"))
    for key, cell in run["cells"].items():
        if all(abs(pos[axis] - (cell[axis] + 0.5)) <= NEAR for axis in range(3)):
            run["added"][key].append((args.get("engineTypeStr"), args.get("itemName"), args.get("id")))


def _dispenserCount(pos, dim):
    item = compFactory.CreateItem(levelId)
    return sum((item.GetContainerItem(pos, slot, dim) or {}).get("count", 0) for slot in range(DISPENSER_SLOTS))


def _emptyDispenser(pos, dim):
    item = compFactory.CreateItem(levelId)
    for slot in range(DISPENSER_SLOTS):
        item.SpawnItemToContainer({}, slot, pos, dim)


def _powerUp():
    run = _run.get("dispense")
    for key, (x, y, z) in run["cells"].items():
        _put((x, y, z - 1), REDSTONE, run["dim"])
    compFactory.CreateGame(levelId).AddTimer(WATCH, _stopDispense)


def _stopDispense():
    run = _run.get("dispense")
    dim = run["dim"]
    for key, cell in run["cells"].items():
        run["left"][key] = _dispenserCount(cell, dim)
        _emptyDispenser(cell, dim)
    for key, added in run["added"].items():
        for _type, _item, entityId in added:
            if _type == "minecraft:item" and entityId:
                DestroyEntity(entityId)
    run["not_restored"] = _restore(run)
    run["done"] = True


def mcdk_test_tomato_dispense_start():
    """发射器里装 4 个烂番茄 / 4 个雪球（对照），旁边放红石块激活一次；读出来的是现在的样子（C-090 还没改，见 docs/ARCHITECTURE.md）。"""
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "tomato_dispense_start", "ok": False, "error": "no player"}
    playerId = players[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    home = compFactory.CreatePos(playerId).GetFootPos()
    x, y, z = int(math.floor(home[0])), int(math.floor(home[1])) + ABOVE, int(math.floor(home[2])) + 6
    cells = dict((key, (x + 2 + 4 * k, y, z)) for k, (key, _item) in enumerate(DISPENSE_CASES))
    touched = [pos for cell in cells.values() for pos in (cell, (cell[0], cell[1], cell[2] - 1))]
    run = {"dim": dim, "cells": cells, "original": [(pos, SceneUndo.snapshot(pos, dim)) for pos in touched], "added": dict((key, []) for key in cells),
           "left": {}, "done": False}
    problems = []
    for key, itemName in DISPENSE_CASES:
        cell = cells[key]
        compFactory.CreateBlockInfo(levelId).SetBlockNew(cell, {"name": DISPENSER, "aux": DISPENSER_UP}, 0, dim)
        compFactory.CreateItem(levelId).SpawnItemToContainer({"itemName": itemName, "auxValue": 0, "count": LOADED}, 0, cell, dim)
        if _name(cell, dim) != DISPENSER or _dispenserCount(cell, dim) != LOADED:
            problems.append(key)
    if problems:
        for cell in cells.values():
            _emptyDispenser(cell, dim)
        return {"case": "tomato_dispense_start", "ok": False, "not_placed": problems, "not_restored": _restore(run)}
    _run["dispense"] = run
    compFactory.CreateGame(levelId).AddTimer(POWER_AFTER, _powerUp)
    return {"case": "tomato_dispense_start", "ok": True, "cells": cells, "collect_after": POWER_AFTER + WATCH + 0.5}


def mcdk_test_tomato_dispense_collect():
    run = _run.get("dispense")
    if run is None:
        return {"case": "tomato_dispense", "ok": False, "error": "先调 mcdk_test_tomato_dispense_start"}
    if not run["done"]:
        return {"case": "tomato_dispense", "ok": False, "error": "too early"}
    _run.pop("dispense")
    added = run["added"]
    snowballShot = any(kind == "minecraft:snowball" for kind, _item, _id in added["snowball"])
    return {"case": "tomato_dispense", "ok": snowballShot and run["left"]["snowball"] == LOADED - 1,
            "tomato_shot": any(kind == RottenTomato.ITEM for kind, _item, _id in added["tomato"]),
            "tomato_dropped": any(kind == "minecraft:item" and item == RottenTomato.ITEM for kind, item, _id in added["tomato"]),
            "added": added, "left": run["left"], "not_restored": run["not_restored"]}
