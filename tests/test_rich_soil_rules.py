# -*- coding: utf-8 -*-
# runner: both
"""沃土 / 沃土耕地的纯规则（Shared/Rules/RichSoilRules）：上面压了东西的沃土耕地变回沃土、下面的洞穴藤蔓结果。接线在 test_rich_soil_glue 里。"""
from __future__ import print_function

import fdtest

Rules = fdtest.load("Shared.Rules.RichSoilRules")
Tags = fdtest.load("Shared.Data.Tags")

FULL = (0.0, 0.0, 0.0, 1.0, 1.0, 1.0)


def testASolidBlockAboveTurnsRichFarmlandBack():
    # JE FarmBlock.canSurvive：上面 isSolid() 就活不住（RichSoilFarmlandBlock.tick → turnToRichSoil）。
    # isSolid（BlockStateBase.calculateSolid，没有 forceSolid 的）：碰撞盒的包围盒三边平均 ≥ 0.7291666…，或者高 ≥ 1
    assert Rules.covers("minecraft:stone", FULL)
    assert Rules.covers("minecraft:stone_slab", (0.0, 0.0, 0.0, 1.0, 0.5, 1.0))          # 平均 0.833
    assert Rules.covers("minecraft:chest", (0.025, 0.0, 0.025, 0.975, 0.95, 0.975))
    assert Rules.covers("minecraft:oak_fence", (0.375, 0.0, 0.375, 0.625, 1.5, 0.625))  # 高 1.5
    assert not Rules.covers("minecraft:white_carpet", (0.0, 0.0, 0.0, 1.0, 0.0625, 1.0))  # 平均 0.6875
    assert not Rules.covers("minecraft:torch", ())                                       # 没有碰撞盒
    assert not Rules.covers("minecraft:air", ())
    assert not Rules.covers("arris:cabbages_stage0", ())
    assert not Rules.covers("minecraft:stone", None)                                     # 没读到：不动


def testFenceGatesMovingPistonsAndStemFruitsDoNotCount():
    # FarmBlock.canSurvive 放过栅栏门（FenceGateBlock，农夫乐事的绳栅栏门也是）、移动中的活塞；RichSoilFarmlandBlock 再放过南瓜、西瓜（StemGrownBlock）
    for name in ("minecraft:fence_gate", "minecraft:spruce_fence_gate", "minecraft:crimson_fence_gate", "arris:rope_fence_gate",
                 "arris:rope_fence_gate_open", "minecraft:moving_block", "minecraft:pumpkin", "minecraft:melon_block"):
        assert not Rules.covers(name, FULL), name
    assert Rules.covers("minecraft:carved_pumpkin", FULL)                                # 雕过的南瓜不是 StemGrownBlock
    assert Rules.covers("minecraft:lit_pumpkin", FULL)


def testJavasForcedSolidityWins():
    # forceSolidOn 的（派、盛宴、蛋糕、灯笼、告示牌……）照碰撞盒不实心也算压住；forceSolidOff 的（梯子、雪层、末地烛……）怎样都不算
    for name in Tags.BLOCK_TAGS[Tags.PIES] + Tags.BLOCK_TAGS[Tags.FEASTS]:
        assert Rules.covers(name, (0.125, 0.0, 0.125, 0.875, 0.25, 0.875)), name
    for name in ("minecraft:lantern", "minecraft:standing_sign", "minecraft:oak_hanging_sign", "minecraft:web", "minecraft:candle_cake",
                 "minecraft:red_candle_cake", "minecraft:bamboo", "minecraft:pointed_dripstone"):
        assert Rules.covers(name, ()), name
    for name in ("minecraft:snow_layer", "minecraft:ladder", "minecraft:end_rod", "minecraft:big_dripleaf"):
        assert not Rules.covers(name, FULL), name


def testCaveVinesBelowGetBerries():
    # JE CaveVines.performBonemeal：没结果的结上果（isValidBonemealTarget = !BERRIES）。基岩版 CaveVinesBlock::onFertilized：
    # 下面一格还是洞穴藤蔓（三种之一）的换成结了果的"身"，不然是结了果的"头"；growing_plant_age 带过去（调用方抄）
    body, head = "minecraft:cave_vines_body_with_berries", "minecraft:cave_vines_head_with_berries"
    assert Rules.berriedVine("minecraft:cave_vines", "minecraft:air") == head
    assert Rules.berriedVine("minecraft:cave_vines", "minecraft:stone") == head
    for below in ("minecraft:cave_vines", body, head):
        assert Rules.berriedVine("minecraft:cave_vines", below) == body, below
    assert Rules.berriedVine(body, "minecraft:air") is None and Rules.berriedVine(head, "minecraft:air") is None    # 已经结了果
    assert Rules.berriedVine("minecraft:weeping_vines", "minecraft:air") is None


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
