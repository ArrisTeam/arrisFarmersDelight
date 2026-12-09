# -*- coding: utf-8 -*-
"""CropTick - 作物随机刻的生长规则：脚下耕地的公式、长一级的概率、稻苗长穗、番茄沿绳子往上爬（双端，纯规则）

world 是个只读接口（引擎里是 Server/FarmWorld.py，测试里是假世界）：
    nameAt(pos)      方块名（没加载按空气）
    moistureAt(pos)  原版耕地 minecraft:farmland 的湿润度 0-7
概率的来龙去脉见 GrowthRates、阶段表见 CropGrowth；randomTick 返回要做的修改（FarmEdits）。
light 是这一族作物看的那一格 JE 的原始亮度（服务端从引擎给的亮度估回来，Shared/Rules/RawLight：会估高、不会估低）。
活不住（tooDark：JE 的 canSurvive 要原始亮度 ≥ 8）的在随机刻里带掉落打掉；JE 是在邻居更新时判（updateShape → canSurvive），
这边没有每次邻居更新都读光，挪到随机刻。种下时也判（Server/Crops、RichSoil）。
"""
from . import FarmEdits, ItemTags, Stems
from .CropGrowth import FAMILIES, SOIL, splitStage, stageName, lastStage, isFamilyBlock
from .GrowthRates import growthSpeed, vanillaChance, bedrockChance, bedrockChanceOf, RICE_CHANCE
from ..Data import Tags

FARMLAND = "minecraft:farmland"
RICH_FARMLAND = "arris:rich_soil_farmland"
RICH_FARMLAND_MOIST = "arris:rich_soil_farmland_moist"
ROPE = "arris:rope"
# 番茄藤能爬的绳子：这张名单 ∪ 方块标签 farmersdelight:ropes（JE TomatoBlock.canClimbBlock，配置 enableTomatoVineClimbingTaggedRopes 缺省开）。
# 藤没了放回去的还是本包的绳子（JE 的 defaultTomatoVineRope，TomatoVine.ROPE）
ROPES = (ROPE,)
RICE_PREFIX = "arris:rice_stage"
RICE_SUPPORTING = "arris:rice_supporting"
PANICLE_PREFIX = "arris:rice_upper_crop_stage"
PANICLE_FIRST = PANICLE_PREFIX + "0"
VINE_PREFIX = "arris:tomatoes_vine_stage"
VINE_FIRST = VINE_PREFIX + "0"
# 地上那株往上最多挂 3 节藤：TomatoBlock.climbRopeAbove 的 vineHeight（这节藤下面连着几节藤再加 1，地上那株算 1）要 < 3 才再长
MAX_VINES = 3


def isRiceLower(name):
    return name == RICE_SUPPORTING or isFamilyBlock(name, RICE_PREFIX)


def isVine(name):
    return isFamilyBlock(name, VINE_PREFIX)


def _soilValue(world, mode, cell):
    name = world.nameAt(cell)
    if mode == "rice" and isRiceLower(name):
        # 稻穗脚下的稻苗养得了它（RicePaniclesBlock.mayPlaceOn），不算"肥沃"；稻穗是 CROP 类，同一层的耕地也照下面记（Block.canSustainPlant）
        return 1.0
    if name == FARMLAND:
        return 3.0 if world.moistureAt(cell) > 0 else 1.0
    if name == RICH_FARMLAND_MOIST:
        return 3.0
    if name == RICH_FARMLAND:
        return 1.0
    return 0.0


def cropSpeed(world, prefix, pos):
    """CropBlock.getGrowthSpeed：pos 是作物的位置，读脚下 3×3 和四边四角有没有同种作物（这一族的 rowStages 那几级、kin 里的原版方块）。"""
    spec = FAMILIES[prefix]
    mode = spec.get("speed", "farmland")
    rowStages = spec.get("rowStages")
    kin = spec.get("kin", ())
    x, y, z = pos
    center = 0.0
    ring = []
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            value = _soilValue(world, mode, (x + dx, y - 1, z + dz))
            if dx == 0 and dz == 0:
                center = value
            else:
                ring.append(value)

    def same(dx, dz):
        name = world.nameAt((x + dx, y, z + dz))
        return name in kin or isFamilyBlock(name, prefix, rowStages)

    eastWest = same(-1, 0) or same(1, 0)
    northSouth = same(0, -1) or same(0, 1)
    diagonal = same(-1, -1) or same(1, -1) or same(1, 1) or same(-1, 1)
    return growthSpeed(center, ring, eastWest, northSouth, diagonal)


