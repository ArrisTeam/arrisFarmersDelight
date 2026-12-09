# -*- coding: utf-8 -*-
"""RichSoilStems - 沃土耕地上连着瓜的南瓜茎、西瓜茎：瓜没了变回满龄的茎，脚下没了掉落（服务端）

规则在 Shared/Rules/Stems.py（JE 的 AttachedStemBlock.updateShape）。茎本身在 cropsDict 里，随机刻、骨粉、脚下没了都和别的作物走一处
（Server/CropTicks、BoneMeal、Crops.OnCropNeighborChanged）；种子在 Server/RichSoil.SEEDS。连着瓜的茎不在 cropsDict 里（它不往下长），
方块 JSON 开了 netease:neighborchanged_sendto_script，邻居事件在这里接。
"""
from .EventRegistry import registerHandler
from .FarmWorld import FarmWorld
from ..Shared.Rules import FarmEdits, Stems


@registerHandler("BlockNeighborChangedServerEvent", match=Stems.ATTACHED_BLOCKS)
def OnAttachedStemNeighborChanged(args):
    pos = (args["posX"], args["posY"], args["posZ"])
    neighborPos = (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"])
    world = FarmWorld(args["dimensionId"])
    if neighborPos == FarmEdits.below(pos):
        # BushBlock.updateShape：脚下站不住就带掉落打掉（连着瓜的茎是 PLAINS 类，泥土类、耕地、沃土、沃土耕地都站得住）
        if args["toBlockName"] not in Stems.PLAINS_GROUND:
            world.apply([FarmEdits.destroy(pos)])
        return
    world.apply(Stems.detachedEdits(args["blockName"], pos, neighborPos, args["toBlockName"]))
