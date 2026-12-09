# -*- coding: utf-8 -*-
# runner: both
"""作物阶段表（Shared/Rules/CropGrowth.py）：每一级方块覆盖 JE 的哪几个年龄，与方块定义、cropsDict 对得上。

阶段表原来只有"最大阶段"一列（旧催熟表），现在每族还带 JE 年龄的分段、各次转变的概率和骨粉算法；
旧的 11 族与最大阶段仍然一一对应。
"""
from __future__ import print_function

import io
import json
import os

import fdtest

CropGrowth = fdtest.load("Shared.Rules.CropGrowth")
Farming = fdtest.load("Shared.Data.Farming")

# 旧催熟表（farmCrop.CropAccelerateTheRipening）里的 11 族与最大阶段；番茄苗那一族 2026-12-10 补了 JE 年龄 3 那一级（对照表 A-030），6 → 7
_LEGACY_CHAIN = [
    ("arris:cabbages_stage", 7), ("arris:budding_tomatoes_stage", 7), ("arris:tomatoes_vine_stage", 3),
    ("arris:onions_stage", 3), ("arris:rich_soil_wheat", 7), ("arris:rich_soil_beetroot", 3),
    ("arris:rich_soil_carrots", 3), ("arris:rich_soil_potatoes", 3), ("arris:rice_stage", 3),
    ("arris:rice_upper_crop_stage", 3), ("arris:rich_soil_torchflower", 2),
]


def _blockIdentifiers():
    found = set()
    blocks = os.path.join(fdtest.BP, "netease_blocks")
    for folder, _, files in os.walk(blocks):
        for name in files:
            if name.endswith(".json"):
                with io.open(os.path.join(folder, name), encoding="utf-8") as handle:
                    data = json.load(handle)
                found.add(data["minecraft:block"]["description"]["identifier"])
    return found


def testTableCoversExactlyTheLegacyCropsAndTheStems():
    # 旧催熟表的 11 族，加上后来的沃土耕地上的南瓜茎、西瓜茎（Shared/Rules/Stems）
    stems = [("arris:rich_soil_pumpkin_stem", 7), ("arris:rich_soil_melon_stem", 7)]
    assert sorted(CropGrowth.CROP_MAX_STAGE.items()) == sorted(_LEGACY_CHAIN + stems)
    assert sorted(CropGrowth.FAMILIES) == sorted(prefix for prefix, _ in _LEGACY_CHAIN + stems)


def testSplitStage():
    assert CropGrowth.splitStage("arris:onions_stage2") == ("arris:onions_stage", 2)
    # 番茄苗那一族按名字表（names）：JE 年龄 3 是 arris:budding_tomatoes_age3（第 3 级），stage3..6 是地上那株番茄藤（第 4..7 级）
    assert CropGrowth.splitStage("arris:budding_tomatoes_stage6") == ("arris:budding_tomatoes_stage", 7)
    assert CropGrowth.splitStage("arris:budding_tomatoes_stage3") == ("arris:budding_tomatoes_stage", 4)
    assert CropGrowth.splitStage("arris:budding_tomatoes_age3") == ("arris:budding_tomatoes_stage", 3)
    assert CropGrowth.splitStage("arris:budding_tomatoes_stage2") == ("arris:budding_tomatoes_stage", 2)
    assert CropGrowth.splitStage("arris:budding_tomatoes_stage7") == (None, None)
    assert CropGrowth.splitStage("arris:rich_soil") == (None, None)
    for name in ("arris:organic_compost_stage2", "minecraft:wheat", "arris:cabbages_stagex", "arris:onions_stage4",
                 "arris:cabbages_stage8", "arris:rich_soil_torchflower3", ""):
        assert CropGrowth.splitStage(name) == (None, None), name


def testAgeRangesTileTheJeAgeAxis():
    # 每一级覆盖一段连续的 JE 年龄，所有级拼起来正好是 0..maxAge，没有空洞也不重叠
    for prefix in CropGrowth.FAMILIES:
        covered = []
        for stage in range(CropGrowth.lastStage(prefix) + 1):
            low, high = CropGrowth.ageRange(prefix, stage)
            assert low <= high
            covered.extend(range(low, high + 1))
            for age in range(low, high + 1):
                assert CropGrowth.stageOfAge(prefix, age) == stage, (prefix, stage, age)
        assert covered == list(range(CropGrowth.maxAge(prefix) + 1)), prefix
        assert CropGrowth.stageOfAge(prefix, 99) == CropGrowth.lastStage(prefix)


