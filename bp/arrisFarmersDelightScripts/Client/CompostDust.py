# -*- coding: utf-8 -*-
"""CompostDust - 有机肥顶上冒菌丝：客户端动画刻轮到它就在顶上放一颗菌丝粒子（客户端）

JE 的 OrganicCompostBlock.animateTick：每次轮到 1/10 的机会在顶上随机一点放一颗 MYCELIUM。基岩版：有机肥的四个方块 JSON 写了
netease:block_animate_random_tick（trigger_rate 0.1，引擎按这个概率给本端发 BlockAnimateRandomTickEvent，不用服务端参与），
这里收到就在 JE 的位置放一颗 arris:mycelium（概率、位置的出处在 Shared/Rules/CompostDust.py）。
"""
import random

from ..QuModLibs.Client import Listen
from .Engine import compFactory
from ..Shared.Rules.CompostDust import DUST, dustSpot, isCompost


@Listen("BlockAnimateRandomTickEvent")
def OnCompostAnimateTick(args):
    # 这个事件对所有带该组件的自定义方块都来（闪亮沙拉、炉灶、煎锅、别的模组的），只管有机肥
    if not isCompost(args["blockName"]):
        return
    compFactory.CreateParticleSystem(None).Create(DUST, dustSpot(args["blockPos"], random.random(), random.random()))
