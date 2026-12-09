# -*- coding: utf-8 -*-
"""CrumbTextures - 盛菜、吃 / 切派、收菌落飞的方块碎屑用 JE 的哪张贴图（双端，纯数据）

JE 的方块碎屑（BlockParticleOption + TerrainParticle）是这块方块模型 "particle" 那张贴图的一小块；名字是 farmersdelight:block/ 下的。
tools/gen_crumb_colors.py 按这里的贴图名读 JE 的原图算颜色（Shared/Data/CrumbColors.py）；怎么用在 Shared/Rules/BlockCrumbs.py。
tests/test_block_crumbs.py 有 .refs 时从 JE 的方块模型重推一遍。
"""


def _stages(prefix, texture, count=4):
    return [("arris:%s_stage%d" % (prefix, stage), texture) for stage in range(count)]


# 方块 -> 贴图。盛宴是还有份数的那几级（空盘 JE 不放碎屑；饭卷拼盘 JE 不放，不列）；派是 template_pie 的 "#top"，巧克力派自己写了 chocolate_pie_top
PARTICLE_TEXTURES = dict(
    _stages("roast_chicken_block", "roast_chicken") + _stages("stuffed_pumpkin_block", "stuffed_pumpkin_bottom")
    + _stages("honey_glazed_ham_block", "honey_glazed_ham") + _stages("shepherds_pie_block", "shepherds_pie_top")
    + _stages("gleaming_salad_block", "gleaming_salad")
    + [("arris:apple_pie", "apple_pie_top"), ("arris:sweet_berry_cheesecake", "sweet_berry_cheesecake_top"),
       ("arris:chocolate_pie", "chocolate_pie_top"), ("arris:pumpkin_pie", "pumpkin_pie_top")])
# 菌落 -> 每个 JE 年龄（0-3）一张：model 是 minecraft:block/cross，粒子贴图就是那张 cross
COLONIES = {"arris:brown_mushroom_colony": "brown_mushroom_colony_stage%d", "arris:red_mushroom_colony": "red_mushroom_colony_stage%d"}
COLONY_AGES = 4


def allTextures():
    """要有颜色的全部贴图名。"""
    names = set(PARTICLE_TEXTURES.values())
    for pattern in COLONIES.values():
        names.update(pattern % age for age in range(COLONY_AGES))
    return sorted(names)
