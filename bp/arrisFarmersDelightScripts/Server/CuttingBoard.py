# -*- coding: utf-8 -*-
"""CuttingBoard - 砧板：放上一叠物品、用对的工具一件件切、空手取回（服务端）

照 JE（FD 的 CuttingBoardBlock.use）：板空着时手里什么都能整叠放上去（同一种再放接着叠，叠满为止；创造模式手里留着），每切一下切一件、提示还剩几个；
潜行着拿工具对着空板使用是把它插进板里（ToolCarvingEvent / carveToolOnBoard：有材质等级的工具、三叉戟、剪刀），板上记一个 IsItemCarved 标记（Helpers/BoardDish.carvedOf）：
插着工具的板放不上别的、也切不了，空手取回才清掉；平常放上去的工具是躺着的（标记为假）。
板上有东西、放不上去的（别的东西、同一种但叠满了或数据不一样）就当是拿工具来切：工具不对提示换工具（判定和站点同一套：Shared/Rules/CuttingStation.fitsTool），
带 chance 的产物按概率给，从板的侧面带着初速弹出去（CuttingBoardBlockEntity:89-92，Helpers/Drops.PopFromBoard）。空手取回进背包（:69 的 Inventory.add：
先叠到同种的格子上、叠不上放第一个空格；这边交给引擎的 SpawnItemToPlayerInv，放不下掉在脚下，Helpers/Player.GiveOrDropItem），创造模式取回的东西不给玩家（:68）。
放上去、取回、切一件各响 FD 自己的那一声（Shared/Rules/BoardSounds 的 FD_PLACE / FD_TAKE / processed），切一件还飞出 5 颗这件东西的碎屑（Client/Endpoints.PlayCrumbs）。
拆了板：板上的东西从方块里随机一点掉出来（CuttingBoardBlock.onRemove 的 Containers.dropItemStack，Helpers/Drops.ScatterItem），摆着的菜的每一层也是（HoD 的 CuttingBoardBlockMixin）。
下面撑不住（JE 的 canSurvive：下面那格的顶面正中得有东西托着——空气、液体、花草、火把、地毯、下半砖、耕地、箱子都不行，按引擎给的碰撞盒判，Shared/Rules/BoardSupport）：
放不下，已经放着的在下面变成这样时当场被拆（updateShape）。
板上的东西只存在方块实体数据 cuttingDict（带数量，整件存：附魔、耐久、改名等数据一起，Shared/Rules/HandsOn/ItemData.py）；
画面由各客户端按广播自己渲染（Helpers/BlockItems.py）。
"""
from .EventRegistry import registerHandler
from .Helpers import BoardDish, Deeds
from .Helpers.BlockItems import DropLegacyDisplays, PublishBoard
from .Helpers.Drops import PopFromBoard, ScatterItem
from .Helpers.Engine import compFactory, levelId, GetBlockEntityData, GetCarriedItem, SetCarriedItem, ShowTip
from .Helpers.Fx import ToAllPlayerCrumbs, ToAllPlayerPlaySound
from .Helpers.Items import CanStack, GetItemType, GetMaxStack, IsKnife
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
    """手里的工具插进这块空板（carveToolOnBoard）；插不了什么都不做。返回插了没有。"""
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    carried = GetCarriedItem(playerId, True)
    if not blockEntityData or not carried or blockEntityData["cuttingDict"] or BoardDish.hasAny(blockEntityData):
        return False
    if not BoardStation.Env(IsKnife, GetItemType).canStick(carried) or SetPlayerUsedCD(playerId) is True:
        return False
    stack = ItemData.stored(carried, 1)
    blockEntityData["cuttingDict"] = stack
    BoardDish.setCarved(blockEntityData, True)
    if not IsCreative(playerId):
        SetCarriedItem(playerId, None)
    ToAllPlayerPlaySound(dimensionId, _center(blockPos), *BoardSounds.CARVE)
    PublishBoard(dimensionId, blockPos, stack, True)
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
    # 空手：取回砧板上的东西，进背包（JE 的 Inventory.add，不是塞进手里；对照表 B-165）
    taken = takeOff(dimensionId, blockPos, blockEntityData)
    if taken and not IsCreative(playerId):                 # JE CuttingBoardBlock.java:68：创造模式取回的东西不给玩家
        GiveOrDropItem(playerId, taken, dimensionId)


