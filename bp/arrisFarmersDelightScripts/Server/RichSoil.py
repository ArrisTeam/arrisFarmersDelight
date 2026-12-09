# -*- coding: utf-8 -*-
"""RichSoil - 沃土与沃土耕地：锄地、种原版作物、湿润 / 干燥、满湿时催熟上方作物、蘑菇变菌落（服务端）

概率与范围见 Shared/Rules/RichSoilRules.py（JE 的 RichSoilBlock / RichSoilFarmlandBlock）：
附近（水平 4 格、竖直 0 到 +1）有水或正下雨就湿润；湿润的沃土耕地和沃土每次随机刻 20% 给上方植物催熟一次（同骨粉）。
"""
import random

from .BoneMeal import BoostPlant
from .EventRegistry import registerHandler
from .FarmWorld import FarmWorld
from .Helpers import Deeds
from .Helpers.Engine import compFactory, levelId, GetBlockName, GetCarriedItem, SetCarriedItem
from .Helpers.Fx import ToAllPlayerPlaySound, ToAllPlayerGrowthParticle
from .Helpers.Items import GetItemType
from .Helpers.Player import IsCreative, SetPlayerUsedCD, SetNotCreateItem
from .MushroomColony import PlaceColony
from ..Shared.Data import Tags
from ..Shared.Data.Farming import PLANTED_FROM_BELOW, UNAFFECTED_BY_RICH_SOIL
from ..Shared.Rules import BoardSupport, ColonyRules, CropTick, FarmEdits, ItemTags, KnifeWear, RichSoilRules
from ..Shared.Rules.CropGrowth import splitStage

RICH_SOIL = "arris:rich_soil"
FARMLAND = "arris:rich_soil_farmland"
FARMLAND_MOIST = "arris:rich_soil_farmland_moist"
# 沃土耕地上种原版作物：种子 → 对应的沃土作物方块
SEEDS = {
    "minecraft:wheat_seeds": "arris:rich_soil_wheat0",
    "minecraft:beetroot_seeds": "arris:rich_soil_beetroot0",
    "minecraft:potato": "arris:rich_soil_potatoes0",
    "minecraft:carrot": "arris:rich_soil_carrots0",
    "minecraft:torchflower_seeds": "arris:rich_soil_torchflower0",
    "minecraft:pumpkin_seeds": "arris:rich_soil_pumpkin_stem0",
    "minecraft:melon_seeds": "arris:rich_soil_melon_stem0",
}


def _setBlock(pos, name, dimensionId):
    FarmWorld(dimensionId).apply([FarmEdits.block(pos, name)])


def _hydrated(world, pos):
    """RichSoilFarmlandBlock：附近有水，或者头顶正下着雨。"""
    if world.rainingAt(pos):
        return True
    for cell in RichSoilRules.hydrationCells(pos):
        if world.hasWaterAt(cell):
            return True
    return False


def _hanging(name):
    return ItemTags.blockListed(name, PLANTED_FROM_BELOW, Tags.PLANTED_FROM_BELOW)


def _boostHanging(world, plantPos):
    """催熟沃土下面倒挂着长的植物（JE 的 boostPlant 对 planted_from_below 的那一支）：能催的只有没结果的洞穴藤蔓，结上果（RichSoilRules.berriedVine），
    长度（growing_plant_age）带过去，只冒骨粉的粒子。别的模组登记进标签的倒挂植物没有可调用的骨粉接口，不动。"""
    name = world.nameAt(plantPos)
    if not _hanging(name) or ItemTags.blockListed(name, UNAFFECTED_BY_RICH_SOIL, Tags.UNAFFECTED_BY_RICH_SOIL):
        return
    berried = RichSoilRules.berriedVine(name, world.nameAt(FarmEdits.below(plantPos)))
    if berried is None:
        return
    age = world.statesAt(plantPos).get(RichSoilRules.VINE_AGE, 0)
    world.apply([FarmEdits.block(plantPos, berried), FarmEdits.states(plantPos, {RichSoilRules.VINE_AGE: age})])
    ToAllPlayerGrowthParticle((plantPos[0] + 0.5, plantPos[1] + 0.5, plantPos[2] + 0.5))


def _tryBoost(world, pos):
    """JE RichSoilBlock.tryBoostingPlantsAboveAndBelow：掷一次；上面不是倒挂植物、催得动就到此为止，不然看下面倒挂着的（planted_from_below）。"""
    if random.random() >= RichSoilRules.boostChance():
        return
    above = FarmEdits.above(pos)
    if not _hanging(world.nameAt(above)) and BoostPlant(world, above):
        return
    _boostHanging(world, FarmEdits.below(pos))


@registerHandler("BlockRandomTickServerEvent", match=RICH_SOIL)
def OnRichSoilRandomTick(args):
    pos = (args["posX"], args["posY"], args["posZ"])
    world = FarmWorld(args["dimensionId"])
    abovePos = FarmEdits.above(pos)
    aboveName = world.nameAt(abovePos)
    colony = ColonyRules.MUSHROOM_TO_COLONY.get(aboveName)
    if colony is None and aboveName in ColonyRules.COLONY_BLOCKS and world.growthAt(abovePos) in ColonyRules.SPROUT_GROWTH:
        colony = aboveName                    # 菌落"单个蘑菇"那一档（有机肥上放的蘑菇，有机肥堆成了沃土）：JE 这里是原版蘑菇
    if colony is not None:
        PlaceColony(world, abovePos, colony)  # JE convertMushroomToColony：变成年龄 0 的菌落，这一刻不再催熟
        return
    _tryBoost(world, pos)


