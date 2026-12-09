# -*- coding: utf-8 -*-
# runner: both
"""原版耕地退成泥土时是生物踩坏的还是自然干掉的（Shared/Rules/FarmlandTrample.py），对着 2026-12-09 实机量到的数（3.10.0.467018）：

- FarmBlockToDirtBlockServerEvent 的 setBlockType 是官方枚举 SetBlockType（MAN_MADE 0、NATURE 1、API 2）：
  玩家摔在耕地上踩坏是 0；猪摔下来踩坏是 1，和自然干掉同一个数；
- 作物收到的邻居事件里耕地原来的 aux（fromBlockAuxValue）：湿耕地被踩是 7 / 6，干耕地是 0；自然干掉的 200 个全是 0；
- 事件那一刻耕地上面那一格里的猪：踩的那只脚在 y + 0.938、竖直速度正好 0.0；一直站着的脚在 0.938 / 0.94、竖直速度 -0.078。
"""
from __future__ import print_function

import fdtest

Trample = fdtest.load("Shared.Rules.FarmlandTrample")

LANDED = (0.9375, 0.0)          # 踩的那只：刚落地
STANDING = (0.9375, -0.078)     # 一直站着的
SPAWNED_STANDING = (0.94, -0.078)


def testTheReasonsAreTheOfficialSetBlockTypeEnum():
    assert (Trample.MAN_MADE, Trample.NATURE) == (0, 1)


def testOnlyFarmlandThatWasAlreadyDryCanHaveDriedOut():
    assert Trample.mayHaveDriedOut(0) is True
    for moisture in (1, 6, 7):
        assert Trample.mayHaveDriedOut(moisture) is False, moisture


def testACreatureThatJustLandedOnTheFarmlandTopTramples():
    assert Trample.justLanded(*LANDED) is True
    assert Trample.justLanded(0.938, 0.0) is True, "实机读数（取三位）"


def testAStandingCreatureDoesNotTrample():
    assert Trample.justLanded(*STANDING) is False
    assert Trample.justLanded(*SPAWNED_STANDING) is False


def testASpeedOfZeroAwayFromTheFarmlandTopIsNotALanding():
    for foot in (0.0, 0.5, 1.0, 1.5, 2.9):
        assert Trample.justLanded(foot, 0.0) is False, foot


def testTheFarmlandIsKeptOnlyWhenNatureDidItWithoutALanding():
    assert Trample.keepsFarmland(Trample.NATURE, []) is True, "自然干掉，上面没有生物"
    assert Trample.keepsFarmland(Trample.NATURE, [STANDING, SPAWNED_STANDING]) is True, "上面站着生物，自然干掉"
    assert Trample.keepsFarmland(Trample.NATURE, [STANDING, LANDED]) is False, "有一只刚落地：踩的"
    assert Trample.keepsFarmland(Trample.MAN_MADE, []) is False, "玩家踩的"
    assert Trample.keepsFarmland(2, []) is False, "API 和别的值：照旧拆"
    assert Trample.keepsFarmland(None, []) is False


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
