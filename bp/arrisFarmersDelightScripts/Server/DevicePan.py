# -*- coding: utf-8 -*-
"""DevicePan - 设备接口的煎锅（放在地上的）：状态（锅里那一叠、煎成什么、这一件还剩几秒、热不热、含不含水）和放进去、取出来（服务端）

放进去、取出来走经典右键的同一步（Server/SkilletStock 的 room / fill / takeOut）：这锅回到 FD 原样、广播、计时、声音和玩家做同一下一样。
和玩家的出入：东西不从执行者手里扣、不往他手里塞（放进去的个数在 moved，取出来的进 items）；煎不了、含水回 wrong_item / waterlogged，
said 是玩家那一下的提示。煎好的照原玩法从锅里弹出来（Server/Skillet 的 tick），接口不另外交给调用方。
"这一件还剩几秒"只对 FD 原样煎的那一叠有数（Server/Skillet：计时从起点倒数到 1，起点 = 一件几秒 + 1）；沉浸式交互前置的厨师颠过的那一锅
（HandFrying：两面分开煎、等人颠）是 None。
"""
from . import HandFrying, Skillet, SkilletStock
from .Helpers import PanContents
from .Helpers.BlockItems import DropLegacyDisplays
from .Helpers.Heat import IsHeatedAt
from .Helpers.Items import CanStack, Piles
from ..Api.ExtensionApi import DeviceCalls as Calls
from ..Shared.Data import Tips
from ..Shared.Rules import Grilling
from ..Shared.Rules import HandsOnOptions as Options
from ..Shared.Rules.HandsOn import Frying, ItemData

BLOCKS = (Skillet.SKILLET,)


def _pan(blockEntityData):
    item = blockEntityData[PanContents.KEY]
    return ItemData.copyOf(item) if item and item.get("newItemName") and (item.get("count") or 0) > 0 else None


def _byHand(dimensionId, blockPos, blockEntityData):
    """这一锅是不是厨师颠过、两面分开煎的（HandFrying；重启后还没读回来的看存档）。站点关了的按 FD 原样。"""
    if not Options.skillet():
        return False
    hand = HandFrying.peek(dimensionId, blockPos)
    if hand is not None:
        return hand.frying.byHand
    saved = blockEntityData[HandFrying.SAVE_KEY]
    return bool(saved) and Frying.Frying().load(saved).byHand


def view(dimensionId, blockPos, blockName, blockEntityData):
    item = _pan(blockEntityData)
    cooked = Grilling.resultOf(item["newItemName"], item["newAuxValue"]) if item else None
    remaining = total = None
    if cooked is not None and not _byHand(dimensionId, blockPos, blockEntityData):
        total = Skillet._timerStart(blockEntityData) - 1.0
        timer = blockEntityData["cookTimer"]
        known = isinstance(timer, (int, float)) and not isinstance(timer, bool)
        remaining = min(max(float(timer) - 1.0, 0.0), total) if known else total
    return {"heated": IsHeatedAt(blockPos, dimensionId), "waterlogged": PanContents.isWaterlogged(dimensionId, blockPos), "item": item,
            "result": {"newItemName": cooked, "newAuxValue": item["newAuxValue"], "count": 1} if cooked else None,
            "remaining": remaining, "total": total, "idle": item is None}


def act(request, blockEntityData, actor):
    """skillet.item 放进去 / 取出来。"""
    if request.verb == Calls.INSERT:
        return _insert(request, blockEntityData)
    return _extract(request, blockEntityData)


def _insert(request, blockEntityData):
    item = request.item
    if not Grilling.canCook(item["newItemName"], item["newAuxValue"]):           # 营火配方：表，或引擎的配方
        return Calls.refused(Calls.WRONG_ITEM, [Calls.saying(Tips.SKILLET_INVALID_ITEM)])
    if PanContents.isWaterlogged(request.dimensionId, request.pos):
        return Calls.refused(Calls.WATERLOGGED, [Calls.saying(Tips.SKILLET_UNDERWATER)])
    pan = blockEntityData[PanContents.KEY]
    if pan and not CanStack(pan, item):
        return Calls.refused(Calls.OCCUPIED)
    room = SkilletStock.room(pan, item)
    if room <= 0:
        return Calls.refused(Calls.FULL)
    wanted = request.wanted()
    moved = min(wanted, room)
    if not request.simulate:
        DropLegacyDisplays(blockEntityData)
        SkilletStock.fill(request.dimensionId, request.pos, blockEntityData, ItemData.copyOf(item), moved)
    return Calls.reply(True, Calls.partial(moved, wanted), moved=moved)


def _extract(request, blockEntityData):
    item = _pan(blockEntityData)
    if item is None:
        return Calls.refused(Calls.EMPTY)
    if not request.simulate:
        DropLegacyDisplays(blockEntityData)
        item = ItemData.copyOf(SkilletStock.takeOut(request.dimensionId, request.pos, blockEntityData, request.count))
    elif request.count is not None:
        item["count"] = min(request.count, item["count"])
    return Calls.reply(True, moved=item["count"], items=Piles([item]))
