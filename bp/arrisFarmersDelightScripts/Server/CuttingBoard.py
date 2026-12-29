# -*- coding: utf-8 -*-
"""CuttingBoard - 砧板：放上一叠物品、用对的工具一件件切、空手取回（服务端）

照 JE（FD 的 CuttingBoardBlock.use）：板空着时手里什么都能整叠放上去（同一种再放接着叠，叠满为止；创造模式手里留着），每切一下切一件、提示还剩几个；
潜行着拿工具对着空板使用是把它插进板里（ToolCarvingEvent / carveToolOnBoard：有材质等级的工具、三叉戟、剪刀），板上记一个 IsItemCarved 标记（Helpers/BoardDish.carvedOf）：
插着工具的板放不上别的、也切不了，空手取回才清掉；平常放上去的工具是躺着的（标记为假）。
板上有东西、放不上去的（别的东西、同一种但叠满了或数据不一样）就当是拿工具来切：工具不对提示换工具（判定和站点同一套：Shared/Rules/CuttingStation.fitsTool），
带 chance 的产物按概率给，从板的侧面带着初速弹出去（CuttingBoardBlockEntity:89-92，Helpers/Drops.PopFromBoard）。空手取回进背包（:69 的 Inventory.add：
先叠到同种的格子上、叠不上放第一个空格；这边交给引擎的 SpawnItemToPlayerInv，放不下掉在脚下，Helpers/Player.GiveOrDropItem），创造模式取回的东西不给玩家（:68）。
放上去、取回、切一件各响 FD 自己的那一声（Shared/Rules/BoardSounds 的 FD_PLACE / FD_TAKE / processed），切一件还飞出 5 颗这件东西的碎屑（Client/Endpoints.PlayCrumbs）。
放上去、取下来、切一件的那一步在 BoardStock.py（设备接口 DeviceBoard 也用它）；每一下都先结算、再表现（Helpers/Settle）：板上的数据和玩家手里的先改好
（手里的没写成就把板改回去），声音、碎屑、广播、提示最后做，出错不影响结算。
拆了板：板上的东西从方块里随机一点掉出来（CuttingBoardBlock.onRemove 的 Containers.dropItemStack，Helpers/Drops.ScatterItem），摆着的菜的每一层也是（HoD 的 CuttingBoardBlockMixin）。
下面撑不住（JE 的 canSurvive：下面那格的顶面正中得有东西托着——空气、液体、花草、火把、地毯、下半砖、耕地、箱子都不行，按引擎给的碰撞盒判，Shared/Rules/BoardSupport）：
放不下，已经放着的在下面变成这样时当场被拆（updateShape）。
板上的东西只存在方块实体数据 cuttingDict（带数量，整件存：附魔、耐久、改名等数据一起，Shared/Rules/HandsOn/ItemData.py）；
画面由各客户端按广播自己渲染（Helpers/BlockItems.py）。
"""
from . import BoardStock
from .EventRegistry import registerHandler
from .Helpers import BoardDish, Deeds, Moves, Settle
from .Helpers.BlockItems import DropLegacyDisplays, PublishBoard
from .Helpers.Drops import PopFromBoard, ScatterItem
from .Helpers.Engine import compFactory, levelId, GetBlockEntityData, GetCarriedItem, SetCarriedItem, ShowTip
from .Helpers.Items import GetItemType, IsKnife, Left
from .Helpers.Player import GiveOrDropItem, IsCreative, SetPlayerUsedCD, SetCarriedDurability
from ..Shared.Data import Tips
from ..Shared.Rules import BoardSounds, BoardStation, BoardSupport, CuttingStation
from ..Shared.Rules.HandsOn import ItemData

CUTTING_BOARD = "arris:cutting_board"


def _carries(pos, dimensionId, name=None):
    """pos 这一格（砧板正下面）撑不撑得住砧板。name：事件说它变成了什么——世界里读到的要是另一种（还没换过去），就只按名字判。"""
    info = compFactory.CreateBlockInfo(levelId)
    below = info.GetBlockNew(pos, dimensionId)
    if not below or (name is not None and below["name"] != name):
        return BoardSupport.survives(name)
    return BoardSupport.survives(below["name"], below.get("aux", 0), BoardSupport.boxOf(info.GetBlockCollision(pos, dimensionId), pos))


