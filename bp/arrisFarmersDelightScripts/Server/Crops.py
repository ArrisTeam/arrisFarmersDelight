# -*- coding: utf-8 -*-
"""Crops - 作物：下方没了就掉落、种水稻、黑处不让种、蘑菇放上有机肥 / 沃土、采摘番茄（服务端）

随机刻生长见 Server/CropTicks.py，骨粉见 Server/BoneMeal.py，沃土 / 沃土耕地见 Server/RichSoil.py，
蘑菇菌落见 Server/MushroomColony.py，野生作物见 Server/WildCrops.py。随机刻生长、有机肥（OrganicCompost）、
刀收稻草（Straw）三个模块没有别处引用，在文件末尾导入即登记。
"""
import random

from . import FarmlandKeep
from .EventRegistry import registerHandler
from .FarmWorld import FarmWorld
from .Helpers import Deeds, Moves
from .Helpers.Engine import compFactory, levelId, System, GetBlockName, GetCarriedItem, ShowTip
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.MinedDrops import ReplaceDrops
from .Helpers.Player import SetPlayerUsedCD, SetNotCreateItem
from .BoneMeal import ApplyBoneMeal
from .MushroomColony import PlaceColony
from ..Shared.Data import Tips
from ..Shared.Data.Farming import cropsDict
from ..Shared.Rules import BoneMealRules, CropPlanting, CropTick, FarmEdits, TomatoVine
from ..Shared.Rules.ColonyRules import GROWABLE_ON, GROWTH_STATE, MUSHROOM_TO_COLONY, SPROUT_GROWTH
from ..Shared.Rules.CropGrowth import splitStage
from ..Shared.Rules.Ticks import probability

# 成熟的番茄右键采摘，不让手里的物品在它们上面生效（JE 只有番茄能右键采摘；卷心菜和别的作物一样打掉收获）
_HARVESTABLE = ("arris:budding_tomatoes_stage6", "arris:tomatoes_vine_stage3")
_RICE_UPPER = ("arris:rice_upper_crop_stage0", "arris:rice_upper_crop_stage1", "arris:rice_upper_crop_stage2",
               "arris:rice_upper_crop_stage3")
_CROP_GROUND = ("minecraft:farmland", "arris:rich_soil_farmland_moist", "arris:rich_soil_farmland", "minecraft:grass_block")
_RICE_GROUND = CropPlanting.RICE_GROUND           # 稻米脚下（种下、活着都看它）：表在 Shared/Rules/CropPlanting，新联动接口 ext.crops 种稻也读它
_RICE_STAGES = ("arris:rice_stage0", "arris:rice_stage1", "arris:rice_stage2", "arris:rice_stage3")
_MUSHROOM_GROUND = ("arris:organic_compost_stage0", "arris:organic_compost_stage1", "arris:organic_compost_stage2",
                    "arris:organic_compost_stage3", "arris:rich_soil")
# 采摘成熟番茄时额外掉一个烂番茄的概率（TomatoBlock.use：nextFloat() < 0.05）
ROTTEN_TOMATO_PERCENT = 5
# 引擎替种子种下的作物和地面（物品 JSON 的 minecraft:seed：crop_result、plant_at，tests/test_crop_light.py 对着物品 JSON 核；表在 CropPlanting）
SEED_CROPS = CropPlanting.SEED_CROPS
SEED_GROUND = CropPlanting.FARMLANDS


def _below(args):
    return (args["posX"], args["posY"] - 1, args["posZ"])


def _sneaking(playerId):
    return compFactory.CreatePlayer(playerId).isSneaking() is True


def _setBlock(pos, name, dimensionId, handling=0):
    """换方块（handling 1：照战利品表掉东西、通知邻居；0：不通知邻居）；返回引擎的回答（没写上是 False：区块没加载、离玩家太远……）。"""
    if handling:
        return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name}, handling, dimensionId)
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name}, 0, dimensionId, False, False)


# ---------------- 方块变化 ----------------

