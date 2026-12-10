# -*- coding: utf-8 -*-
"""Livestock - 狗粮 / 马饲料喂给驯服的狼、马类的增益，马驴骡被马饲料吸引、狼向本包的肉讨食（服务端）

喂食照 JE 的 DogFoodItem / HorseFeedItem：真点一下驯服的生物，回满血并得到状态效果，吃掉手里一份（狗粮还给一个碗，创造模式不耗），
在它身上冒 5 颗 FD 的星星（位置 Shared/Rules/UseBursts.starPositions，广播 Helpers/Fx.ToAllPlayerBurst）。
JE 在"玩家右键实体"的事件里处理；这边接 PlayerDoInteractServerEvent：生物的 minecraft:interact 有一条对上了、玩家真点了才来
（2026-12-10 实机，键鼠：准星对着不点不来，每点一下正好一次；参数 playerId、interactEntityId、itemDict = 点之前手里的东西）。
那一条是 Server/AnimalFood 运行时并进去的"玩家 + 手里是狗粮 / 马饲料"（Shared/Data/Mobs.FEED_INTERACTIONS，规则 Shared/Rules/FeedInteract.py），
没驯服的也有，所以点没驯服的狼不会把狗粮吃掉；没驯服的这里什么都不做（JE 落到原版：野马发怒、成年野狼吃掉狗粮，没做，C-041）。
不接 PlayerInteractServerEvent：官方文档写它在"玩家可以与实体交互时"就来（键鼠是准星对着实体时、触屏是出现交互按钮时），
2026-12-10 实机：准星对上驯服的马、不点，它就来了、照旧喂掉了一份（2026-12-10 以前就是这样）；在里面置 cancel 还会把真交互挡掉。
不借原版的治疗 / 繁殖组件（那条路只在生物满血时才触发喂食事件，也只认马和狼）。
喂食规则与吸引 / 讨食的组件都在 Shared/Data/Mobs.py。猫、鸡、猪、兔子、鹦鹉、狼认本包的食物（吸引、繁殖、喂小崽、驯服、治疗）是 Server/AnimalFood.py。
"""
import random

from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, GetCarriedItem, GetEngineTypeStr
from .Helpers.Fx import ToAllPlayerBurst, ToAllPlayerPlaySound
from .Helpers.Player import GiveOrDropItem, IsCreative, SetNotCreateItem, SetPlayerUsedCD
from ..Shared.Data.Mobs import livestockComponents
from ..Shared.Rules import JeSounds, UseBursts
from ..Shared.Rules.Livestock import HEALTH, feedFor, isTamed


@registerHandler("AddEntityServerEvent", match=livestockComponents)
def InitLivestockComponents(args):
    # 给原版马、驴、骡追加吸引组件、狼追加讨食组件（加上本模组的物品）；喂食那一条交互由 Server/AnimalFood 晚两拍并
    eventComp = compFactory.CreateEntityEvent(args["id"])
    for name, value in livestockComponents[args["engineTypeStr"]].items():
        eventComp.AddActorComponent(name, value)


def _isTamed(entityId):
    tamedFlag = compFactory.CreateEntityDefinitions(entityId).IsTamed()
    ownerId = compFactory.CreateActorOwner(entityId).GetEntityOwner() if tamedFlag is None else None
    return isTamed(tamedFlag, ownerId)


@registerHandler("PlayerDoInteractServerEvent")
def OnFeedTamedAnimal(args):
    # 真点了驯服的目标：回满血、加状态效果、吃掉一份。这一下引擎已经交给了并进去的那一条交互（use_item 为假，引擎不扣东西），
    # 不骑也不开背包（minecraft:interact 先于骑乘：Strata 引擎研究 interact.md §4）。原版的马铠、鞍、狼铠……点上了也来这个事件：手里不是饲料就不管。
    # 手里是什么照服务端现在读的，不看事件里的 itemDict。没驯服的什么都不发生：JE 落到原版（野马 / 驴 / 骡 / 羊驼发怒，成年野狼把狗粮当肉吃掉、
    # 进求爱），这边没做，见 docs/ARCHITECTURE.md「和 JE 的出入」（对照表 C-041）
    playerId = args["playerId"]
    victimId = args["interactEntityId"]
    carried = GetCarriedItem(playerId)
    feed = feedFor((carried or {}).get("newItemName"), GetEngineTypeStr(victimId))
    if feed is None or not _isTamed(victimId) or SetPlayerUsedCD(playerId) is True:
        return
    compFactory.CreateAttr(victimId).ResetToMaxValue(HEALTH)
    effectComp = compFactory.CreateEffect(victimId)
    for effectName, seconds, amplifier in feed["effects"]:
        effectComp.AddEffectToEntity(effectName, seconds, amplifier, True)
    dimensionId = compFactory.CreateDimension(victimId).GetEntityDimensionId()
    foot = compFactory.CreatePos(victimId).GetFootPos()
    ToAllPlayerPlaySound(dimensionId, JeSounds.blockCenterOf(foot), feed["sound"], JeSounds.FEED_VOLUME, JeSounds.FEED_PITCH)
    size = compFactory.CreateCollisionBox(victimId).GetSize()
    if foot and size:
        ToAllPlayerBurst(dimensionId, UseBursts.STAR, UseBursts.starPositions(foot, size[0], size[1], random))   # JE 的 5 颗星星（C-039）
    SetNotCreateItem(playerId, carried)
    if feed["returns"] and not IsCreative(playerId):
        GiveOrDropItem(playerId, {"itemName": feed["returns"], "count": 1}, dimensionId)