def takeOff(dimensionId, blockPos, blockEntityData, count=None):
    """从板上取走 count 个（None：整叠），响取回那一声、广播；取空了插着的标记一起清掉（removeItem：isItemCarvingBoard = false）。
    经典右键空手取回（整叠，进玩家背包）和设备接口（Server/DeviceBoard.py）共用。返回取下来的物品字典（数据原样）；板上没东西是 None。"""
    board = blockEntityData["cuttingDict"]
    if not board:
        return None
    taken = ItemData.restored(board)
    taken["count"] = taken["count"] if count is None else min(count, taken["count"])
    left = dict(board, count=board["count"] - taken["count"]) if board["count"] > taken["count"] else None
    blockEntityData["cuttingDict"] = left
    if left is None:
        BoardDish.setCarved(blockEntityData, None)
    ToAllPlayerPlaySound(dimensionId, _center(blockPos), *BoardSounds.FD_TAKE)
    PublishBoard(dimensionId, blockPos, left, BoardDish.carvedOf(blockEntityData))
    return taken


def _center(blockPos):
    return (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5)


def _kind(item):
    return (item["newItemName"], item.get("newAuxValue") or 0)


def _useWithItem(blockEntityData, carriedDict, blockPos, dimensionId, playerId):
    if carriedDict["newItemName"] == "arris:skillet_item":
        return                           # 煎锅物品潜行才放成方块（Server/SkilletItem.py），这一下不当东西摆上板
    board = blockEntityData["cuttingDict"]
    if board and BoardDish.carvedOf(blockEntityData):
        return                           # 插着工具的板：放不上去、也切不了（CuttingBoardBlockEntity 的 canAddItem / processStoredItemUsingTool 开头就返回）
    if room(board, carriedDict) > 0:
        _place(blockEntityData, carriedDict, blockPos, dimensionId, playerId)      # FD 的 canAddItem：板空着，或是同一种（数据也一样）还有空位
    else:
        _process(blockEntityData, board, carriedDict, blockPos, dimensionId, playerId)


def _place(blockEntityData, carriedDict, blockPos, dimensionId, playerId):
    """手里那一叠放上板（板上已有同一种时叠上去，叠满为止）；创造模式手里的不少。数据（附魔、改名……）存不进方块实体数据的不放，不然取回时会丢数据。"""
    if not ItemData.storable(carriedDict):
        ShowTip(playerId, Tips.BOARD_UNSTORABLE)
        return
    moved = min(carriedDict["count"], room(blockEntityData["cuttingDict"], carriedDict))
    putOn(dimensionId, blockPos, blockEntityData, carriedDict, moved)
    if not IsCreative(playerId):
        left = dict(carriedDict)
        left["count"] -= moved
        SetCarriedItem(playerId, left if left["count"] > 0 else None)


def room(board, item):
    """板上还放得下几个 item：板空着是一整叠；板上是同一种（数据也一样）叠到满为止；别的东西是 0（插没插着、摆没摆着菜由调用的一方先看）。"""
    if board and not CanStack(board, item):
        return 0
    return max(0, GetMaxStack(item) - (board["count"] if board else 0))


