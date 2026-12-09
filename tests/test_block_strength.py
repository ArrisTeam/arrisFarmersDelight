# -*- coding: utf-8 -*-
# runner: py3
"""每个方块的硬度、爆炸抗性对照 JE（ModBlocks，FD 1.3.4），外加炉灶的亮度和挖掘工具。

JE：strength(a) 把硬度和爆炸抗性都设成 a，strength(a, b) 分别设；没写 strength 的抄 copy 的原版方块（木桶 2.5、耕地 0.6、干草块 0.5、
白色羊毛 0.8、蛋糕 0.5、橡木木板 / 栅栏 2.0 / 3.0、砖块 2.0 / 6.0，草和作物、蘑菇一碰就碎）；盛宴是 feastProperties() 的 strength(0.5F)。
表写在这里，写的是 JE 的数；旁边有 JE 的源码（.refs/FarmersDelight）时，再从 ModBlocks.java 按上面的规则重新推一遍，和表对账。
沃土耕地上的原版作物（bp/netease_blocks/vanilla/）是我们自己的方块，JE 里那一格就是原版作物本身，照原版作物比（MC 1.20.1 都是 instabreak）。
bp/netease_blocks 里每个方块都要在这两张表里。
基岩的方块：旧格式写 minecraft:destroy_time / explosion_resistance，新格式写 destructible_by_mining / destructible_by_explosion；
一碰就碎的作物、野生作物可以不写（缺省就是 0）。基岩版的 block_light_emission 是 0~1 的比例，引擎 ×15 取整。

刻度：硬度照 JE 的数写（空手挖炉灶 10 秒，和 JE 一样）；爆炸抗性写 JE 的数 × 5（BLAST_SCALE），新旧两种写法都是这个刻度。
2026-12-07 在游戏里量的（3.10.0.467018）：一块方块放在黑曜石上，在它上方不同高度引爆不同威力的爆炸，看炸不炸得掉；拿 23 种原版方块做对照
（JE 的抗爆从玻璃 0.3 到末地石 9.0），"炸得掉的门槛"和 JE 的数同升同降，本包的方块全按 JSON 写的数 × 0.2 落位：写 6.0 的炉灶、厨锅、煎锅
和书架（1.5）同档，写 0.8 的榻榻米（新写法）比玻璃还脆。Strata 知识库的反编译读法也是运行时存 JSON × 0.2。官方文档 destructible_by_explosion
那句"实际爆炸抗性 = 5 × explosion_resistance"照字面读是反的，以实测为准。
"""
from __future__ import print_function

import io
import os
import re

import blockkit
import fdtest

JE_DIR = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "java", "vectorwing", "farmersdelight", "common")
CABINETS = ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "bamboo", "crimson", "warped")
CRATES = ("carrot", "potato", "beetroot", "cabbage", "tomato", "onion")
WILD = ("sandy_shrub", "wild_cabbages", "wild_onions", "wild_tomatoes", "wild_carrots", "wild_potatoes", "wild_beetroots", "wild_rice")
PIES = ("apple_pie", "sweet_berry_cheesecake", "chocolate_pie", "pumpkin_pie")
FEASTS = ("roast_chicken_block", "stuffed_pumpkin_block", "honey_glazed_ham_block", "shepherds_pie_block", "gleaming_salad_block",
          "rice_roll_medley_block")
# 方块 JSON 里的爆炸抗性 = JE 的数 × 5（运行时存的是 JSON × 0.2；量法见文件头）
BLAST_SCALE = 5

# JE 的注册名 -> (硬度, 爆炸抗性)
JE_STRENGTH = dict(
    [("stove", (2.0, 6.0)), ("cooking_pot", (0.5, 6.0)), ("skillet", (0.5, 6.0)), ("wooden_basket", (1.5, 1.5)),
     ("bamboo_basket", (1.5, 1.5)), ("cutting_board", (2.0, 2.0)), ("rice_bale", (0.5, 0.5)), ("rice_bag", (0.8, 0.8)),
     ("straw_bale", (0.5, 0.5)), ("rope", (0.2, 0.2)), ("safety_net", (0.2, 0.2)), ("rope_fence", (1.0, 1.0)),
     ("rope_fence_gate", (1.0, 1.0)), ("canvas_rug", (0.2, 0.2)), ("tatami", (0.8, 0.8)), ("full_tatami_mat", (0.3, 0.3)),
     ("half_tatami_mat", (0.3, 0.3)), ("brown_mushroom_colony", (0.0, 0.0)), ("red_mushroom_colony", (0.0, 0.0)),
     ("organic_compost", (1.2, 1.2)), ("rich_soil", (0.5, 0.5)), ("rich_soil_farmland", (0.6, 0.6)),
     ("cabbages", (0.0, 0.0)), ("onions", (0.0, 0.0)), ("budding_tomatoes", (0.0, 0.0)), ("tomatoes", (0.0, 0.0)),
     ("tomatoes_on_rope", (0.0, 0.0)), ("rice", (0.2, 0.2)), ("rice_panicles", (0.0, 0.0))]
    + [("%s_cabinet" % wood, (2.5, 2.5)) for wood in CABINETS] + [("%s_crate" % crop, (2.0, 3.0)) for crop in CRATES]
    + [(name, (0.0, 0.0)) for name in WILD] + [(name, (0.5, 0.5)) for name in PIES] + [(name, (0.5, 0.5)) for name in FEASTS])


