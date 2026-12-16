# -*- coding: utf-8 -*-
"""GrowthScene - 作物自检（McdkGrowthTest / McdkFarmlandTest）摆场景、数方块、找实体的小工具（服务端，只给 Debug 用）

场景都摆在第一个玩家附近（刚进世界时离玩家 5 个区块以外 SetBlockNew 会悄悄失败）；摆之前记下原来的方块、摆完逐格读回核对
（进世界头几秒写方块也会丢），收的时候换回原来的：按方块名 + 方块状态记、按方块状态放回（SceneUndo；按 (名字, aux) 放回，
置了 update_bit 的树叶会变成另一种树叶），restore 返回没放回去的格子。
"""
from . import SceneUndo
from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity

AIR, STONE, GLASS, FARMLAND = "minecraft:air", "minecraft:stone", "minecraft:glass", "minecraft:farmland"
ITEM_ENTITY = "minecraft:item"
SURVIVAL = 0                    # GetPlayerGameType / SetPlayerGameType 的数：0 生存、1 创造


def player():
    """(玩家 id, 脚下那一格 (x, y, z), 维度)；没有玩家返回 (None, None, None)。"""
    players = serverApi.GetPlayerList()
    if not players:
        return None, None, None
    playerId = players[0]
    foot = compFactory.CreatePos(playerId).GetFootPos()
    cell = (int(foot[0] // 1), int(foot[1] // 1), int(foot[2] // 1))
    return playerId, cell, compFactory.CreateDimension(playerId).GetEntityDimensionId()


def gameMode(playerId):
    return compFactory.CreateGame(levelId).GetPlayerGameType(playerId)


def inSurvival(playerId, action, *params):
    """在生存模式下调 action(*params)、返回它的返回，调完当场切回原来的模式（出了错也切回）：扣耐久、扣种子创造模式不扣（JE 和这边都一样），
    又别把生存模式留到 collect——开发世界里生存模式的玩家会挨怪打。切模式当场生效（McdkKnifeTest 同一次调用里切了再量，实机过了）。"""
    mode = gameMode(playerId)
    compFactory.CreatePlayer(playerId).SetPlayerGameType(SURVIVAL)
    try:
        return action(*params)
    finally:
        compFactory.CreatePlayer(playerId).SetPlayerGameType(mode)


def block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(tuple(pos), dim) or {}
    return info.get("name"), info.get("aux") or 0


def nameAt(pos, dim):
    return block(pos, dim)[0]


def put(pos, name, dim, aux=0):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(tuple(pos), {"name": name, "aux": aux}, 0, dim)


def snapshot(pos, dim):
    """这一格原来的样子（SceneUndo.snapshot：方块名、方块状态）：restore 按它放回。"""
    return SceneUndo.snapshot(pos, dim)


def box(low, high):
    """low..high（两头都含）里的每一格。"""
    return [(x, y, z) for x in range(low[0], high[0] + 1) for y in range(low[1], high[1] + 1) for z in range(low[2], high[2] + 1)]


def farmPatch(x0, y, z0, size, crop, groundAux, clear):
    """一块 size×size 的地的摆法（给 build）：下面一层石头、一层耕地（aux groundAux）、一层作物，作物上面再清空 clear 格。"""
    plan = []
    for dx in range(size):
        for dz in range(size):
            x, z = x0 + dx, z0 + dz
            plan += [((x, y + 1 + up, z), AIR, 0) for up in range(clear, 0, -1)]
            plan += [((x, y - 1, z), STONE, 0), ((x, y, z), FARMLAND, groundAux), ((x, y + 1, z), crop, 0)]
    return plan


def walledPatch(x0, y, z0, size, crop, groundAux, wall):
    """farmPatch（作物上面清空到耕地以上 wall 格），外圈一圈：两层石头垫着、上面 wall 格高的玻璃墙，放在里面的生物走不出去。"""
    plan = farmPatch(x0, y, z0, size, crop, groundAux, wall - 1)
    for dx in range(-1, size + 1):
        for dz in range(-1, size + 1):
            if not (0 <= dx < size and 0 <= dz < size):
                x, z = x0 + dx, z0 + dz
                plan += [((x, y - 1, z), STONE, 0), ((x, y, z), STONE, 0)] + [((x, y + up, z), GLASS, 0) for up in range(1, wall + 1)]
    return plan


def build(plan, dim):
    """plan：[(坐标, 方块名, aux)]。先记下这些格子原来的方块，再依次放下；返回 (原来的 [(坐标, snapshot)], 读回来不对的 [[坐标, 要的, 读到的]])。"""
    saved = [(pos, snapshot(pos, dim)) for pos, _name, _aux in plan]
    for pos, name, aux in plan:
        put(pos, name, dim, aux)
    wrong = [[list(pos), name, nameAt(pos, dim)] for pos, name, _aux in plan if nameAt(pos, dim) != name]
    return saved, wrong


def restore(saved, dim):
    """换回 build 记下的原来的方块（倒着放：先上面的东西，再地面；按方块状态放回，SceneUndo.restore）。返回没放回去的 [[坐标, 要的, 读到的]]。"""
    return SceneUndo.restore(saved, dim)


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


def sweep(low, high, dim, known, identifier=ITEM_ENTITY):
    """删掉盒子里新出来的 identifier 实体（不在 known 里的：开始之前就在那里的不动）；返回删了几个。"""
    entityIds = [entityId for entityId in entitiesIn(low, high, dim, identifier) if entityId not in known]
    for entityId in entityIds:
        DestroyEntity(entityId)
    return len(entityIds)


def removeEntities(low, high, dim, identifier):
    entityIds = entitiesIn(low, high, dim, identifier)
    for entityId in entityIds:
        DestroyEntity(entityId)
    return len(entityIds)


def setTickSpeed(speed):
    """/gamerule randomtickspeed；返回命令有没有执行成。"""
    return compFactory.CreateCommand(levelId).SetCommand("/gamerule randomtickspeed %d" % speed)
