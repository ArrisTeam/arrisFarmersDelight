# -*- coding: utf-8 -*-
"""MinedScene - 「挖掉以后地上有什么」的自检（McdkMinedTest）搭场景用的：摆方块、换工具、替玩家挖、数掉了什么、都放回原样（服务端，只给 Debug 用，不进发布包）

场地是第一个玩家东边 3 格、脚下那一层的一格或几格（往南数），下面垫石头、上面空一格。挖走 CreateBlockInfo(玩家).PlayerDestoryBlock：和真左键一样来
ServerPlayerTryDestroyBlockEvent、BlockRemoveServerEvent、DestroyBlockEvent，掉的东西当场就在地上（2026-12-19 第十九轮核对员就是这样把全部方块扫了一遍）。
用法：run = begin(玩家)；put(run, 方块, aux)；fallen = dig(run, 工具名)；counted(fallen)；finally 里 restoreScene(run)、restorePlayer(run)，返回的都是没放回去的。
"""
import math

from . import SceneUndo
from ..Helpers.Engine import compFactory, levelId, DestroyEntity, GetCarriedItem, GetEngineTypeStr, SetCarriedItem

AIR, STONE, ITEM_ENTITY, SURVIVAL = "minecraft:air", "minecraft:stone", "minecraft:item", 0
REACH = 2                       # 数、收一格周围几格里的掉落物


def stack(name, count=1, **more):
    """物品字典；耐久、附魔这些用关键字带上。"""
    return dict(more, newItemName=name, newAuxValue=0, count=count)


_PICKAXE, _SILK = "minecraft:iron_pickaxe", [(16, 1)]
# last 是耐久只剩最后一下的精准采集铁镐：挖掉这一块就坏了，发 DestroyBlockEvent 的时候手上已经空了
TOOLS = {"hand": None, "pickaxe": stack(_PICKAXE), "silk": stack(_PICKAXE, enchantData=_SILK), "last": stack(_PICKAXE, enchantData=_SILK, durability=0),
         "knife": stack("arris:iron_knife"), "shears": stack("minecraft:shears"), "silk_shears": stack("minecraft:shears", enchantData=_SILK)}


def put(run, name, aux=0, up=0):
    x, y, z = run["pos"]
    compFactory.CreateBlockInfo(levelId).SetBlockNew((x, y + up, z), {"name": name, "aux": aux}, 0, run["dim"])


def _fallen(run):
    """这一格周围 REACH 格里这次掉的：[(实体, 物品)]；开始之前就在的、收走了的不算。"""
    low, high = tuple(value - REACH for value in run["pos"]), tuple(value + REACH + 1 for value in run["pos"])
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, run["dim"]) or []
    return [(entityId, compFactory.CreateItem(levelId).GetDroppedItem(entityId, True) or {}) for entityId in found
            if GetEngineTypeStr(entityId) == ITEM_ENTITY and entityId not in run["known"]]


def sweep(run):
    """把这次掉的收走，返回收走的 [(实体, 物品)]。"""
    fallen = _fallen(run)
    for entityId, _item in fallen:
        DestroyEntity(entityId)
        run["known"].add(entityId)
    return fallen


def counted(fallen):
    """掉的东西按物品合起来：[[物品, aux, 个数]]，排好序。"""
    total = {}
    for _entityId, item in fallen:
        key = (item.get("newItemName"), item.get("newAuxValue") or 0)
        total[key] = total.get(key, 0) + (item.get("count") or 0)
    return sorted([name, aux, count] for (name, aux), count in total.items())


def begin(playerId, rows=(0,)):
    """场地：rows 是往南第几格各挖一处，run["spots"] 是那几格，run["pos"] 是现在挖的那一格（开头是第一格）。记下原样，玩家切到生存。"""
    foot, dim = compFactory.CreatePos(playerId).GetFootPos(), compFactory.CreateDimension(playerId).GetEntityDimensionId()
    x, y, z = int(math.floor(foot[0])) + 3, int(math.floor(foot[1] + 0.1)), int(math.floor(foot[2]))
    run = {"player": playerId, "dim": dim, "known": set(), "last": [], "hand": GetCarriedItem(playerId, True),
           "mode": compFactory.CreateGame(levelId).GetPlayerGameType(playerId), "flying": compFactory.CreateFly(playerId).IsPlayerFlying() is True}
    run["spots"] = [(x, y, z + south) for south in rows]
    run["saved"] = [((x, y + up, spot[2]), SceneUndo.snapshot((x, y + up, spot[2]), dim)) for spot in run["spots"] for up in (-1, 0, 1)]
    for spot in reversed(run["spots"]):
        run["pos"] = spot
        run["known"].update(entityId for entityId, _item in _fallen(run))
        for up, name in ((1, AIR), (0, AIR), (-1, STONE)):
            put(run, name, up=up)
    compFactory.CreatePlayer(playerId).SetPlayerGameType(SURVIVAL)
    return run


def dig(run, toolName):
    """手里换成 TOOLS 里的那件，挖掉 run["pos"] 那一格，掉的当场收走、返回。last 的另记一行 [换上去以后读回的耐久, 挖完手上空了没有] 在 run["last"] 里。"""
    playerId, tool = run["player"], TOOLS[toolName]
    SetCarriedItem(playerId, dict(tool) if tool else None)
    durability = (GetCarriedItem(playerId, True) or {}).get("durability")
    compFactory.CreateBlockInfo(playerId).PlayerDestoryBlock(run["pos"], 0, False)
    if toolName == "last":
        run["last"].append([durability, GetCarriedItem(playerId, True) is None])
    return sweep(run)


def restoreScene(run):
    """收掉掉落物、方块放回；返回没放回去的格子。"""
    sweep(run)
    failed = SceneUndo.restore(run["saved"], run["dim"])
    sweep(run)
    return failed


def restorePlayer(run):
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
