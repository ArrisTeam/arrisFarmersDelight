# -*- coding: utf-8 -*-
"""BoneMeal - 骨粉对本模组植物的效果，沃土催熟也走这里（服务端）

效果本身照 JE 的 BonemealableBlock 写在 Shared/Rules/BoneMealRules.py（纯规则、离线测试）；
这里只负责读世界、把修改落地、放特效、扣骨粉。
沃土催熟农夫乐事的骨粉不认的方块（BoneMealRules.handles 为假：下游模组的作物、树苗）时，问登记进 ext.crops 的处理者可选的 boneMeal
（Api/ExtensionApi/CropBoost.askHandlers；JE 的沃土对任何 BonemealableBlock 都 performBonemeal），它说催熟了才冒粒子。
反过来下游的土（下界乐事的复生土）催熟农夫乐事自己的植物走 BoostOwnPlant（ext.crops.boost，能力 crop_boost）：就是 BoostPlant 里农夫乐事自己的那一支。
"""
import random

from .FarmWorld import FarmWorld
from .Helpers.Fx import ToAllPlayerPlaySound, ToAllPlayerGrowthParticle
from .Helpers.Player import SetNotCreateItem
from ..Api.ExtensionApi import CropBoost
from ..Shared.Data import Tags
from ..Shared.Data.Farming import UNAFFECTED_BY_RICH_SOIL
from ..Shared.Rules import BoneMealRules, FarmEdits, ItemTags


def _boneMealEffect(dimensionId, pos):
    ToAllPlayerPlaySound(dimensionId, pos, "item.bone_meal.use")
    ToAllPlayerGrowthParticle(pos)


def ApplyBoneMeal(playerId, itemDict, blockName, blockPos, dimensionId):
    """对本模组植物使用骨粉。JE 认的合法目标才用掉骨粉（效果没出来也算用掉，比如野生作物 20% 不长）；返回是否用掉。"""
    world = FarmWorld(dimensionId)
    valid, edits = BoneMealRules.boneMeal(world, blockName, blockPos, random)
    if not valid:
        return False
    world.apply(edits)
    x, y, z = blockPos
    _boneMealEffect(dimensionId, (x + 0.5, y + 0.5, z + 0.5))
    SetNotCreateItem(playerId, itemDict)
    return True


def _unaffected(name):
    """沃土不催熟的植物：名单 UNAFFECTED_BY_RICH_SOIL ∪ 方块标签 farmersdelight:unaffected_by_rich_soil（菌落、野生作物、沙地灌木……）。"""
    return ItemTags.blockListed(name, UNAFFECTED_BY_RICH_SOIL, Tags.UNAFFECTED_BY_RICH_SOIL)


def _growOwn(world, name, plantPos):
    """农夫乐事自己的植物照骨粉的规矩长一下（JE 沃土的 performBonemeal，不看骨粉物品才看的 isBonemealSuccess）：
    是合法目标、改动都写进世界了才算长了（FarmWorld.apply 看引擎的回答）。"""
    valid, edits = BoneMealRules.boneMeal(world, name, plantPos, random)
    return valid and world.apply(edits)


def _growthParticle(plantPos):
    # JE 只发 levelEvent 2005（PARTICLES_PLANT_GROWTH）：原版 LevelRenderer 那一支只放粒子，不响骨粉声（骨粉物品用的 1505 才带声音）
    x, y, z = plantPos
    ToAllPlayerGrowthParticle((x + 0.5, y + 0.5, z + 0.5))


def BoostPlant(world, plantPos):
    """沃土 / 沃土耕地催熟 plantPos 的植物（RichSoilBlock.boostPlant）：不受影响的（_unaffected）、不是合法目标的不动；农夫乐事的骨粉不认的方块
    交给下游处理者的 boneMeal（CropBoost.askHandlers，没人认就不动）；催熟了只冒骨粉的粒子、没有声音。返回是否催熟了。"""
    name = world.nameAt(plantPos)
    if _unaffected(name):
        return False
    if BoneMealRules.handles(name):
        grown = _growOwn(world, name, plantPos)
    else:
        grown = name != FarmEdits.AIR and CropBoost.askHandlers(name, plantPos, world.dimensionId)
    if grown:
        _growthParticle(plantPos)
    return grown


def BoostOwnPlant(plantPos, dimensionId):
    """ext.crops.boost（能力 crop_boost）：下游的土催熟 plantPos 上农夫乐事自己的植物，和沃土对它做的一样（BoostPlant 里农夫乐事自己的那一支）。
    农夫乐事的骨粉不认的（原版的、下游的、空气）、不受沃土影响的、这一下没长（熟透了）、写方块没写上都答 False；催熟了冒骨粉的粒子、答 True。
    不掷概率（调用方掷过了），不问下游的处理者。"""
    world = FarmWorld(dimensionId)
    name = world.nameAt(plantPos)
    if not BoneMealRules.handles(name) or _unaffected(name) or not _growOwn(world, name, plantPos):
        return False
    _growthParticle(plantPos)
    return True
