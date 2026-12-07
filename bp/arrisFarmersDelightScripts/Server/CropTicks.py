# -*- coding: utf-8 -*-
"""CropTicks - 作物随机刻：按 JE 的概率长一级、稻苗长穗、番茄沿绳子往上爬（服务端）

概率与阶段换算在 Shared/Rules/CropTick.py、CropGrowth.py、GrowthRates.py（JE 的公式，已换成 Bedrock 随机刻的概率）；
这里读事件、读世界、把修改落地。下游往 cropsDict 里追加的作物（本模组不认识的）仍按旧办法：光照 9-15 时每次随机刻长一级。
光照照 JE 看原始亮度（不带昼夜，露天的作物夜里照长）：事件给的 brightness 带着昼夜和天气的变暗量，交给规则之前经
FarmWorld.rawLight 估回去（Shared/Rules/RawLight）。稻苗看的是上面一格（CropGrowth 的 lightAbove），那一格读 GetBlockLightLevel 再估。
"""
import random

from .EventRegistry import registerHandler
from .FarmWorld import FarmWorld
from ..Shared.Data.Farming import cropsDict
from ..Shared.Rules import CropTick, FarmEdits
from ..Shared.Rules.CompostRules import COMPOST_STAGES
from ..Shared.Rules.CropGrowth import FAMILIES, splitStage

LEGACY_LIGHT = (9, 15)
# cropsDict 里不是作物的条目：有机肥有自己的处理（OrganicCompost.py），沃土不往下长
_NOT_CROPS = frozenset(COMPOST_STAGES + ("arris:rich_soil",))


def _lightOf(world, prefix, pos, brightness):
    """这一族作物看的那一格的原始亮度：稻苗看上面一格，别的看自己那一格（事件给的就是它）。"""
    if FAMILIES[prefix].get("lightAbove"):
        return world.rawLightAt(FarmEdits.above(pos))
    return world.rawLight(brightness)


@registerHandler("BlockRandomTickServerEvent", match=cropsDict)
def OnCropRandomTick(args):
    blockName = args["fullName"]
    pos = (args["posX"], args["posY"], args["posZ"])
    world = FarmWorld(args["dimensionId"])
    prefix = splitStage(blockName)[0]
    if prefix is not None:
        world.apply(CropTick.randomTick(world, blockName, pos, _lightOf(world, prefix, pos, args["brightness"]), random))
    elif blockName not in _NOT_CROPS and cropsDict[blockName]:
        # 下游登记的作物：成熟阶段映射到空字符串，不再往下长
        if LEGACY_LIGHT[0] <= world.rawLight(args["brightness"]) <= LEGACY_LIGHT[1]:
            world.apply([FarmEdits.block(pos, cropsDict[blockName])])
