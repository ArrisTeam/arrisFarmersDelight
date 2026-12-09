# -*- coding: utf-8 -*-
# runner: both
"""沃土耕地上的南瓜茎、西瓜茎（JE StemBlock / AttachedStemBlock）的纯规则：生长、结瓜、骨粉、连着瓜的茎变回去（Shared/Rules/Stems、CropGrowth、CropTick、
BoneMealRules）。方块、模型、贴图、战利品表在 test_stems_files 里，服务端接线在 test_stems_glue 里。"""
from __future__ import print_function

import fdtest
from farmkit import FakeWorld, ScriptRng, plot

CropGrowth = fdtest.load("Shared.Rules.CropGrowth")
CropTick = fdtest.load("Shared.Rules.CropTick")
BoneMealRules = fdtest.load("Shared.Rules.BoneMealRules")
Rates = fdtest.load("Shared.Rules.GrowthRates")
Stems = fdtest.load("Shared.Rules.Stems")
FarmEdits = fdtest.load("Shared.Rules.FarmEdits")

PUMPKIN, MELON = "arris:rich_soil_pumpkin_stem", "arris:rich_soil_melon_stem"
MOIST = "arris:rich_soil_farmland_moist"
POS = (0, 1, 0)
NORTH = (0, 1, -1)


def _field(prefix=PUMPKIN, stage=7):
    """湿的沃土耕地 3×3（公式 f = 1 + 3 + 8 × 3 / 4 = 10，JE 每次随机刻 1 / (25 / 10 + 1) = 1/3），正中种一株。"""
    return plot(FakeWorld(), POS, MOIST).put(POS, prefix + str(stage))


def testTwoStemFamiliesLikeJavasStemBlock():
    for prefix, kin in ((PUMPKIN, "minecraft:pumpkin_stem"), (MELON, "minecraft:melon_stem")):
        spec = CropGrowth.FAMILIES[prefix]
        assert spec["starts"] == tuple(range(8)) and spec["kind"] == "stem" and spec["bone"] == "stem", prefix
        assert spec["rates"] == ("soil",) * 7 and spec["light"] == 9 and spec["kin"] == (kin,)
        assert "survive" not in spec, "StemBlock 是 BushBlock：种下、活着都不看光"
        for stage in range(8):
            assert not CropTick.tooDark(prefix, stage, 0)


def testYoungStemsGrowWithTheWheatFormula():
    world = _field(stage=3)
    assert abs(CropTick.growChance(world, PUMPKIN, 3, POS) - Rates.bedrockChance(1.0 / 3)) < 1e-9
    edits = CropTick.randomTick(world, PUMPKIN + "3", POS, 15, ScriptRng(randoms=[0.0]))
    assert edits == [FarmEdits.block(POS, PUMPKIN + "4")]
    assert CropTick.randomTick(world, PUMPKIN + "3", POS, 8, ScriptRng(randoms=[0.0])) == [], "原始亮度 < 9 不长"
    assert CropTick.randomTick(world, PUMPKIN + "3", POS, 15, ScriptRng(randoms=[0.43])) == []


def testAFullGrownStemBearsAFruitOnTheChosenSide():
    # StemBlock.randomTick：同一个公式掷成了，四个方向里挑一个（北 东 南 西），那一格空气、下面是泥土类 / 耕地 / 沃土 / 沃土耕地就结瓜
    chance = Rates.bedrockChance(1.0 / 3)
    for index, facing in enumerate(Stems.HORIZONTAL):
        world = _field()
        target = Stems.offset(POS, facing)
        world.put(FarmEdits.below(target), "minecraft:dirt")
        edits = CropTick.randomTick(world, PUMPKIN + "7", POS, 15, ScriptRng(randoms=[chance - 1e-6], ints=[index]))
        assert edits == [FarmEdits.block(target, "minecraft:pumpkin"), FarmEdits.block(POS, "arris:rich_soil_attached_pumpkin_stem_" + facing)]
    world = _field(MELON)
    edits = CropTick.randomTick(world, MELON + "7", POS, 15, ScriptRng(randoms=[0.0], ints=[0]))
    assert edits == [FarmEdits.block(NORTH, "minecraft:melon_block"), FarmEdits.block(POS, "arris:rich_soil_attached_melon_stem_north")]
    assert CropTick.randomTick(_field(), PUMPKIN + "7", POS, 15, ScriptRng(randoms=[chance + 1e-6], ints=[0])) == []
    assert CropTick.randomTick(_field(), PUMPKIN + "7", POS, 8, ScriptRng(randoms=[0.0], ints=[0])) == []


