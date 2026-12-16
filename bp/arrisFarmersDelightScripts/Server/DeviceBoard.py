# -*- coding: utf-8 -*-
"""DeviceBoard - 设备接口的砧板：状态（板上的东西、插着没有、按哪条切）和放上去、取下来、切一件（服务端）

放上去、取下来、切一件走经典右键的同一步（Server/BoardStock 的 room / putOn / takeOff / cutOne）：声音、碎屑、广播和玩家做同一下一样，
也是先结算（改板上的数据）、再表现（showPut / showTake / showCut：声音、广播出错不影响回答，Helpers/Settle）。
和玩家的出入：
- 放上去只收切得了的东西（有砧板配方，否则 no_recipe；玩家什么都能放）；数据存不进方块的（ItemData.storable）回 wrong_item，said 是玩家那一下的提示；
  板上插着工具、摆着沉浸式交互前置站点的菜（层）、是别的东西都回 occupied。
- 切一件的工具是调用方给的 item（不碰执行者的手），按哪条切、对不对和玩家同一个判法（CuttingStation.recipeForTool：同一样原料几条配方里
  第一条工具对得上的）；状态里 recipe 是第一条、recipes 是全部几条；这一件的产物不弹到世界里，进回答的 items；
  这一刀的耐久（KnifeWear.hurt：耐久附魔按概率免掉；执行者是创造模式的玩家才不磨）在改板之前算好（门面已经查过 durability / enchantData 的写法），
  写进 toolDamage，农夫乐事不扣、工具碎了也不响破碎声；
  不报"切开了一件"（Helpers/Deeds：成就只算玩家自己切的）。还剩几个、不能切、换工具这几句提示收进 said，不发给谁。
- 取下来的不进谁的背包，进 items（插着的工具也算，取空了插着的标记清掉）；摆着的菜的层不动。
"""
import random

from . import BoardStock, CuttingBoard
from .Helpers import BoardDish
from .Helpers.BlockItems import DropLegacyDisplays
from .Helpers.Engine import compFactory, levelId
from .Helpers.Items import CanStack, GetItemType, IsKnife, Piles
from ..Api.ExtensionApi import DeviceCalls as Calls
from ..Api.ExtensionApi.Facade import getExtensionApi
from ..Shared.Data import Tips
from ..Shared.Rules import CuttingStation, KnifeWear
from ..Shared.Rules.HandsOn import ItemData

BLOCKS = (CuttingBoard.CUTTING_BOARD,)


def _board(blockEntityData):
    """板上的东西（换回物品字典）；空着是 None。"""
    board = blockEntityData["cuttingDict"]
    return ItemData.restored(board) if board and board.get("newItemName") and (board.get("count") or 0) > 0 else None


def _kind(item):
    return (item["newItemName"], item.get("newAuxValue") or 0)


def view(dimensionId, blockPos, blockName, blockEntityData):
    item = _board(blockEntityData)
    carved = item is not None and BoardDish.carvedOf(blockEntityData) is True
    recipes = []
    if item is not None and not carved:
        recipes = getExtensionApi("server").recipes.findRecipes("cutting", item["newItemName"], item["newAuxValue"])
    return {"item": item, "carved": carved, "recipe": recipes[0] if recipes else None, "recipes": recipes,
            "idle": item is None and not BoardDish.hasAny(blockEntityData)}


def act(request, blockEntityData, actor):
    """board.item 放上去 / 取下来，board.cut 切一件。"""
    if request.verb == Calls.INSERT:
        return _insert(request, blockEntityData)
    if request.verb == Calls.EXTRACT:
        return _extract(request, blockEntityData)
    return _cut(request, blockEntityData, actor)


