# -*- coding: utf-8 -*-
"""GrowthScene - 作物自检（McdkGrowthTest / McdkFarmlandTest）摆场景、数方块、找实体的小工具（服务端，只给 Debug 用）

场景都摆在第一个玩家附近（刚进世界时离玩家 5 个区块以外 SetBlockNew 会悄悄失败）；摆之前记下原来的方块、摆完逐格读回核对
（进世界头几秒写方块也会丢），收的时候换回原来的。
"""
from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity

AIR = "minecraft:air"
ITEM_ENTITY = "minecraft:item"


def player():
    """(玩家 id, 脚下那一格 (x, y, z), 维度)；没有玩家返回 (None, None, None)。"""
    players = serverApi.GetPlayerList()
    if not players:
        return None, None, None
    playerId = players[0]
    foot = compFactory.CreatePos(playerId).GetFootPos()
    cell = (int(foot[0] // 1), int(foot[1] // 1), int(foot[2] // 1))
    return playerId, cell, compFactory.CreateDimension(playerId).GetEntityDimensionId()


def block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(tuple(pos), dim) or {}
    return info.get("name"), info.get("aux") or 0


def nameAt(pos, dim):
    return block(pos, dim)[0]


def put(pos, name, dim, aux=0):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(tuple(pos), {"name": name, "aux": aux}, 0, dim)


def box(low, high):
    """low..high（两头都含）里的每一格。"""
    return [(x, y, z) for x in range(low[0], high[0] + 1) for y in range(low[1], high[1] + 1) for z in range(low[2], high[2] + 1)]


def build(plan, dim):
    """plan：[(坐标, 方块名, aux)]。先记下这些格子原来的方块，再依次放下；返回 (原来的 [(坐标, 名, aux)], 读回来不对的 [[坐标, 要的, 读到的]])。"""
    saved = [(pos,) + block(pos, dim) for pos, _name, _aux in plan]
    for pos, name, aux in plan:
        put(pos, name, dim, aux)
    wrong = [[list(pos), name, nameAt(pos, dim)] for pos, name, _aux in plan if nameAt(pos, dim) != name]
    return saved, wrong


def restore(saved, dim):
    """换回 build 记下的原来的方块（倒着放：先上面的东西，再地面）。"""
    for pos, name, aux in reversed(saved):
        put(pos, name or AIR, dim, aux)


def tally(cells, dim):
    counts = {}
    for pos in cells:
        name = nameAt(pos, dim)
        counts[name] = counts.get(name, 0) + 1
    return counts


def entitiesIn(low, high, dim, identifier):
    """low..high 这个盒子里（按脚下坐标，盒子各边外扩一格）的 identifier 实体 id。"""
    found = []
    for entityId, info in (serverApi.GetEngineActor() or {}).items():
        info = info or {}
        if info.get("identifier") != identifier or info.get("dimensionId") != dim:
            continue
        foot = compFactory.CreatePos(entityId).GetFootPos()
        if foot and all(low[axis] - 1 <= foot[axis] <= high[axis] + 2 for axis in range(3)):
            found.append(entityId)
    return found


def dropsIn(low, high, dim):
    """盒子里的掉落物：{物品名: 个数}。"""
    counts = {}
    for entityId in entitiesIn(low, high, dim, ITEM_ENTITY):
        item = compFactory.CreateItem(levelId).GetDroppedItem(entityId, False) or {}
        name = item.get("newItemName")
        counts[name] = counts.get(name, 0) + (item.get("count") or 0)
    return counts


def removeEntities(low, high, dim, identifier):
    entityIds = entitiesIn(low, high, dim, identifier)
    for entityId in entityIds:
        DestroyEntity(entityId)
    return len(entityIds)


def setTickSpeed(speed):
    """/gamerule randomtickspeed；返回命令有没有执行成。"""
    return compFactory.CreateCommand(levelId).SetCommand("/gamerule randomtickspeed %d" % speed)
