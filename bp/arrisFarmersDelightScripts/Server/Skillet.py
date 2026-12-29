# -*- coding: utf-8 -*-
"""Skillet - 放置的煎锅：放入一叠食物、逐个煎熟弹出、取回（服务端）

煎锅物品放成方块（只有潜行才放）、方块里记着那一件煎锅、拆掉原样掉回在 Server/SkilletItem.py，放置本身在 Server/ItemToBlock.py（与派共用一份）。
锅里的东西只存在方块实体数据 cookingDict，画面由各客户端按广播自己渲染（Helpers/BlockItems.py），不再生成展示实体。
煎锅站点（沉浸式交互前置在场时）手放的一批由 HandFrying.py 两面分开煎、等着颠锅；右键放进来的照这里一件一件煎。
一件煎多久照 JE（SkilletBlock.getSkilletCookingTime：6 秒，方块里那件煎锅带火焰附加 I 是 4 秒、II 起 3 秒）；
含水的煎锅（液体层有水）不能煎：放食物提示"被水泡着可没法烹饪啊……"，锅里已有的东西浮出来（JE SkilletBlockEntity.cookingTick：ItemUtils.dropItems，
每叠从方块里随机一点掉出来）。煎好的一件从锅心往上、往侧面带着初速弹出去（cookAndOutputItems:102-105，Helpers/Drops.PopFromPan）；拆了锅锅里的东西也是随机散出来
（SkilletBlock.onRemove 的 Containers.dropItemStack，Helpers/Drops.ScatterItem）。
右键放食物照 JE 的 addItemToCook：锅空着、或锅里是同一种（数据也一样）就放进去，叠到一叠的最大数量为止、剩下的留在手里，每放进去一次这一件的计时从头算；
别的放不进去，什么也不发生。放进去响一声挂灯，锅原本是空的又在热源上再响一声下料，空手取回不响（Shared/Rules/SkilletRules 的 SOUND_*）。
放进去、取出来的那一步在 SkilletStock.py（设备接口 DevicePan 也用它）：先结算（锅里的数据、玩家手里的；手里的没写成就把锅改回去，Helpers/Settle），
再广播、响声（出错不影响结算）。数据存不进方块实体数据的（ItemData.storable 说否）放不进去，什么也不发生。
煎好的一件先从锅里扣掉（落盘）再弹出去：弹的时候出错、有人这时来取锅里的，都不会多出一件。/setblock、结构放出的煎锅没走放置事件，第一次 tick 补上热源。
放进去了、空手取回了是 SUCCESS，这一下归煎锅；煎不了（提示）、泡着水（提示）、放不进去都是 PASS，手里的东西照常对着锅用出去（见 OnUseItemOnPlacedSkillet）。
"""
import time

from . import HandFrying, PanLook, SkilletItem, SkilletStock
from .EventRegistry import registerHandler
from .Helpers import Moves, PanContents, Settle
from .Helpers.BlockItems import DropLegacyDisplays, PublishSkillet
from .Helpers.Drops import PopFromPan, ScatterItem
from .Helpers.Engine import compFactory, GetBlockEntityData, GetBlockName, GetCarriedItem, SetCarriedItem, ShowTip
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.Heat import RefreshHeat
from .Helpers.Items import GetMaxStack, Left
from .Helpers.Player import IsCreative, SetPlayerUsedCD
from ..Shared.Data import Tips
from ..Shared.Rules import GrillBlocks, Grilling
from ..Shared.Rules import SkilletRules as Rules
from ..Shared.Rules.BlockDisplay import modelCount
from ..Shared.Rules.HandsOn import ItemData
from ..Shared.Rules.Ticks import Pacer
from ..Shared.Rules.UseClaims import UseClaims

