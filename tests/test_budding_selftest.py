# -*- coding: utf-8 -*-
# runner: both
"""番茄苗年龄 3 的游戏内自检（Server/Debug/McdkBuddingTest）的期望和方块 JSON、JE 的形状对得上：期望写错了，游戏里报"没过"的是自检自己。"""
from __future__ import print_function

import fakeengine
import fdtest
import test_block_shapes

world = fakeengine.install()
T = fdtest.load("Server.Debug.McdkBuddingTest")
CropGrowth = fdtest.load("Shared.Rules.CropGrowth")


def testTheExpectedBoxesAreWhatTheBlockJsonSaysAndJavasShapes():
    prefix = "arris:budding_tomatoes_stage"
    for case, _dx, name, box in T.CELLS:
        if box is None:
            continue
        assert test_block_shapes.ours(name)[0] == box, (case, name)
        age = CropGrowth.ageRange(prefix, CropGrowth.splitStage(name)[1])[0]
        assert box == (0, 0, 0, 16, (2, 6, 10, 14)[age], 16), (case, age)        # JE BuddingBushBlock.SHAPE_BY_AGE


def testTheBoneMealTargetIsTheAgeThreeBlockAndItsResultsAreTheGroundTomato():
    assert [name for case, _dx, name, _box in T.CELLS if case == "bone"] == [CropGrowth.BUDDING_AGE3]
    assert T.TOMATOES == tuple(CropGrowth.stageName("arris:budding_tomatoes_stage", stage) for stage in range(4, 8))
    assert T.mcdk_test_budding_collect()["error"] == "not started"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
