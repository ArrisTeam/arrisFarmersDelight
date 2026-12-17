# -*- coding: utf-8 -*-
"""ExtensionCrops - 新联动接口 ext.crops 里农夫乐事自己的作物：分发里的第一个处理者，照玩家的规矩种下、收获（服务端）

被 ModServer 导入时就把处理者和读方块名、方块状态的函数交给 Api/ExtensionApi/Crops（provide）：各模组 LoadServerAddonScriptsAfter 的先后没有保证，
别的模组什么时候拿到 ext，接口都已经能用。下游登记的处理者排在它后面（ext.crops.registerHandler）。规矩和玩家同一份：
- 种（plant）：种子种在什么地上、种成什么、作物那一格要空着还是水源看 Shared/Rules/CropPlanting（玩家种的 Server/Crops、RichSoil 读同一张表；
  水源 = minecraft:water / flowing_water、方块状态 liquid_depth 为 0，同玩家种稻、野生稻）；
  要看光的作物那一格原始亮度确定不到 8 种不下（CropTick.tooDark，JE 的 canSurvive；稻苗不看光、不读亮度）。种下照脚本种的样子放（不通知邻居），
  在作物那一格底下响 dig.grass（同玩家种稻米、沃土耕地上种原版种子）。不扣种子、不发成就。
- 收（harvest）：收法看 Shared/Rules/CropHarvest。番茄照玩家右键摘（Crops.PickTomato：掉落、声音、退回的那一阶都一样）；
  打掉的照战利品表掉东西（FarmEdits.destroy：SetBlockNew 空气、旧方块处理 1、通知邻居），replant 为真时原地放回第 0 阶；
  熟稻穗打掉以后下半（rice_supporting）当场回到成熟的稻苗（同 Crops.OnRiceSupportingNeighborChanged，不等邻居事件）。
  actorId 主手拿着刀时照玩家拿刀收（Server/Straw）：熟稻穗掉稻米不掉稻穗；熟稻穗、沃土上的熟小麦另按 STRAW_SOURCES 的概率掉稻草。
  不查领地、冒险模式这些（调用的模组自己判），不发成就。
- 改世界的那一下写上了才结算（FarmWorld.apply 答 True；引擎的 SetBlockNew 在区块没加载、离玩家太远时答 False）：种下没写上答 False、不响声；
  打掉 / 摘没写上答 False，不掉稻米、稻草、番茄，不补种。补种、稻穗下半回到稻苗是打掉以后的事，它们没写上不改答案（已经收了）。
- 催熟（boost，ext.crops.boost：下游的土催熟这一格上农夫乐事自己的植物）：Server/BoneMeal.BoostOwnPlant，就是沃土 BoostPlant 里农夫乐事自己的那一支。
  不是分发里的方法（下游的处理者不用有它），门面直接交给农夫乐事自己的处理者。
"""
from .BoneMeal import BoostOwnPlant
from .Crops import PickTomato
from .FarmWorld import FarmWorld
from .Helpers.Engine import compFactory, ItemPosType
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.Items import IsKnife
from ..Api.ExtensionApi import Crops as CropsApi
from ..Shared.Data.Farming import STRAW_SOURCES
from ..Shared.Rules import CropHarvest, CropPlanting, CropTick, FarmEdits
from ..Shared.Rules.CropGrowth import FAMILIES, splitStage
from ..Shared.Rules.StrawRules import strawChance
from ..Shared.Rules.Ticks import probability

PLANT_SOUND = "dig.grass"
RICE, STRAW = "arris:rice", "arris:straw"


def _tooDark(world, crop, pos):
    """要看光的作物（CropGrowth 里写了 survive 的）这一格原始亮度确定不到 8；稻苗不看光，不读亮度。"""
    prefix, stage = splitStage(crop)
    if prefix is None or FAMILIES[prefix].get("survive") is None:
        return False
    return CropTick.tooDark(prefix, stage, world.rawLightAt(pos))


def _holdsKnife(actorId):
    """收的那个实体（玩家、女仆这类生物都行）主手是刀（Helpers/Items.IsKnife：knifeList 加上刀的标签）。"""
    if actorId is None:
        return False
    held = compFactory.CreateItem(actorId).GetEntityItem(ItemPosType.CARRIED, 0)
    return bool(held) and IsKnife(held.get("newItemName"))