SKILLET = "arris:skillet"
# 每件食物煎 6 秒：计时从 7 倒数到 1（没有火焰附加时；有的话起点见 _timerStart）
COOK_TIMER = 7
POWDER_SNOW_BUCKET = "minecraft:powder_snow_bucket"
# 每个煎锅每 TICK_STEP 秒处理一次（真实时间节拍，不受 /time set、doDaylightCycle false 影响），计时按步长累加
TICK_STEP = 0.25
_pacer = Pacer(TICK_STEP)
# 方块使用把这一下认领了（放进去了）：同一下的物品使用看到才拦（OnUseItemOnPlacedSkillet）
_claims = UseClaims()


def _timerStart(blockEntityData):
    """一件食物的倒计时起点：JE SkilletBlock.getSkilletCookingTime（营火配方 600 刻 -> 6 秒，火焰附加 I 4 秒、II 起 3 秒）加 1，
    计时从起点倒数到 1 就是煎好。火焰附加看方块里记着的那件煎锅。"""
    return Rules.cookingSeconds(Rules.CAMPFIRE_TICKS, SkilletItem.fireAspectOf(blockEntityData)) + 1.0


def _onlyUsedInTheAir(itemName):
    """JE 里只有 use、没有 useOn 的桶（BucketItem / MobBucketItem / MilkBucketItem；细雪桶是 BlockItem，不算）：
    客户端那一侧 SkilletBlock.use 先回 CONSUME，Minecraft.startUseItem 就不再发 useItem，对着锅倒不出来。"""
    return itemName.endswith("bucket") and itemName != POWDER_SNOW_BUCKET


# 优先级 100（和砧板一样）。JE 的 SkilletBlock.use（java:64-88）：放进去了是 SUCCESS，手里的东西不再对着锅用出去；煎不了 / 泡着水（提示）、
# 放不进去是 PASS，服务端照常 useOn（方块放到锅旁边、打火石在锅边点火，原来一律拦掉）；桶只有 use，JE 的客户端那一侧先回了 CONSUME，倒不出来，照旧拦。
# 方块使用先到（OnServerSkilletBlockUse 认领了记一笔 _claims），拦得住的是这里的 ret（方块使用的 cancel 拦不住）。潜行时原版不调 use：放过（Server/SkilletItem.py 再放一口锅）
@registerHandler("ServerItemUseOnEvent", match=SKILLET, priority=100)
def OnUseItemOnPlacedSkillet(args):
    playerId = args["entityId"]
    if compFactory.CreatePlayer(playerId).isSneaking() is True:
        return None
    place = (args["dimensionId"], (args["x"], args["y"], args["z"]))
    if not _claims.take(playerId, place, time.time()) and not _onlyUsedInTheAir(args["itemDict"]["newItemName"]):
        return None
    args["ret"] = True
    return True


@registerHandler("ServerBlockUseEvent", match=SKILLET)
def OnServerSkilletBlockUse(args):
    blockPos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimensionId"]
    playerId = args["playerId"]
    if SetPlayerUsedCD(playerId) is True:
        return
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    if not blockEntityData:
        return
    DropLegacyDisplays(blockEntityData)
    carriedDict = GetCarriedItem(playerId, True)
    if carriedDict:
        if not Grilling.canCook(carriedDict["newItemName"], carriedDict.get("newAuxValue") or 0):    # 营火配方：表，或引擎的配方
            ShowTip(playerId, Tips.SKILLET_INVALID_ITEM)          # JE 的 addItemToCook：煎不了的都提示（锅、砧板、煎锅物品也是），PASS
        elif _addFood(dimensionId, blockPos, blockEntityData, carriedDict, playerId):
            _claims.claim(playerId, (dimensionId, blockPos), time.time())
        return
    taken, kept = SkilletStock.takeOut(blockEntityData)          # 取回没有声音；创造模式取下来的东西不给玩家，就这么没了（SkilletBlock.java:71-77）
    if not taken or IsCreative(playerId) or Settle.settle(blockEntityData, kept, SetCarriedItem, playerId, taken):
        SkilletStock.tookOut(dimensionId, blockPos, blockEntityData, taken)      # 塞不进手里就把锅改回去


