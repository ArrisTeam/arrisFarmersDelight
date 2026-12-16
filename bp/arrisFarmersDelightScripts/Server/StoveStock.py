# -*- coding: utf-8 -*-
"""StoveStock - 炉灶六个烤位上的东西：缺省数据、哪几个空着、放上去（FD 的 AbstractStoveBlockEntity.placeFood）（服务端）

经典右键（Server/Stove.py，一次一件）和设备接口（Server/DeviceStove.py，一次几件）共用这一份；烤不烤得了、盖没盖住、数据存不存得进、放哪几格由调用的一方先判。
放上去分两半（Helpers/Settle）：placeFood 只改方块实体数据（结算），返回改之前的值；玩家右键接着扣手里的，没扣成就撤回；
都结算好了再调 placed：手翻过的烤位交回 FD 原样（grill.farmersDelightsWay）、广播，附近的人看得到世界外观（StoveLook）时报 placed，
否则响一声放食物（FD 的 LANTERN_PLACE 0.5 / 1.0）；广播、声音出错只打日志，不影响结算。
烤位上的东西整件存（Shared/Rules/HandsOn/ItemData.stored：py2 的 unicode 换成 str、元组换成列表，方块实体数据只收这些），
拿出来交给引擎（丢出来、退回生食）时换回物品字典的样子（ItemData.restored）。
"""
import time

from . import HandGrill, StoveLook
from .Helpers import Settle
from .Helpers.BlockItems import PublishStove
from .Helpers.Fx import ToAllPlayerPlaySound
from ..Shared.Rules import GrillBlocks
from ..Shared.Rules.HandsOn import ItemData

STOVE_SLOTS = 6
# 每个烤位 30 秒（JE：炉灶按营火配方的 600 刻）：计时从 30 倒数到 0
COOK_TIMER = HandGrill.COOK_TIMER


def _empty():
    return {"itemDict": None, "cookTimer": COOK_TIMER}


def InitStoveData(blockEntityData):
    """炉灶 6 个烤位的默认数据；/setblock、结构放出的炉灶没走放置事件，用到时补上。"""
    for index in range(STOVE_SLOTS):
        blockEntityData[str(index)] = _empty()


def EnsureStoveData(blockEntityData):
    """缺的烤位补上默认数据，已经有的不动（只缺几个键的炉灶别把别的烤位上的东西清掉）。"""
    for index in range(STOVE_SLOTS):
        if blockEntityData[str(index)] is None:
            blockEntityData[str(index)] = _empty()


def freeSlots(blockEntityData):
    """空着的烤位，序号从小到大（FD 的 getNextEmptySlot 取第一个）；没补默认数据的烤位（/setblock 放的炉灶）算空。"""
    found = []
    for index in range(STOVE_SLOTS):
        slotData = blockEntityData[str(index)]
        if not (slotData and slotData.get("itemDict")):
            found.append(index)
    return found


def placeFood(blockEntityData, item, places):
    """item 一件一件放上 places 这几个空烤位的结算（FD 的 placeFood：一个烤位一件，FD 原样从头烤 COOK_TIMER 秒）：只改方块实体数据，
    存的是数量为 1 的一份（ItemData.stored），item 不改。返回改之前的值。"""
    kept = Settle.keep(blockEntityData, [str(place) for place in places])
    stack = ItemData.stored(item, 1)
    for place in places:
        blockEntityData[str(place)] = {"itemDict": dict(stack), "cookTimer": COOK_TIMER}
    return kept


def placed(dimensionId, blockPos, blockEntityData, places):
    """放上去以后：手翻过的烤位交回 FD 原样，广播；附近的人看得到世界外观时报 placed，否则响一声放食物（广播、声音出错不影响结算）。"""
    hand = HandGrill.peek(dimensionId, blockPos)
    if hand is not None:
        for place in places:
            hand.grill.farmersDelightsWay(place)
    Settle.show("炉灶放上去的广播", PublishStove, dimensionId, blockPos, blockEntityData)
    if StoveLook.enabled():
        Settle.show("炉灶放上去的世界外观", _look, dimensionId, blockPos, blockEntityData, hand, places)
    else:
        Settle.show("炉灶放上去的声音", ToAllPlayerPlaySound, dimensionId, (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5),
                    *GrillBlocks.SOUND_FOOD)


def _look(dimensionId, blockPos, blockEntityData, hand, places):
    StoveLook.event(dimensionId, blockPos, "placed", {"places": list(places)})
    StoveLook.tick(dimensionId, blockPos, blockEntityData, hand, time.time())
