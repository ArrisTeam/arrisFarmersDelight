# -*- coding: utf-8 -*-
"""CompostDust - 有机肥顶上冒的菌丝粒子：多大的机会、冒在哪（双端，纯规则）

JE 的 OrganicCompostBlock.animateTick（java:86-92）：客户端的动画刻（ClientLevel.animateTick 每刻在玩家周围随机抽位置，抽中哪一格就调那一格的
animateTick）轮到这一格时，random.nextInt(10) == 0 才在顶上 (x + nextFloat, y + 1.1, z + nextFloat) 放一颗 ParticleTypes.MYCELIUM，速度 0。
基岩版：四个有机肥方块的 JSON 写 netease:block_animate_random_tick（官方文档：和原版樱花树叶 / 末地烛同一套逻辑，客户端动画刻轮到这一格时按 trigger_rate
的概率发 BlockAnimateRandomTickEvent，不用服务端参与），trigger_rate 就是 JE 的 1/10（TRIGGER_RATE，tests/test_compost_dust.py 守着它和 JSON 一样）；
客户端 Client/CompostDust.py 收到就在 dustSpot 放一颗 DUST（rp/particles/arris_mycelium.json：原版菌丝粒子 minecraft:mycelium_dust_particle 的样子，
原版的是手动发射的，Create 出来一颗也不发，改成放一次出一颗）。
"""
from .CompostRules import COMPOST_STAGES

DUST = "arris:mycelium"
TRIGGER_RATE = 0.1               # JE：random.nextInt(10) == 0
HEIGHT = 1.1                     # JE：pos.getY() + 1.1D


def isCompost(blockName):
    return blockName in COMPOST_STAGES


def dustSpot(blockPos, randomX, randomZ):
    """菌丝粒子的位置：randomX / randomZ 是 [0, 1) 的随机数（JE 的 random.nextFloat()）。"""
    return (blockPos[0] + randomX, blockPos[1] + HEIGHT, blockPos[2] + randomZ)