def testTheChosenSideMustBeAirOverGroundThatHoldsAFruit():
    blocked = _field().put(NORTH, "minecraft:stone")
    assert CropTick.randomTick(blocked, PUMPKIN + "7", POS, 15, ScriptRng(randoms=[0.0], ints=[0])) == [], "挑中的放不下：这一刻什么都不做"
    for ground in ("minecraft:stone", "minecraft:sand", "minecraft:air"):
        world = _field().put(FarmEdits.below(NORTH), ground)
        assert CropTick.randomTick(world, PUMPKIN + "7", POS, 15, ScriptRng(randoms=[0.0], ints=[0])) == [], ground
    for ground in sorted(Stems.PLAINS_GROUND):
        world = _field().put(FarmEdits.below(NORTH), ground)
        assert CropTick.randomTick(world, PUMPKIN + "7", POS, 15, ScriptRng(randoms=[0.0], ints=[0])), ground


def testThePlainsGroundIsJavasDirtTagPlusFarmlands():
    # 原版 1.20.1 data/minecraft/tags/blocks/dirt.json（基岩版的名字：rooted_dirt 是 dirt_with_roots）+ FD 往里加的沃土 + 耕地 + 沃土耕地
    dirt = ("minecraft:dirt", "minecraft:grass_block", "minecraft:podzol", "minecraft:coarse_dirt", "minecraft:mycelium",
            "minecraft:dirt_with_roots", "minecraft:moss_block", "minecraft:mud", "minecraft:muddy_mangrove_roots")
    assert Stems.PLAINS_GROUND == frozenset(dirt + ("arris:rich_soil", "minecraft:farmland", "arris:rich_soil_farmland", MOIST))


def testBoneMealLikeStemBlock():
    # 没满龄才合法；年龄 + nextInt(2, 5) 封顶 7；长到 7 当场再跑一次随机刻（JE 的概率，不换算）
    assert BoneMealRules.boneMeal(_field(), PUMPKIN + "7", POS, ScriptRng()) == (False, [])
    assert BoneMealRules.boneMeal(_field(stage=1), PUMPKIN + "1", POS, ScriptRng(ints=[3])) == (True, [FarmEdits.block(POS, PUMPKIN + "4")])
    valid, edits = BoneMealRules.boneMeal(_field(stage=5), PUMPKIN + "5", POS, ScriptRng(randoms=[0.3333], ints=[4, 0]))
    assert valid and edits == [FarmEdits.block(NORTH, "minecraft:pumpkin"), FarmEdits.block(POS, "arris:rich_soil_attached_pumpkin_stem_north")]
    valid, edits = BoneMealRules.boneMeal(_field(stage=5), PUMPKIN + "5", POS, ScriptRng(randoms=[0.3334], ints=[4, 0]))
    assert valid and edits == [FarmEdits.block(POS, PUMPKIN + "7")], "1/3 没掷中：只长到 7"
    dark = _field(stage=5)
    dark.light[POS] = 8
    valid, edits = BoneMealRules.boneMeal(dark, PUMPKIN + "5", POS, ScriptRng(randoms=[0.0], ints=[4, 0]))
    assert valid and edits == [FarmEdits.block(POS, PUMPKIN + "7")], "原始亮度 < 9：那次随机刻不长"


def testAnAttachedStemFallsBackWhenTheFruitIsGone():
    attached = "arris:rich_soil_attached_pumpkin_stem_east"
    east = (1, 1, 0)
    assert Stems.detachedEdits(attached, POS, east, "minecraft:air") == [FarmEdits.block(POS, PUMPKIN + "7")]
    assert Stems.detachedEdits(attached, POS, east, "minecraft:carved_pumpkin") == [FarmEdits.block(POS, PUMPKIN + "7")]
    assert Stems.detachedEdits(attached, POS, east, "minecraft:pumpkin") == []
    assert Stems.detachedEdits(attached, POS, NORTH, "minecraft:air") == [], "别的方向的邻居不管"
    assert Stems.detachedEdits("arris:rich_soil_attached_melon_stem_north", POS, NORTH, "minecraft:air") == [FarmEdits.block(POS, MELON + "7")]
    assert len(Stems.ATTACHED_BLOCKS) == 8


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
