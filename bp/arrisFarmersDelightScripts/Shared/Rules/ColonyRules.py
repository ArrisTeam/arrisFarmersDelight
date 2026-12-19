# -*- coding: utf-8 -*-
"""ColonyRules - 蘑菇菌落：Bedrock 的 8 个 arris:growth 对应 JE 的 4 个年龄（双端，纯规则）

JE 的 MushroomColonyBlock 有 4 个年龄（0-3，贴图 stage0-3），只在沃土上长：每次随机刻 25%（random.nextInt(4) == 0）；
年龄 0-3 掉 2/3/4/5 个蘑菇，剪刀剪满龄的掉菌落本身（loot_tables/blocks/*_mushroom_colony.json）。
Bedrock 方块的 arris:growth 有 0-7，贴图、掉落（netease_blocks/*_mushroom_colony.json 里每个 growth 一个排列）是：
    growth 0-1  单个蘑菇的贴图（JE 没有）   掉 1 个蘑菇   arris_*_mushroom_colony_sprout
    growth 2-3  colony_stage0   JE 年龄 0   掉 2 个   colony0
    growth 4-5  colony_stage1   JE 年龄 1   掉 3 个   colony1
    growth 6    colony_stage2   JE 年龄 2   掉 4 个   colony2
    growth 7    colony_stage3   JE 年龄 3   掉 5 个（剪刀剪掉菌落本身）  colony3
每个年龄取一个"标准状态" GROWTH_OF_AGE（正好是 JE 那 4 张贴图），自然生长、骨粉、收获都落在标准状态上。菌落从哪来、是几：
    放下菌落物品（剪刀剪下的、创造栏拿的）   PLACED_GROWTH = 7，满龄（JE MushroomColonyItem；Server/MushroomColony 在放置事件里改）
    沃土把蘑菇变成菌落、蘑菇放到沃土 / 有机肥上   年龄 0 = growth 2（Server/MushroomColony.PlaceColony）
    世界生成（netease_features/*_mushroom_colony_feature.json）   growth 2-7，四个年龄各占四分之一（JE 是 0-3 均匀取）
growth 0-1 是方块的缺省状态：只在旧存档里（2026-12-07 以前放下的菌落物品都是它）和不带状态的 /setblock、/fill 放出来的；
外观是单个蘑菇、掉 1 个（和打掉一株蘑菇一样），生长上算年龄 0，脚下是沃土时第一次随机刻换成年龄 0 的外观。
growth 3、5 只有世界生成放（还有旧存档），照所在的年龄走。
"""
from .GrowthRates import COLONY_CHANCE, bedrockChance

COLONY_BLOCKS = ("arris:brown_mushroom_colony", "arris:red_mushroom_colony")
GROWTH_STATE = "arris:growth"
MAX_AGE = 3
AGE_OF_GROWTH = (0, 0, 0, 0, 1, 1, 2, 3)
GROWTH_OF_AGE = (2, 4, 6, 7)
SPROUT_GROWTH = (0, 1)
# 放下菌落物品以后的 arris:growth（JE MushroomColonyItem.getPlacementState：放下就是 COLONY_AGE 3）
PLACED_GROWTH = GROWTH_OF_AGE[MAX_AGE]
# 只有这些地面上的菌落才会长（tags/blocks/mushroom_colony_growable_on：只有沃土）
GROWABLE_ON = ("arris:rich_soil",)
# 放在沃土上的蘑菇在随机刻变成哪种菌落（RichSoilBlock.convertMushroomToColony）
MUSHROOM_TO_COLONY = {
    "minecraft:brown_mushroom": "arris:brown_mushroom_colony",
    "minecraft:red_mushroom": "arris:red_mushroom_colony",
}
# 菌落 → 它长的那种蘑菇（右键收获掉的就是它）
MUSHROOM_OF_COLONY = dict((colony, mushroom) for mushroom, colony in MUSHROOM_TO_COLONY.items())
# 战利品表要掉的蘑菇数（JE 年龄 0-3 → 2/3/4/5；外观是单个蘑菇的 growth 0-1 掉 1 个）。表在 JSON 里，这里给测试对照
MUSHROOMS_OF_AGE = (2, 3, 4, 5)
SPROUT_MUSHROOMS = 1


def ageOfGrowth(growth):
    """JE 年龄；不认识的 growth（比 7 大）按最老的算。"""
    if growth < 0:
        return 0
    if growth >= len(AGE_OF_GROWTH):
        return MAX_AGE
    return AGE_OF_GROWTH[growth]


def mushroomsOfGrowth(growth):
    return SPROUT_MUSHROOMS if growth in SPROUT_GROWTH else MUSHROOMS_OF_AGE[ageOfGrowth(growth)]


def drops(colony, growth, shears):
    """玩家打掉一个菌落该掉的 [(物品, 个数)]（和方块 JSON 指的战利品表一样，精准采集引擎不查表）：剪刀剪满龄的掉菌落自己，别的照年龄掉蘑菇。"""
    if shears and ageOfGrowth(growth) == MAX_AGE:
        return [(colony, 1)]
    return [(MUSHROOM_OF_COLONY[colony], mushroomsOfGrowth(growth))]


def tickGrowth(growth, rnd):
    """一次随机刻（脚下是沃土）后的 arris:growth；没有变化返回 None。"""
    age = ageOfGrowth(growth)
    settled = GROWTH_OF_AGE[age] if growth in SPROUT_GROWTH else growth
    if age < MAX_AGE and rnd.random() < bedrockChance(COLONY_CHANCE):
        return GROWTH_OF_AGE[age + 1]
    return settled if settled != growth else None


def boneMealGrowth(growth, rnd):
    """骨粉：(是不是合法目标, 新的 arris:growth)。MushroomColonyBlock：没长满才算，年龄 +1 或 +2。"""
    age = ageOfGrowth(growth)
    if age >= MAX_AGE:
        return False, None
    newAge = min(MAX_AGE, age + rnd.randint(1, 2))
    return True, GROWTH_OF_AGE[newAge]


def harvest(growth, tool):
    """右键收获（MushroomColonyBlock.use）：剪刀把年龄 -1、掉 1 个蘑菇；刀把年龄清零、掉"原来的年龄"个蘑菇。
    年龄 0 的（没长出来）不能收，别的工具不算。tool 是 "shears" / "knife" / None。
    返回 (新的 arris:growth, 掉几个蘑菇)，不能收返回 None。"""
    age = ageOfGrowth(growth)
    if age <= 0:
        return None
    if tool == "shears":
        return GROWTH_OF_AGE[age - 1], 1
    if tool == "knife":
        return GROWTH_OF_AGE[0], age
    return None
