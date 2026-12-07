# -*- coding: utf-8 -*-
"""FarmlandKeep - 干耕地上的作物：原版耕地退成泥土时先不拆作物，等引擎说是怎么退的（服务端）

JE（Forge 的 FarmBlock.randomTick / shouldMaintainFarmland）：耕地湿度到 0 时，上面有作物（耕地养得了的 IPlantable，农夫乐事的作物都算）
就保持耕地，只是长得慢；生物踩坏（fallOn → turnToDirt）照样变泥土，上面的作物跟着掉。引擎不把自定义作物算作"上面有作物"，
干透的原版耕地照样退成泥土，作物就被 Crops.OnCropNeighborChanged 当成"脚下没了"拆掉（2026-12-07 实机：干耕地上 64 株卷心菜 6 分钟全没，
原版小麦全在）。量到的先后：耕地换成泥土 → 上面的作物收到 BlockNeighborChangedServerEvent（fromBlockName 耕地、toBlockName 泥土）→
同一趟里紧跟着 FarmBlockToDirtBlockServerEvent（dimension / setBlockType / x / y / z；setBlockType 1 = 自然干掉，0 = 生物踩坏；
这时那一格已经是泥土，在这个事件里 SetBlockNew 放回耕地管用）。官方文档：指令或者接口改的不发这个事件。所以：
- Crops.OnCropNeighborChanged 碰到"脚下的原版耕地变成泥土"不当场拆，交给 wait：记下（耕地那一格 → 作物那一格），排一个 0 秒的定时器；
- FarmBlockToDirtBlockServerEvent 来了、那一格记着：自然干掉就把耕地放回去（干的，aux 0），作物留着；别的原因（踩的）照旧拆作物（带掉落）；
- 定时器到了还记着（指令 / 接口把耕地改成了泥土，没有这个事件）：作物还在、脚下还站不住，就拆（带掉落）。
记录只活到这个定时器（下一刻），玩家下线、区块卸载都不用管。
"""
from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, levelId, GetBlockName
from ..Shared.Data.Farming import cropsDict

FARMLAND, DIRT, AIR = "minecraft:farmland", "minecraft:dirt", "minecraft:air"
# FarmBlockToDirtBlockServerEvent 的 setBlockType：自然干掉是 1（2026-12-07 实机；生物踩坏是 0）
DRIED_OUT = 1
_waiting = {}             # (维度, 耕地的 x, y, z) → (上面那株作物的坐标, 作物站得住的地面)


def turnsToDirt(args):
    """这个邻居事件说的是不是"原版耕地变成了泥土"。"""
    return args["toBlockName"] == DIRT and args["fromBlockName"] == FARMLAND


def wait(args, ground):
    """作物脚下的原版耕地刚变成泥土：先不拆，等 FarmBlockToDirtBlockServerEvent。ground 是作物站得住的地面（没等来事件时拿来复查）。"""
    dimensionId = args["dimensionId"]
    key = (dimensionId, args["posX"], args["posY"] - 1, args["posZ"])
    _waiting[key] = ((args["posX"], args["posY"], args["posZ"]), ground)
    compFactory.CreateGame(levelId).AddTimer(0.0, _noEvent, key)


def waiting():
    """测试和自检用：现在还记着几格。"""
    return len(_waiting)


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
    if args["setBlockType"] == DRIED_OUT:
        # JE：上面有作物的耕地干了也不退。放回去的是干的耕地（aux 0），和 JE 湿度到 0 时一样
        compFactory.CreateBlockInfo(levelId).SetBlockNew(key[1:], {"name": FARMLAND, "aux": 0}, 0, key[0])
    else:
        _drop(record[0], key[0])
