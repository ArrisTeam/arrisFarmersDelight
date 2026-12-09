# -*- coding: utf-8 -*-
# runner: both
"""放方块时能直接占掉的格子（Shared/Rules/Replaceable.py，对照表 B-108）对照 JE 的 BlockPlaceContext / 方块的 replaceable 属性。

JE（原版 1.20.1）：BlockItem 放方块要那一格 canBeReplaced——Blocks.java 里写了 .replaceable() 的 24 种原版方块（tests/test_worldgen_grounds.py 的
JE_REPLACEABLE 逐个列着），农夫乐事的沙生灌木照抄高草丛也是；雪只有一层的才算（SnowLayerBlock.canBeReplaced）；野生作物、野生稻覆写成不能
（WildCropBlock / WildRiceBlock.canBeReplaced 返回 false）。点到的方块自己能被替换就放进它那一格，否则放在点到的那一面外侧。
基岩版的名字和地物 floor_coarse_dirt 的"上面一格可替换"名单（test_worldgen_grounds 对着 JE 核过）是同一张：这里核两张一样。
"""
from __future__ import print_function

import io
import json
import os

import fdtest

Replaceable = fdtest.load("Shared.Rules.Replaceable")


def testTheListIsTheOneTheWorldgenUses():
    path = os.path.join(fdtest.BP, "netease_features", "floor_coarse_dirt_feature.json")
    with io.open(path, encoding="utf-8") as handle:
        top = json.load(handle)["minecraft:single_block_feature"]["may_attach_to"]["top"]
    assert sorted(Replaceable.REPLACEABLE) == sorted(top), sorted(set(Replaceable.REPLACEABLE) ^ set(top))


def testOnlyOneLayerOfSnowIsReplaced():
    assert Replaceable.replaceable("minecraft:snow_layer", lambda: {"height": 0, "covered_bit": False})
    assert not Replaceable.replaceable("minecraft:snow_layer", lambda: {"height": 1, "covered_bit": False})
    assert Replaceable.replaceable("minecraft:snow_layer")                       # 读不到方块态：缺省一层


def testWhatIsNotReplaced():
    for name in ("minecraft:stone", "minecraft:red_flower", "arris:wild_cabbages", "arris:wild_rice", "arris:rope", "minecraft:snow",
                 None):
        assert not Replaceable.replaceable(name), name
    for name in ("minecraft:air", "minecraft:water", "minecraft:flowing_lava", "minecraft:short_grass", "minecraft:light_block_7",
                 "arris:sandy_shrub"):
        assert Replaceable.replaceable(name), name


def testTheClickedBlockIsTakenWhenItIsReplaceable():
    clicked = (3, 64, 5)
    assert Replaceable.placeCell(clicked, 1, "minecraft:short_grass") == clicked
    assert Replaceable.placeCell(clicked, 1, "minecraft:snow_layer", lambda: {"height": 0}) == clicked
    assert Replaceable.placeCell(clicked, 1, "minecraft:snow_layer", lambda: {"height": 3}) == (3, 65, 5)
    assert Replaceable.placeCell(clicked, 1, "minecraft:stone") == (3, 65, 5)
    assert Replaceable.placeCell(clicked, 2, "minecraft:stone") == (3, 64, 4)       # 北面
    assert Replaceable.placeCell(clicked, 5, "minecraft:stone") == (4, 64, 5)       # 东面


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