def putOn(dimensionId, blockPos, blockEntityData, item, moved):
    """把 item 的 moved 个放上板（板上有同一种时叠上去）：整件存进方块实体数据（Shared/Rules/HandsOn/ItemData）、标成躺着的、响放上去那一声、广播。
    经典右键（_place）和设备接口（Server/DeviceBoard.py）共用；放不放得上、放几个由调用的一方先算（room）。返回板上现在的那一叠。"""
    board = blockEntityData["cuttingDict"]
    stack = dict(board) if board else ItemData.stored(item)
    stack["count"] = (board["count"] if board else 0) + moved
    blockEntityData["cuttingDict"] = stack
    BoardDish.setCarved(blockEntityData, False)              # 放上去的是躺着的（addItem 不碰 isItemCarvingBoard，它这时本来就是假）
    ToAllPlayerPlaySound(dimensionId, _center(blockPos), *BoardSounds.FD_PLACE)
    PublishBoard(dimensionId, blockPos, stack, False)
    return stack


def _process(blockEntityData, board, carriedDict, blockPos, dimensionId, playerId):
    """JE 的 processStoredItemUsingTool：板上的东西没有切法提示不能切，手里的工具不对提示换工具，对了切一件。"""
    result = CuttingStation.recipeOf(_kind(board))
    if not result:
        ShowTip(playerId, Tips.BOARD_INVALID_ITEM)
    elif CuttingStation.fitsTool(carriedDict["newItemName"], GetItemType(carriedDict), result, IsKnife):
        _cutOne(blockEntityData, board, result, carriedDict, blockPos, dimensionId, playerId)
    else:
        ShowTip(playerId, Tips.BOARD_INVALID_TOOL)


def _cutOne(blockEntityData, cuttingDict, result, carriedDict, blockPos, dimensionId, playerId):
    """经典右键切一件：产物从板的侧面弹出去（FD 的 spawnItemEntity，朝板的朝向逆时针那一边），工具掉一点耐久，提示还剩几个。"""
    left = cutOne(dimensionId, blockPos, blockEntityData, cuttingDict, result, carriedDict,
                  lambda item: PopFromBoard(dimensionId, blockPos, item))
    SetCarriedDurability(playerId, carriedDict, dimensionId, blockPos)    # JE 的 hurtAndBreak(1)：耐久魔咒按概率免掉、降到 0 以下才碎
    if left > 0:
        ShowTip(playerId, Tips.BOARD_REMAINING, left)
    Deeds.done(playerId, Deeds.CUT_ON_BOARD, cuttingDict["newItemName"])     # JE 在这里触发 use_cutting_board


def cutOne(dimensionId, blockPos, blockEntityData, board, recipe, tool, give):
    """板上这一叠（board）用 tool 按 recipe 切一件（processStoredItemUsingTool 切成的那一下）：这一件的产物（带 chance 的按概率，时运加成）
    逐叠交给 give，飞碎屑、响切声，板上少一件（切完了插着的标记一起清掉）、广播。经典右键（_cutOne：产物从板的侧面弹出去）和设备接口
    （Server/DeviceBoard.py：产物交给执行者）共用；工具对不对由调用的一方先判，工具的耐久、提示、成就也归它。返回板上还剩几件。"""
    for name, aux, count in CuttingStation.resultsFor(recipe, 1, fortune=CuttingStation.fortuneOf(tool)):
        give({"newItemName": name, "newAuxValue": aux, "count": count})
    ToAllPlayerCrumbs(dimensionId, blockPos, board["newItemName"])
    yields = [entry["itemName"] for entry in recipe["itemList"]]
    ToAllPlayerPlaySound(dimensionId, _center(blockPos), *BoardSounds.processed(
        tool["newItemName"], board["newItemName"], yields, CuttingStation.strokeOf(recipe), GetItemType(board) == "block"))
    left = (board.get("count") or 1) - 1
    blockEntityData["cuttingDict"] = dict(board, count=left) if left > 0 else None
    if left <= 0:
        BoardDish.setCarved(blockEntityData, None)
    PublishBoard(dimensionId, blockPos, blockEntityData["cuttingDict"], BoardDish.carvedOf(blockEntityData))
    return left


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
