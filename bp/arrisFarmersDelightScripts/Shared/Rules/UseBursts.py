# -*- coding: utf-8 -*-
"""UseBursts - 物品用出去时冒的一小撮粒子放在哪（双端，纯规则）

服务端算好每一颗的位置广播出去（Server/Helpers/Fx.ToAllPlayerBurst），客户端在每一处放一颗（Client/UseBursts.py）。随机数由调用方给
（random 模块或 random.Random），测试里换成定的。
- 喂狗粮 / 马饲料成功（JE DogFoodItem / HorseFeedItem 的 EntityInteract 事件，java:68-73 / 72）：5 颗 FD 的星星（ModParticleTypes.STAR），
  每颗在 (getRandomX(1.0), getRandomY() + 0.5, getRandomZ(1.0))：getRandomX 是 x + 碰撞箱宽 × (2 × 随机 − 1)（整个宽，不是半宽），
  getRandomY 是脚下往上 碰撞箱高 × 随机；StarParticle.Factory 再往上 0.3。给的高斯初速在 StarParticle 里乘了 0.01，比每刻 0.1 的上升小得多，不计。
  粒子自己（往上 0.1 格每刻、每刻乘 0.86、活 16 刻、半边长 0.15 ~ 0.3）在 rp/particles/arris_star.json。
- 原版堆肥桶收了一件（JE ComposterBlock.handleFill，levelEvent 1500）：10 颗原版的堆肥粒子（ParticleTypes.COMPOSTER），x、z 从方块边往里 0.13125、
  宽 0.7375，y 从堆肥面往上 1/32 到方块顶；堆肥面是这一层的形状（SHAPES[层数]：里面从 max(2, 1 + 2 × 层数) / 16 挖空）在方块中间的高度，
  客户端收到时读的是收完以后的层数。粒子自己在 rp/particles/arris_composter_fill.json。
"""
STAR = "arris:star"
STAR_COUNT = 5
STAR_LIFT = 0.5               # getRandomY() + 0.5
STAR_FACTORY_LIFT = 0.3       # StarParticle.Factory：new StarParticle(level, x, y + 0.3D, z)

COMPOSTER = "arris:composter_fill"
COMPOSTER_COUNT = 10
COMPOSTER_INSET = 0.13125     # (double) 0.13125F
COMPOSTER_SPAN = 0.7375       # (double) 0.7375F
ABOVE_SURFACE = 1 / 32.0      # 0.03125D

PARTICLES = frozenset([STAR, COMPOSTER])


def starPositions(footPos, width, height, rand):
    """喂食成功的 5 颗星星：footPos 是生物的脚下（实体位置），width / height 是碰撞箱的宽高。"""
    x, y, z = footPos
    return [(x + width * (2 * rand.random() - 1), y + height * rand.random() + STAR_LIFT + STAR_FACTORY_LIFT, z + width * (2 * rand.random() - 1))
            for _ in range(STAR_COUNT)]


def compostSurface(level):
    """堆肥桶这一层的堆肥面离方块底多高（JE ComposterBlock.SHAPES[层数] 在方块中间的上表面；8 层和 7 层一样）。"""
    return max(2, 1 + 2 * min(level, 7)) / 16.0


def composterPositions(blockPos, level, rand):
    """堆肥桶收了一件的 10 颗堆肥粒子：blockPos 是堆肥桶这一格，level 是收完以后的层数。"""
    x, y, z = blockPos
    low = compostSurface(level) + ABOVE_SURFACE
    return [(x + COMPOSTER_INSET + COMPOSTER_SPAN * rand.random(), y + low + rand.random() * (1.0 - low), z + COMPOSTER_INSET + COMPOSTER_SPAN * rand.random())
            for _ in range(COMPOSTER_COUNT)]
