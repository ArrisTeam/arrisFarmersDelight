# -*- coding: utf-8 -*-
"""MushroomColony - 蘑菇菌落：放下菌落物品是满龄，在沃土上随机刻生长，沃土把放着的蘑菇变成菌落（服务端）

年龄 / 状态的对应与概率见 Shared/Rules/ColonyRules.py（JE 年龄 0-3，每次随机刻 25%，只在沃土上长：名单 GROWABLE_ON ∪ 方块标签
farmersdelight:mushroom_colony_growable_on）。
放下菌落物品照 MushroomColonyItem：满龄。引擎放下的是方块的缺省状态（growth 0，物品的 aux 不管用，3.10 实机），
EntityPlaceBlockAfterServerEvent（实体拿方块物品放下方块之后）里改成满龄；脚本 SetBlockNew、/setblock、世界生成放的不发这个事件。
掉落（年龄 0-3 掉 2/3/4/5 个蘑菇，剪刀剪满龄的菌落掉菌落本身）写在 loot_tables/arris_*_mushroom_colony*.json 里。
右键收获照 MushroomColonyBlock.use：剪刀剪一个蘑菇、年龄 -1；刀割下全部蘑菇、年龄清零。
"""
import random

from .EventRegistry import registerHandler
from .FarmWorld import FarmWorld
from .Helpers.Engine import GetCarriedItem
from .Helpers.Fx import ToAllPlayerPlaySound
from .Helpers.Items import IsKnife
from .Helpers.Player import SetPlayerUsedCD, SetCarriedDurability
from ..Shared.Data import Tags
from ..Shared.Rules import ColonyRules, FarmEdits, ItemTags

SHEARS = "minecraft:shears"


def PlaceColony(world, pos, colonyName):
    """在 pos 放一个新菌落：JE 的菌落年龄 0，对应贴图正好是 stage0 的 growth 2。"""
    world.apply([FarmEdits.block(pos, colonyName),
                 FarmEdits.states(pos, {ColonyRules.GROWTH_STATE: ColonyRules.GROWTH_OF_AGE[0]})])


@registerHandler("EntityPlaceBlockAfterServerEvent", match=ColonyRules.COLONY_BLOCKS)
def OnMushroomColonyPlaced(args):
    # 拿菌落物品放下的（剪刀剪下的满龄菌落、创造栏拿的）：JE 放下就是满龄
    pos = (args["x"], args["y"], args["z"])
    FarmWorld(args["dimensionId"]).apply([FarmEdits.states(pos, {ColonyRules.GROWTH_STATE: ColonyRules.PLACED_GROWTH})])


@registerHandler("BlockRandomTickServerEvent", match=ColonyRules.COLONY_BLOCKS)
def OnMushroomColonyRandomTick(args):
    pos = (args["posX"], args["posY"], args["posZ"])
    world = FarmWorld(args["dimensionId"])
    if not ItemTags.blockListed(world.nameAt(FarmEdits.below(pos)), ColonyRules.GROWABLE_ON, Tags.MUSHROOM_COLONY_GROWABLE_ON):
        return
    growth = ColonyRules.tickGrowth(world.growthAt(pos), random)
    if growth is not None:
        world.apply([FarmEdits.states(pos, {ColonyRules.GROWTH_STATE: growth})])


def _toolOf(itemDict):
    if not itemDict:
        return None
    itemName = itemDict["newItemName"]
    if itemName == SHEARS:
        return "shears"
    return "knife" if IsKnife(itemName) else None


@registerHandler("ServerBlockUseEvent", match=ColonyRules.COLONY_BLOCKS)
def OnMushroomColonyUse(args):
    playerId = args["playerId"]
    held = GetCarriedItem(playerId)
    tool = _toolOf(held)
    pos = (args["x"], args["y"], args["z"])
    dimensionId = args["dimensionId"]
    world = FarmWorld(dimensionId)
    plan = ColonyRules.harvest(world.growthAt(pos), tool)
    if plan is None or SetPlayerUsedCD(playerId) is True:
        return
    growth, count = plan
    world.apply([FarmEdits.states(pos, {ColonyRules.GROWTH_STATE: growth}),
                 FarmEdits.drop(pos, ColonyRules.MUSHROOM_OF_COLONY[args["blockName"]], count)])
    ToAllPlayerPlaySound(dimensionId, (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5),
                         "mob.sheep.shear" if tool == "shears" else "dig.grass")
    SetCarriedDurability(playerId, held, dimensionId, pos)
    args["cancel"] = True
