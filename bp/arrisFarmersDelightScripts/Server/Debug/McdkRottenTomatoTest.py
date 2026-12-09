# -*- coding: utf-8 -*-
"""McdkRottenTomatoTest - 烂番茄打中玩家 / 生物的击退（对照表 C-086）的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。规则在 Shared/Rules/RottenTomato.knocksBack，接线在 Server/Tools.OnRottenTomatoKnock（DamageEvent 里把打中玩家的 knock 关掉）。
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
"""
import math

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
    for pos, name in run["original"]:
        _put(pos, name, run["dim"])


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
    _restore(run)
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
    original = [(pos, _name(pos, dim)) for pos in cells]
    run = {"player": playerId, "dim": dim, "home": home, "original": original, "mode": compFactory.CreateGame(levelId).GetPlayerGameType(playerId),
           "events": [], "done": False}
    notPlaced = []
    for pos in cells:
        _put(pos, STONE, dim)
        if _name(pos, dim) != STONE:
            notPlaced.append(pos)
    pigId = System.CreateEngineEntityByTypeStr(PIG, (x + PIG_X, y + 1.0, z + ROW_Z), (0.0, 0.0), dim) if not notPlaced else None
    if notPlaced or not pigId:
        _restore(run)
        return {"case": "tomato_knock_start", "ok": False, "not_placed": notPlaced[:5] + (["pig"] if not notPlaced else [])}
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
            "before": run["before"], "after": run["after"]}
