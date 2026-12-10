# -*- coding: utf-8 -*-
"""ItemToBlock - 煎锅物品、整块的派对方块使用时放成方块（服务端）

以前煎锅的放置逻辑有两份（这里和 skillet.py 各一份），只靠共用的交互冷却互斥；现在只留这一份。
放进哪一格（targetCell）：煎锅、派都照 JE 的 BlockItem（BlockPlaceContext；JE 的 SkilletItem、派的 PlaceableItem、原版南瓜派借的
DEBUG_PUMPKIN_PIE 都是 BlockItem，对照表 B-108）——点到的方块能被替换（草、一层雪……）就放进它那一格，不然放在点到的那一面外侧，
那一格要能被替换（空气、水、熔岩、草丛……，Shared/Rules/Replaceable）。2026-12-10 之前只有煎锅这样，派只放进空气。
煎锅方块写了 netease:water_source：放进水源格时水留在它的液体层里（JE 的 WATERLOGGED）；派没写（JE 的 PieBlock 不含水，
放进水源格那一格就没水了；这边 SetBlockNew 换掉水以后液体层空不空没量过，Server/Debug/McdkSkilletPlaceTest 的 pie_water 量）。
原版南瓜派（minecraft:pumpkin_pie）也走这里，照 JE 的 PlacePumpkinPieMixin：对方块使用要么放成方块、要么放不下，
都不会落到"吃"；只有配置要求潜行（缺省不要求）而玩家没潜行时才交给原版去吃。
派要下面撑着（JE 的 PieBlock.canSurvive，Server/FoodBlocks.standsOn）：看的是放进去的那一格（点草丛就是草那一格）下面，
撑不住就放不下，和那一格被占着一样什么都不动。
"""
from . import FoodBlocks
from .EventRegistry import registerHandler
from .Helpers import Deeds
from .Helpers.Engine import compFactory, levelId, GetBlockEntityData, GetBlockName
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.Placement import DetectionExperimentalHoliday
from .Helpers.Player import SetPlayerUsedCD, SetNotCreateItem
from ..Shared.Data import Food
from ..Shared.Data.Food import itemChangeBlockDict, pieList
from ..Shared.Rules import JeSounds, Replaceable
from ..Shared.Rules.Placement import auxFromAngle, placesPumpkinPie

# 点在这些方块上时不放置（展示框要放物品，砧板要把物品摆上去）
_SKIP_BLOCKS = ("minecraft:frame", "minecraft:glow_frame", "arris:cutting_board")


def _itemName(args):
    return args["itemDict"]["newItemName"]


def _statesOf(pos, dimensionId):
    return lambda: compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId)


def targetCell(args):
    """这一下要放进哪一格（JE 的 BlockPlaceContext，煎锅、派一样）；放不下返回 None（只看那一格，不看下面撑不撑得住、交互冷却）。"""
    clicked, dimensionId = (args["x"], args["y"], args["z"]), args["dimensionId"]
    cell = Replaceable.placeCell(clicked, args["face"], args["blockName"], _statesOf(clicked, dimensionId))
    return cell if Replaceable.replaceable(GetBlockName(cell, dimensionId), _statesOf(cell, dimensionId)) else None


# 优先级 98：排在野生作物检查（99）之后、作物 / 水稻 / 骨粉（50）之前，与旧版顺序一致
@registerHandler("ServerItemUseOnEvent", match=itemChangeBlockDict, keyOf=_itemName, priority=98)
def OnPlaceItemAsBlock(args):
    if args["blockName"] in _SKIP_BLOCKS:
        return
    itemDict = args["itemDict"]
    itemName = itemDict["newItemName"]
    playerId = args["entityId"]
    if itemName == Food.PUMPKIN_PIE:
        if not placesPumpkinPie(compFactory.CreatePlayer(playerId).isSneaking(), Food.PUMPKIN_PIE_SNEAK_TO_PLACE):
            return
        args["ret"] = True       # 按住右键每刻重发：冷却内、放不下的时候也要取消，不然会开始吃
    x, y, z = args["x"], args["y"], args["z"]
    dimensionId = args["dimensionId"]
    if SetPlayerUsedCD(playerId) is True:
        return
    setPos = targetCell(args)
    if setPos is None:
        return
    pX, pY, pZ = compFactory.CreatePos(playerId).GetFootPos()
    facing = auxFromAngle(x, z, pX, pZ)
    blockAux = DetectionExperimentalHoliday().get(facing, facing)
    blockName = itemChangeBlockDict[itemName]
    if blockName in pieList and not FoodBlocks.standsOn((setPos[0], setPos[1] - 1, setPos[2]), dimensionId):
        return                     # JE 的 PieBlock.canSurvive：下面撑不住（悬空、贴着墙侧面、地毯 / 下半砖上）放不下（BlockItem.canPlace）
    SetNotCreateItem(playerId, itemDict)
    compFactory.CreateBlockInfo(levelId).SetBlockNew(setPos, {"name": blockName}, 0, dimensionId)
    blockStates = compFactory.CreateBlockState(levelId).GetBlockStates(setPos, dimensionId)
    if blockStates:
        blockStates["direction"] = blockAux
        compFactory.CreateBlockState(levelId).SetBlockStates(setPos, blockStates, dimensionId)
    blockEntityData = GetBlockEntityData(dimensionId, setPos)
    if blockEntityData and blockName in pieList:
        ToAllPlayerPlaySound(dimensionId, JeSounds.center(setPos), *JeSounds.PIE_PLACE)
        blockEntityData["blockStatus"] = 0.0
        blockEntityData["setMolang"] = False
    Deeds.done(playerId, Deeds.PLACED_BLOCK, blockName)                     # 脚本放的，引擎不报放置事件