def _cutPanicle(world, pos, knife):
    """打掉熟稻穗：不拿刀照战利品表掉稻穗；拿刀掉稻米（JE rice_panicles 战利品表 match_tool 刀的那一支）。下半回到成熟的稻苗。
    稻穗没打掉（没写上）什么都不掉、下半不动，返回 False。"""
    if not world.apply([FarmEdits.block(pos, FarmEdits.AIR) if knife else FarmEdits.destroy(pos)]):
        return False
    edits = [FarmEdits.drop(pos, RICE)] if knife else []
    below = FarmEdits.below(pos)
    before, after = CropHarvest.PANICLE_BASE
    if world.nameAt(below) == before:
        edits.append(FarmEdits.block(below, after))
    world.apply(edits)
    return True


def _breakCrop(world, pos, after, replant):
    """打掉熟作物（照战利品表掉东西），replant 为真时原地放回第 0 阶。没打掉（没写上）不补种，返回 False。"""
    if not world.apply([FarmEdits.destroy(pos)]):
        return False
    if replant:
        world.apply([FarmEdits.block(pos, after)])
    return True


class FarmersDelightCrops(object):
    """农夫乐事自己的作物：ext.crops 分发里的第一个处理者（参数由门面规整过：名字是 str、坐标是整数元组）。"""

    boost = staticmethod(BoostOwnPlant)          # ext.crops.boost(那一格, 维度)：和沃土对农夫乐事自己的植物做的一样，催熟了是 True

    @staticmethod
    def matureState(blockName):
        return {"state": None, "value": None} if CropHarvest.harvestOf(blockName) is not None else None

    @staticmethod
    def seedPlanting(seedName):
        planting = CropPlanting.plantingOf(seedName)
        if planting is None:
            return None
        crop, soils, medium = planting
        return {"crop": crop, "soils": list(soils), "medium": medium}

    @staticmethod
    def plant(seedName, pos, dimensionId, simulate=False):
        """pos 是作物那一格。种得下（simulate 为假时：已经种下、写上了）返回 True。"""
        planting = CropPlanting.plantingOf(seedName)
        if planting is None:
            return False
        world = FarmWorld(dimensionId)
        crop = CropPlanting.cropAt(seedName, world.nameAt(FarmEdits.below(pos)))
        cell = world.nameAt(pos)
        states = world.statesAt(pos) if cell in CropPlanting.WATER_BLOCKS else None   # 水的 liquid_depth：水源才种得下稻
        if crop is None or not CropPlanting.holds(planting[2], cell, states) or _tooDark(world, crop, pos):
            return False
        if simulate:
            return True
        if not world.apply([FarmEdits.block(pos, crop)]):
            return False                                    # 没写上：没种下，不响声（调用方把种子退回去）
        ToAllPlayerPlaySound(dimensionId, (pos[0] + 0.5, pos[1], pos[2] + 0.5), PLANT_SOUND)
        return True

    @staticmethod
    def harvest(pos, dimensionId, actorId=None, replant=True):
        """pos 那一株熟作物照玩家的规矩收。收了返回 True；没熟、不是农夫乐事该收的，打掉 / 摘的那一下没写上的，什么都不动（不掉东西、
        不补种、不出稻草）、返回 False。"""
        world = FarmWorld(dimensionId)
        name = world.nameAt(pos)
        found = CropHarvest.harvestOf(name)
        if found is None:
            return False
        kind, after = found
        if kind == CropHarvest.PICK:
            return PickTomato(name, pos, dimensionId)       # 右键摘不算"破坏"：拿着刀也不掉稻草
        knife = _holdsKnife(actorId)
        cut = _cutPanicle(world, pos, knife) if kind == CropHarvest.PANICLE else _breakCrop(world, pos, after, replant)
        if not cut:
            return False
        if knife and probability(strawChance(STRAW_SOURCES, name, None)):
            world.apply([FarmEdits.drop(pos, STRAW)])
        return True


def _nameAt(pos, dimensionId):
    return FarmWorld(dimensionId).nameAt(pos)


def _statesAt(pos, dimensionId):
    """那一格的方块状态（读不到是空字典）：门面核对下游写了状态名的作物熟没熟用。"""
    return FarmWorld(dimensionId).statesAt(pos)


OWN = FarmersDelightCrops()
CropsApi.provide(own=OWN, nameAt=_nameAt, statesAt=_statesAt)