def _stages(prefix, count, *extra):
    return ["arris:%s%d" % (prefix, stage) for stage in range(count)] + ["arris:" + name for name in extra]


# JE 的注册名 -> 基岩这边对应的方块（名字不一样、拆成几级的；没写的就是 arris:<同名>）
NETEASE = {
    "stove": ["arris:stove", "arris:stove_extinguish"], "bamboo_basket": ["arris:basket"],
    "rope_fence_gate": ["arris:rope_fence_gate", "arris:rope_fence_gate_open"],
    "full_tatami_mat": ["arris:tatami_full_mat", "arris:tatami_full_mat_head"], "half_tatami_mat": ["arris:tatami_half_mat"],
    "organic_compost": _stages("organic_compost_stage", 4), "rich_soil_farmland": ["arris:rich_soil_farmland", "arris:rich_soil_farmland_moist"],
    "cabbages": _stages("cabbages_stage", 8), "onions": _stages("onions_stage", 4), "budding_tomatoes": _stages("budding_tomatoes_stage", 3, "budding_tomatoes_age3"),
    "tomatoes": _stages("budding_tomatoes_stage", 7)[3:], "tomatoes_on_rope": _stages("tomatoes_vine_stage", 4),
    "rice": _stages("rice_stage", 4, "rice_supporting"), "rice_panicles": _stages("rice_upper_crop_stage", 4),
    "roast_chicken_block": _stages("roast_chicken_block_stage", 4, "roast_chicken_block_leftover"),
    "stuffed_pumpkin_block": _stages("stuffed_pumpkin_block_stage", 4),
    "honey_glazed_ham_block": _stages("honey_glazed_ham_block_stage", 4, "honey_glazed_ham_block_leftover"),
    "shepherds_pie_block": _stages("shepherds_pie_block_stage", 4, "shepherds_pie_block_leftover"),
    "gleaming_salad_block": _stages("gleaming_salad_block_stage", 4, "gleaming_salad_block_leftover"),
    "rice_roll_medley_block": _stages("rice_roll_medley_block_stage", 8, "rice_roll_medley_block_leftover"),
}
# copy 的原版方块（MC 1.20.1 的 Blocks）：(硬度, 爆炸抗性)
VANILLA = {"BRICKS": (2.0, 6.0), "OAK_PLANKS": (2.0, 3.0), "HAY_BLOCK": (0.5, 0.5), "WHITE_WOOL": (0.8, 0.8), "BROWN_CARPET": (0.1, 0.1),
           "WHITE_CARPET": (0.1, 0.1), "OAK_FENCE": (2.0, 3.0), "BARREL": (2.5, 2.5), "BROWN_MUSHROOM": (0.0, 0.0),
           "RED_MUSHROOM": (0.0, 0.0), "DIRT": (0.5, 0.5), "FARMLAND": (0.6, 0.6), "CAKE": (0.5, 0.5), "TALL_GRASS": (0.0, 0.0),
           "WHEAT": (0.0, 0.0), "CARROTS": (0.0, 0.0), "POTATOES": (0.0, 0.0), "BEETROOTS": (0.0, 0.0), "TORCHFLOWER_CROP": (0.0, 0.0),
           "PUMPKIN_STEM": (0.0, 0.0), "MELON_STEM": (0.0, 0.0), "ATTACHED_PUMPKIN_STEM": (0.0, 0.0), "ATTACHED_MELON_STEM": (0.0, 0.0)}
# 沃土耕地上的原版作物（bp/netease_blocks/vanilla/）：原版方块 -> 我们照它做的方块（基岩版的原版作物种不到自定义的耕地上）
RICH_SOIL_CROPS = {"WHEAT": _stages("rich_soil_wheat", 8), "CARROTS": _stages("rich_soil_carrots", 4),
                   "POTATOES": _stages("rich_soil_potatoes", 4), "BEETROOTS": _stages("rich_soil_beetroot", 4),
                   "TORCHFLOWER_CROP": _stages("rich_soil_torchflower", 3),
                   "PUMPKIN_STEM": _stages("rich_soil_pumpkin_stem", 8), "MELON_STEM": _stages("rich_soil_melon_stem", 8),
                   "ATTACHED_PUMPKIN_STEM": ["arris:rich_soil_attached_pumpkin_stem_" + facing for facing in ("north", "east", "south", "west")],
                   "ATTACHED_MELON_STEM": ["arris:rich_soil_attached_melon_stem_" + facing for facing in ("north", "east", "south", "west")]}


