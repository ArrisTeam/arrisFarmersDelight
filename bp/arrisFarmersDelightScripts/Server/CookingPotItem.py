# -*- coding: utf-8 -*-
"""CookingPotItem - 厨锅拆下来带着锅里的菜和改过的名字，放回去菜和名字还在（服务端）

JE：厨锅的战利品表用 copy_meal 把盛出格里那叠菜写进掉落的厨锅物品（BlockEntityTag），copy_name 把锅的名字写回物品；放下时方块实体
从物品里读回菜，setPlacedBy 把物品的名字给方块实体（界面标题用它，CookingPotBlockEntity.getName）；食材格、容器格、成品格里的东西照常掉出来；
创造模式拆不出物品（菜也就没了）。
基岩版：方块的战利品表改成空的，厨锅物品由这里在方块没了的时候掉——带着菜的把菜记在物品的 extraId 里、悬停文字写进 customTips
（规则见 Shared/Rules/PotItem.py），改过名的用官方接口 SetCustomName 写回名字（对照表 B-084）；精准采集不查战利品表，引擎照样再掉一口空锅，
挖掉以后把它拿走（Helpers/ScriptDrops）；放置前（ServerEntityTryPlaceBlockEvent，
这时还看得到手里的物品）记下它带的菜和名字（GetCustomName），方块实体建好时菜写进预览槽、名字写进 customName。界面标题读 customName
（Server/CookingPotHost.titleOf）。活塞推不动厨锅（JE 也是，Server/Pistons.py），方块没了就是拆了。
"""
import time

from .EventRegistry import registerHandler
from .Helpers import PotContainer
from .Helpers.Engine import compFactory, levelId, System, GetCarriedItem
from .Helpers.Player import IsCreative
from .Helpers.ScriptDrops import ScriptDrops
from ..Shared.Rules import PotItem
from ..Shared.Rules.SkilletRules import BreakMarks

NAME_KEY = "customName"         # 方块实体数据里锅的名字（str；没改过名的没有这个键）
_pending = PotItem.Pending()
_creativeBreaks = BreakMarks()
_drops = ScriptDrops("厨锅")


def _nameOf(playerId, item):
    """物品改过的名字（铁砧改的，官方接口 GetCustomName）；没有为 None。要写进方块实体数据，换成 str（py2 的 unicode 引擎只打日志、不存）。"""
    name = compFactory.CreateItem(playerId).GetCustomName(item)
    return PotContainer.plain(name) if name else None


@registerHandler("ServerEntityTryPlaceBlockEvent", match=PotItem.POT)
def OnTryPlacePot(args):
    # 手里这口锅带着菜、改过名：记下来，方块实体建好时写进去（放置被别的处理函数取消的话，这笔记录过几秒自己作废）。
    # 每次试放都先把这一格上一次的记录清掉：带菜的锅放置被取消、几秒内又在同一格放了一口空锅，空锅不能拿到那份菜（带菜的那口还在背包里，等于复制）
    key = (args["dimensionId"], args["x"], args["y"], args["z"])
    _pending.take(key, time.time())
    held = GetCarriedItem(args["entityId"], True)
    if not held or held.get("newItemName") != PotItem.POT:
        return
    meal, name = PotItem.mealOf(held.get("extraId") or ""), _nameOf(args["entityId"], held)
    if meal or name:
        _pending.put(key, (meal, name), time.time())


def attachPending(blockEntityData, dimensionId, blockPos):
    """方块实体建好了：刚放下去的那口锅带的菜放进预览槽，名字记进 customName。"""
    pending = _pending.take((dimensionId,) + tuple(blockPos), time.time())
    meal, name = pending if pending else (None, None)
    if meal:
        PotContainer.setPreview(blockEntityData, meal)
    if name:
        blockEntityData[NAME_KEY] = name


@registerHandler("ServerPlayerTryDestroyBlockEvent", match=PotItem.POT)
def OnTryBreakPot(args):
    # 创造模式的玩家拆厨锅：JE 的战利品表只在非创造时结算，不掉厨锅（方块真没了时在 dropPot 里认这笔记录）
    _drops.aim(args)
    if IsCreative(args["playerId"]):
        _creativeBreaks.put((args["dimensionId"], args["x"], args["y"], args["z"]), time.time())


def dropPot(blockEntityData, dimensionId, blockPos):
    """厨锅没了：掉一口厨锅物品，锅里那叠菜跟着它走（JE 的 copy_meal），改过的名字写回去（copy_name）；创造模式拆的不掉。"""
    meal = PotContainer.preview(blockEntityData) if blockEntityData else {}
    if meal:
        PotContainer.setPreview(blockEntityData, None)
    if _creativeBreaks.take((dimensionId,) + tuple(blockPos), time.time()):
        return
    itemComp = compFactory.CreateItem(levelId)
    info = itemComp.GetItemBasicInfo(meal["newItemName"], meal.get("newAuxValue") or 0) if meal else None
    item = PotItem.itemOf(meal, (info or {}).get("itemName"))
    name = blockEntityData[NAME_KEY] if blockEntityData else None
    if name:
        itemComp.SetCustomName(item, name)
    entityId = System.CreateEngineItemEntity(item, dimensionId, (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5))
    _drops.made(dimensionId, blockPos, entityId)


@registerHandler("DestroyBlockEvent", match=PotItem.POT)
def OnPotMined(args):
    # 精准采集：引擎照样掉的那一口空锅拿走，留 dropPot 掉的那一口
    _drops.settle(args)
