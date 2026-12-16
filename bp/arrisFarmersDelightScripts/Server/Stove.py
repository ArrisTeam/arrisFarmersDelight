# -*- coding: utf-8 -*-
"""Stove - 炉灶顶上的 6 个烤位：放入、逐个烤熟弹出、熄火时冷却、破坏时掉落（服务端）

点着的（StoveList，下游可追加自己的炉灶）和熄着的（arris:stove_extinguish，Shared/Rules/GrillBlocks）炉灶都收食物、都掉东西，JE 的 AbstractStoveBlock.use
放食物不看 LIT；只有点着的会烤，熄着的 FD 原样的件每一步冷却（AbstractStoveBlockEntity.coolItems：进度每刻 -2，不低于 0），手放的件不动（HoD）。
点火 / 灭火换方块、数据带过去在 StoveSwap.py（用打火石、铲子等在 StoveFire.py）。
烤位上的东西只存在方块实体数据 "0".."5"（整件存，ItemData.stored），画面由各客户端按广播自己渲染（Helpers/BlockItems.py），不再生成展示实体。
缺省数据、空烤位、放上去的那一步在 StoveStock.py（设备接口 DeviceStove 也用它）：先结算（烤位的数据、玩家手里的；手里的没扣成就把烤位改回去，
Helpers/Settle），再广播、响声（出错不影响结算）；数据存不进方块实体数据的放不上去（什么也不发生），刚点着 / 熄灭、换方块带过去的东西
还没写进新方块实体的那一刻也不放（StoveSwap.pending：放上去的会被随后写进去的快照盖掉）。
炉灶站点（沉浸式交互前置在场时）手放 / 手翻过的烤位由 HandGrill.py 两面分开烤、等着翻（进度存在方块实体数据 handGrill 里，重启后在第一次 tick 接上）；
右键放上去的照这里每件 30 秒烤好弹出。
站在点燃的炉灶上会被烫（JE 的 stepOn，规则在 Shared/Rules/StoveBurn.py；引擎事件 OnStandOnBlockServerEvent 要方块带 netease:on_stand_on）；
每次踩炉事件都判便宜的几条，照 JE 的无敌帧周期（10 刻）才真调 Hurt（StoveBurn.HurtPacer），记录按实体存、实体没了（EntityRemoveEvent）丢掉；
冰霜行者要读脚上那一格，只在真要扎的那一刻读（每个踩炉事件都读的话，脚上没东西时引擎每次往调试日志写一行）。
上面盖了东西（那一格的选取框碰到烤架区：锅、煎锅、砧板、地毯、下半砖……，Shared/Rules/StoveCover；上半砖、开着的活板门不算）：烤架上的东西全丢出来，生的熟的、手放的 FD 的都一样（FD 的 shouldDropItems）；
只对照 JE 判盖住的炉灶（GrillBlocks.checksCover：农夫乐事自己的，registerStove(..., coverCheck=True) 登记的）：JE 的 isStoveTopCovered 只判 StoveBlock，下游的炉灶不判；
丢出来和拆炉灶掉的东西都是 FD 的 ItemUtils.dropItems：每件从方块里随机一点掉出来、带随机初速；烤好的从灶面弹出去（Helpers/Drops.py）。
烤架的世界外观（东西、冒烟等翻、烤好的汽和闪）每一步照 StoveLook 广播给附近的人，站点开不开着都一样。
"""
import time

from . import HandGrill, StoveLook, StoveSwap
from .EventRegistry import registerHandler
from .Helpers import Settle
from .Helpers.BlockItems import DropLegacyDisplays, Publish, PublishStove
from .Helpers.Drops import PopOut, ScatterItem
from .Helpers.Engine import compFactory, levelId, GetBlockEntityData, GetBlockName, GetEngineTypeStr, IsLiving
from .Helpers.Player import SetPlayerUsedCD, SetNotCreateItem
from .StoveStock import COOK_TIMER, STOVE_SLOTS, EnsureStoveData, InitStoveData, freeSlots, placeFood, placed  # noqa: F401 - 别处照旧从 Stove 取
from ..Shared.Data.Cooking import StoveList
from ..Shared.Rules import BoardSupport, GrillBlocks, Grilling, StoveBurn, StoveCover
from ..Shared.Rules.BlockDisplay import KIND_STOVE
from ..Shared.Rules.HandsOn import ItemData
from ..Shared.Rules.Ticks import Pacer
# 每个炉灶每 TICK_STEP 秒处理一次（真实时间节拍，不受 /time set、doDaylightCycle false 影响），计时按步长累加
TICK_STEP = 0.25
_pacer = Pacer(TICK_STEP)
# 烫伤的伤害类型：JE 的 stove_burn 不在 is_fire 里（抗火挡不住、火焰保护不加成），护甲、普通保护照常。基岩版"火焰伤害"只有
# fire / fire_tick / lava / magma（StoveBurn.FIRE_CAUSES），campfire 不在里面；原来的 magma 抗火挡得住（2026-12 实机，对照表 B-032）。
# JE 的 fireImmune() 由 StoveBurn.FireImmunity 自己判；死亡信息给不了 JE 那句"被烤的酥脆"
BURN_CAUSE = "campfire"
_immunity = StoveBurn.FireImmunity()
_burns = StoveBurn.HurtPacer()             # 照 JE 的无敌帧周期（10 刻）才调 Hurt、读脚上那一格