def _expected():
    """[(基岩的方块, 对照的是谁, JE 的 (硬度, 爆炸抗性))]：两张表里的每个方块。"""
    rows = []
    for name, strength in sorted(JE_STRENGTH.items()):
        rows += [(identifier, "JE " + name, strength) for identifier in NETEASE.get(name, ["arris:" + name])]
    for vanilla, identifiers in sorted(RICH_SOIL_CROPS.items()):
        rows += [(identifier, "原版 " + vanilla, VANILLA[vanilla]) for identifier in identifiers]
    return rows


def _value(components, old, new, newKey):
    if old in components:
        return components[old]["value"]
    if new in components:
        return components[new][newKey]
    return None


def _strength(components):
    return (_value(components, "minecraft:destroy_time", "minecraft:destructible_by_mining", "seconds_to_destroy"),
            _value(components, "minecraft:explosion_resistance", "minecraft:destructible_by_explosion", "explosion_resistance"))


def testEveryBlockHasJavasHardnessAndFiveTimesItsBlastResistance():
    definitions = blockkit.blockDefinitions()
    wrong = []
    for identifier, source, (hardness, resistance) in _expected():
        found = _strength(definitions[identifier][0])
        # 一碰就碎的（JE 0 / 0）可以不写，缺省就是 0
        expected = (hardness, round(resistance * BLAST_SCALE, 6))
        if found[0] is None and hardness == 0.0:
            found = (0.0, found[1])
        if found[1] is None and resistance == 0.0:
            found = (found[0], 0.0)
        if found != expected:
            wrong.append("%s（%s）：%r，应为 %r" % (identifier, source, found, expected))
    assert not wrong, "\n".join(wrong)


def testEveryBlockFileIsInTheTables():
    defined = set(blockkit.blockDefinitions())
    listed = set(row[0] for row in _expected())
    assert not defined - listed, "bp/netease_blocks 里有、表里没有（写进表里：对照 JE 的哪个方块）：%s" % sorted(defined - listed)
    assert not listed - defined, "表里有、bp/netease_blocks 里没有：%s" % sorted(listed - defined)


def _read(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def _javaStrength():
    """{JE 注册名: (硬度, 爆炸抗性)}：从 ModBlocks.java 按 strength / instabreak / feastProperties / copy 推出来（帆布告示牌没移植，跳过）。"""
    source = _read(os.path.join(JE_DIR, "registry", "ModBlocks.java"))
    found = {}
    for chunk in source.split("BLOCKS.register(")[1:]:
        chunk = chunk.split("public static")[0]
        name = re.match(r'\s*"(\w+)"', chunk).group(1)
        if name.endswith("_sign"):
            continue
        strength = re.findall(r"strength\(([\d.]+)F(?:,\s*([\d.]+)F)?\)", chunk)
        copied = re.search(r"copy\(Blocks\.(\w+)\)", chunk)
        if strength:
            hardness, resistance = strength[-1]
            found[name] = (float(hardness), float(resistance or hardness))
        elif "instabreak()" in chunk or "copy(ModBlocks.TOMATO_CROP" in chunk:
            found[name] = (0.0, 0.0)
        elif "feastProperties()" in chunk:
            found[name] = (0.5, 0.5)
        elif copied:
            found[name] = VANILLA[copied.group(1)]
        else:
            raise AssertionError("推不出 %s 的硬度：%s" % (name, chunk[:120]))
    return found


def testTheTableIsJavasOwn():
    if not os.path.isdir(JE_DIR):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    derived = _javaStrength()
    assert derived == JE_STRENGTH, sorted(set(derived.items()) ^ set(JE_STRENGTH.items()))


def testLitStoveGivesLightThirteenAndTheBurntOutOneNone():
    lit = blockkit.components("arris:stove")["minecraft:block_light_emission"]["emission"]
    assert int(lit * 15) == 13 and int(round(lit * 15)) == 13        # 取整、四舍五入都是 13
    assert blockkit.components("arris:stove_extinguish")["minecraft:block_light_emission"]["emission"] == 0


def testStoveNeedsAPickaxeToDropLikeBricks():
    for identifier in ("arris:stove", "arris:stove_extinguish"):
        tier = blockkit.components(identifier)["netease:tier"]
        assert tier["digger"] == "pickaxe" and tier["destroy_special"] is True


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