def _insert(request, blockEntityData):
    item = request.item
    if CuttingStation.recipeOf(_kind(item)) is None:
        return Calls.refused(Calls.NO_RECIPE)
    if not ItemData.storable(item):
        return Calls.refused(Calls.WRONG_ITEM, [Calls.saying(Tips.BOARD_UNSTORABLE)])
    board = blockEntityData["cuttingDict"]
    if BoardDish.hasAny(blockEntityData) or (board and (BoardDish.carvedOf(blockEntityData) or not CanStack(board, item))):
        return Calls.refused(Calls.OCCUPIED)                 # 摆着菜、插着工具、是别的东西（同一种但数据不一样也算）
    room = BoardStock.room(board, item)
    if room <= 0:
        return Calls.refused(Calls.FULL)
    wanted = request.wanted()
    moved = min(wanted, room)
    if not request.simulate:
        DropLegacyDisplays(blockEntityData)
        BoardStock.putOn(blockEntityData, item, moved)
        BoardStock.showPut(request.dimensionId, request.pos, blockEntityData)
    return Calls.reply(True, Calls.partial(moved, wanted), moved=moved)


def _extract(request, blockEntityData):
    item = _board(blockEntityData)
    if item is None:
        return Calls.refused(Calls.EMPTY)
    if not request.simulate:
        DropLegacyDisplays(blockEntityData)
        item, _kept = BoardStock.takeOff(blockEntityData, request.count)
        BoardStock.showTake(request.dimensionId, request.pos, blockEntityData)
    elif request.count is not None:
        item["count"] = min(request.count, item["count"])
    return Calls.reply(True, moved=item["count"], items=Piles([item]))


def _cut(request, blockEntityData, actor):
    """切一件：板上的东西少一个、这一件的产物进 items，提示收进 said，耐久写进 toolDamage（见模块说明）。"""
    board = blockEntityData["cuttingDict"]
    if BoardDish.hasAny(blockEntityData):
        return Calls.refused(Calls.OCCUPIED)
    if _board(blockEntityData) is None:
        return Calls.refused(Calls.EMPTY)
    if BoardDish.carvedOf(blockEntityData):
        return Calls.refused(Calls.OCCUPIED)
    if CuttingStation.recipeOf(_kind(board)) is None:
        return Calls.refused(Calls.NO_RECIPE, [Calls.saying(Tips.BOARD_INVALID_ITEM)])
    tool = request.item
    recipe = CuttingStation.recipeForTool(_kind(board), tool["newItemName"], GetItemType(tool), IsKnife) if tool is not None else None
    if recipe is None:                                       # 同一样原料几条配方各用各的工具：按手里这件挑那条，一条都对不上是 need_tool
        return Calls.refused(Calls.NEED_TOOL, [Calls.saying(Tips.BOARD_INVALID_TOOL)])
    if request.simulate:
        left = (board.get("count") or 1) - 1
        found = [{"newItemName": name, "newAuxValue": aux, "count": count}
                 for name, aux, count in CuttingStation.expectedResults(recipe, CuttingStation.fortuneOf(tool))]
        damage = _wear(tool, actor.creative, 0)
    else:
        damage = _wear(tool, actor.creative, KnifeWear.unbreakingOf(tool))     # 改板之前算完这一刀的磨损：算的时候出错板上什么都没少
        DropLegacyDisplays(blockEntityData)
        found, left, _kept = BoardStock.cutOne(blockEntityData, board, recipe, tool)
        BoardStock.showCut(request.dimensionId, request.pos, blockEntityData, board, recipe, tool)
    said = [Calls.saying(Tips.BOARD_REMAINING, left)] if left > 0 else []
    return Calls.reply(True, items=Piles(found), said=said, toolDamage=damage, result=Calls.CUT)


def _wear(tool, creative, unbreaking):
    """这一刀给工具掉几点耐久（JE 的 hurtAndBreak(1)，KnifeWear.hurt：不会坏的、创造模式的不掉，耐久附魔每级按概率免掉；simulate 不掷，给 unbreaking=0）。"""
    info = compFactory.CreateItem(levelId).GetItemBasicInfo(tool["newItemName"], tool.get("newAuxValue") or 0) or {}
    outcome, _left = KnifeWear.hurt(tool.get("durability"), info.get("maxDurability"), unbreaking, creative, random.randint)
    return 0 if outcome == KnifeWear.KEEP else 1