@registerHandler("ServerPlaceBlockEntityEvent", match=GrillBlocks.isGrill)
def OnServerStoveCreate(args):
    blockPos = (args["posX"], args["posY"], args["posZ"])
    if StoveSwap.apply(args["dimension"], blockPos):        # 点火 / 灭火换过来的：快照里的东西原样带过来，不是新放的空炉灶
        return
    blockEntityData = GetBlockEntityData(args["dimension"], blockPos)
    if blockEntityData:
        EnsureStoveData(blockEntityData)                      # 已经有数据的（带过来的）不覆盖；新放的是空的，补上默认值


def covered(dimensionId, blockPos, blockName=None):
    """炉灶上面那格盖没盖住烤架（StoveCover：JE 的 isStoveTopCovered 看那一格的形状）。名字就说不盖的（空气、液体……）不去问选取框；
    要问的拿引擎的 GetBlockClip（选取框的包围盒，世界坐标）换成相对那一格的盒子（BoardSupport.boxOf）。
    只有照 JE 判盖住的炉灶才可能是 True（GrillBlocks.checksCover；blockName 是这座炉灶的方块名，不给就现读）：JE 的 isStoveTopCovered 开头是
    instanceof StoveBlock，下游继承 AbstractStoveBlock 的炉灶上面放什么都照样放、照样烤。"""
    if not GrillBlocks.checksCover(blockName or GetBlockName(blockPos, dimensionId)):
        return False
    above = (blockPos[0], blockPos[1] + 1, blockPos[2])
    name = GetBlockName(above, dimensionId)
    if not StoveCover.covers(name):
        return False
    return StoveCover.covers(name, BoardSupport.boxOf(compFactory.CreateBlockInfo(levelId).GetBlockClip(above, dimensionId), above))


# 优先级 10：ServerItemUseOnEvent 里最后处理（与旧版模块加载顺序一致，见 Server/ModServer.py）。
# JE 的 AbstractStoveBlock.tryToPlaceFoodItem（java:130-142）：上面盖住了、手里的东西没有营火配方，都安静地 PASS——不提示、不置 ret，手里的东西照常用出去
# （往灶顶搭方块、倒水）；潜行拿着东西时原版不调方块的 use（ServerPlayerGameMode.useItemOn），也不放。放满了是 CONSUME（什么也不做）。
@registerHandler("ServerItemUseOnEvent", match=GrillBlocks.isGrill, priority=10)
def OnServerStoveItemUse(args):
    itemDict = args["itemDict"]
    x, y, z = args["x"], args["y"], args["z"]
    dimensionId = args["dimensionId"]
    playerId = args["entityId"]
    if compFactory.CreatePlayer(playerId).isSneaking() is True:
        return
    blockEntityData = GetBlockEntityData(dimensionId, (x, y, z))
    if not blockEntityData or not Grilling.canCook(itemDict["newItemName"], itemDict.get("newAuxValue") or 0):    # 营火配方：表，或引擎的配方
        return
    if StoveSwap.pending(dimensionId, (x, y, z)):
        return                                       # 刚换过方块、带过去的东西还没写进来：现在放的会被快照盖掉
    EnsureStoveData(blockEntityData)
    DropLegacyDisplays(blockEntityData)
    if covered(dimensionId, (x, y, z), args.get("blockName")):
        return
    free = freeSlots(blockEntityData)
    if not free or not ItemData.storable(itemDict) or SetPlayerUsedCD(playerId) is True:
        return
    # 先放（存的是数量为 1 的一份），再扣手里的（SetNotCreateItem 就地改那件），没扣成就把烤位改回去；最后广播、响声
    kept = placeFood(blockEntityData, itemDict, free[:1])
    if Settle.settle(blockEntityData, kept, SetNotCreateItem, playerId, itemDict):
        placed(dimensionId, (x, y, z), blockEntityData, free[:1])


