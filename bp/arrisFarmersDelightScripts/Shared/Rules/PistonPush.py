# -*- coding: utf-8 -*-
"""PistonPush - 活塞推不动、粘性活塞拉不走的方块：JE 里带方块实体的那些（双端，纯规则）

JE：原版 PistonBaseBlock.isPushable 的最后一句是 !state.hasBlockEntity()（hasBlockEntity 就是"方块是 EntityBlock"），
伸出时这样的方块挡住整个推（PistonStructureResolver），粘性活塞缩回时只收回活塞头、方块留在原地（triggerEvent）。
农夫乐事里是 EntityBlock 的：炉灶、厨锅、煎锅、竹篮和木篮、砧板、11 种橱柜（ModBlocks 里注册成 CabinetBlock 的都是，红树木那种 ModBlockEntityTypes 漏写了，
照样是 EntityBlock），还有帆布告示牌（这边没做）。这边对应的方块，名单不另抄，用各自现成的表（下游往表里追加的方块一样推不动）：
- 厨锅 PotItem.POT、煎锅 SkilletRules.SKILLET_BLOCK；
- 炉灶 GrillBlocks.isGrill：联动表 StoveList 里点着的，加上熄着的孪生方块（JE 的炉灶是一个方块，点没点着是 LIT 状态）；
- 砧板 CuttingStation.BOARD_BLOCKS；橱柜 CabinetLook.isCabinet（联动表 cabinetList ∪ 方块标签 farmersdelight:cabinets：下游的柜子在 JE 里也是
  CabinetBlock）；篮子 Data/Blocks.basketList（JE 的竹篮是这边的 arris:basket）。
基岩版的引擎照推不误，服务端在活塞事件里整个取消（Server/Pistons.py）。
"""
from ..Data.Blocks import basketList
from .CabinetLook import isCabinet
from .CuttingStation import BOARD_BLOCKS
from .GrillBlocks import isGrill
from .PotItem import POT
from .SkilletRules import SKILLET_BLOCK


def unpushable(blockName):
    """活塞推不动、也拉不走这个方块（JE 里它带方块实体）。"""
    return blockName == POT or blockName == SKILLET_BLOCK or isGrill(blockName) or blockName in BOARD_BLOCKS \
        or blockName in basketList or isCabinet(blockName)


def anyUnpushable(blockNames):
    """blockNames（可以是边走边取名字的迭代器）里有没有推不动的：碰到第一个就停，后面的不再取。"""
    for blockName in blockNames:
        if unpushable(blockName):
            return True
    return False
