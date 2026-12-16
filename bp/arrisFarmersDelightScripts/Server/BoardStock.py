# -*- coding: utf-8 -*-
"""BoardStock - 砧板上那一叠：放上去（FD 的 CuttingBoardBlockEntity.addItem）、取下来（removeItem）、切一件（processStoredItemUsingTool）（服务端）

经典右键（Server/CuttingBoard.py）和设备接口（Server/DeviceBoard.py）共用这一份；收不收、放几个、工具对不对、东西给谁由调用的一方管。
每一步分两半（Helpers/Settle）：putOn / takeOff / cutOne 只改方块实体数据（结算），返回改之前的值；玩家右键接着扣手里的 / 给他，没成就撤回；
都结算好了再调 showPut / showTake / showCut 响声、飞碎屑、广播（表现层，各自出错只打日志，不影响结算）。
板上的东西只存在方块实体数据 cuttingDict（带数量，整件存：附魔、耐久、改名等数据一起，Shared/Rules/HandsOn/ItemData.py），插没插着记在 isItemCarved。
"""
from .Helpers import BoardDish, Settle
from .Helpers.BlockItems import PublishBoard
from .Helpers.Fx import ToAllPlayerCrumbs, ToAllPlayerPlaySound
from .Helpers.Items import CanStack, GetItemType, GetMaxStack
from ..Shared.Rules import BoardSounds, BoardStation, CuttingStation
from ..Shared.Rules.HandsOn import ItemData

KEYS = ("cuttingDict", BoardStation.CARVED_DATA)        # 放上去 / 取下来 / 切一件改的键：撤回只写回它们


def room(board, item):
    """板上还放得下几个 item：板空着是一整叠；板上是同一种（数据也一样）叠到满为止；别的东西是 0（插没插着、摆没摆着菜由调用的一方先看）。"""
    if board and not CanStack(board, item):
        return 0
    return max(0, GetMaxStack(item) - (board["count"] if board else 0))


def putOn(blockEntityData, item, moved):
    """把 item 的 moved 个放上板（板上有同一种时叠上去）的结算：整件存进方块实体数据（ItemData.stored）、标成躺着的。返回改之前的值；
    放上去那一声和广播在 showPut。放不放得上、放几个由调用的一方先算（room）。"""
    kept = Settle.keep(blockEntityData, KEYS)
    board = blockEntityData["cuttingDict"]
    stack = dict(board) if board else ItemData.stored(item)
    stack["count"] = (board["count"] if board else 0) + moved
    blockEntityData["cuttingDict"] = stack
    BoardDish.setCarved(blockEntityData, False)              # 放上去的是躺着的（addItem 不碰 isItemCarvingBoard，它这时本来就是假）
    return kept


def showPut(dimensionId, blockPos, blockEntityData):
    """放上去以后：响放上去那一声（BoardSounds.FD_PLACE）、广播。"""
    announce(dimensionId, blockPos, blockEntityData, BoardSounds.FD_PLACE, "砧板放上去")


def takeOff(blockEntityData, count=None):
    """从板上取走 count 个（None：整叠）的结算：只改方块实体数据，取空了插着的标记一起清掉（removeItem：isItemCarvingBoard = false）。
    返回 (取下来的物品字典（数据原样，ItemData.restored）, 改之前的值)；板上没东西是 (None, None)。取回那一声和广播在 showTake。"""
    board = blockEntityData["cuttingDict"]
    if not board:
        return None, None
    kept = Settle.keep(blockEntityData, KEYS)
    taken = ItemData.restored(board)
    taken["count"] = taken["count"] if count is None else min(count, taken["count"])
    left = dict(board, count=board["count"] - taken["count"]) if board["count"] > taken["count"] else None
    blockEntityData["cuttingDict"] = left
    if left is None:
        BoardDish.setCarved(blockEntityData, None)
    return taken, kept


def showTake(dimensionId, blockPos, blockEntityData):
    """取下来以后：响取回那一声（BoardSounds.FD_TAKE）、广播。"""
    announce(dimensionId, blockPos, blockEntityData, BoardSounds.FD_TAKE, "砧板取回")


def cutOne(blockEntityData, board, recipe, tool):
    """板上这一叠（board）用 tool 按 recipe 切一件（processStoredItemUsingTool 切成的那一下）的结算：算出这一件的产物（带 chance 的按概率，
    时运加成），板上少一件（切完了插着的标记一起清掉）。只改方块实体数据，返回 (产物 [物品字典, ...], 板上还剩几件, 改之前的值)。
    工具对不对由调用的一方先判，工具的耐久、产物给谁、提示、成就也归它；碎屑、切声、广播在 showCut。"""
    products = [{"newItemName": name, "newAuxValue": aux, "count": count}
                for name, aux, count in CuttingStation.resultsFor(recipe, 1, fortune=CuttingStation.fortuneOf(tool))]
    kept = Settle.keep(blockEntityData, KEYS)
    left = (board.get("count") or 1) - 1
    blockEntityData["cuttingDict"] = dict(board, count=left) if left > 0 else None
    if left <= 0:
        BoardDish.setCarved(blockEntityData, None)
    return products, left, kept


def showCut(dimensionId, blockPos, blockEntityData, board, recipe, tool):
    """切了一件以后：飞 5 颗这件东西的碎屑（Client/Endpoints.PlayCrumbs）、响切声、广播（各自出错不影响结算）。board 是切之前板上的那一叠。"""
    Settle.show("砧板切菜的碎屑", ToAllPlayerCrumbs, dimensionId, blockPos, board["newItemName"])
    Settle.show("砧板切菜的声音", _cutSound, dimensionId, blockPos, board, recipe, tool)
    Settle.show("砧板切菜的广播", PublishBoard, dimensionId, blockPos, blockEntityData["cuttingDict"], BoardDish.carvedOf(blockEntityData))


def _cutSound(dimensionId, blockPos, board, recipe, tool):
    """切一件那一声（JE 的 playProcessingSound，Shared/Rules/BoardSounds.processed）。"""
    yields = [entry["itemName"] for entry in recipe["itemList"]]
    ToAllPlayerPlaySound(dimensionId, center(blockPos), *BoardSounds.processed(
        tool["newItemName"], board["newItemName"], yields, CuttingStation.strokeOf(recipe), GetItemType(board) == "block"))


def announce(dimensionId, blockPos, blockEntityData, sound, what):
    """板上的东西变了：在方块中心响 sound、广播板上现在的样子（各自出错只打日志，Helpers/Settle.show）。"""
    Settle.show(what + "的声音", ToAllPlayerPlaySound, dimensionId, center(blockPos), *sound)
    Settle.show(what + "的广播", PublishBoard, dimensionId, blockPos, blockEntityData["cuttingDict"], BoardDish.carvedOf(blockEntityData))


def center(blockPos):
    return (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5)
