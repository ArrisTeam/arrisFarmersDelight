# -*- coding: utf-8 -*-
"""MovedBlocks - 本包哪些方块会被机械动力的动态结构搬走、落地以后要补什么（服务端；认"被搬走"在 Helpers/Moves）

落地时方块先放下（ServerPlaceBlockEntityEvent 照新放的写缺省数据），方块实体数据随后写回，客户端不会因为写回重画，所以：
- 厨锅、煎锅：热源是新位置的，heatEnable 清空让下一步重算（和 /setblock 放出来的一样）；菜的旗也清空让下一步重发；
- 煎锅、炉灶、砧板上的东西、派吃到第几块：隔 SHOW_SECONDS 广播一次（客户端的方块实体这时才建好）；
- 手工烹饪 / 煎 / 烤的进度：忘掉写回之前建的那份，下一步按写回的数据重读。
爬绳番茄藤没有要补的，不登记；移除时直接问 Moves.moved（Server/Crops.OnVineRemoved）。
"""
from . import HandCooking, HandFrying, HandGrill, PotLook, StoveLook
from .EventRegistry import registerHandler
from .Helpers import BoardDish, Moves
from .Helpers.BlockItems import PublishBoard, PublishBoardDish, PublishSkillet, PublishStove
from .Helpers.Engine import GetBlockEntityData, compFactory, levelId
from .Helpers.Fx import ToAllPlayerBlockMolang
from ..Shared.Data.Cooking import StoveList, StoveUnlitDict
from ..Shared.Data.Food import pieList
from ..Shared.Rules.CuttingStation import BOARD_BLOCKS
from ..Shared.Rules.PotItem import POT
from ..Shared.Rules.SkilletRules import SKILLET_BLOCK

SHOW_SECONDS = 0.5
_facade = [None]        # 机械动力的服务端门面；没接上为 None


def _showLater(show):
    """landed 的一种：隔 SHOW_SECONDS 现读方块实体数据交给 show(维度, 位置, 数据)；那时方块不在了就不发。"""
    def push(dimensionId, blockPos):
        data = GetBlockEntityData(dimensionId, blockPos)
        if data:
            show(dimensionId, blockPos, data)

    def landed(dimensionId, blockPos):
        compFactory.CreateGame(levelId).AddTimer(SHOW_SECONDS, push, dimensionId, blockPos)
    return landed


def _potLanded(dimensionId, blockPos):
    HandCooking.forget(dimensionId, blockPos)
    PotLook.forget(dimensionId, blockPos)
    data = GetBlockEntityData(dimensionId, blockPos)
    if data:
        data["heatEnable"] = data["mealEnable"] = None


def _showSkillet(dimensionId, blockPos, data):
    PublishSkillet(dimensionId, blockPos, data["cookingDict"])


def _skilletLanded(dimensionId, blockPos):
    HandFrying.forget(dimensionId, blockPos)
    data = GetBlockEntityData(dimensionId, blockPos)
    if data:
        data["heatEnable"] = None
    _showLater(_showSkillet)(dimensionId, blockPos)


def _stoveLanded(dimensionId, blockPos):
    HandGrill.forget(dimensionId, blockPos)
    StoveLook.forget(dimensionId, blockPos)
    _showLater(PublishStove)(dimensionId, blockPos)


def _showBoard(dimensionId, blockPos, data):
    if BoardDish.hasAny(data):
        PublishBoardDish(dimensionId, blockPos, BoardDish.layersOf(data), BoardDish.dishOf(data))
    else:
        PublishBoard(dimensionId, blockPos, data["cuttingDict"], BoardDish.carvedOf(data))


def _showPie(dimensionId, blockPos, data):
    ToAllPlayerBlockMolang(blockPos, "variable.mod_pie", data["blockStatus"] or 0.0)


def carried():
    """要登记的：[(方块名, 落地后做什么)]。炉灶的表是活的（下游经 ext.registerStove 登记进来），每次现取。"""
    return [((POT,), _potLanded), ((SKILLET_BLOCK,), _skilletLanded),
            (tuple(StoveList) + tuple(StoveUnlitDict.values()), _stoveLanded), (tuple(BOARD_BLOCKS), _showLater(_showBoard)),
            (tuple(pieList), _showLater(_showPie))]


def attach(facade):
    """机械动力的服务端门面到手（Compat/Create/MovesServer）。返回没登记上的（Moves.attach）。"""
    refused = Moves.attach(facade, carried())
    if refused is not None:
        _facade[0] = facade
    return refused


@registerHandler("ClientLoadAddonsFinishServerEvent")
def OnPlayerReady(args):
    # 下游的炉灶可能在机械动力的 ready 之后才登记进来：有人进服时照现在的表再登记一次（同样的方块换掉原来的，没有害处）
    if _facade[0] is not None:
        Moves.attach(_facade[0], carried())