@registerHandler("BlockNeighborChangedServerEvent", match=CUTTING_BOARD)
def OnCuttingBoardNeighborChanged(args):
    # 下方方块撑不住了（JE 的 updateShape + canSurvive）：像被挖掉一样拆下来，掉板自己，板上的东西从方块里散落（BlockRemoveServerEvent）
    neighborPos = (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"])
    if neighborPos == (args["posX"], args["posY"] - 1, args["posZ"]) and not _carries(neighborPos, args["dimensionId"], args["toBlockName"]):
        blockPos = (args["posX"], args["posY"], args["posZ"])
        if Moves.moved(args["dimensionId"], blockPos):
            return                       # 连同下面那块一起被搬走（机械动力的结构、VBE 的船），只是下面那块先没：板马上也走，拆了就多掉一块
        compFactory.CreateBlockInfo(levelId).SetBlockNew(blockPos, {"name": BoardSupport.AIR}, 1, args["dimensionId"])


@registerHandler("ServerEntityTryPlaceBlockEvent", match=CUTTING_BOARD)
def OnTryPlaceCuttingBoard(args):
    # JE 的 canSurvive：下面撑不住（贴着墙侧面放、悬空、放在地毯 / 下半砖 / 花草上）就放不下，物品留在手里
    if not _carries((args["x"], args["y"] - 1, args["z"]), args["dimensionId"]):
        args["cancel"] = True


# 优先级 100：在其它 ServerItemUseOnEvent 处理之前把这一下物品使用拦下（ret；ServerBlockUseEvent 的 cancel 拦不住，实机量过）：
# JE 的 CuttingBoardBlock.use 对板的每一下都是 SUCCESS / CONSUME，手里的东西不再对着板用出去（不在板上放方块、不倒水、不点火、不出怪）。
# 潜行拿着东西时原版不调 use：插得进的工具插进去（这一下归板），别的照常用出去（方块放到板旁边，和 JE 一样）
@registerHandler("ServerItemUseOnEvent", match=CUTTING_BOARD, priority=100)
def OnServerCuttingBoardItemUse(args):
    if _carveWhenSneaking(args) is not False:
        args["ret"] = True


def _carveWhenSneaking(args):
    """JE 的 ToolCarvingEvent：潜行着拿工具对着砧板使用——插进空板（carveToolOnBoard：有材质等级的工具、三叉戟、剪刀，板得是空的），响插工具的那一声，
    创造模式手里的留着。潜行拿着东西时引擎不发方块使用（ServerBlockUseEvent），所以挂在物品使用上；摆着菜的层的板不插（站点里的 carve 也不插）。
    返回 None：没潜行；潜行时返回插进去了没有。"""
    playerId = args["entityId"]
    if compFactory.CreatePlayer(playerId).isSneaking() is not True:
        return None
    return carve(playerId, (args["x"], args["y"], args["z"]), args["dimensionId"])


def carve(playerId, blockPos, dimensionId):
    """手里的工具插进这块空板（carveToolOnBoard）；插不了什么都不做。返回插了没有（手里的没清掉也算没插：板改回去）。"""
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    carried = GetCarriedItem(playerId, True)
    if not blockEntityData or not carried or blockEntityData["cuttingDict"] or BoardDish.hasAny(blockEntityData):
        return False
    if not BoardStation.Env(IsKnife, GetItemType).canStick(carried) or SetPlayerUsedCD(playerId) is True:
        return False
    kept = Settle.keep(blockEntityData, BoardStock.KEYS)
    blockEntityData["cuttingDict"] = ItemData.stored(carried, 1)
    BoardDish.setCarved(blockEntityData, True)
    if not IsCreative(playerId) and not Settle.settle(blockEntityData, kept, SetCarriedItem, playerId, None):
        return False
    BoardStock.announce(dimensionId, blockPos, blockEntityData, BoardSounds.CARVE, "砧板插工具")
    return True


@registerHandler("ServerBlockUseEvent", match=CUTTING_BOARD)
def OnServerCuttingBoardBlockUse(args):
    blockPos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimensionId"]
    playerId = args["playerId"]
    if SetPlayerUsedCD(playerId) is True:
        return
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    if not blockEntityData:
        return
    DropLegacyDisplays(blockEntityData)
    if BoardDish.giveBack(playerId, dimensionId, blockPos, blockEntityData):
        return                           # 站点摆到一半的菜：经典玩法右键先全还给玩家
    carriedDict = GetCarriedItem(playerId, True)
    if carriedDict:
        _useWithItem(blockEntityData, carriedDict, blockPos, dimensionId, playerId)
        return
    # 空手：取回砧板上的东西，进背包（JE 的 Inventory.add，不是塞进手里；对照表 B-165）；创造模式取回的东西不给玩家（JE CuttingBoardBlock.java:68）。
    # 给不出去（背包放不下又掉不出来）就把板改回去
    taken, kept = BoardStock.takeOff(blockEntityData)
    if taken is not None and (IsCreative(playerId) or Settle.settle(blockEntityData, kept, GiveOrDropItem, playerId, taken, dimensionId)):
        BoardStock.showTake(dimensionId, blockPos, blockEntityData)


def _kind(item):
    return (item["newItemName"], item.get("newAuxValue") or 0)


def _useWithItem(blockEntityData, carriedDict, blockPos, dimensionId, playerId):
    if carriedDict["newItemName"] == "arris:skillet_item":
        return                           # 煎锅物品潜行才放成方块（Server/SkilletItem.py），这一下不当东西摆上板
    board = blockEntityData["cuttingDict"]
    if board and BoardDish.carvedOf(blockEntityData):
        return                           # 插着工具的板：放不上去、也切不了（CuttingBoardBlockEntity 的 canAddItem / processStoredItemUsingTool 开头就返回）
    if BoardStock.room(board, carriedDict) > 0:
        _place(blockEntityData, carriedDict, blockPos, dimensionId, playerId)      # FD 的 canAddItem：板空着，或是同一种（数据也一样）还有空位
    else:
        _process(blockEntityData, board, carriedDict, blockPos, dimensionId, playerId)


def _place(blockEntityData, carriedDict, blockPos, dimensionId, playerId):
    """手里那一叠放上板（板上已有同一种时叠上去，叠满为止）；创造模式手里的不少。数据（附魔、改名……）存不进方块实体数据的不放，不然取回时会丢数据。
    先结算（板上加上、手里扣掉；手里的没扣成就把板改回去），再响、再广播。"""
    if not ItemData.storable(carriedDict):
        ShowTip(playerId, Tips.BOARD_UNSTORABLE)
        return
    moved = min(carriedDict["count"], BoardStock.room(blockEntityData["cuttingDict"], carriedDict))
    kept = BoardStock.putOn(blockEntityData, carriedDict, moved)
    if IsCreative(playerId) or Settle.settle(blockEntityData, kept, SetCarriedItem, playerId, Left(carriedDict, moved)):
        BoardStock.showPut(dimensionId, blockPos, blockEntityData)


def _process(blockEntityData, board, carriedDict, blockPos, dimensionId, playerId):
    """JE 的 processStoredItemUsingTool / getMatchingRecipe：板上的东西没有切法提示不能切；有切法就按手里的工具挑那一条
    （同一样原料可以有几条、各用各的工具，CuttingStation.recipeForTool），一条都对不上提示换工具，对上了按它切一件。"""
    kind = _kind(board)
    if not CuttingStation.recipeOf(kind):
        ShowTip(playerId, Tips.BOARD_INVALID_ITEM)
        return
    result = CuttingStation.recipeForTool(kind, carriedDict["newItemName"], GetItemType(carriedDict), IsKnife)
    if result:
        _cutOne(blockEntityData, board, result, carriedDict, blockPos, dimensionId, playerId)
    else:
        ShowTip(playerId, Tips.BOARD_INVALID_TOOL)


def _cutOne(blockEntityData, cuttingDict, result, carriedDict, blockPos, dimensionId, playerId):
    """经典右键切一件：先结算（板上少一件、手里的工具掉一点耐久——JE 的 hurtAndBreak(1)：耐久魔咒按概率免掉、降到 0 以下才碎；手里的没写成就把板改回去），
    再把产物从板的侧面弹出去（FD 的 spawnItemEntity，朝板的朝向逆时针那一边），最后碎屑、切声、广播、提示还剩几个（表现层）。"""
    products, left, kept = BoardStock.cutOne(blockEntityData, cuttingDict, result, carriedDict)
    if not Settle.settle(blockEntityData, kept, SetCarriedDurability, playerId, carriedDict, dimensionId, blockPos):
        return
    for item in products:
        PopFromBoard(dimensionId, blockPos, item)
    BoardStock.showCut(dimensionId, blockPos, blockEntityData, cuttingDict, result, carriedDict)
    if left > 0:
        Settle.show("砧板还剩几个的提示", _remainingTip, playerId, left)
    Deeds.done(playerId, Deeds.CUT_ON_BOARD, cuttingDict["newItemName"])     # JE 在这里触发 use_cutting_board


def _remainingTip(playerId, left):
    ShowTip(playerId, Tips.BOARD_REMAINING, left)


@registerHandler("BlockRemoveServerEvent", match=CUTTING_BOARD)
def OnCuttingBoardRemove(args):
    blockPos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimension"]
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    if not blockEntityData:
        return
    DropLegacyDisplays(blockEntityData)
    cuttingDict = blockEntityData["cuttingDict"]
    if cuttingDict:
        ScatterItem(dimensionId, blockPos, ItemData.restored(cuttingDict))              # FD 的 Containers.dropItemStack：从方块里随机一点掉出来
    BoardDish.spill(dimensionId, blockPos, blockEntityData)
    PublishBoard(dimensionId, blockPos, None)
