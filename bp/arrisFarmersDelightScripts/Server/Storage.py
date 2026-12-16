# -*- coding: utf-8 -*-
"""Storage - 橱柜这一下归它、堆肥桶接受本模组物品；导入篮子的模块来登记它（服务端）

橱柜与篮子是 netease:block_chest，界面与存储都由引擎负责；篮子吸掉落物在 Basket.py，橱柜的开门 / 关门声和开着门的样子在 CabinetDoors.py（端点模块，ModServer 导入；改橱柜方块态的唯一一处是 CabinetStates.py）
（客户端报开 / 关、按格子数人头，第一个人打开响开门声、最后一个人离开响关门声，照 JE；原来这里每次右键都响开门声、没有关门声）。
橱柜的方块 JSON 写着 netease:block_chest.mute 为 true，照官方文档是关掉引擎自己的开关声。
堆肥桶右键收本包的东西由这里做（概率、层数、声音照 JE 的 ComposterBlock），每收一件冒 10 颗堆肥粒子（JE handleFill；位置 Shared/Rules/UseBursts，
广播 Helpers/Fx.ToAllPlayerBurst，原来放的是骨粉的绿色粒子）。漏斗往堆肥桶里送是引擎自己做的：物品 JSON 写了 netease:compostable
（Shared/Rules/Composter.engineChance），方块物品和下游登记的写不了，只有右键认。
"""
import random

from . import Basket  # noqa: F401 - 导入即登记
from .CabinetStates import isCabinet
from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, levelId, GetCarriedItem
from .Helpers.Fx import ToAllPlayerBurst, ToAllPlayerPlaySound
from .Helpers.Player import SetPlayerUsedCD, SetNotCreateItem
from ..Shared.Data.Farming import ComposterItemDict
from ..Shared.Rules import Composter, UseBursts
from ..Shared.Rules.Ticks import probability

COMPOSTER = "minecraft:composter"
FILL = "composter_fill_level"

# 原版堆肥桶要登记后才会触发 ServerBlockUseEvent
compFactory.CreateBlockUseEventWhiteList(levelId).AddBlockItemListenForUseEvent(COMPOSTER + ":*")


@registerHandler("ServerBlockUseEvent", match=isCabinet)
def OnOpenCabinet(args):
    # JE 的 CabinetBlock.use 总是 CONSUME：这一下归橱柜（开界面是引擎的事），占住交互冷却、别的处理不再接。开门 / 关门声在 CabinetDoors 按人头放。
    # 橱柜 = cabinetList ∪ 方块标签 farmersdelight:cabinets（下游的柜子也是：不然拿着派点它，柜子开了、派也放到了旁边）
    SetPlayerUsedCD(args["playerId"])


def _fill(pos, dimensionId):
    """堆肥桶的方块状态和层数（读不到层数是 None）。"""
    blockStates = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId)
    return blockStates, (blockStates or {}).get(FILL)


def _claims(level, itemDict):
    """这一下归不归堆肥桶：手里是能堆肥的、桶没到 8 层（7 层也归：不收、不扣，但也不让别的处理把东西放下）。
    JE ComposterBlock.use：不潜行时方块的 use 先于物品；8 层是取骨粉，交给原版。"""
    return bool(itemDict) and (itemDict["newItemName"], itemDict["newAuxValue"]) in ComposterItemDict and \
        level is not None and level < Composter.FULL


def _compost(playerId, itemDict, pos, dimensionId, blockStates):
    # 0 层第一件必成，1~6 层按概率涨一层、成不成都扣一件，7 层不收不扣，涨到 7 层后 1 秒变成可取的 8 层（Shared/Rules/Composter.py）
    level = blockStates[FILL]
    if not Composter.accepts(level) or SetPlayerUsedCD(playerId) is True:
        return                                         # 按住右键每刻重发：一下只放一件（JE 的右键间隔 4 刻）；同一下的另一个事件也在这里挡住
    x, y, z = pos
    SetNotCreateItem(playerId, itemDict)
    item = (itemDict["newItemName"], itemDict["newAuxValue"])
    after = Composter.nextLevel(level, level > 0 and probability(ComposterItemDict[item]))
    # JE handleFill（原版一样）：每放一件只响一声，涨了一层 fill_success，没涨 fill；成没成都冒 10 颗堆肥粒子，落在收完以后那一层的堆肥面上方（C-121）
    ToAllPlayerPlaySound(dimensionId, (x + 0.5, y, z + 0.5), Composter.fillSound(after > level))
    ToAllPlayerBurst(dimensionId, UseBursts.COMPOSTER, UseBursts.composterPositions(pos, after, random))
    if after > level:
        blockStates[FILL] = after
        compFactory.CreateBlockState(levelId).SetBlockStates(pos, blockStates, dimensionId)
        if after == Composter.READY:
            compFactory.CreateGame(levelId).AddTimer(Composter.READY_SECONDS, _ripen, pos, dimensionId)


# 优先级 100：排在野生作物（99）、物品放成方块（98，派）、种水稻（50）之前，见 Server/ModServer.py 的优先级表——
# 派、菌落、填馅南瓜这些能堆肥又能放成方块的东西点堆肥桶，不潜行时归堆肥（JE：方块的 use 在先），不放成方块
@registerHandler("ServerItemUseOnEvent", match=COMPOSTER, priority=100)
def OnUseItemOnComposter(args):
    playerId = args["entityId"]
    if compFactory.CreatePlayer(playerId).isSneaking() is True:
        return                                         # 潜行：JE 不调方块的 use，照常放方块
    pos = (args["x"], args["y"], args["z"])
    blockStates, level = _fill(pos, args["dimensionId"])
    if level == Composter.FULL:
        return True                                    # 8 层：JE / 原版这一下是取骨粉——让后面的"放成方块"让开，但不置 ret，交给原版取
    if not _claims(level, args["itemDict"]):
        return
    args["ret"] = True
    _compost(playerId, args["itemDict"], pos, args["dimensionId"], blockStates)
    return True


@registerHandler("ServerBlockUseEvent", match=COMPOSTER)
def OnUseComposter(args):
    playerId = args["playerId"]
    pos = (args["x"], args["y"], args["z"])
    blockStates, level = _fill(pos, args["dimensionId"])
    handItemDict = GetCarriedItem(playerId)
    if not _claims(level, handItemDict):
        return
    args["cancel"] = True                              # 这一下归堆肥（7 层也是：不收，也不放下）
    _compost(playerId, handItemDict, pos, args["dimensionId"], blockStates)


def _ripen(pos, dimensionId):
    # 7 层过 1 秒变成可取的 8 层（引擎自己已经变了、或者被挖掉了就不管）
    blockStates = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId)
    if not blockStates or blockStates.get(FILL) != Composter.READY:
        return
    blockStates[FILL] = Composter.FULL
    compFactory.CreateBlockState(levelId).SetBlockStates(pos, blockStates, dimensionId)
    ToAllPlayerPlaySound(dimensionId, (pos[0] + 0.5, pos[1], pos[2] + 0.5), "block.composter.ready")

