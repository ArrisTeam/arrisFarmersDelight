# -*- coding: utf-8 -*-
"""ColonyGround - 蘑菇菌落放得下、站得住的地面和亮度（双端，纯规则）

JE MushroomColonyBlock.canSurvive（放下时 BlockItem 也问它，邻居一变 BushBlock.updateShape 再问，不行就变成空气、照掉落表掉东西）：
- 脚下在 #minecraft:mushroom_grow_block 里（原版的菌丝、灰化土、绯红 / 诡异菌岩，FD 加了沃土和有机肥）：什么光都行；
- 否则这一格的原始亮度要 < 13（PLACING_LIGHT_LEVEL），并且脚下的方块 canSustainPlant：菌落是 Forge 的 PLAINS 植物，
  认 mayPlaceOn 的"实心渲染"整块（isSolidRender）、#minecraft:dirt、原版耕地，FD 的沃土耕地（CROP、PLAINS 都认）也算。
别的模组的土登记进方块标签 minecraft:mushroom_grow_block（名字照 JE，Shared/Data/Tags.MUSHROOM_GROW_BLOCK）就和名单里的一样算。
"实心渲染"、在不在标签里由服务端问引擎（Server/MushroomColony），这里只拿结果。有机肥在 Bedrock 是四个阶段的方块，沃土耕地是干、湿两个方块。
"""
GROW_BLOCKS = frozenset([
    "minecraft:mycelium", "minecraft:podzol", "minecraft:crimson_nylium", "minecraft:warped_nylium",
    "arris:organic_compost_stage0", "arris:organic_compost_stage1", "arris:organic_compost_stage2", "arris:organic_compost_stage3",
    "arris:rich_soil",
])
# canSustainPlant 认的（实心渲染的整块之外）：#minecraft:dirt（JE 1.20.1 的 9 个 + FD 的沃土）、原版耕地、沃土耕地
SUSTAINS = frozenset([
    "minecraft:dirt", "minecraft:grass_block", "minecraft:podzol", "minecraft:coarse_dirt", "minecraft:mycelium",
    "minecraft:dirt_with_roots", "minecraft:moss_block", "minecraft:mud", "minecraft:muddy_mangrove_roots", "arris:rich_soil",
    "minecraft:farmland", "arris:rich_soil_farmland", "arris:rich_soil_farmland_moist",
])
PLACING_LIGHT = 13


def survives(ground, solidRender, light, tagged=False):
    """脚下是 ground（它是不是实心渲染的整块：solidRender；在不在 mushroom_grow_block 标签里：tagged）、这一格亮度是 light 时，菌落放得下 / 站得住吗。"""
    if tagged or ground in GROW_BLOCKS:
        return True
    return light < PLACING_LIGHT and (bool(solidRender) or ground in SUSTAINS)
