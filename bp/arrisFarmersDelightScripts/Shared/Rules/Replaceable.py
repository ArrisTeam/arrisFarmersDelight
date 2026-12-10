# -*- coding: utf-8 -*-
"""Replaceable - 放方块时能直接占掉的格子、点了哪个方块放进哪一格（JE 的 BlockPlaceContext）（双端，纯规则）

JE（原版 1.20.1）：BlockItem 放方块要那一格 canBeReplaced——方块的 replaceable 属性（Blocks.java 里写了 .replaceable() 的 24 种：空气、水、熔岩、
草、蕨、枯萎的灌木、海草、高海草、火、灵魂火、雪、藤蔓、发光地衣、光源方块、高草丛、大型蕨、结构空位、两种洞穴空气、气泡柱、诡异 / 绯红菌索、
下界苗、垂根），农夫乐事的沙生灌木照抄高草丛也是；雪只有一层的才算（SnowLayerBlock.canBeReplaced：拿的不是雪时 layers == 1）。
点到的方块自己能被占掉就放进它那一格（BlockPlaceContext.replaceClicked），否则放在点到的那一面外侧。用的是 Server/ItemToBlock.targetCell：
煎锅和派（JE 里都是 BlockItem）。
基岩版的名字和 bp/netease_features/floor_coarse_dirt_feature.json 地物"上面一格可替换"的名单是同一张（tests/test_worldgen_grounds.py 对着 JE 核过，
tests/test_replaceable.py 核两张一样）：水、熔岩各是源头 / 流动两个方块名，光源方块按亮度是 16 个，雪是 snow_layer（一层 = 方块态 height 0）。
"""
from .Placement import placePositions

AIR = "minecraft:air"
SNOW_LAYER = "minecraft:snow_layer"
SNOW_HEIGHT = "height"
REPLACEABLE = frozenset((
    AIR, "minecraft:water", "minecraft:flowing_water", "minecraft:lava", "minecraft:flowing_lava",
    "minecraft:short_grass", "minecraft:fern", "minecraft:deadbush", "minecraft:seagrass", "minecraft:fire", "minecraft:soul_fire",
    SNOW_LAYER, "minecraft:vine", "minecraft:glow_lichen", "minecraft:tall_grass", "minecraft:large_fern", "minecraft:structure_void",
    "minecraft:bubble_column", "minecraft:warped_roots", "minecraft:nether_sprouts", "minecraft:crimson_roots", "minecraft:hanging_roots",
    "arris:sandy_shrub",
) + tuple("minecraft:light_block_%d" % level for level in range(16)))


def replaceable(name, statesOf=None):
    """这一格放方块时能不能直接占掉。statesOf() 给这一格的方块态（只有雪要看：一层才算）；没加载的格子 name 是 None，不行。"""
    if name == SNOW_LAYER:
        states = statesOf() if statesOf is not None else None
        return (states or {}).get(SNOW_HEIGHT, 0) == 0
    return name in REPLACEABLE


def placeCell(clicked, face, clickedName, clickedStatesOf=None):
    """点了 clicked 那一格（方块名 clickedName）的 face 面放方块：放进哪一格（JE BlockPlaceContext.getClickedPos）。"""
    if replaceable(clickedName, clickedStatesOf):
        return tuple(clicked)
    return tuple(placePositions(*clicked)[face])
