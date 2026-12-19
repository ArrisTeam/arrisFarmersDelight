# -*- coding: utf-8 -*-
"""Straw - 刀具收割：草丛 / 高草丛 / 沙地灌木 / 成熟麦子 / 成熟稻穗额外掉稻草，刀收成熟稻穗得稻米；两种捆放下时的朝向（服务端）

JE 的 straw_from_* 战利品修改器只在拿 straw_harvesters 标签（刀）破坏时生效；概率表在 Shared/Data/Farming.py 的
STRAW_SOURCES，判定在 Shared/Rules/StrawRules.py。是不是刀沿用 Helpers/Items.IsKnife（knifeList 加上 arris:knife 标签）。
稻穗的战利品表按 JE 掉 rice_panicle；拿刀收时（rice_panicles.json 里 match_tool 刀的那一支）换成稻米。精准采集不查战利品表、掉方块自己，也在这里换。
稻草捆、稻米捆（对照表 A-161）：放下以后照点的那一面写方块态（稻草捆竖着 / 横着，稻米捆六个朝向；规则 Shared/Rules/BaleFacing）。
"""
from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, levelId, System, GetCarriedItem
from .Helpers.Items import IsKnife
from .Helpers.MinedDrops import ReplaceDrops, SilkTouch
from .Helpers.Player import IsCreative
from ..Shared.Data.Farming import STRAW_SOURCES
from ..Shared.Rules import BaleFacing
from ..Shared.Rules.StrawRules import strawChance
from ..Shared.Rules.Ticks import probability

RIPE_PANICLE, PANICLE, RICE = "arris:rice_upper_crop_stage3", "arris:rice_panicle", "arris:rice"


def _heldKnife(playerId):
    """玩家手里拿着刀（创造模式没有掉落，不算）。"""
    if IsCreative(playerId):
        return False
    held = GetCarriedItem(playerId)
    return bool(held) and IsKnife(held["newItemName"])


def _dropAt(args, itemName):
    pos = (args["x"] + 0.5, args["y"], args["z"] + 0.5)
    System.CreateEngineItemEntity({"itemName": itemName, "count": 1, "auxValue": 0}, args["dimensionId"], pos)


@registerHandler("DestroyBlockEvent", match=STRAW_SOURCES)
def OnDestroyStrawSource(args):
    if not _heldKnife(args["playerId"]):
        return
    if probability(strawChance(STRAW_SOURCES, args["fullName"], args.get("auxData"))):
        _dropAt(args, "arris:straw")


@registerHandler("DestroyBlockEvent", match=RIPE_PANICLE)
def OnDestroyRipePanicle(args):
    # 刀收成熟的稻穗掉稻米，别的工具掉稻穗。引擎掉的是战利品表的那一个稻穗，精准采集掉的是方块自己：换成该掉的（旁边地上原有的不动：引擎会把掉的并进去）
    playerId = args["playerId"]
    knife = _heldKnife(playerId)
    given = [(PANICLE, 1)] if knife and not SilkTouch(playerId, args["dimensionId"]) else None
    ReplaceDrops(args, [(RICE if knife else PANICLE, 1)], "稻穗", given)


@registerHandler("EntityPlaceBlockAfterServerEvent", match=BaleFacing.BALES)
def OnBalePlaced(args):
    # JE：稻草捆按点的那一面的轴竖着 / 横着放，稻米捆朝着点的那一面（事件的 face 是被点的那一面）。/setblock、结构放的不来这个事件，是缺省的竖着 / 朝上
    changes = BaleFacing.placedStates(args["fullName"], args["face"])
    if not changes:
        return
    pos, dimensionId = (args["x"], args["y"], args["z"]), args["dimensionId"]
    stateComp = compFactory.CreateBlockState(levelId)
    states = dict(stateComp.GetBlockStates(pos, dimensionId) or {})
    states.update(changes)
    stateComp.SetBlockStates(pos, states, dimensionId)
