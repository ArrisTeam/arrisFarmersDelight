# -*- coding: utf-8 -*-
# runner: both
"""炉灶上面那格算不算盖住了烤架（Shared/Rules/StoveCover.py）：FD 的 isStoveTopCovered（AbstractStoveBlock.java:206-211）看上面那格的形状（getShape）
和烤架区 box(3, 0, 3, 13, 1, 13) 有没有交集（对照表 B-024）。基岩版给了选取框（GetBlockClip 的包围盒）就看它；只给名字（前置包的炉灶站点那几处）
就除了空气、液体、光源方块、结构空位都算。站点开不开（GrillStation.opens 的 covered）、站点收不收、经典玩法丢不丢用的是同一个函数。"""
from __future__ import print_function

import fdtest

Cover = fdtest.load("Shared.Rules.StoveCover")
Rules = fdtest.load("Shared.Rules.GrillStation")
Board = fdtest.load("Shared.Rules.BoardSupport")


def testPotsSkilletsBoardsAndEveryOtherBlockCoverTheGrillWhenOnlyTheNameIsKnown():
    for name in ("arris:cooking_pot", "arris:skillet", "arris:cutting_board", "minecraft:stone", "minecraft:oak_slab", "minecraft:carpet",
                 "minecraft:torch", "minecraft:red_flower", "minecraft:snow_layer", "minecraft:trapdoor"):
        assert Cover.covers(name), name


def testAirLiquidsAndUnknownAboveDoNotCover():
    for name in ("minecraft:air", "minecraft:cave_air", "minecraft:water", "minecraft:flowing_water", "minecraft:lava", "minecraft:flowing_lava",
                 "minecraft:light_block", "minecraft:structure_void", "", None):
        assert not Cover.covers(name) and not Cover.covers(name, (0.0, 0.0, 0.0, 1.0, 1.0, 1.0)), name


def testWithTheShapeOnlyWhatReachesTheGrillingAreaCovers():
    """烤架区是那一格最底下 1 像素、中间 10x10（3/16 ~ 13/16）。"""
    covering = {"整格": (0.0, 0.0, 0.0, 1.0, 1.0, 1.0), "下半砖": (0.0, 0.0, 0.0, 1.0, 0.5, 1.0), "地毯": (0.0, 0.0, 0.0, 1.0, 0.0625, 1.0),
                "厨锅": (0.125, 0.0, 0.125, 0.875, 0.625, 0.875), "火把": (0.4, 0.0, 0.4, 0.6, 0.6, 0.6), "一层雪": (0.0, 0.0, 0.0, 1.0, 0.125, 1.0),
                "合着的下半活板门": (0.0, 0.0, 0.0, 1.0, 0.1875, 1.0), "砧板": (0.0625, 0.0, 0.0625, 0.9375, 0.0625, 0.9375)}
    clear = {"上半砖": (0.0, 0.5, 0.0, 1.0, 1.0, 1.0), "合着的上半活板门": (0.0, 0.8125, 0.0, 1.0, 1.0, 1.0),
             "开着的活板门（北边）": (0.0, 0.0, 0.0, 1.0, 1.0, 0.1875), "开着的活板门（南边）": (0.0, 0.0, 0.8125, 1.0, 1.0, 1.0),
             "开着的活板门（西边）": (0.0, 0.0, 0.0, 0.1875, 1.0, 1.0), "门（东边）": (0.8125, 0.0, 0.0, 1.0, 1.0, 1.0),
             "离地 1 像素的东西": (0.0, 0.0625, 0.0, 1.0, 1.0, 1.0), "角上的柱子": (0.0, 0.0, 0.0, 0.1875, 1.0, 0.1875), "没有选取框": Board.EMPTY}
    for label, box in covering.items():
        assert Cover.covers("t:block", box), label
    for label, box in clear.items():
        assert not Cover.covers("t:block", box), label


def testFireCoversByNameWhateverItsSelectionBoxSays():
    """JE 的火（BaseFireBlock.getShape）是贴地 1 像素的一层：碰得到烤架区。基岩版火的选取框没量过，按名字算盖住。"""
    for name in ("minecraft:fire", "minecraft:soul_fire"):
        assert Cover.covers(name, Board.EMPTY) and Cover.covers(name, (0.0, 0.5, 0.0, 1.0, 1.0, 1.0)) and Cover.covers(name), name


def testTheEnginesClipBoxIsTakenRelativeToTheBlockAbove():
    above = (-12, 65, 30)
    box = Board.boxOf({"min": [-12.0, 65.5, 30.0], "max": [-11.0, 66.0, 31.0]}, above)
    assert box == (0.0, 0.5, 0.0, 1.0, 1.0, 1.0) and not Cover.covers("minecraft:stone_slab", box), "上半砖"
    assert Cover.covers("minecraft:stone_slab", Board.boxOf({"min": [-12.0, 65.0, 30.0], "max": [-11.0, 65.5, 31.0]}, above)), "下半砖"


def testACoveredStoveDoesNotOpenTheStationWhateverIsInHand():
    """上面摆着锅（FD 的锅 / 煎锅形状都碰得到烤架区）：烤架是它们的，站点不开，和"盖住了就丢东西"是同一个判断。"""
    assert not Rules.opens(None, "", Cover.covers("arris:cooking_pot")) and not Rules.opens("minecraft:beef", "food", Cover.covers("arris:skillet"))
    assert Rules.opens(None, "", Cover.covers("minecraft:air")) and Rules.opens("minecraft:beef", "food", Cover.covers("minecraft:water"))


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