@registerHandler("BlockRandomTickServerEvent", match=FARMLAND)
def OnDryFarmlandRandomTick(args):
    pos = (args["posX"], args["posY"], args["posZ"])
    world = FarmWorld(args["dimensionId"])
    if _hydrated(world, pos):
        world.apply([FarmEdits.block(pos, FARMLAND_MOIST)])


@registerHandler("BlockRandomTickServerEvent", match=FARMLAND_MOIST)
def OnMoistFarmlandRandomTick(args):
    pos = (args["posX"], args["posY"], args["posZ"])
    world = FarmWorld(args["dimensionId"])
    if _hydrated(world, pos):
        _tryBoost(world, pos)
    elif random.random() < RichSoilRules.dryChance():
        world.apply([FarmEdits.block(pos, FARMLAND)])


def _checkCover(pos, dimensionId):
    """JE RichSoilFarmlandBlock.tick：还是沃土耕地、上面那一格把它压住了（RichSoilRules.covers）就变回沃土。"""
    world = FarmWorld(dimensionId)
    if world.nameAt(pos) not in (FARMLAND, FARMLAND_MOIST):
        return
    above = FarmEdits.above(pos)
    box = BoardSupport.boxOf(compFactory.CreateBlockInfo(levelId).GetBlockCollision(above, dimensionId), above)
    if RichSoilRules.covers(world.nameAt(above), box):
        world.apply([FarmEdits.block(pos, RICH_SOIL)])


@registerHandler("BlockNeighborChangedServerEvent", match=(FARMLAND, FARMLAND_MOIST))
def OnRichFarmlandNeighborChanged(args):
    # JE FarmBlock.updateShape：上面那一格变了、活不住，排一个 1 刻后的 tick 再判（栅栏门、移动中的活塞、南瓜 / 西瓜不算压住）。
    # 这边下一刻（0 秒的定时器）读那一格的名字和碰撞盒再判
    pos = (args["posX"], args["posY"], args["posZ"])
    if (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"]) == FarmEdits.above(pos):
        compFactory.CreateGame(levelId).AddTimer(0.0, _checkCover, pos, args["dimensionId"])


def _wearHoe(playerId, dimensionId, center):
    """锄头照 JE 的 hurtAndBreak(1) 磨一点（ItemStack.hurt：创造模式、不会坏的不扣，耐久魔咒按概率免掉；规则 Shared/Rules/KnifeWear.hurt），
    剩余耐久降到 0 以下就碎了。拿带 userData 的整件物品，写回去别的数据原样。"""
    held = GetCarriedItem(playerId, True)
    if not held:
        return
    info = compFactory.CreateItem(levelId).GetItemBasicInfo(held["newItemName"], held.get("newAuxValue") or 0) or {}
    outcome, left = KnifeWear.hurt(held.get("durability"), info.get("maxDurability"), KnifeWear.unbreakingOf(held), IsCreative(playerId),
                                   random.randint)
    if outcome == KnifeWear.WEAR:
        held["durability"] = left
        SetCarriedItem(playerId, held)
    elif outcome == KnifeWear.BREAK:
        SetCarriedItem(playerId, None)
        ToAllPlayerPlaySound(dimensionId, center, "random.break")


@registerHandler("ItemUseOnAfterServerEvent", match=RICH_SOIL)
def OnHoeRichSoil(args):
    # JE RichSoilBlock.getToolModifiedState：锄头（HOE_TILL）、上面是空气才锄成沃土耕地，点哪一面都行（Forge 的 HoeItem 不看面）；
    # 不然 HoeItem 返回 PASS：不响、锄头不掉耐久。锄成了响锄地声、锄头 hurtAndBreak(1)
    if GetItemType(args["itemDict"]) != "hoe":
        return
    pos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimensionId"]
    if GetBlockName(FarmEdits.above(pos), dimensionId) != FarmEdits.AIR:
        return
    playerId = args["entityId"]
    if SetPlayerUsedCD(playerId) is True:
        return
    center = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
    _setBlock(pos, FARMLAND, dimensionId)
    ToAllPlayerPlaySound(dimensionId, center, "use.gravel", 1.0, 1.0)
    _wearHoe(playerId, dimensionId, center)


@registerHandler("ItemUseOnAfterServerEvent", match=(FARMLAND, FARMLAND_MOIST))
def OnPlantOnRichFarmland(args):
    playerId = args["entityId"]
    if SetPlayerUsedCD(playerId) is True:
        return
    x, y, z = args["x"], args["y"], args["z"]
    dimensionId = args["dimensionId"]
    itemDict = args["itemDict"]
    if args["face"] != 1 or GetBlockName((x, y + 1, z), dimensionId) != "minecraft:air":
        return
    cropBlock = SEEDS.get(itemDict["newItemName"])
    if cropBlock:
        prefix, stage = splitStage(cropBlock)
        if CropTick.tooDark(prefix, stage, FarmWorld(dimensionId).rawLightAt((x, y + 1, z))):
            return                       # JE 的 canSurvive：那一格原始亮度确定不到 8，种不下（种子不扣）
        _setBlock((x, y + 1, z), cropBlock, dimensionId)
        ToAllPlayerPlaySound(dimensionId, (x + 0.5, y + 1, z + 0.5), "dig.grass")
        SetNotCreateItem(playerId, itemDict)
        Deeds.done(playerId, Deeds.PLACED_BLOCK, cropBlock)


# 连着瓜的南瓜 / 西瓜茎：没有别处引用，在这里导入即登记
from . import RichSoilStems  # noqa: E402,F401
