# -*- coding: utf-8 -*-
"""SkilletStock - 放下的煎锅里那一叠：放进去（JE 的 SkilletBlockEntity.addItemToCook）、取出来（SkilletBlock.use 空手取回）（服务端）

经典右键（Server/Skillet.py）和设备接口（Server/DevicePan.py）共用这一份；收不收（煎不煎得了、含不含水、数据存不存得进）、放几个、东西给谁由调用的一方管。
每一步分两半（Helpers/Settle）：fill / takeOut 只改方块实体数据（结算），返回改之前的值；玩家右键接着扣手里的 / 塞给他，没成就撤回；
都结算好了再调 filled / tookOut：这锅回到 FD 原样（HandFrying.byFarmersDelight：手工煎的进度清零）、广播（Helpers/BlockItems）、声音（出错只打日志）。
- 放进去：锅空着、或锅里是同一种（数据也一样，Helpers/Items.CanStack）才收，叠到一叠的最大数量为止（room）。整件存进方块实体数据 cookingDict
  （Shared/Rules/HandsOn/ItemData.stored：py2 的 unicode 换成 str、元组换成列表，方块实体数据只收这些；存不进去的由调用的一方先用 ItemData.storable 挡掉），
  这一件的计时从头算（Helpers/PanContents.restartTimer，和 Skillet._timerStart 同一个算法）；响一声挂灯（SkilletBlock.java:83），
  锅原本是空的又在热源上，先响一声下料（SkilletBlockEntity.java:188-190；声音在 Shared/Rules/SkilletRules 的 SOUND_*）。
- 取出来：没有声音；取空了计时从头算（取一部分时接着煎手里这一件）；取出来的换回物品字典的样子（ItemData.restored）。
"""
from . import HandFrying
from .Helpers import PanContents, Settle
from .Helpers.BlockItems import PublishSkillet
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.Items import CanStack, GetMaxStack
from ..Shared.Rules import SkilletRules as Rules
from ..Shared.Rules.HandsOn import ItemData

KEY = PanContents.KEY
KEYS = (KEY, "cookTimer")         # 放进去 / 取出来改的键：撤回只写回它们


def room(pan, item):
    """锅里还放得下几个 item：锅空着是一整叠，锅里是同一种（数据也一样）叠到满为止，别的东西是 0。"""
    if pan and not CanStack(pan, item):
        return 0
    return max(0, GetMaxStack(item) - (pan["count"] if pan else 0))


def fill(blockEntityData, item, moved):
    """把 item 的 moved 个放进锅的结算（放不放得进、放几个由调用的一方用 room 先算好）：只改方块实体数据。返回改之前的值。"""
    kept = Settle.keep(blockEntityData, KEYS)
    pan = blockEntityData[KEY]
    stack = dict(pan) if pan else ItemData.stored(item)
    stack["count"] = (pan["count"] if pan else 0) + moved
    blockEntityData[KEY] = stack
    PanContents.restartTimer(blockEntityData)
    return kept


def filled(dimensionId, blockPos, blockEntityData, kept):
    """放进去以后：这锅回到 FD 原样、广播，锅原本是空的（kept 里记着的）又在热源上先响一声下料，再响一声挂灯（广播、声音出错不影响结算）。"""
    HandFrying.byFarmersDelight(dimensionId, blockPos, blockEntityData)
    Settle.show("煎锅放进去的广播", PublishSkillet, dimensionId, blockPos, blockEntityData[KEY])
    center = (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5)
    if not kept[KEY] and blockEntityData["heatEnable"] is True:          # 锅原本是空的又在热源上：先一声下料
        Settle.show("煎锅下料的声音", ToAllPlayerPlaySound, dimensionId, center, *Rules.SOUND_ADD_FOOD)
    Settle.show("煎锅挂灯的声音", ToAllPlayerPlaySound, dimensionId, center, *Rules.SOUND_PLACE)  # 每次放进去都再一声挂灯


def takeOut(blockEntityData, count=None):
    """从锅里取走 count 个（None：整叠）的结算：只改方块实体数据。返回 (取下来的那些（数据原样，ItemData.restored）, 改之前的值)；
    锅空着取到的是 None（计时照样回到起点，同 JE 空手点空锅）。"""
    kept = Settle.keep(blockEntityData, KEYS)
    pan = blockEntityData[KEY]
    taken = None
    if pan:
        taken = ItemData.restored(pan)
        taken["count"] = pan["count"] if count is None else min(count, pan["count"])
        blockEntityData[KEY] = dict(pan, count=pan["count"] - taken["count"]) if pan["count"] > taken["count"] else None
    if not blockEntityData[KEY]:
        PanContents.restartTimer(blockEntityData)
    return taken, kept


def tookOut(dimensionId, blockPos, blockEntityData, taken):
    """取出来以后（没有声音）：取到了东西这锅回到 FD 原样、广播（出错不影响结算）。"""
    if taken:
        HandFrying.byFarmersDelight(dimensionId, blockPos, blockEntityData)
        Settle.show("煎锅取出来的广播", PublishSkillet, dimensionId, blockPos, blockEntityData[KEY])