def _dropWhenCovered(dimensionId, blockPos, blockEntityData, hand, blockName):
    """上面盖了东西：烤架上的东西全丢出来（FD 的 AbstractStoveBlockEntity.serverTick：空炉灶不查，有东西才查）。丢了返回 True。"""
    if not any(HandGrill.slotItem(blockEntityData, index) for index in range(STOVE_SLOTS)):
        return False
    if not covered(dimensionId, blockPos, blockName):
        return False
    dropped = []
    for index in range(STOVE_SLOTS):                 # 先清空烤位（落盘），再丢出来：丢的时候出错不会下一步再丢一遍
        item = HandGrill.slotItem(blockEntityData, index)
        if item:
            dropped.append(item)
            blockEntityData[str(index)] = {"itemDict": None, "cookTimer": COOK_TIMER}
        if hand is not None:
            hand.grill.farmersDelightsWay(index)
    if hand is not None:
        HandGrill.save(hand, blockEntityData)
    Settle.show("炉灶的广播", PublishStove, dimensionId, blockPos, blockEntityData)
    for item in dropped:
        ScatterItem(dimensionId, blockPos, ItemData.restored(item))
    return True


def _announceGrilled(dimensionId, blockPos, blockEntityData, hand):
    """刚烤好的几件告诉附近所有人：一团汽、金光、叮的一声（JE 的 EFFECT_GRILLED，站点开不开着都有）。"""
    while hand is not None and hand.just:
        place = hand.just.pop(0)
        StoveLook.event(dimensionId, blockPos, "grilled", {"place": place, "stack": StoveLook.wire(HandGrill.slotItem(blockEntityData, place))})


def _cool(blockEntityData, index, data):
    """熄着的炉灶上 FD 原样的一件冷却一步（GrillBlocks.cooledTimer）；没烤过的、已经凉透的不写。"""
    timer = data.get("cookTimer")
    cooled = GrillBlocks.cooledTimer(timer, TICK_STEP, COOK_TIMER)
    if cooled != timer:
        data["cookTimer"] = cooled
        blockEntityData[str(index)] = data


@registerHandler("ServerBlockEntityTickEvent", match=GrillBlocks.isGrill)
def OnStoveTick(args):
    dimensionId = args["dimension"]
    blockPos = (args["posX"], args["posY"], args["posZ"])
    now = time.time()
    if not _pacer.due((dimensionId, blockPos), now):
        return
    StoveSwap.apply(dimensionId, blockPos)               # 点火 / 灭火换过来、放置事件还没到的：先把带过来的东西写进去
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    if not blockEntityData:
        return
    EnsureStoveData(blockEntityData)
    blockName = args.get("blockName") or GetBlockName(blockPos, dimensionId)
    lit = GrillBlocks.isLit(blockName)
    still = not lit and not GrillBlocks.ticksWhenUnlit(blockName)     # registerStove(..., unlitTicks=False)：熄着时整个不走（JE 那座炉灶熄着时没有 ticker）
    hand = HandGrill.peek(dimensionId, blockPos) or HandGrill.restore(dimensionId, blockPos, blockEntityData)
    if not still and _dropWhenCovered(dimensionId, blockPos, blockEntityData, hand, blockName):
        StoveLook.tick(dimensionId, blockPos, blockEntityData, hand, now)
        return
    handled, finished = HandGrill.grill(hand, blockEntityData, TICK_STEP, lit) if hand is not None else (set(), False)
    if hand is not None:
        HandGrill.save(hand, blockEntityData)
    for index in range(STOVE_SLOTS):
        data = blockEntityData[str(index)]
        if index in handled or not (data and data.get("itemDict")):
            continue
        if not lit:
            if not still:
                _cool(blockEntityData, index, data)          # 熄着：不烤，FD 原样的件冷却（AbstractStoveBlockEntity.serverTick:107 coolItems）
            continue
        data["cookTimer"] = (data.get("cookTimer") or COOK_TIMER) - TICK_STEP
        blockEntityData[str(index)] = data
        if data["cookTimer"] > 0:
            continue
        rawDict = data["itemDict"]
        cookedName = Grilling.resultOf(rawDict["newItemName"], rawDict.get("newAuxValue") or 0)
        # 配方被附属包移除了：原样退回生食，别让它卡在烤位上
        output = {"itemName": cookedName, "auxValue": rawDict.get("newAuxValue", 0), "count": 1} if cookedName else ItemData.restored(rawDict)
        blockEntityData[str(index)] = {"itemDict": None, "cookTimer": COOK_TIMER}
        PopOut(dimensionId, (args["posX"] + 0.5, args["posY"] + 1.0, args["posZ"] + 0.5), output)       # FD cookAndOutputItems:128-130
        finished = True
    settling = StoveSwap.settling(dimensionId, blockPos, now)
    if finished or settling:
        PublishStove(dimensionId, blockPos, blockEntityData)
    if settling:
        StoveLook.forget(dimensionId, blockPos)           # 刚换过方块的这一秒里每一步都重发：客户端的方块实体和场景在换方块时重建，先到的广播可能被盖掉
    if StoveLook.enabled():
        _announceGrilled(dimensionId, blockPos, blockEntityData, hand)
        StoveLook.tick(dimensionId, blockPos, blockEntityData, hand, now)


