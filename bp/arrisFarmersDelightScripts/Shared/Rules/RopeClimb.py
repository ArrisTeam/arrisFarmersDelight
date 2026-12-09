# -*- coding: utf-8 -*-
"""RopeClimb - 玩家在绳子（和绳上的番茄藤）里这一刻该有的速度，照 JE 的可攀爬方块（双端，纯规则）

JE（原版 1.20.1 LivingEntity.handleRelativeFrictionAndCalculateMovement / handleOnClimbable，LivingEntity.java:2251-2293；
农夫乐事的绳子和绳上的番茄在 #minecraft:climbable 里）每刻：
- 移动之前：水平速度夹在 ±0.15，竖直速度不低于 -0.15（往下滑的上限）；玩家潜行（isSuppressingSlidingDownLadder）时竖直速度是负的就改成 0：停住；
- 移动之后：按着跳（或者水平方向撞了墙）时竖直速度设成 0.2，再照常减重力 0.08、乘 0.98，所以下一刻实际往上走 (0.2 - 0.08) × 0.98 = 0.1176 格
  （每秒 2.35 格）；往下滑每刻 0.15 格（每秒 3 格）；摔落距离清零。
基岩版的玩家脚本只能整个换掉速度（SetPlayerMotion），换的是下一刻要走的那一步：按着跳就给 CLIMB_STEP，别的给夹过的速度。
"撞了墙往上爬"服务端不知道，没做；只管玩家（别的生物不爬）。
"""
HORIZONTAL_LIMIT = 0.15      # 水平速度夹在 ±0.15
FALL_LIMIT = 0.15            # 往下滑最快每刻 0.15 格
CLIMB_SET = 0.2              # 按着跳时竖直速度设成 0.2（移动之后、减重力之前）
GRAVITY = 0.08               # 原版每刻的重力
VERTICAL_DRAG = 0.98         # 原版每刻竖直速度的衰减
CLIMB_STEP = (CLIMB_SET - GRAVITY) * VERTICAL_DRAG      # 按着跳时下一刻实际往上走多少：0.1176 格
SAME = 1e-4                  # 速度差这么点以内不重设（每刻都发一遍会和客户端的移动打架）


def _clamp(value, low, high):
    return max(low, min(high, value))


def climbMotion(motion, jumping, sneaking):
    """玩家在绳子里、速度是 motion (x, y, z)：下一刻该走的那一步。jumping 按着跳，sneaking 潜行。"""
    x, y, z = motion
    x = _clamp(x, -HORIZONTAL_LIMIT, HORIZONTAL_LIMIT)
    z = _clamp(z, -HORIZONTAL_LIMIT, HORIZONTAL_LIMIT)
    if jumping:
        y = CLIMB_STEP
    else:
        y = max(y, -FALL_LIMIT)
        if y < 0 and sneaking:
            y = 0.0
    return (x, y, z)


def differs(before, after):
    """要不要重设：三个分量里有一个差得超过 SAME。"""
    return any(abs(a - b) > SAME for a, b in zip(before, after))


def expectedSpeed(mode):
    """自检用：JE 里玩家在一整根绳子里的竖直速度（格 / 秒，每秒 20 刻）。jump 按着跳往上，fall 什么都不按往下滑，sneak 潜行停住。"""
    return {"jump": CLIMB_STEP * 20, "fall": -FALL_LIMIT * 20, "sneak": 0.0}[mode]