@registerHandler("BlockNeighborChangedServerEvent", match=cropsDict)
def OnCropNeighborChanged(args):
    # 下方不再是耕地 / 草方块（稻米：泥土类 / 耕地，水下的草方块会退化成泥土；绳上的番茄藤：番茄或者另一节藤）时作物掉落；
    # 脚下原来是干的原版耕地、变成泥土的先不拆：等引擎的事件分清是干掉的（放回耕地，作物留着）还是踩坏的（照旧拆）；
    # 原来湿的一定是踩坏的，照旧当场拆。见 FarmlandKeep
    if _below(args) != (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"]):
        return
    name, below = args["blockName"], args["toBlockName"]
    if name in TomatoVine.VINES:
        holds = TomatoVine.holds(below)
    elif name in _RICE_STAGES:
        # 稻苗活着只看脚下、不看水源：JE 的稻苗自己报满水源（RiceBlock.getFluidState 恒是水源），canSurvive 的水那一半在种下的稻苗上不会不满足；
        # 这边要是改看那一格的水，老存档里按旧规矩（只看名字是 minecraft:water）种在流水里的稻苗下一次邻居更新就被冲掉。水源只在种下那一刻看
        holds = below in _RICE_GROUND
    elif FarmlandKeep.mayHaveDriedOut(args):
        FarmlandKeep.wait(args, _CROP_GROUND)
        return
    else:
        holds = below in _CROP_GROUND
    if not holds:
        _setBlock((args["posX"], args["posY"], args["posZ"]), "minecraft:air", args["dimensionId"], handling=1)


def _ropeBack(pos, dimensionId):
    if TomatoVine.ropeBack(GetBlockName(pos, dimensionId)):
        _setBlock(pos, TomatoVine.ROPE, dimensionId)


@registerHandler("BlockRemoveServerEvent", match=TomatoVine.VINES)
def OnVineRemoved(args):
    # JE HangingTomatoBlock：藤没了在原地放回绳子。长一级、摘果子是换成另一节藤，挖掉、炸掉、下面没了是空气——
    # 下一刻看那一格是什么再定（这个事件和方块真正换掉谁先谁后不一定）
    pos = (args["x"], args["y"], args["z"])
    if not Moves.moved(args["dimension"], pos):      # 被机械动力的结构搬走的：绳子在藤里跟着走，原地不再放一根
        compFactory.CreateGame(levelId).AddTimer(0.0, _ropeBack, pos, args["dimension"])


@registerHandler("DestroyBlockEvent", match=TomatoVine.VINES)
def OnVineMined(args):
    # 精准采集不查战利品表、掉这一节藤自己：换成战利品表该掉的。上面绳子放回来了，藤再到手就能放下再挖、绳子一直刷
    ReplaceDrops(args, TomatoVine.drops(args["fullName"], random), "爬绳番茄藤")


@registerHandler("BlockNeighborChangedServerEvent", match="arris:rice_supporting")
def OnRiceSupportingNeighborChanged(args):
    blockPos = (args["posX"], args["posY"], args["posZ"])
    neighborPos = (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"])
    neighborName = args["toBlockName"]
    if neighborPos == _below(args):
        if neighborName not in _RICE_GROUND:
            _setBlock(blockPos, "minecraft:air", args["dimensionId"], handling=1)
    elif neighborPos == (args["posX"], args["posY"] + 1, args["posZ"]):
        # 稻穗没了：下半回到成熟的稻苗
        if neighborName not in _RICE_UPPER:
            _setBlock(blockPos, "arris:rice_stage3", args["dimensionId"])


# ---------------- 对方块使用物品 ----------------

# 优先级 100：在其它 ServerItemUseOnEvent 处理之前取消物品使用（右键是采摘）
@registerHandler("ServerItemUseOnEvent", match=_HARVESTABLE, priority=100)
def OnUseItemOnHarvestable(args):
    args["ret"] = True


# 优先级 50：排在物品放置（98）之后、炉灶（10）之前，与旧版模块加载顺序一致（见 Server/ModServer.py）
@registerHandler("ServerItemUseOnEvent", priority=50)
def OnServerItemUse(args):
    itemDict = args["itemDict"]
    itemName = itemDict["newItemName"]
    dimensionId = args["dimensionId"]
    x, y, z = args["x"], args["y"], args["z"]
    playerId = args["entityId"]
    blockName = args["blockName"]
    face = args["face"]
    if itemName == "arris:rice":
        if SetPlayerUsedCD(playerId) is True:
            return
        _plantRice(playerId, itemDict, blockName, face, (x, y, z), dimensionId)
    elif itemName in SEED_CROPS:
        _refuseInTheDark(args, SEED_CROPS[itemName], blockName, face, (x, y, z), dimensionId)
    elif itemName == "minecraft:bone_meal":
        if blockName in _HARVESTABLE and not _sneaking(playerId):
            return                       # JE TomatoBlock.use：熟了的番茄右键是摘（方块的 use 先于骨粉），交给 OnTomatoUse
        if not BoneMealRules.handles(blockName):
            return                       # 农夫乐事的骨粉不认的方块（原版的、下游模组的作物）：这一下不归这里，不占交互冷却、不挥手
        if SetPlayerUsedCD(playerId) is True:
            return
        ApplyBoneMeal(playerId, itemDict, blockName, (x, y, z), dimensionId)
    elif face == 1 and blockName in _MUSHROOM_GROUND and itemName in MUSHROOM_TO_COLONY:
        _putMushroom(playerId, itemDict, blockName, (x, y + 1, z), dimensionId)


def _putMushroom(playerId, itemDict, ground, pos, dimensionId):
    """玩家拿蘑菇点沃土 / 有机肥的顶面（JE：放下的是原版蘑菇，两种地面都在 mushroom_grow_block 里、什么光照都放得下）。
    基岩版原版蘑菇站不住自定义方块（2026-12-07 实机：脚本放上去，一有邻居更新就掉），放成菌落：沃土上当场是年龄 0（JE 是沃土下一次随机刻才变）；
    有机肥上 JE 一直是一颗蘑菇，用菌落"单个蘑菇"那一档（growth 0，不在沃土上不长；有机肥堆成沃土后沃土的随机刻再变年龄 0，见 Server/RichSoil）。
    上面那一格得是空气（不换掉别的东西）。"""
    if GetBlockName(pos, dimensionId) != "minecraft:air" or SetPlayerUsedCD(playerId) is True:
        return
    SetNotCreateItem(playerId, itemDict)
    ToAllPlayerPlaySound(dimensionId, (pos[0] + 0.5, pos[1] - 0.5, pos[2] + 0.5), "dig.grass")
    colony = MUSHROOM_TO_COLONY[itemDict["newItemName"]]
    world = FarmWorld(dimensionId)
    if ground in GROWABLE_ON:
        PlaceColony(world, pos, colony)
    else:
        world.apply([FarmEdits.block(pos, colony), FarmEdits.states(pos, {GROWTH_STATE: SPROUT_GROWTH[0]})])
    Deeds.done(playerId, Deeds.PLACED_BLOCK, colony)


def _refuseInTheDark(args, cropName, blockName, face, pos, dimensionId):
    """引擎拿种子种作物之前（JE 的 BlockItem.place → canSurvive）：要种的那一格原始亮度确定不到 8 就取消这次使用，引擎不种、种子不扣。
    只管引擎会种的那一下：点种得下的地面的顶面、上面是空气。"""
    above = (pos[0], pos[1] + 1, pos[2])
    if face != 1 or blockName not in SEED_GROUND or GetBlockName(above, dimensionId) != "minecraft:air":
        return
    prefix, stage = splitStage(cropName)
    if CropTick.tooDark(prefix, stage, FarmWorld(dimensionId).rawLightAt(above)):
        args["ret"] = True


def _plantRice(playerId, itemDict, blockName, face, pos, dimensionId):
    x, y, z = pos
    if blockName not in _RICE_GROUND or face != 1:
        return                           # 和 JE 的 RiceItem 一样：不是泥土类 / 耕地的顶面就不提示
    above = (x, y + 1, z)
    cell = GetBlockName(above, dimensionId)
    states = compFactory.CreateBlockState(levelId).GetBlockStates(above, dimensionId) if cell in CropPlanting.WATER_BLOCKS else None
    if not CropPlanting.holds(CropPlanting.WATER, cell, states):
        ShowTip(playerId, Tips.RICE_INVALID_PLACEMENT)   # JE：不是水源 getStateForPlacement 给 null、放置失败，同样提示
        return
    SetNotCreateItem(playerId, itemDict)
    ToAllPlayerPlaySound(dimensionId, (x + 0.5, y + 1, z + 0.5), "dig.grass")
    _setBlock((x, y + 1, z), CropPlanting.RICE_CROP, dimensionId)
    Deeds.done(playerId, Deeds.PLACED_BLOCK, CropPlanting.RICE_CROP)


# ---------------- 采摘 ----------------

def PickTomato(blockName, pos, dimensionId):
    """摘一株熟番茄（JE TomatoBlock.use 熟了的那一支）：退回 TomatoVine.PICKED 那一阶，换上了再在方块处掉 1–2 个番茄、5% 再掉一个烂番茄，
    在方块中心响采摘声；摘了返回 True。玩家右键（OnTomatoUse）和新联动接口 ext.crops 的收获（Server/ExtensionCrops）共用。
    blockName 是调用方以为的那一株（事件带来的、刚读的），先现读那一格核对：同一株可能已经摘过了（玩家这次点击的事件处理到这里之前，
    别的模组经 ext.crops 收了），不是它、不是熟番茄，或者退阶没写上（引擎答 False），什么都不掉、不响，返回 False。"""
    nextName = TomatoVine.PICKED.get(blockName)
    pos = tuple(pos)
    if nextName is None or FarmWorld(dimensionId).nameAt(pos) != blockName or not _setBlock(pos, nextName, dimensionId):
        return False
    x, y, z = pos
    dropPos = (x + 0.5, y, z + 0.5)
    System.CreateEngineItemEntity({"itemName": "arris:tomato", "count": random.randint(1, 2)}, dimensionId, dropPos)
    if probability(ROTTEN_TOMATO_PERCENT):
        System.CreateEngineItemEntity({"itemName": "arris:rotten_tomato", "count": 1}, dimensionId, dropPos)
    ToAllPlayerPlaySound(dimensionId, (x + 0.5, y + 0.5, z + 0.5), TomatoVine.PICK_SOUND, TomatoVine.PICK_VOLUME, TomatoVine.pickPitch(random.random()))
    return True


@registerHandler("ServerBlockUseEvent", match=("arris:budding_tomatoes_stage6", "arris:tomatoes_vine_stage3"))
def OnTomatoUse(args):
    blockName = args["blockName"]
    playerId = args["playerId"]
    # JE TomatoBlock.use：熟了就摘，手里拿着骨粉也一样；只有潜行拿着东西时 JE 不调方块的 use，骨粉走 OnServerItemUse
    carriedDict = GetCarriedItem(playerId) or {}
    if carriedDict.get("newItemName") == "minecraft:bone_meal" and _sneaking(playerId):
        return
    if SetPlayerUsedCD(playerId) is True:
        return
    if PickTomato(blockName, (args["x"], args["y"], args["z"]), args["dimensionId"]):
        Deeds.done(playerId, Deeds.HARVESTED, blockName)          # 真摘了才记（成就）：事件过期、没写上的不算
    # 摘没摘成都拦下这一下（点的是熟番茄）；ServerBlockUseEvent 的拦截字段是 cancel（ret 属于 ServerItemUseOnEvent）
    args["cancel"] = True


@registerHandler("ServerBlockUseEvent", match=("arris:rice_stage3", "arris:rice_supporting"))
def OnRiceUse(args):
    playerId = args["playerId"]
    if SetPlayerUsedCD(playerId) is True:
        return
    carriedDict = GetCarriedItem(playerId)
    if carriedDict and carriedDict.get("newItemName") == "minecraft:bone_meal":
        ApplyBoneMeal(playerId, carriedDict, args["blockName"], (args["x"], args["y"], args["z"]), args["dimensionId"])


# 随机刻生长、有机肥、刀收稻草：没有别处引用，在这里导入即登记
from . import CropTicks, OrganicCompost, Straw  # noqa: E402,F401
