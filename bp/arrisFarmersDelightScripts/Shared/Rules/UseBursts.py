# -*- coding: utf-8 -*-
"""UseBursts - 物品用出去时冒的一小撮粒子放在哪（双端，纯规则）

服务端算好每一颗的位置广播出去（Server/Helpers/Fx.ToAllPlayerBurst），客户端在每一处放一颗（Client/UseBursts.py）。随机数由调用方给
（random 模块或 random.Random），测试里换成定的。
- 喂狗粮 / 马饲料成功（JE DogFoodItem / HorseFeedItem 的 EntityInteract 事件，java:68-73 / 72）：5 颗 FD 的星星（ModParticleTypes.STAR），
  每颗在 (getRandomX(1.0), getRandomY() + 0.5, getRandomZ(1.0))：getRandomX 是 x + 碰撞箱宽 × (2 × 随机 − 1)（整个宽，不是半宽），
  getRandomY 是脚下往上 碰撞箱高 × 随机；StarParticle.Factory 再往上 0.3。给的高斯初速在 StarParticle 里乘了 0.01，比每刻 0.1 的上升小得多，不计。
  粒子自己（往上 0.1 格每刻、每刻乘 0.86、活 16 刻、半边长 0.15 ~ 0.3）在 rp/particles/arris_star.json。
"""
STAR = "arris:star"
STAR_COUNT = 5
STAR_LIFT = 0.5               # getRandomY() + 0.5
STAR_FACTORY_LIFT = 0.3       # StarParticle.Factory：new StarParticle(level, x, y + 0.3D, z)

PARTICLES = frozenset([STAR])


def starPositions(footPos, width, height, rand):
    """喂食成功的 5 颗星星：footPos 是生物的脚下（实体位置），width / height 是碰撞箱的宽高。"""
    x, y, z = footPos
    return [(x + width * (2 * rand.random() - 1), y + height * rand.random() + STAR_LIFT + STAR_FACTORY_LIFT, z + width * (2 * rand.random() - 1))
            for _ in range(STAR_COUNT)]

