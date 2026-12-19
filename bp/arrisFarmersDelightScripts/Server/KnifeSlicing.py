# -*- coding: utf-8 -*-
"""KnifeSlicing - 刀切蛋糕、用刀拆派和蛋糕掉切片、用刀拆南瓜掉南瓜片（服务端）

照 JE：
- 手里拿刀右键蛋糕（含插蜡烛的）切下一片，不吃、不耗刀（KnifeItem.onCakeInteraction）；插蜡烛的那一支看的是方块标签
  farmersdelight:drops_cake_slice：名单（Slicing.CANDLE_CAKES）∪ 这个标签，别的模组登记进来的方块也照插蜡烛的蛋糕切；
- 用刀破坏派 / 蛋糕，掉剩下口数的切片（PastrySlicingModifier：slicing_*.json），插蜡烛的蛋糕额外掉 7 片；派的战利品表是空的，精准采集也什么都不掉
  （引擎照样掉方块自己、不记得吃过几口：拿走，Helpers/MinedDrops）；
- 用刀破坏南瓜（没有精准采集）掉 4 片南瓜片，不掉南瓜（scavenging_pumpkin.json）。
手里拿刀右键派切下一片在 FoodBlocks.py。创造模式破坏方块本来就不掉东西，这里也不补。
"""
import time

from .EventRegistry import registerHandler
from .Helpers.Drops import PopItem
from .Helpers.Engine import compFactory, levelId, System, DestroyEntity, GetBlockEntityData, GetCarriedItem
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.Items import IsKnife
from .Helpers.MinedDrops import ReplaceDrops, SilkTouch
from .Helpers.Player import IsCreative, SetPlayerUsedCD
from ..Shared.Data import Slicing as Data
from ..Shared.Data import Tags
from ..Shared.Rules import ItemTags
from ..Shared.Rules import Slicing as Rules
from ..Shared.Rules.MobLoot import SILK_TOUCH, enchantLevel

CAKES = (Data.CAKE,) + Data.CANDLE_CAKES
SLICEABLE = frozenset(CAKES + tuple(Data.pieSliceItems))
AIR = {"name": "minecraft:air"}


def cutsLikeACake(blockName):
    """拿刀右键能切下一片蛋糕的方块：蛋糕、插蜡烛的蛋糕（名单），或带 farmersdelight:drops_cake_slice 的（JE 的 onCakeInteraction 看这个标签）。"""
    return ItemTags.blockListed(blockName, CAKES, Tags.DROPS_CAKE_SLICE)

# 原版蛋糕要登记后才会触发 ServerBlockUseEvent（用刀右键要抢在"吃蛋糕"之前取消）
for _cake in CAKES:
    compFactory.CreateBlockUseEventWhiteList(levelId).AddBlockItemListenForUseEvent(_cake + ":*")

_tickets = Rules.SliceTickets()


def _knifeInHand(playerId):
    handItemDict = GetCarriedItem(playerId, True)
    if handItemDict and IsKnife(handItemDict["newItemName"]):
        return handItemDict
    return None


def _spawn(dimensionId, blockPos, itemName, count):
    itemDict = {"newItemName": itemName, "newAuxValue": 0, "count": count}
    System.CreateEngineItemEntity(itemDict, dimensionId, (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5))


def _cakeBites(blockPos, dimensionId, aux):
    # 蛋糕已吃口数：优先读方块状态 bite_counter，读不到退回 aux（蛋糕的 aux 就是口数）
    states = compFactory.CreateBlockState(levelId).GetBlockStates(blockPos, dimensionId)
    if states and "bite_counter" in states:
        return states["bite_counter"]
    return aux or 0


@registerHandler("ServerBlockUseEvent", match=cutsLikeACake)
def OnKnifeOnCake(args):
    playerId = args["playerId"]
    if _knifeInHand(playerId) is None:
        return
    args["cancel"] = True          # 手里拿着刀不吃蛋糕
    if SetPlayerUsedCD(playerId) is True:
        return
    _cutCake(args["blockName"], (args["x"], args["y"], args["z"]), args["dimensionId"], args.get("aux"))


# 优先级 60（和拿刀雕南瓜一样，只认蛋糕）：JE 的 onCakeInteraction 挂在 RightClickBlock 事件上，在"潜行拿着东西不调方块的 use"之前，潜行照样切；
# 潜行拿着东西时引擎不发方块使用（ServerBlockUseEvent），只有物品使用这一个事件，在这里切（对照表 B-251）。不潜行时切在上面的方块使用里，这里不管
@registerHandler("ServerItemUseOnEvent", match=cutsLikeACake, priority=60)
def OnSneakKnifeOnCake(args):
    playerId = args["entityId"]
    if compFactory.CreatePlayer(playerId).isSneaking() is not True or _knifeInHand(playerId) is None:
        return None
    args["ret"] = True
    if SetPlayerUsedCD(playerId) is not True:
        _cutCake(args["blockName"], (args["x"], args["y"], args["z"]), args["dimensionId"], args.get("blockAuxValue"))
    return True