def testRatesCoverEveryJeTransition():
    for prefix, spec in CropGrowth.FAMILIES.items():
        assert len(spec["rates"]) == CropGrowth.maxAge(prefix), prefix


def testOnionCarrotPotatoAgesFollowJeBlockstate():
    # farmersdelight blockstates/onions.json：age 0,1 → stage0；2,3 → stage1；4,5,6 → stage2；7 → stage3
    for prefix in ("arris:onions_stage", "arris:rich_soil_carrots", "arris:rich_soil_potatoes"):
        assert [CropGrowth.stageOfAge(prefix, age) for age in range(8)] == [0, 0, 1, 1, 2, 2, 2, 3], prefix


def testTomatoAgeAxisJoinsBuddingAndTomatoCrop():
    prefix = "arris:budding_tomatoes_stage"
    # JE 年龄轴：budding 0-3、番茄 0-3 共 8 个，一个年龄一级（JE budding_tomatoes 年龄 0-3 四张模型；2026-12-10 之前年龄 3 并在第 2 级里）
    assert [CropGrowth.stageOfAge(prefix, age) for age in range(8)] == list(range(8))
    assert CropGrowth.ageRange(prefix, 2) == (2, 2) and CropGrowth.ageRange(prefix, 3) == (3, 3)
    assert [CropGrowth.stageName(prefix, stage) for stage in range(8)] == [
        "arris:budding_tomatoes_stage0", "arris:budding_tomatoes_stage1", "arris:budding_tomatoes_stage2", "arris:budding_tomatoes_age3",
        "arris:budding_tomatoes_stage3", "arris:budding_tomatoes_stage4", "arris:budding_tomatoes_stage5", "arris:budding_tomatoes_stage6"]
    spec = CropGrowth.FAMILIES[prefix]
    assert spec["rowStages"] == (0, 1, 2, 3) and spec["climbFrom"] == 4, "同种作物认苗的四级；第 4 级（地上那株 0 龄）起爬绳"


def testOldSavesKeepTheirBuddingStages():
    # 旧存档里的方块名不变、各自还是原来那个 JE 年龄起：stage2 = 苗年龄 2（原来是 2-3），stage3..6 = 番茄 0-3
    prefix = "arris:budding_tomatoes_stage"
    for name, age in (("arris:budding_tomatoes_stage2", 2), ("arris:budding_tomatoes_stage3", 4), ("arris:budding_tomatoes_stage6", 7)):
        assert CropGrowth.ageRange(prefix, CropGrowth.splitStage(name)[1])[0] == age, name


def testEveryStageHasABlockAndIsInCropsDict():
    identifiers = _blockIdentifiers()
    for prefix in CropGrowth.FAMILIES:
        for stage in range(CropGrowth.lastStage(prefix) + 1):
            name = CropGrowth.stageName(prefix, stage)
            assert name in identifiers, name
            assert name in Farming.cropsDict, name       # 随机刻生长走的是 cropsDict 登记的方块
        if "names" not in CropGrowth.FAMILIES[prefix]:
            assert CropGrowth.stageName(prefix, CropGrowth.lastStage(prefix) + 1) not in identifiers, prefix
        else:
            assert len(CropGrowth.FAMILIES[prefix]["names"]) == CropGrowth.lastStage(prefix) + 1, prefix


def testIsFamilyBlock():
    assert CropGrowth.isFamilyBlock("arris:cabbages_stage3", "arris:cabbages_stage")
    assert not CropGrowth.isFamilyBlock("arris:onions_stage3", "arris:cabbages_stage")
    assert CropGrowth.isFamilyBlock("arris:budding_tomatoes_stage1", "arris:budding_tomatoes_stage", (0, 1, 2, 3))
    assert CropGrowth.isFamilyBlock("arris:budding_tomatoes_age3", "arris:budding_tomatoes_stage", (0, 1, 2, 3))
    assert not CropGrowth.isFamilyBlock("arris:budding_tomatoes_stage3", "arris:budding_tomatoes_stage", (0, 1, 2, 3))
    assert not CropGrowth.isFamilyBlock("arris:budding_tomatoes_stage4", "arris:budding_tomatoes_stage", (0, 1, 2, 3))
    assert not CropGrowth.isFamilyBlock("minecraft:air", "arris:cabbages_stage")


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
