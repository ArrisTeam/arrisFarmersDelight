# -*- coding: utf-8 -*-
"""FoodBlocks - 放在地上的食物：派切块吃（手里拿刀则切下一片）、盘装食物用碗盛、下面撑不住就掉（服务端）

盛一份、吃一块、切一块都飞 3 颗那块方块的碎屑（JE 的 sendParticles(BLOCK)；饭卷拼盘不飞），在哪、什么颜色在 Shared/Rules/BlockCrumbs。
盛宴和派都要下面撑着（JE 的 FeastBlock / PieBlock.canSurvive：canSupportRigidBlock，规则在 Shared/Rules/RigidSupport）：
盛宴的整份是方块物品、引擎放的，放不下在 ServerEntityTryPlaceBlockEvent 里取消；派是 Server/ItemToBlock 用脚本放的，放之前问 standsOn；
已经放着的，下面那格变了（BlockNeighborChangedServerEvent，方块 JSON 带 netease:neighborchanged_sendto_script）撑不住就当场拆掉，
照战利品表掉东西（JE 的 updateShape 返回空气 -> destroyBlock(pos, true)：整份掉自己、吃过的掉碗……，派什么都不掉）。
"""
from .EventRegistry import registerHandler
from .Helpers.Drops import PopItem
from .Helpers.Engine import compFactory, levelId, GetBlockEntityData, GetCarriedItem, ShowTip
from .Helpers.Fx import ToAllPlayerPlaySound, ToAllPlayerBlockMolang, ToAllPlayerBlockCrumbs
from .Helpers.Items import IsKnife
from .Helpers.Placement import FacingOfAux
from .Helpers.Player import IsCreative, SetPlayerUsedCD, SetNotCreateItem, GiveOrDropItem
from ..Shared.Data import Tips
from ..Shared.Data.CrumbColors import CrumbColors
from ..Shared.Data.Food import pieList, platePackagedFoodDict
from ..Shared.Data.Slicing import PIE_BITES, SLICE_SOUND, pieSliceItems
from ..Shared.Rules import BlockCrumbs, BoardSupport, JeSounds, RigidSupport, Slicing
from ..Shared.Rules.Placement import facingOfYaw
from ..Shared.Rules.Eating import SATURATION, canEat, eatenFood

AIR = {"name": "minecraft:air"}

# 一个派 4 块；每吃一块等于吃一片派（JE 的 PIE_SLICE）：营养 3、饱和度修饰 0.3，速度 I 30 秒（不冒粒子）
PIE_NUTRITION = 3
PIE_SATURATION_MODIFIER = 0.3
PIE_SPEED_SECONDS = 30


def _takeBite(dimensionId, blockPos, blockEntityData):
    # 派少一块（吃掉或被刀切下）：记口数、同步画面，最后一块没了就拆掉方块
    blockEntityData["blockStatus"] = (blockEntityData["blockStatus"] or 0.0) + 1
    blockStatus = blockEntityData["blockStatus"]
    ToAllPlayerBlockMolang(blockPos, "variable.mod_pie", blockStatus)
    if blockStatus >= PIE_BITES:
        compFactory.CreateBlockInfo(levelId).SetBlockNew(blockPos, {"name": "minecraft:air"}, 0, dimensionId)


def _crumbs(dimensionId, blockPos, blockName, kind):
    # JE 的 sendParticles(BLOCK(state), …)：state 是变之前的那块方块（这边派的口数不在方块名里，盛宴是盛之前那一级）
    ToAllPlayerBlockCrumbs(dimensionId, BlockCrumbs.burst(kind, blockPos, BlockCrumbs.textureOf(blockName), CrumbColors))


def _feedPlayer(playerId):
    # 吃一片派的饥饿值与饱和度（Java 版 FoodData.eat 的算法）
    playerComp = compFactory.CreatePlayer(playerId)
    attrComp = compFactory.CreateAttr(playerId)
    hunger, saturation = eatenFood(playerComp.GetPlayerHunger(), attrComp.GetAttrValue(SATURATION),
                                   PIE_NUTRITION, PIE_SATURATION_MODIFIER)
    playerComp.SetPlayerHunger(hunger)
    attrComp.SetAttrValue(SATURATION, saturation)


@registerHandler("ServerBlockUseEvent", match=pieList)
def OnEatPie(args):
    blockPos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimensionId"]
    playerId = args["playerId"]
    handItemDict = GetCarriedItem(playerId)
    sliceItem = pieSliceItems.get(args["blockName"])
    cutting = bool(sliceItem and handItemDict and IsKnife(handItemDict["newItemName"]))
    if not cutting and not canEat(compFactory.CreatePlayer(playerId).GetPlayerHunger(), IsCreative(playerId)):
        return          # JE PieBlock.consumeBite：吃不了（饥饿值满了）什么也不发生，这一下放行，也不占交互冷却
    if SetPlayerUsedCD(playerId) is True:
        return
    blockEntityData = GetBlockEntityData(dimensionId, blockPos)
    if not blockEntityData:
        return
    if cutting:
        # 手里拿着刀：切下一片朝玩家那边飞出来，不吃、不耗刀（JE 的 PieBlock.cutSlice；原来没有初速）
        _takeBite(dimensionId, blockPos, blockEntityData)
        offset, motion = Slicing.pieSliceDrop(facingOfYaw(compFactory.CreateRot(playerId).GetRot()[1]))
        PopItem(dimensionId, tuple(corner + shift for corner, shift in zip(blockPos, offset)), {"newItemName": sliceItem, "newAuxValue": 0, "count": 1}, motion)
        ToAllPlayerPlaySound(dimensionId, (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5), *SLICE_SOUND)
        _crumbs(dimensionId, blockPos, args["blockName"], BlockCrumbs.PIE)
        return
    ToAllPlayerPlaySound(dimensionId, JeSounds.center(blockPos), *JeSounds.PIE_EAT)
    compFactory.CreateEffect(playerId).AddEffectToEntity("speed", PIE_SPEED_SECONDS, 0, False)
    _feedPlayer(playerId)
    _takeBite(dimensionId, blockPos, blockEntityData)
    _crumbs(dimensionId, blockPos, args["blockName"], BlockCrumbs.PIE)


