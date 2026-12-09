# -*- coding: utf-8 -*-
"""RichSoilRules - 沃土耕地的湿度、沃土催熟的概率与范围、上面压了东西变回沃土（双端，纯规则）

JE 的 RichSoilFarmlandBlock.randomTick：附近有水或正下雨，湿度补满到 7；否则每次随机刻 -1。
湿度 7（"完全湿润"）的每次随机刻，沃土和沃土耕地以 20% 的概率给上方的植物催熟一次
（RichSoilBlock.tryBoostingPlantsAboveAndBelow，Configuration.RICH_SOIL_BOOST_CHANCE 缺省 0.2；
unaffected_by_rich_soil 标签里的不算）。Bedrock 的沃土耕地只分干（湿度 0）和湿（湿度 7）两个方块：
湿的一块断水以后要连着 7 次不湿的随机刻才干，换成 Bedrock 每刻的概率就是 dryChance。
"""
from .GrowthRates import RICH_SOIL_BOOST_CHANCE, bedrockChance
from ..Data import Tags

WATER_RADIUS = 4                  # 水平 ±4，竖直 0 ~ +1（RichSoilFarmlandBlock.isNearWater）
MOISTURE_STEPS = 7                # 湿度 7 → 0 要这么多次不湿的随机刻

# 上面压了东西的沃土耕地变回沃土（JE RichSoilFarmlandBlock.canSurvive = FarmBlock.canSurvive || 上面是 StemGrownBlock，
# 活不住就在下一刻 turnToRichSoil）。FarmBlock.canSurvive：上面那一格 !isSolid()、或者是栅栏门（FenceGateBlock）、移动中的活塞。
# isSolid 是 BlockStateBase.calculateSolid：forceSolidOn 的算、forceSolidOff 的不算，别的看碰撞盒的包围盒——三边平均 ≥ 0.7291666…
# 或者高 ≥ 1 才算。这边拿引擎的 GetBlockCollision（BoardSupport.boxOf 换成这一格里的坐标）照这条算，forceSolid 的按名字另说。
SOLID_AVERAGE = 0.7291666666666666
SOLID_HEIGHT = 1.0
# 不算压住的：栅栏门（基岩版原版的叫 fence_gate / *_fence_gate；农夫乐事的绳栅栏门 JE 是 FenceGateBlock）、移动中的活塞、南瓜、西瓜
NOT_COVERING = frozenset(("arris:rope_fence_gate", "arris:rope_fence_gate_open", "minecraft:moving_block", "minecraft:pumpkin",
                          "minecraft:melon_block"))
# JE forceSolidOff（原版 1.20.1 Blocks.java）：怎样都不算实心
NEVER_SOLID = frozenset(("minecraft:ladder", "minecraft:snow_layer", "minecraft:end_rod", "minecraft:chorus_plant", "minecraft:azalea",
                         "minecraft:flowering_azalea", "minecraft:big_dripleaf"))
_COLORS = ("white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray", "light_gray", "cyan", "purple", "blue", "brown",
           "green", "red", "black")
# JE forceSolidOn：碰撞盒不够也算实心。原版 1.20.1 Blocks.java 里放得到耕地上面、基岩版的碰撞盒又不够的那些（栅栏、墙按碰撞盒就够；
# 告示牌、珊瑚另按名字认，见 _forcedSolid），农夫乐事的派、盛宴（JE 的 feastProperties / copy(CAKE)）
ALWAYS_SOLID = frozenset(("minecraft:web", "minecraft:cake", "minecraft:candle_cake", "minecraft:chain", "minecraft:lantern",
                          "minecraft:soul_lantern", "minecraft:bell", "minecraft:turtle_egg", "minecraft:conduit", "minecraft:bamboo",
                          "minecraft:bamboo_sapling", "minecraft:lightning_rod", "minecraft:pointed_dripstone", "minecraft:sculk_vein")
                         + tuple("minecraft:%s_candle_cake" % color for color in _COLORS)
                         + Tags.BLOCK_TAGS[Tags.PIES] + Tags.BLOCK_TAGS[Tags.FEASTS])


# 沃土 / 湿的沃土耕地下面倒挂的洞穴藤蔓（JE 标签 planted_from_below）：催熟就是结上发光浆果（CaveVines.performBonemeal）。
# 基岩版三个方块：没结果的 cave_vines（头、身都是它）、结了果的身、结了果的头，长度在 growing_plant_age 里
CAVE_VINES = "minecraft:cave_vines"
CAVE_VINES_BODY_BERRIES = "minecraft:cave_vines_body_with_berries"
CAVE_VINES_HEAD_BERRIES = "minecraft:cave_vines_head_with_berries"
CAVE_VINE_BLOCKS = (CAVE_VINES, CAVE_VINES_BODY_BERRIES, CAVE_VINES_HEAD_BERRIES)
VINE_AGE = "growing_plant_age"


def berriedVine(name, belowName):
    """沃土催熟下面的洞穴藤蔓 name（它下面一格是 belowName）：结上果以后换成的方块；不是没结果的洞穴藤蔓返回 None。
    基岩版 CaveVinesBlock::onFertilized（3.9 反编译）：下面一格还是洞穴藤蔓的换成"身"，不然是"头"；growing_plant_age 由调用方带过去。"""
    if name != CAVE_VINES:
        return None
    return CAVE_VINES_BODY_BERRIES if belowName in CAVE_VINE_BLOCKS else CAVE_VINES_HEAD_BERRIES


def _fenceGate(name):
    return name == "minecraft:fence_gate" or (name.startswith("minecraft:") and name.endswith("_fence_gate"))


def _forcedSolid(name):
    if name in ALWAYS_SOLID:
        return True
    local = name.split(":")[-1]
    # 告示牌（立着的、贴墙的、悬挂的，基岩版都叫 *sign）；失活的珊瑚（JE 的 dead_*_coral / _fan / _wall_fan / _block 都是 forceSolidOn）
    return name.startswith("minecraft:") and (local.endswith("sign") or (local.startswith("dead_") and "coral" in local))


def covers(name, box):
    """沃土耕地上面那一格是 name（方块名）、碰撞盒 box（BoardSupport.boxOf 的结果：这一格里的 (minX, minY, minZ, maxX, maxY, maxZ)，
    没有碰撞盒是空元组，没读到是 None）时，沃土耕地是不是被压住、要变回沃土。"""
    if name is None or name in NOT_COVERING or _fenceGate(name) or name in NEVER_SOLID:
        return False
    if _forcedSolid(name):
        return True
    if not box:
        return False
    sizes = (box[3] - box[0], box[4] - box[1], box[5] - box[2])
    return sum(sizes) / 3.0 >= SOLID_AVERAGE or sizes[1] >= SOLID_HEIGHT


def hydrationCells(pos):
    """耕地 pos 周围算"有水"的格子：水平 ±WATER_RADIUS、竖直 0 与 +1。"""
    x, y, z = pos
    for dx in range(-WATER_RADIUS, WATER_RADIUS + 1):
        for dz in range(-WATER_RADIUS, WATER_RADIUS + 1):
            for dy in (0, 1):
                yield (x + dx, y + dy, z + dz)


def boostChance():
    """Bedrock 每次随机刻沃土催熟上方作物的概率。"""
    return bedrockChance(RICH_SOIL_BOOST_CHANCE)


def dryChance():
    """湿润的沃土耕地在没有水的情况下，Bedrock 每次随机刻变干的概率。"""
    return bedrockChance(1.0, MOISTURE_STEPS)