def _addFood(dimensionId, blockPos, blockEntityData, carriedDict, playerId):
    """JE SkilletBlockEntity.addItemToCook：含水的提示；锅空着、或锅里是同一种（数据也一样）就放进去，叠到一叠的最大数量为止，剩下的留在手里。
    返回放进去了没有（JE 的 SkilletBlock.use：数量变了才是 SUCCESS）。"""
    if PanContents.isWaterlogged(dimensionId, blockPos):
        ShowTip(playerId, Tips.SKILLET_UNDERWATER)
        return False
    moved = min(carriedDict["count"], SkilletStock.room(blockEntityData["cookingDict"], carriedDict))
    if moved <= 0 or not ItemData.storable(carriedDict):          # 数据存不进方块实体数据：放不进去（PASS），不然取回时丢数据
        return False
    kept = SkilletStock.fill(blockEntityData, carriedDict, moved)
    if not IsCreative(playerId) and not Settle.settle(blockEntityData, kept, SetCarriedItem, playerId, Left(carriedDict, moved)):
        return False                                               # 手里的没扣成：锅改回去
    SkilletStock.filled(dimensionId, blockPos, blockEntityData, kept)
    return True


@registerHandler("BlockNeighborChangedServerEvent", match=SKILLET)
def OnSkilletNeighborChanged(args):
    neighborPos = (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"])
    if neighborPos != (args["posX"], args["posY"] - 1, args["posZ"]):
        return
    blockPos = (args["posX"], args["posY"], args["posZ"])
    blockEntityData = GetBlockEntityData(args["dimensionId"], blockPos)
    if blockEntityData:
        # 营火点燃 / 熄灭时名字不变，这里每次都重新读状态；断了热进度不清零，每一步慢慢退（_cool）
        RefreshHeat(blockEntityData, blockPos, neighborPos, args["dimensionId"], args["toBlockName"])


@registerHandler("ServerPlaceBlockEntityEvent", match=SKILLET)
def OnServerSkilletCreate(args):
    blockPos = (args["posX"], args["posY"], args["posZ"])
    dimensionId = args["dimension"]
    ToAllPlayerPlaySound(dimensionId, (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5), *Rules.SOUND_SET_DOWN)
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    if blockEntityData:
        SkilletItem.attachPending(blockEntityData, dimensionId, blockPos)
        belowPos = (args["posX"], args["posY"] - 1, args["posZ"])
        blockEntityData["cookTimer"] = _timerStart(blockEntityData)
        RefreshHeat(blockEntityData, blockPos, belowPos, dimensionId, GetBlockName(belowPos, dimensionId))


def _floodDrop(blockEntityData, dimensionId, blockPos):
    """JE cookingTick：含水的煎锅里的东西全部掉出来（不管熟没熟）。"""
    cookingDict = blockEntityData["cookingDict"]
    if not cookingDict:
        return
    blockEntityData["cookingDict"] = None                          # 先清掉（落盘）再丢出来：丢的时候出错不会下一步再丢一遍
    blockEntityData["cookTimer"] = _timerStart(blockEntityData)
    HandFrying.byFarmersDelight(dimensionId, blockPos, blockEntityData)
    Settle.show("煎锅的广播", PublishSkillet, dimensionId, blockPos, None)
    ScatterItem(dimensionId, blockPos, ItemData.restored(cookingDict))


@registerHandler("ServerBlockEntityTickEvent", match=SKILLET)
def OnSkilletTick(args):
    dimensionId = args["dimension"]
    blockPos = (args["posX"], args["posY"], args["posZ"])
    now = time.time()
    if not _pacer.due((dimensionId, blockPos), now):
        return
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    if not blockEntityData:
        return
    if blockEntityData["heatEnable"] is None:                      # /setblock、结构放出的煎锅没走放置事件：补上热源状态（同厨锅）
        belowPos = (blockPos[0], blockPos[1] - 1, blockPos[2])
        RefreshHeat(blockEntityData, blockPos, belowPos, dimensionId, GetBlockName(belowPos, dimensionId))
    _cook(dimensionId, blockPos, blockEntityData)
    if PanLook.enabled():
        # 世界外观广播（前置包在场时才开）：锅里的东西、热源、两面熟度变了就发给附近的人
        PanLook.tick(dimensionId, blockPos, blockEntityData, HandFrying.handOf(dimensionId, blockPos, blockEntityData), now)


def _cook(dimensionId, blockPos, blockEntityData):
    if PanContents.isWaterlogged(dimensionId, blockPos):
        _floodDrop(blockEntityData, dimensionId, blockPos)
        return
    if blockEntityData["heatEnable"] is not True:
        _cool(blockEntityData)
        return
    hand = HandFrying.peek(dimensionId, blockPos)
    if hand is None and blockEntityData[HandFrying.SAVE_KEY]:
        hand = HandFrying.handOf(dimensionId, blockPos, blockEntityData)      # 重启之后：存档里有两面进度，接着煎
    if hand is not None and HandFrying.fry(hand, dimensionId, blockPos, blockEntityData, TICK_STEP, SkilletItem.fireAspectOf(blockEntityData)):
        return
    cookingDict = blockEntityData["cookingDict"]
    cooked = Grilling.resultOf(cookingDict.get("newItemName"), cookingDict.get("newAuxValue") or 0) if cookingDict else None
    if cooked is None:
        return
    if blockEntityData["cookTimer"] is None:
        blockEntityData["cookTimer"] = _timerStart(blockEntityData)
    blockEntityData["cookTimer"] -= TICK_STEP
    if blockEntityData["cookTimer"] > 1.0:
        return
    stack, count = GetMaxStack(cookingDict), cookingDict["count"] - 1
    # 先把这一件从锅里扣掉（新字典整个赋值才落盘：只就地改取回来的字典，区块卸载后数量会恢复原样），再弹出去：
    # 弹的时候出错（初速设不上……）、生成掉落物时有人来取锅里的，都不会被这里的旧数据盖回去、多出一件
    left = dict(cookingDict, count=count) if count > 0 else None
    blockEntityData["cookingDict"] = left
    blockEntityData["cookTimer"] = _timerStart(blockEntityData)
    if left is None or modelCount(count, stack) != modelCount(cookingDict["count"], stack):     # 展示的层数（FD 的 getModelCount）：变了才重发
        Settle.show("煎锅的广播", PublishSkillet, dimensionId, blockPos, left)
    PopFromPan(dimensionId, blockPos, {"itemName": cooked, "auxValue": cookingDict.get("newAuxValue", 0), "count": 1})


def _cool(blockEntityData):
    """JE cookingTick（SkilletBlockEntity.java:65-67）：不在热源上时进度每刻 -2、不低于 0（原来断热那一刻计时直接回到满）。
    这边的计时是"还剩几秒 + 1"，从起点倒数到 1：进度 = 起点 - 计时，退回去用炉灶那条同样的式子（GrillBlocks.cooledTimer，每秒退 2 秒）。"""
    timer, start = blockEntityData["cookTimer"], _timerStart(blockEntityData)
    if timer is not None and timer < start:
        blockEntityData["cookTimer"] = GrillBlocks.cooledTimer(timer - 1.0, TICK_STEP, start - 1.0) + 1.0


@registerHandler("BlockRemoveServerEvent", match=SKILLET)
def OnSkilletRemove(args):
    blockPos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimension"]
    _pacer.forget((dimensionId, blockPos))
    HandFrying.forget(dimensionId, blockPos)
    if Moves.moved(dimensionId, blockPos):
        PublishSkillet(dimensionId, blockPos, None)
        return                                   # 被机械动力的结构搬走：煎锅和锅里的东西都跟着走
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    if blockEntityData:
        DropLegacyDisplays(blockEntityData)
        cookingDict = blockEntityData["cookingDict"]
        if cookingDict:
            ScatterItem(dimensionId, blockPos, ItemData.restored(cookingDict))
        PublishSkillet(dimensionId, blockPos, None)
    # 方块的战利品表是空的，煎锅自己在这里掉（连耐久、附魔一起；方块实体丢了也掉一把新的，不能凭空没了）
    SkilletItem.dropStored(blockEntityData, dimensionId, blockPos)
