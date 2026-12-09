# -*- coding: utf-8 -*-
"""FarmlandKeep - 干耕地上的作物：原版耕地退成泥土时先不拆作物，分清是干掉的还是踩坏的（服务端）

JE（Forge 的 FarmBlock.randomTick / shouldMaintainFarmland）：耕地湿度到 0 时，上面有作物（耕地养得了的 IPlantable，农夫乐事的作物都算）
就保持耕地，只是长得慢；生物踩坏（fallOn → turnToDirt）照样变泥土，上面的作物跟着掉。引擎不把自定义作物算作"上面有作物"，
干透的原版耕地照样退成泥土，作物就被 Crops.OnCropNeighborChanged 当成"脚下没了"拆掉（2026-12-07 实机：干耕地上 64 株卷心菜 6 分钟全没，
原版小麦全在）。量到的先后：耕地换成泥土 → 上面的作物收到 BlockNeighborChangedServerEvent（fromBlockName 耕地、toBlockName 泥土，
fromBlockAuxValue 是耕地原来的湿度）→ 同一趟里紧跟着 FarmBlockToDirtBlockServerEvent（dimension / setBlockType / x / y / z；
这时那一格已经是泥土，在这个事件里 SetBlockNew 放回耕地管用）。官方文档：指令或者接口改的不发这个事件。
setBlockType 是官方枚举 SetBlockType（2026-12-09 实机）：玩家踩坏是 0（MAN_MADE）；生物踩坏和自然干掉都是 1（NATURE）——
2026-12-07 那一轮把 1 当成"自然干掉"，生物踩坏的耕地也被放了回去、作物一株没掉。分开它们的两条在 Shared/Rules/FarmlandTrample：
- Crops.OnCropNeighborChanged 碰到"脚下的原版耕地变成泥土"：耕地原来湿（fromBlockAuxValue 不是 0）的一定是踩的，照旧当场拆；
  原来干的（0）不当场拆，交给 wait：记下（耕地那一格 → 作物那一格），排一个 0 秒的定时器；
- FarmBlockToDirtBlockServerEvent 来了、那一格记着：1 而且上面那一格里没有刚落地的生物（creaturesAbove：活的、不是玩家；脚在耕地顶面、
  竖直速度正好 0 的算刚落地）→ 自然干掉，把耕地放回去（干的，aux 0），作物留着；0（玩家踩的）、上面有刚落地的生物、别的值 → 照旧拆作物（带掉落）；
- 定时器到了还记着（指令 / 接口把耕地改成了泥土，没有这个事件）：作物还在、脚下还站不住，就拆（带掉落）。
记录只活到这个定时器（下一刻），玩家下线、区块卸载都不用管。
"""
from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, levelId, GetBlockName, GetEngineTypeStr, IsLiving
from ..Shared.Data.Farming import cropsDict
from ..Shared.Rules import FarmlandTrample

FARMLAND, DIRT, AIR, PLAYER = "minecraft:farmland", "minecraft:dirt", "minecraft:air", "minecraft:player"
# 读耕地上面的生物：耕地那一格起往上 3 格的盒子（2026-12-09 实机量猪的落地速度时用的就是这一个）
ABOVE_HEIGHT = 3
_waiting = {}             # (维度, 耕地的 x, y, z) → (上面那株作物的坐标, 作物站得住的地面)


def mayHaveDriedOut(args):
    """这个邻居事件说的是不是"原版耕地变成了泥土"、而且耕地原来已经是干的（只有这种可能是自然干掉的，要等事件）。"""
    return args["toBlockName"] == DIRT and args["fromBlockName"] == FARMLAND and FarmlandTrample.mayHaveDriedOut(args["fromBlockAuxValue"])


def wait(args, ground):
    """作物脚下的干耕地刚变成泥土：先不拆，等 FarmBlockToDirtBlockServerEvent。ground 是作物站得住的地面（没等来事件时拿来复查）。"""
    dimensionId = args["dimensionId"]
    key = (dimensionId, args["posX"], args["posY"] - 1, args["posZ"])
    _waiting[key] = ((args["posX"], args["posY"], args["posZ"]), ground)
    compFactory.CreateGame(levelId).AddTimer(0.0, _noEvent, key)


def waiting():
    """测试和自检用：现在还记着几格。"""
    return len(_waiting)


def creaturesAbove(dimensionId, pos):
    """耕地 pos 上面那一格里的生物：[(脚的高度 - pos 的 y, 竖直速度)]。只算活的（Helpers.Engine.IsLiving：JE 只有 LivingEntity 踩得坏耕地），
    掉落物、经验球这些不算；玩家不算（玩家踩坏的事件是 0，事件是 1 时站在上面的玩家不是踩它的那个）。"""
    x, y, z = pos
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, (x, y, z), (x + 1, y + ABOVE_HEIGHT, z + 1), dimensionId) or []
    creatures = []
    for entityId in found:
        if not IsLiving(entityId) or GetEngineTypeStr(entityId) == PLAYER:
            continue
        foot = compFactory.CreatePos(entityId).GetFootPos()
        motion = compFactory.CreateActorMotion(entityId).GetMotion()
        if foot and motion:
            creatures.append((foot[1] - y, motion[1]))
    return creatures


def _drop(pos, dimensionId):
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": AIR}, 1, dimensionId)


def _noEvent(key):
    record = _waiting.pop(key, None)
    if record is None:
        return                                      # 事件来过了
    cropPos, ground = record
    dimensionId = key[0]
    if GetBlockName(key[1:], dimensionId) not in ground and GetBlockName(cropPos, dimensionId) in cropsDict:
        _drop(cropPos, dimensionId)


@registerHandler("FarmBlockToDirtBlockServerEvent")
def OnFarmlandToDirt(args):
    key = (args["dimension"], args["x"], args["y"], args["z"])
    record = _waiting.pop(key, None)
    if record is None:
        return
    reason = args["setBlockType"]
    creatures = creaturesAbove(key[0], key[1:]) if reason == FarmlandTrample.NATURE else []
    if FarmlandTrample.keepsFarmland(reason, creatures):
        # JE：上面有作物的耕地干了也不退。放回去的是干的耕地（aux 0），和 JE 湿度到 0 时一样
        compFactory.CreateBlockInfo(levelId).SetBlockNew(key[1:], {"name": FARMLAND, "aux": 0}, 0, key[0])
    else:
        _drop(record[0], key[0])
