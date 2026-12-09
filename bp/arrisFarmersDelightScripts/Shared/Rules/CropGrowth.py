# -*- coding: utf-8 -*-
"""CropGrowth - 作物的阶段表：每一级方块对应 JE 的哪几个年龄、怎么长（双端，纯规则）

作物的每个阶段是一个单独的方块，名字以阶段数字结尾（如 arris:cabbages_stage3）；names 给了的那一族（番茄苗）按这张名字表，
第 s 级是 names[s]（JE 年龄 3 的那张外观是后补的，名字 arris:budding_tomatoes_age3，原来的 stage3..6 已经是地上那株番茄藤，名字不动）。
JE 的作物有 8 个年龄（0-7），Bedrock 这边有的每个年龄一个方块（卷心菜），有的几个年龄合成一个方块（洋葱 4 个）。
FAMILIES 把每一级方块覆盖的 JE 年龄记在 starts 里：第 s 级从年龄 starts[s] 起，到下一级的起点之前为止。
生长的时间、骨粉的增量都按 JE 的年龄算，再换回方块（见 GrowthRates、CropTick、BoneMealRules）。

rates[a] 是 JE 年龄 a → a+1 那次转变每次随机刻的概率（JE 的，没换算过）：
    浮点数    固定概率（稻苗、番茄）
    "soil"    CropBlock 公式，由脚下 3×3 的耕地算出（见 CropTick.cropSpeed）
    ("soil", f)  同上再乘 f（甜菜根、火把花苗）
survive 是活得住、种得下要的原始亮度（JE 的 canSurvive，见 CropTick.tooDark）；稻苗没有（RiceBlock.canSurvive 不看光），
surviveStages 限定哪几级看光（开了花的火把花在 JE 是另一种方块 TORCHFLOWER，FlowerBlock，不看光）。
生长公式里"旁边是不是同种作物"（CropBlock.getGrowthSpeed 的 is(block)）认这一族的方块，rowStages 给了就只认这几级
（JE 里长到头变成另一种方块的：budding 番茄 → 番茄，火把花苗 → 火把花）；kin 是同样算同种的原版方块：沃土耕地上的原版作物
在 JE 就是原版作物方块，旁边普通耕地上的原版小麦也是 is(Blocks.WHEAT)（基岩的方块名，tests/test_crop_tick.py 对着原版资源包核）。
"""
from .GrowthRates import CROP_LIGHT, RICE_LIGHT, SURVIVE_LIGHT, RICE_CHANCE, TOMATO_CHANCE, SLOW_CROP_FACTOR

SOIL = "soil"
_FAST8 = (0, 1, 2, 3, 4, 5, 6, 7)
_EIGHT_IN_FOUR = (0, 2, 4, 7)          # 洋葱 / 胡萝卜 / 土豆：JE blockstate 里 8 个年龄合成 4 个模型
_SLOW_SOIL = (SOIL, SLOW_CROP_FACTOR)
# 番茄苗 JE 年龄 3 那张外观（budding_tomatoes_stage3 模型；对照表 A-030，2026-12-10 补）
BUDDING_AGE3 = "arris:budding_tomatoes_age3"
_BUDDING_NAMES = (tuple("arris:budding_tomatoes_stage%d" % stage for stage in range(3)) + (BUDDING_AGE3,)
                  + tuple("arris:budding_tomatoes_stage%d" % stage for stage in range(3, 7)))

