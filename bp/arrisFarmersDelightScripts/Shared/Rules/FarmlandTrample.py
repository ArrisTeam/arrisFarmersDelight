# -*- coding: utf-8 -*-
"""FarmlandTrample - 原版耕地退成泥土时，是生物踩坏的还是自然干掉的（双端，纯规则）

FarmBlockToDirtBlockServerEvent 的 setBlockType 是官方枚举 SetBlockType：MAN_MADE 0（人为）、NATURE 1（自然）、API 2。
2026-12-09 实机（3.10.0.467018）：玩家摔在耕地上踩坏是 0；生物（猪）摔下来踩坏是 1，和自然干掉同一个数。生物踩的靠两条分开：
1. 耕地原来的湿度（上面的作物收到的邻居事件里的 fromBlockAuxValue，耕地的 aux 就是 moisturized_amount）：原版没水时随机刻里湿度减 1、
   到 0 之后才退成泥土，所以不是 0 的一定不是干掉的（实机：湿耕地被踩时是 7 / 6，自然干掉的 200 个邻居事件全是 0）。
2. 事件那一刻耕地上面那一格里的生物：踩的那只刚落地，脚在耕地顶面（实机 y + 0.938）、竖直速度（GetMotion 的第二项）正好是 0.0；
   一直站在耕地上的生物脚也在顶面，竖直速度是 -0.078（实机样本都是这个数）。
"""

MAN_MADE, NATURE = 0, 1
FARMLAND_TOP = 15.0 / 16        # 耕地顶面比它那一格的底高 15/16（实机踩的猪、站着的猪脚都在 y + 0.938，贴着放的在 0.94）
FOOT_SLACK = 0.01               # 脚离顶面这么近算"在耕地上"
LANDED_SPEED = 0.0              # 刚落地那一刻的竖直速度（实机正好 0.0；站着的 -0.078）


def mayHaveDriedOut(moistureBefore):
    """耕地退成泥土之前的湿度（邻居事件的 fromBlockAuxValue）：只有 0 才可能是自然干掉的，别的一定是踩坏的。"""
    return moistureBefore == 0


def justLanded(footAbove, verticalSpeed):
    """这个生物是不是刚落到这一格耕地上。footAbove：脚的高度减耕地那一格的 y；verticalSpeed：GetMotion 的竖直分量。"""
    return abs(footAbove - FARMLAND_TOP) <= FOOT_SLACK and verticalSpeed == LANDED_SPEED


def keepsFarmland(setBlockType, creatures):
    """FarmBlockToDirtBlockServerEvent 来了：要不要把耕地放回去、作物留着（自然干掉）。creatures：事件那一刻上面那一格里的生物
    [(footAbove, verticalSpeed)]（不算玩家：玩家踩的事件是 0）。1 而且没有刚落地的生物才放回；0（玩家踩的）、2（接口）和别的值都不放回。"""
    return setBlockType == NATURE and not any(justLanded(foot, speed) for foot, speed in creatures)
