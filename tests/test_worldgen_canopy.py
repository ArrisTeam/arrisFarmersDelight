# -*- coding: utf-8 -*-
# runner: both
"""树冠下不起丛（对照表 W-022）：野生作物、菌落的每一丛先探原点头顶那一列，有东西就整丛不放。

JE（FD 1.3.4）一丛的原点取 MOTION_BLOCKING 高度图（树叶、原木都算，放地物时跟着已经放下的树更新），再在原点上下 3 格里撒：
头顶最高的挡移动方块在地面上一格（基岩的原点 o）往上 3 格或更高时，JE 的原点在它上面一格，撒的范围够不着地面，整丛落空。
基岩的 query.heightmap 放地物时不含本区块刚放下的树（2026-12-07 实机：黑森林里树冠下照样满额起丛），原点总在地面上一格，
所以每一丛前面加一道探测：从原点往上第 3 格到第 32 格都得是空气（search_feature 逐格试放"空气换空气"，在事务里试、全成了才提交，
写回去的还是空气），不是就整丛不放（aggregate_feature 的 early_out first_failure：第一项失败就停）。野生稻照 JE 取水底的高度（W-023），不加。
Strata 离线（同一个种子、规则临时改成每个区块都试，18 个落点各 9×9 个区块）：探测通过的丛占试的比例黑森林 15%、桦木林 54%、针叶林 58%、
繁花森林 67%、沼泽 69%，平原、草甸、沙漠、蘑菇岛 100%，和 2026-12-07 实机抽样数的"头顶有 3 格以上挡移动方块的陆地列"占比
（黑森林 83%、桦木林 51%、针叶林 49%、繁花森林 34%、沼泽 29%、平原 1%）对得上；长出来的株数黑森林 741 → 188、针叶林的马铃薯 799 → 485，平原不变。
"""
from __future__ import print_function

import io
import json
import os

import fdtest

FEATURES = os.path.join(fdtest.BP, "netease_features")
PROBE = "arris:clear_above_feature"
CELL = "arris:clear_above_cell_feature"
LOWEST, HIGHEST = 3, 32           # 原点往上第几格到第几格要是空气
PATCHES = ("wild_cabbages", "wild_beetroots", "wild_carrots", "wild_onions", "wild_potatoes", "wild_tomatoes",
           "brown_mushroom_colony", "red_mushroom_colony")


def _load(name):
    with io.open(os.path.join(FEATURES, name + ".json"), encoding="utf-8") as handle:
        return json.load(handle)


def testEveryPatchProbesTheColumnFirstAndStopsWhenItFails():
    for crop in PATCHES:
        patch = _load("patch_%s_feature" % crop)["minecraft:aggregate_feature"]
        assert patch["early_out"] == "first_failure", crop
        assert patch["features"][0] == PROBE and PROBE not in patch["features"][1:], crop


def testWildRiceIsNotProbed():
    # JE 的野生稻换成 OCEAN_FLOOR_WG（没算树的水底），不看树冠；这边规则直接放 scatter_wild_rice_feature
    rules = os.path.join(fdtest.BP, "netease_feature_rules", "wet_after_surface_wild_rice_feature_rules.json")
    with io.open(rules, encoding="utf-8") as handle:
        assert json.load(handle)["minecraft:feature_rules"]["description"]["places_feature"] == "arris:scatter_wild_rice_feature"


def testTheProbeNeedsEveryCellFromThreeToThirtyTwoAboveTheOriginToBeAir():
    search = _load("clear_above_feature")["minecraft:search_feature"]
    assert search["description"]["identifier"] == PROBE and search["places_feature"] == CELL
    assert search["search_volume"] == {"min": [0, LOWEST, 0], "max": [0, HIGHEST, 0]} and search["search_axis"] == "+y"
    assert search["required_successes"] == HIGHEST - LOWEST + 1           # 一格都不能少：数够了才提交
    cell = _load("clear_above_cell_feature")["minecraft:single_block_feature"]
    assert cell["description"]["identifier"] == CELL
    # 只有空气那格试得成，成了写回去的也是空气：世界里什么都不变
    assert cell["places_block"] == {"name": "minecraft:air"} and cell["may_replace"] == ["minecraft:air"]
    assert "may_attach_to" not in cell and "may_not_attach_to" not in cell
    assert cell["enforce_placement_rules"] is False and cell["enforce_survivability_rules"] is False


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