@registerHandler("ServerBlockUseEvent", match=platePackagedFoodDict)
def OnServePlatedFood(args):
    # 盘装食物：拿碗右键盛一份（饭卷拼盘不用碗）。盛完最后一份：有空盘的菜留下空盘、再点一下收走，
    # 没有空盘的菜（南瓜盅）整道消失，最后一份也盛给玩家（JE 的 FeastBlock：hasLeftovers 为假时拿走最后一份就拆掉）
    blockName = args["blockName"]
    x, y, z = args["x"], args["y"], args["z"]
    blockPos = (x, y, z)
    dimensionId = args["dimensionId"]
    playerId = args["playerId"]
    if SetPlayerUsedCD(playerId) is True:
        return
    handItemDict = GetCarriedItem(playerId) or {}
    packagedFoodDict = platePackagedFoodDict[blockName]
    name = packagedFoodDict.get("target")
    if packagedFoodDict.get("item") is None:
        # 吃剩的空盘：收走（掉落物按方块的战利品表）
        compFactory.CreateBlockInfo(levelId).SetBlockNew(blockPos, {"name": "minecraft:air"}, 1, dimensionId)
        return
    itemDict = {"itemName": packagedFoodDict.get("item"), "count": 1}
    needsBowl = blockName[0:28] != "arris:rice_roll_medley_block"
    if needsBowl and handItemDict.get("newItemName") != "minecraft:bowl":
        ShowTip(playerId, Tips.FEAST_USE_CONTAINER, Tips.BOWL)         # JE 填的是盛菜容器的名字：客户端按玩家的语言查碗叫什么
        return
    if name is None:
        # 没有空盘可留的菜：最后一份盛出，整道菜消失
        compFactory.CreateBlockInfo(levelId).SetBlockNew(blockPos, {"name": "minecraft:air"}, 1, dimensionId)
    else:
        compFactory.CreateBlockInfo(levelId).SetBlockNew(blockPos, {"name": name}, 0, dimensionId)
        blockStates = compFactory.CreateBlockState(levelId).GetBlockStates(blockPos, dimensionId)
        if blockStates:
            blockStates["direction"] = FacingOfAux(args["aux"])
            compFactory.CreateBlockState(levelId).SetBlockStates(blockPos, blockStates, dimensionId)
    ToAllPlayerPlaySound(dimensionId, blockPos, "armor.equip_generic")     # FD 的 block.food.take_portion 就是原版的 item.armor.equip_generic
    _crumbs(dimensionId, blockPos, blockName, BlockCrumbs.SERVE)
    if needsBowl:
        SetNotCreateItem(playerId, handItemDict)
    GiveOrDropItem(playerId, itemDict, dimensionId)


def standsOn(belowPos, dimensionId, name=None):
    """belowPos 这一格（盛宴 / 派正下面）撑不撑得住它（RigidSupport）。name：事件说那一格变成了什么——世界里读到的要是另一种（还没换过去），就只按名字判。"""
    info = compFactory.CreateBlockInfo(levelId)
    below = info.GetBlockNew(belowPos, dimensionId)
    if not below or (name is not None and below["name"] != name):
        return RigidSupport.survives(name)
    return RigidSupport.survives(below["name"], below.get("aux", 0), BoardSupport.boxOf(info.GetBlockCollision(belowPos, dimensionId), belowPos))


def _standing(blockName):
    """要下面撑着的方块：盛宴的每一级（含空盘）和派；两张表都是活的，下游追加的盛宴也算。"""
    return blockName in platePackagedFoodDict or blockName in pieList


@registerHandler("BlockNeighborChangedServerEvent", match=_standing)
def OnFoodBlockNeighborChanged(args):
    # 下面那格变了、撑不住（JE 的 updateShape + canSurvive）：像被挖掉一样拆，照战利品表掉
    belowPos = (args["posX"], args["posY"] - 1, args["posZ"])
    if (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"]) == belowPos and not standsOn(belowPos, args["dimensionId"], args["toBlockName"]):
        compFactory.CreateBlockInfo(levelId).SetBlockNew((args["posX"], args["posY"], args["posZ"]), AIR, 1, args["dimensionId"])


@registerHandler("ServerEntityTryPlaceBlockEvent", match=platePackagedFoodDict)
def OnTryPlaceFeast(args):
    # 盛宴的整份是方块物品，引擎放：下面撑不住（悬空、贴着墙侧面、地毯 / 下半砖 / 栅栏上）就放不下，物品留在手里
    if not standsOn((args["x"], args["y"] - 1, args["z"]), args["dimensionId"]):
        args["cancel"] = True
