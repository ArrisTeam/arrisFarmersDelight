# -*- coding: utf-8 -*-
"""Pistons - 活塞推不动、粘性活塞拉不走厨锅、煎锅、炉灶、砧板、橱柜、篮子（服务端）

JE 里带方块实体的方块活塞推不动（名单和出处在 Shared/Rules/PistonPush.py）。基岩版的引擎照推不误：netease:block_entity 的 movable: false
只管得住拉、管不住推，被推走的厨锅、煎锅原地还掉出一口锅 / 一把煎锅（推一次多一个）。
PistonActionServerEvent 在方块挪动之前来，这时 blockList 那几格上还是原来的方块：有一个推不动的就把 cancel 置真（2026-12-07 实机）——
伸出时活塞不伸、方块原地不动、什么都不掉；缩回时（粘性活塞）活塞自己缩回去、方块留在原地。
被取消的活塞只要还通着电就一直重试（每个每秒约 10 次），所以这里只读 blockList 上那几格的名字，碰到第一个推不动的就停。
"""
from .EventRegistry import registerHandler
from .Helpers.Engine import GetBlockName
from ..Shared.Rules import PistonPush


@registerHandler("PistonActionServerEvent")
def OnPistonAction(args):
    dimensionId = args["dimensionId"]
    if PistonPush.anyUnpushable(GetBlockName(tuple(pos), dimensionId) for pos in args["blockList"]):
        args["cancel"] = True