def _usesSoil(rate):
    return rate == SOIL or isinstance(rate, tuple)


def _jeRate(rate, vanilla):
    if rate == SOIL:
        return vanilla
    if isinstance(rate, tuple):
        return vanilla * rate[1]
    return rate


def growChance(world, prefix, stage, pos):
    """这一级方块每次随机刻（已经光照够了）长到下一级的概率，Bedrock 的；已经是最后一级返回 0。"""
    spec = FAMILIES[prefix]
    starts = spec["starts"]
    if stage + 1 >= len(starts):
        return 0.0
    rates = spec["rates"][starts[stage]:starts[stage + 1]]
    vanilla = None
    if any(_usesSoil(rate) for rate in rates):
        vanilla = vanillaChance(cropSpeed(world, prefix, pos))
    return bedrockChanceOf([_jeRate(rate, vanilla) for rate in rates])


def canClimb(name):
    """TomatoBlock.canClimbBlock：番茄藤能爬上这个方块（ROPES ∪ 标签 farmersdelight:ropes）。"""
    return ItemTags.blockListed(name, ROPES, Tags.ROPES)


def climbEdit(world, pos, isVineBlock):
    """TomatoBlock.climbRopeAbove：上面是能爬的绳子（canClimb）就在那一格长一节藤。pos 是地上那株（isVineBlock 假）或一节藤（真）。"""
    top = FarmEdits.above(pos)
    if not canClimb(world.nameAt(top)):
        return None
    hanging = 0
    if isVineBlock:
        while isVine(world.nameAt(FarmEdits.below(pos, hanging + 1))):
            hanging += 1
    if hanging + 1 < MAX_VINES:
        return FarmEdits.block(top, VINE_FIRST)
    return None


def tooDark(prefix, stage, light):
    """JE 的 canSurvive 看光的那一半：原始亮度 < 8 活不住、种不下（看得到天时原始亮度是 15，不用另看）。
    稻苗不看光（RiceBlock.canSurvive 只看脚下和水）；开了花的火把花（JE 是另一种方块 TORCHFLOWER）不看。"""
    spec = FAMILIES[prefix]
    survive = spec.get("survive")
    if survive is None or light >= survive:
        return False
    stages = spec.get("surviveStages")
    return stages is None or stage in stages


def _riceHead(world, pos, light, rnd):
    """稻苗长到头以后每次随机刻有机会长出稻穗（RiceBlock.tick）：上面是空气、稻穗在那一格活得住（light 是上面那一格的原始亮度）时，
    下半变成 rice_supporting。"""
    if world.nameAt(FarmEdits.above(pos)) != FarmEdits.AIR or tooDark(PANICLE_PREFIX, 0, light):
        return []
    if rnd.random() >= bedrockChance(RICE_CHANCE):
        return []
    return [FarmEdits.block(pos, RICE_SUPPORTING), FarmEdits.block(FarmEdits.above(pos), PANICLE_FIRST)]


def _stemFruit(world, prefix, pos, rnd):
    """满龄的南瓜 / 西瓜茎（StemBlock.randomTick 的 else 那一支）：和长一龄同一个公式掷一次，成了就挑个方向结瓜（Stems.fruitEdits）。"""
    if rnd.random() >= bedrockChance(vanillaChance(cropSpeed(world, prefix, pos))):
        return []
    return Stems.fruitEdits(world, prefix, pos, rnd)


def randomTick(world, blockName, pos, light, rnd):
    """一次随机刻：返回要做的修改。活不住的打掉；不认识的方块、光照不够、已经长到头的什么都不做。"""
    prefix, stage = splitStage(blockName)
    if prefix is None:
        return []
    if tooDark(prefix, stage, light):
        return [FarmEdits.destroy(pos)]
    spec = FAMILIES[prefix]
    if light < spec["light"]:
        return []
    if spec["kind"] == "rice" and stage == lastStage(prefix):
        return _riceHead(world, pos, light, rnd)
    if spec["kind"] == "stem" and stage == lastStage(prefix):
        return _stemFruit(world, prefix, pos, rnd)
    edits = []
    chance = growChance(world, prefix, stage, pos)
    if chance > 0 and rnd.random() < chance:
        edits.append(FarmEdits.block(pos, stageName(prefix, stage + 1)))
    climbFrom = spec.get("climbFrom")
    if climbFrom is not None and stage >= climbFrom:
        climb = climbEdit(world, pos, spec["kind"] == "tomatoVine")
        if climb is not None:
            edits.append(climb)
    return edits
