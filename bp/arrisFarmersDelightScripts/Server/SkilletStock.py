# -*- coding: utf-8 -*-
"""SkilletStock - 放下的煎锅里那一叠：放进去（JE 的 SkilletBlockEntity.addItemToCook）、取出来（SkilletBlock.use 空手取回）（服务端）

经典右键（Server/Skillet.py）和设备接口（Server/DevicePan.py）共用这一份；收不收（煎不煎得了、含不含水）、放几个、东西给谁由调用的一方管。
- 放进去：锅空着、或锅里是同一种（数据也一样，Helpers/Items.CanStack）才收，叠到一叠的最大数量为止（room）。收了这锅回到 FD 原样
  （HandFrying.byFarmersDelight：手工煎的进度清零）、写进方块实体数据 cookingDict、广播（Helpers/BlockItems）、这一件的计时从头算
  （Helpers/PanContents.restartTimer，和 Skillet._timerStart 同一个算法），响一声挂灯（SkilletBlock.java:83）；锅原本是空的又在热源上，先响一声下料
  （SkilletBlockEntity.java:188-190；声音在 Shared/Rules/SkilletRules 的 SOUND_*）。
- 取出来：没有声音，这锅回到 FD 原样、广播；取空了计时从头算（取一部分时接着煎手里这一件）。
"""
from . import HandFrying
from .Helpers import PanContents
from .Helpers.BlockItems import PublishSkillet
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.Items import CanStack, GetMaxStack
from ..Shared.Rules import SkilletRules as Rules

KEY = PanContents.KEY


def room(pan, item):
    """锅里还放得下几个 item：锅空着是一整叠，锅里是同一种（数据也一样）叠到满为止，别的东西是 0。"""
    if pan and not CanStack(pan, item):
        return 0
    return max(0, GetMaxStack(item) - (pan["count"] if pan else 0))


def fill(dimensionId, blockPos, blockEntityData, item, moved):
    """把 item 的 moved 个放进锅（放不放得进、放几个由调用的一方用 room 先算好）。返回锅里现在的那一叠。"""
    pan = blockEntityData[KEY]
    HandFrying.byFarmersDelight(dimensionId, blockPos, blockEntityData)
    stack = dict(pan) if pan else dict(item)
    stack["count"] = (pan["count"] if pan else 0) + moved
    blockEntityData[KEY] = stack
    PublishSkillet(dimensionId, blockPos, stack)
    PanContents.restartTimer(blockEntityData)
    center = (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5)
    if not pan and blockEntityData["heatEnable"] is True:          # 锅原本是空的又在热源上：先一声下料
        ToAllPlayerPlaySound(dimensionId, center, *Rules.SOUND_ADD_FOOD)
    ToAllPlayerPlaySound(dimensionId, center, *Rules.SOUND_PLACE)  # 每次放进去都再一声挂灯
    return stack


def takeOut(dimensionId, blockPos, blockEntityData, count=None):
    """从锅里取走 count 个（None：整叠）。返回取下来的那些（数据原样）；锅空着是 None（计时照样回到起点，同 JE 空手点空锅）。"""
    pan = blockEntityData[KEY]
    taken = None
    if pan:
        HandFrying.byFarmersDelight(dimensionId, blockPos, blockEntityData)
        taken = dict(pan)
        taken["count"] = pan["count"] if count is None else min(count, pan["count"])
        left = dict(pan, count=pan["count"] - taken["count"]) if pan["count"] > taken["count"] else None
        blockEntityData[KEY] = left
        PublishSkillet(dimensionId, blockPos, left)
    if not blockEntityData[KEY]:
        PanContents.restartTimer(blockEntityData)
    return taken