@registerHandler("OnStandOnBlockServerEvent", match=StoveList)
def OnStandOnStove(args):
    # JE AbstractStoveBlock.burnEntitySteppingOnStove：StoveList 里都是点燃的炉灶；JE 每刻 hurt、靠无敌帧 10 刻扎一下。这里每次踩炉事件
    # 判便宜的几条（_hot），照那个周期才真调 Hurt（StoveBurn.HurtPacer）；冰霜行者到真要扎的那一刻才读脚上那件（_frostWalker）
    entityId = args["entityId"]
    if not IsLiving(entityId):
        return
    if _burns.step(entityId, time.time(), _hot(args, entityId), lambda: not _frostWalker(entityId)):
        compFactory.CreateHurt(entityId).Hurt(StoveBurn.DAMAGE, BURN_CAUSE, None, None, False)


def _hot(args, entityId):
    """这一刻照 JE 烫不烫，冰霜行者以外的几条，先判便宜的：碰到烤架区、没潜行（读不到也按潜行算：isSteppingCarefully）、不防火（按类型记着）。"""
    foot = compFactory.CreatePos(entityId).GetFootPos()
    size = compFactory.CreateCollisionBox(entityId).GetSize()
    if foot is None or not size:
        return False
    touching = StoveBurn.touchesGrill((args["blockX"], args["blockY"], args["blockZ"]), foot, size[0], size[1])
    sneaking = touching and GetEngineTypeStr(entityId) == "minecraft:player" and compFactory.CreatePlayer(entityId).isSneaking() is not False
    fireImmune = lambda: _immunity.of(GetEngineTypeStr(entityId), compFactory.CreateEntityEvent(entityId).GetComponents)
    return StoveBurn.hotFloor(touching, sneaking, True, fireImmune)


def _frostWalker(entityId):
    """脚上那件带不带冰霜行者：读那一格的物品字典（GetEntityItem，玩家、生物都能读），看 enchantData。只在真要扎的那一刻读：
    以前每个踩炉事件都调 GetEquItemEnchant，脚上没东西时引擎每调一次往调试日志写一行（StoveBurn 的说明）。"""
    return StoveBurn.bootsHaveFrostWalker(compFactory.CreateItem(entityId).GetEntityItem(StoveBurn.ARMOR_POS, StoveBurn.FOOT_SLOT))


@registerHandler("EntityRemoveEvent")
def OnBurnedEntityGone(args):
    _burns.forget(args.get("id"))             # 实体没了（死了、被清除、玩家下线）：丢掉它挨烫的记录


@registerHandler("BlockRemoveServerEvent", match=GrillBlocks.isGrill)
def OnStoveRemove(args):
    blockPos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimension"]
    if StoveSwap.claims(dimensionId, blockPos, args["fullName"], time.time()):
        return                                                # 点火 / 灭火换方块：东西跟着带过去，不是拆了（StoveSwap）
    _pacer.forget((dimensionId, blockPos))
    HandGrill.forget(dimensionId, blockPos)
    StoveLook.forget(dimensionId, blockPos)
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    if not blockEntityData:
        return
    for index in range(STOVE_SLOTS):
        data = blockEntityData[str(index)]
        itemDict = data.get("itemDict") if data else None
        if itemDict:
            ScatterItem(dimensionId, blockPos, ItemData.restored(itemDict))
    DropLegacyDisplays(blockEntityData)
    Publish(dimensionId, blockPos, KIND_STOVE, {})