def _cutCake(blockName, blockPos, dimensionId, aux):
    """刀切下一片：蛋糕少一口（最后一口切完没了），插蜡烛的变成少一口的蛋糕、掉出蜡烛；切下的那片从切口往西飞出来、响切声。"""
    blockInfo = compFactory.CreateBlockInfo(levelId)
    bites = 0                      # 插蜡烛的蛋糕：JE 的切片写在 pos.getX()，当已吃 0 口
    if blockName == Data.CAKE:
        bites = _cakeBites(blockPos, dimensionId, aux)
        nextBites = Rules.cakeAfterCut(bites)
        if nextBites is None:
            blockInfo.SetBlockNew(blockPos, AIR, 0, dimensionId)
        else:
            compFactory.CreateBlockState(levelId).SetBlockStates(blockPos, {"bite_counter": nextBites}, dimensionId)
    else:
        # 插蜡烛的蛋糕（或带 drops_cake_slice 标签的方块）：变成只少了一片的蛋糕，蜡烛掉出来（JE：换成 BITES = 1 的蛋糕再 dropResources）。
        # 别的模组的方块没有对应的蜡烛：JE 会掉它战利品表里的东西，这边不掉
        blockInfo.SetBlockNew(blockPos, {"name": Data.CAKE}, 0, dimensionId)
        compFactory.CreateBlockState(levelId).SetBlockStates(blockPos, {"bite_counter": 1}, dimensionId)
        candle = Rules.candleOf(blockName)
        if candle:
            _spawn(dimensionId, blockPos, candle, 1)
    offset, motion = Rules.cakeSliceDrop(bites)       # 从切口那边往西飞出来（KnifeItem.onCakeInteraction；原来在方块中心、没有初速）
    PopItem(dimensionId, tuple(corner + shift for corner, shift in zip(blockPos, offset)), {"newItemName": Data.CAKE_SLICE, "newAuxValue": 0, "count": 1}, motion)
    ToAllPlayerPlaySound(dimensionId, (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5), *Data.SLICE_SOUND)


def _slicesLeft(blockName, blockPos, dimensionId, aux):
    if blockName in Data.pieSliceItems:
        blockEntityData = GetBlockEntityData(dimensionId, blockPos)
        return Rules.pieSlicesLeft(blockEntityData["blockStatus"] if blockEntityData else None)
    if blockName == Data.CAKE:
        return Rules.cakeSlicesLeft(_cakeBites(blockPos, dimensionId, aux))
    return Data.CAKE_BITES         # 插蜡烛的蛋糕：额外 7 片


# 引擎先发"即将破坏"（方块还在，读得到口数），破坏完成才发"已被破坏"；切片等后一个事件到了再掉，破坏被取消就不白掉
@registerHandler("ServerPlayerTryDestroyBlockEvent", match=SLICEABLE)
def OnTryBreakSliceable(args):
    playerId = args["playerId"]
    if IsCreative(playerId) or _knifeInHand(playerId) is None:
        return
    blockName = args["fullName"]
    blockPos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimensionId"]
    drops = Rules.sliceDrops(blockName, _slicesLeft(blockName, blockPos, dimensionId, args.get("auxData")))
    _tickets.put((dimensionId,) + blockPos, drops, playerId, time.time())


@registerHandler("DestroyBlockEvent", match=SLICEABLE)
def OnBrokeSliceable(args):
    blockPos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimensionId"]
    for itemName, count in _tickets.take((dimensionId,) + blockPos, args["playerId"], time.time()):
        _spawn(dimensionId, blockPos, itemName, count)
    if args["fullName"] in Data.pieSliceItems and SilkTouch(args["playerId"], dimensionId):
        ReplaceDrops(args, [], "派")


@registerHandler("DestroyBlockEvent", match=Data.PUMPKIN)
def OnBrokePumpkin(args):
    # 用刀破坏南瓜（没有精准采集）：南瓜换成 4 片南瓜片。只在真的拿掉了掉出来的南瓜时才补片，免得两样都有
    playerId = args["playerId"]
    handItemDict = None if IsCreative(playerId) else _knifeInHand(playerId)
    if handItemDict is None or enchantLevel(handItemDict, SILK_TOUCH) > 0:
        return
    itemComp = compFactory.CreateItem(levelId)
    removed = False
    for entityId in args["dropEntityIds"] or []:
        dropped = itemComp.GetDroppedItem(entityId)
        if dropped and dropped["newItemName"] == Data.PUMPKIN:
            DestroyEntity(entityId)
            removed = True
    if removed:
        _spawn(args["dimensionId"], (args["x"], args["y"], args["z"]), Data.PUMPKIN_SLICE, Data.PUMPKIN_SLICES)
