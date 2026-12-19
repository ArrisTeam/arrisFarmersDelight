# -*- coding: utf-8 -*-
"""MushroomColony - 蘑菇菌落：放得下站得住的条件、放下菌落物品是满龄，在沃土上随机刻生长，沃土把放着的蘑菇变成菌落（服务端）

年龄 / 状态的对应与概率见 Shared/Rules/ColonyRules.py（JE 年龄 0-3，每次随机刻 25%，只在沃土上长：名单 GROWABLE_ON ∪ 方块标签
farmersdelight:mushroom_colony_growable_on）。
放下菌落物品照 MushroomColonyItem：满龄。引擎放下的是方块的缺省状态（growth 0，物品的 aux 不管用，3.10 实机），
EntityPlaceBlockAfterServerEvent（实体拿方块物品放下方块之后）里改成满龄；脚本 SetBlockNew、/setblock、世界生成放的不发这个事件。
掉落（年龄 0-3 掉 2/3/4/5 个蘑菇，剪刀剪满龄的菌落掉菌落本身）写在 loot_tables/arris_*_mushroom_colony*.json 里。
精准采集不查战利品表、几龄的都掉菌落自己，而菌落放下就是满龄（一个蘑菇种下、挖起来、再放下就是五个，能一直刷）：挖掉以后换成战利品表该掉的。
右键收获照 MushroomColonyBlock.use：剪刀剪一个蘑菇、年龄 -1；刀割下全部蘑菇、年龄清零；都飞收之前那个年龄的菌落碎屑（Shared/Rules/BlockCrumbs）。
放得下、站得住照 MushroomColonyBlock.canSurvive（Shared/Rules/ColonyGround.py）：放下前（ServerEntityTryPlaceBlockEvent）问，不行就取消；
任何一个邻居变了（BlockNeighborChangedServerEvent）再问，不行就带掉落拆掉。"实心渲染的整块"问引擎的方块基本信息（实心、挡光 15），
亮度读 GetBlockLightLevel（max(方块光, 天空光 − 变暗量)，不比 JE 的原始亮度高：只在确定太亮时判不行）。
"""
import random

from .EventRegistry import registerHandler
from .FarmWorld import FarmWorld
from .Helpers.Engine import compFactory, levelId, GetBlockName, GetCarriedItem
from .Helpers.Fx import ToAllPlayerPlaySound, ToAllPlayerBlockCrumbs
from .Helpers.Items import IsKnife
from .Helpers.MinedDrops import ReplaceDrops
from .Helpers.Player import SetPlayerUsedCD, SetCarriedDurability
from ..Shared.Data import Tags
from ..Shared.Data.CrumbColors import CrumbColors
from ..Shared.Rules import BlockCrumbs, ColonyGround, ColonyRules, FarmEdits, ItemTags

SHEARS = "minecraft:shears"
FULL_ABSORPTION = 15            # 挡光 15：整块不透光（Strata 的原版方块表里和 JE 的 isSolidRender 对得上，见 docs/ARCHITECTURE.md「蘑菇菌落」）


def _solidRender(name):
    """JE 的 isSolidRender（实心渲染的整块）：引擎的方块基本信息里实心、挡光 15。"""
    info = compFactory.CreateBlockInfo(levelId).GetBlockBasicInfo(name) or {}
    return bool(info.get("solid")) and (info.get("blockLightAbsorption") or 0) >= FULL_ABSORPTION


def _survives(pos, dimensionId, ground):
    """菌落在 pos、脚下是 ground 时站不站得住（ColonyGround.survives）。"""
    tagged = ItemTags.blockListed(ground, ColonyGround.GROW_BLOCKS, Tags.MUSHROOM_GROW_BLOCK)
    light = compFactory.CreateBlockInfo(levelId).GetBlockLightLevel(tuple(pos), dimensionId)
    return ColonyGround.survives(ground, not tagged and _solidRender(ground), light, tagged)


def PlaceColony(world, pos, colonyName):
    """在 pos 放一个新菌落：JE 的菌落年龄 0，对应贴图正好是 stage0 的 growth 2。"""
    world.apply([FarmEdits.block(pos, colonyName),
                 FarmEdits.states(pos, {ColonyRules.GROWTH_STATE: ColonyRules.GROWTH_OF_AGE[0]})])


@registerHandler("ServerEntityTryPlaceBlockEvent", match=ColonyRules.COLONY_BLOCKS)
def OnTryPlaceMushroomColony(args):
    # JE 放下之前 canSurvive：脚下、亮度不行就放不下，物品留在手里
    pos = (args["x"], args["y"], args["z"])
    if not _survives(pos, args["dimensionId"], GetBlockName(FarmEdits.below(pos), args["dimensionId"])):
        args["cancel"] = True


@registerHandler("BlockNeighborChangedServerEvent", match=ColonyRules.COLONY_BLOCKS)
def OnMushroomColonyNeighborChanged(args):
    # JE 的 updateShape：哪个邻居变了都再问一次 canSurvive，不行就带掉落拆掉（脚下变了的用事件给的新方块名）
    pos = (args["posX"], args["posY"], args["posZ"])
    below = FarmEdits.below(pos)
    dimensionId = args["dimensionId"]
    neighbor = (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"])
    ground = args["toBlockName"] if neighbor == below else GetBlockName(below, dimensionId)
    if not _survives(pos, dimensionId, ground):
        FarmWorld(dimensionId).apply([FarmEdits.destroy(pos)])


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
    before = world.growthAt(pos)
    world.apply([FarmEdits.states(pos, {ColonyRules.GROWTH_STATE: growth}),
                 FarmEdits.drop(pos, ColonyRules.MUSHROOM_OF_COLONY[args["blockName"]], count)])
    ToAllPlayerPlaySound(dimensionId, (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5),
                         "mob.sheep.shear" if tool == "shears" else "dig.grass")
    # JE 的 sendParticles(BLOCK(收之前的菌落), 方块中心, …)：剪刀 3 颗、刀 10 颗（Shared/Rules/BlockCrumbs）
    kind = BlockCrumbs.COLONY_SHEARS if tool == "shears" else BlockCrumbs.COLONY_KNIFE
    ToAllPlayerBlockCrumbs(dimensionId, BlockCrumbs.burst(kind, pos, BlockCrumbs.textureOf(args["blockName"], before), CrumbColors))
    SetCarriedDurability(playerId, held, dimensionId, pos)
    args["cancel"] = True


@registerHandler("DestroyBlockEvent", match=ColonyRules.COLONY_BLOCKS)
def OnMushroomColonyMined(args):
    # 精准采集掉的菌落自己换成战利品表该掉的（剪刀剪满龄的照样是菌落）。方块已经没了，几龄从事件给的 aux 换算
    name = args["fullName"]
    states = compFactory.CreateBlockState(levelId).GetBlockStatesFromAuxValue(name, int(args.get("auxData") or 0)) or {}
    shears = _toolOf(GetCarriedItem(args["playerId"])) == "shears"
    ReplaceDrops(args, ColonyRules.drops(name, states.get(ColonyRules.GROWTH_STATE) or 0, shears), "蘑菇菌落")