# 方块名前缀（去掉末尾阶段数字）→ 怎么长。kind：crop 普通作物，tomatoBase 番茄地上的一株（budding 阶段接番茄阶段），
# tomatoVine 绳上的番茄，rice 稻苗，panicle 稻穗，stem 南瓜 / 西瓜茎。bone：骨粉怎么算（BoneMealRules）。
FAMILIES = {
    "arris:cabbages_stage": {"starts": _FAST8, "kind": "crop", "bone": "age", "light": CROP_LIGHT, "survive": SURVIVE_LIGHT,
                             "rates": (SOIL,) * 7},
    "arris:onions_stage": {"starts": _EIGHT_IN_FOUR, "kind": "crop", "bone": "age", "light": CROP_LIGHT, "survive": SURVIVE_LIGHT,
                           "rates": (SOIL,) * 7},
    # 年龄轴把 JE 的 budding 年龄 0-3 接上番茄年龄 0-3，一个年龄一级：第 0-3 级是苗（第 3 级是 BUDDING_AGE3），第 4 级起是地上那株番茄 0-3
    # （方块 arris:budding_tomatoes_stage3..6）。前 4 次转变走 CropBlock 公式，后 3 次是番茄的 1/6。2026-12-10 之前苗的年龄 3 并在第 2 级里
    # （一级两次转变）：拆成两级以后每级一次，种下到长成番茄藤的平均时间不变；旧存档里的 stage2 还是年龄 2、接着长到 BUDDING_AGE3
    "arris:budding_tomatoes_stage": {"starts": _FAST8, "kind": "tomatoBase", "bone": "tomatoBase",
                                     "light": CROP_LIGHT, "survive": SURVIVE_LIGHT, "rates": (SOIL,) * 4 + (TOMATO_CHANCE,) * 3,
                                     "rowStages": (0, 1, 2, 3), "climbFrom": 4, "names": _BUDDING_NAMES},
    "arris:tomatoes_vine_stage": {"starts": (0, 1, 2, 3), "kind": "tomatoVine", "bone": "tomatoVine",
                                  "light": CROP_LIGHT, "survive": SURVIVE_LIGHT, "rates": (TOMATO_CHANCE,) * 3, "climbFrom": 0},
    "arris:rich_soil_wheat": {"starts": _FAST8, "kind": "crop", "bone": "age", "light": CROP_LIGHT, "survive": SURVIVE_LIGHT,
                              "rates": (SOIL,) * 7, "kin": ("minecraft:wheat",)},
    "arris:rich_soil_beetroot": {"starts": (0, 1, 2, 3), "kind": "crop", "bone": "slowAge", "light": CROP_LIGHT,
                                 "survive": SURVIVE_LIGHT, "rates": (_SLOW_SOIL,) * 3, "kin": ("minecraft:beetroot",)},
    "arris:rich_soil_carrots": {"starts": _EIGHT_IN_FOUR, "kind": "crop", "bone": "age", "light": CROP_LIGHT,
                                "survive": SURVIVE_LIGHT, "rates": (SOIL,) * 7, "kin": ("minecraft:carrots",)},
    "arris:rich_soil_potatoes": {"starts": _EIGHT_IN_FOUR, "kind": "crop", "bone": "age", "light": CROP_LIGHT,
                                 "survive": SURVIVE_LIGHT, "rates": (SOIL,) * 7, "kin": ("minecraft:potatoes",)},
    # 火把花苗只有 2 个年龄，长到第 3 级就是开花的火把花（JE 的 TorchflowerCropBlock.getStateForAge(2) 是另一种方块 TORCHFLOWER）
    "arris:rich_soil_torchflower": {"starts": (0, 1, 2), "kind": "crop", "bone": "oneAge", "light": CROP_LIGHT,
                                    "survive": SURVIVE_LIGHT, "surviveStages": (0, 1), "rates": (_SLOW_SOIL,) * 2,
                                    "rowStages": (0, 1), "kin": ("minecraft:torchflower_crop",)},
    # 南瓜茎、西瓜茎（JE StemBlock，Shared/Rules/Stems）：和小麦同一个公式；满龄以后不再长一龄，而是按同一个概率结瓜（CropTick.randomTick）。
    # 是 BushBlock 不是 CropBlock：种下、活着都不看光（没有 survive）。同种作物只认这一种茎（连着瓜的茎在 JE 是另一种方块）；
    # kin 是旁边普通耕地上的原版茎（基岩版连着瓜的原版茎也叫这个名字，也算进去了——JE 不算，差在边角）
    "arris:rich_soil_pumpkin_stem": {"starts": _FAST8, "kind": "stem", "bone": "stem", "light": CROP_LIGHT,
                                     "rates": (SOIL,) * 7, "kin": ("minecraft:pumpkin_stem",)},
    "arris:rich_soil_melon_stem": {"starts": _FAST8, "kind": "stem", "bone": "stem", "light": CROP_LIGHT,
                                   "rates": (SOIL,) * 7, "kin": ("minecraft:melon_stem",)},
    # 稻苗泡在水里，光照看上面一格（RiceBlock.tick：getRawBrightness(pos.above(), 0) >= 6）
    "arris:rice_stage": {"starts": (0, 1, 2, 3), "kind": "rice", "bone": "rice", "light": RICE_LIGHT, "lightAbove": True,
                         "rates": (RICE_CHANCE,) * 3},
    "arris:rice_upper_crop_stage": {"starts": (0, 1, 2, 3), "kind": "panicle", "bone": "panicle", "light": CROP_LIGHT,
                                    "survive": SURVIVE_LIGHT, "rates": (SOIL,) * 3, "speed": "rice"},
}

# 方块名前缀 → 最大阶段（历史接口：旧催熟表就是这张）
CROP_MAX_STAGE = dict((prefix, len(spec["starts"]) - 1) for prefix, spec in FAMILIES.items())
# 按名字表的那几族：方块名 → (前缀, 级)
_NAMED = dict((name, (prefix, stage)) for prefix, spec in FAMILIES.items() for stage, name in enumerate(spec.get("names", ())))


def splitStage(blockName):
    """"arris:onions_stage2" → ("arris:onions_stage", 2)；番茄苗那一族按名字表（"arris:budding_tomatoes_stage3" → 第 4 级）；
    不是认识的作物返回 (None, None)。"""
    named = _NAMED.get(blockName)
    if named is not None:
        return named
    prefix, stageText = blockName[:-1], blockName[-1:]
    if prefix not in FAMILIES or "names" in FAMILIES[prefix] or not stageText.isdigit():
        return None, None
    stage = int(stageText)
    if stage > CROP_MAX_STAGE[prefix]:
        return None, None
    return prefix, stage


def stageName(prefix, stage):
    names = FAMILIES[prefix].get("names") if prefix in FAMILIES else None
    return names[stage] if names else prefix + str(stage)


def lastStage(prefix):
    return CROP_MAX_STAGE[prefix]


def maxAge(prefix):
    """JE 年龄轴上的最大年龄（最后一级的起点）。"""
    return FAMILIES[prefix]["starts"][-1]


def ageRange(prefix, stage):
    """第 stage 级方块覆盖的 JE 年龄，闭区间 (最小, 最大)；最后一级只有一个年龄。"""
    starts = FAMILIES[prefix]["starts"]
    first = starts[stage]
    if stage + 1 < len(starts):
        return first, starts[stage + 1] - 1
    return first, first


def stageOfAge(prefix, age):
    """JE 年龄 → 方块级数（超过最大年龄按最后一级）。"""
    starts = FAMILIES[prefix]["starts"]
    stage = 0
    for index, start in enumerate(starts):
        if age >= start:
            stage = index
    return stage


def isFamilyBlock(blockName, prefix, stages=None):
    """blockName 是不是 prefix 这一族的方块（stages 给了就限定在这几级）。"""
    found, stage = splitStage(blockName)
    return found == prefix and (stages is None or stage in stages)
