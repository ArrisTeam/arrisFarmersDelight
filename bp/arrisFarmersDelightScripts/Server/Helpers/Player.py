# -*- coding: utf-8 -*-
"""Player - 玩家相关的小工具：交互冷却、扣物品、扣耐久、给物品（服务端）"""
import random

from . import Settle
from .Engine import compFactory, levelId, System, Call, SetCarriedItem
from .Fx import ToAllPlayerPlaySound
from ...Shared.Rules import KnifeWear

# 交互冷却（秒）：防止一次点击被多个事件 / 按住右键的连发重复处理
USE_COOLDOWN = 0.2
_CD_ATTR = "arrisUsedCD"


def IsCreative(playerId):
    return compFactory.CreateGame(levelId).GetPlayerGameType(playerId) == 1


def ResetPlayerUsedCD(playerId):
    compFactory.CreateModAttr(playerId).SetAttr(_CD_ATTR, False)


def SetPlayerUsedCD(playerId):
    """玩家还在交互冷却中返回 True（调用方应直接 return）；否则开始冷却、让玩家挥一下手并返回 False。

    所有交互处理共用一个冷却：同一次点击会同时触发 ServerItemUseOnEvent 与 ServerBlockUseEvent，
    按住右键时引擎每 tick 重发事件，先处理的一方认领这次点击，其余在冷却内直接返回。
    """
    cd = compFactory.CreateModAttr(playerId).GetAttr(_CD_ATTR)
    if cd:
        return True
    compFactory.CreateModAttr(playerId).SetAttr(_CD_ATTR, True)
    compFactory.CreateGame(levelId).AddTimer(USE_COOLDOWN, ResetPlayerUsedCD, playerId)
    Call(playerId, "PlayAttackAnimationCommon", None)
    return False


def SetNotCreateItem(playerId, itemDict):
    """非创造模式下扣掉手里物品 1 个（itemDict 就是手里那件物品，会被就地改 count；引擎没换上时改回去）。
    返回扣成了没有（创造模式不扣也算成）：炉灶放上去的据此撤回（Helpers/Settle）。"""
    if IsCreative(playerId):
        return True
    itemDict["count"] -= 1
    if SetCarriedItem(playerId, itemDict):
        return True
    itemDict["count"] += 1
    return False


def SetCarriedDurability(playerId, itemDict, dimensionId, pos):
    """手上的工具照 JE 的 hurtAndBreak(1) 磨一点（ItemStack.hurt，规则 Shared/Rules/KnifeWear.hurt）：创造模式、不会坏的不扣，"耐久"魔咒每级
    有 nextInt(级 + 1) > 0 的概率免掉，剩余耐久降到 0 以下才碎（引擎的约定）——碎了手里清空、在 pos 响一声破碎。itemDict 就是手里那件
    （要保留 userData 就带 userData 取），就地改它的 durability 再整件写回去。经典砧板切一件、菌落收割、锄沃土、打火石点炉灶 / 铲子灭火、
    刀挖方块 / 雕南瓜（Server/Tools.WearHeldKnife）都走这里。"会不会坏"按最大耐久认、不按物品类型：组件式的物品（农夫乐事的刀）引擎给的类型是空串
    （2026-12-09 实机）；网易的物品字典里不会坏的东西 durability 也读作 0，所以要问物品信息。
    返回手里的写成了没有（不用写的——创造模式、不会坏的、免掉了——也算成；碎了的那一声是表现层，出错不算）：砧板切一件据此把板改回去。"""
    info = compFactory.CreateItem(levelId).GetItemBasicInfo(itemDict["newItemName"], itemDict.get("newAuxValue") or 0) or {}
    outcome, left = KnifeWear.hurt(itemDict.get("durability"), info.get("maxDurability"), KnifeWear.unbreakingOf(itemDict), IsCreative(playerId),
                                   random.randint)
    if outcome == KnifeWear.WEAR:
        itemDict["durability"] = left
        return SetCarriedItem(playerId, itemDict)
    if outcome == KnifeWear.BREAK:
        if not SetCarriedItem(playerId, None):
            return False
        Settle.show("工具碎了的那一声", ToAllPlayerPlaySound, dimensionId, pos, "random.break")
    return True


def GiveOrDropItem(playerId, itemDict, dimensionId=None):
    """给玩家物品；背包放不下时掉在玩家脚下（SpawnItemToPlayerInv 失败时物品不会凭空消失）。
    返回东西有着落了没有：进了背包、或者掉在了脚下是 True；两样都没成（读不到玩家的位置、引擎没生成掉落物）是 False，
    要结算的地方据此撤回（砧板空手取回：板上的还回去，Helpers/Settle）。"""
    if compFactory.CreateItem(playerId).SpawnItemToPlayerInv(itemDict, playerId):
        return True
    if dimensionId is None:
        dimensionId = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    pos = compFactory.CreatePos(playerId).GetFootPos()
    return pos is not None and bool(System.CreateEngineItemEntity(itemDict, dimensionId, pos))
