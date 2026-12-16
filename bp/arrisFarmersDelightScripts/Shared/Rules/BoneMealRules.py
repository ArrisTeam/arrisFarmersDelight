# -*- coding: utf-8 -*-
"""BoneMealRules - 骨粉对本模组植物的效果，照 JE 的 BonemealableBlock 实现（双端，纯规则）

handles(name) → 骨粉对这个方块有没有说法（boneMeal 认得它）：不认得的（原版的、下游模组的）这一下不归农夫乐事（Server/Crops 不占交互冷却）
boneMeal(world, name, pos, rnd) → (valid, edits)
    valid  JE 的 isValidBonemealTarget：为真骨粉就用掉（isBonemealSuccess 没过也一样）；沃土的"催熟"同样走这里
    edits  要做的修改（FarmEdits），读的是修改前的世界
world 接口：nameAt(pos)、growthAt(pos)（蘑菇菌落的 arris:growth）、rawLightAt(pos)（JE 的原始亮度，估的）；rnd 要有 randint / random。

作物的增量（CropBlock.getBonemealAgeIncrease 是 nextInt(2, 5)）按 JE 年龄算，再按 CropGrowth.FAMILIES 换回 Bedrock 的方块：
    卷心菜 / 洋葱 / 小麦 / 胡萝卜 / 土豆   +2~5 个年龄；甜菜根、稻穗  nextInt(2, 5) / 3；火把花苗  +1
    budding 番茄    年龄轴 0-7（budding 0-3 接番茄 0-3）+1~4；地上和绳上的番茄  nextInt(2, 5) / 2，长不下就催上面的藤
    稻苗            年龄 +1~4，超过 3 就催上面的稻穗，没有稻穗、稻穗在那一格活得住（原始亮度 ≥ 8）就长出来
    南瓜 / 西瓜茎    没满龄才合法，+2~5 封顶 7；长到 7 当场再跑一次 JE 的随机刻（光照、公式、结瓜，见 Shared/Rules/Stems）
"""
from . import FarmEdits
from .ColonyRules import COLONY_BLOCKS, GROWTH_STATE, boneMealGrowth
from .CropGrowth import FAMILIES, maxAge, ageRange, stageOfAge, stageName, lastStage, splitStage
from .CropTick import VINE_PREFIX, canClimb, climbEdit, cropSpeed, isVine, tooDark
from .GrowthRates import vanillaChance
from .Stems import fruitEdits
from .WildSpread import WILD_CROPS, WILD_RICE, SANDY_SHRUB, wildBoneMeal

BASE_PREFIX = "arris:budding_tomatoes_stage"
BASE_FIRST_TOMATO_STAGE = 4          # 番茄苗那一族第 4 级（方块 arris:budding_tomatoes_stage3）起是番茄年龄 0（第 3 级是苗的年龄 3，CropGrowth）
TOMATO_MAX_AGE = 3
RICE_PREFIX = "arris:rice_stage"
RICE_SUPPORTING = "arris:rice_supporting"
PANICLE_PREFIX = "arris:rice_upper_crop_stage"
CLIMB_AFTER_GROWTH = 0.3             # TomatoBlock.performBonemeal：长了以后还有 30% 顺手往绳上爬


def _inc(kind, rnd):
    if kind == "slowAge" or kind == "panicle":
        return rnd.randint(2, 5) // 3
    if kind == "oneAge":
        return 1
    return rnd.randint(2, 5)


def _randomAge(prefix, stage, rnd):
    low, high = ageRange(prefix, stage)
    return rnd.randint(low, high) if high > low else low


def _ageCrop(prefix, stage, pos, kind, rnd):
    if stage >= lastStage(prefix):
        return False, []
    age = _randomAge(prefix, stage, rnd)
    newStage = stageOfAge(prefix, min(maxAge(prefix), age + _inc(kind, rnd)))
    return True, [FarmEdits.block(pos, stageName(prefix, newStage))]


# ---------------- 番茄 ----------------

def _tomatoAge(name):
    prefix, stage = splitStage(name)
    return stage if prefix == VINE_PREFIX else stage - BASE_FIRST_TOMATO_STAGE


def _tomatoName(onVine, age):
    return VINE_PREFIX + str(age) if onVine else stageName(BASE_PREFIX, BASE_FIRST_TOMATO_STAGE + age)


def isTomatoTarget(world, pos, name):
    """TomatoBlock.isValidBonemealTarget：没熟都行；熟了要上面两格以内有能爬的绳子（canClimb）或没熟的藤。"""
    if _tomatoAge(name) < TOMATO_MAX_AGE:
        return True
    for height in (1, 2):
        upName = world.nameAt(FarmEdits.above(pos, height))
        if canClimb(upName):
            return True
        if not isVine(upName):
            return False
        if _tomatoAge(upName) < TOMATO_MAX_AGE:
            return True
    return False


def _tomatoGrow(world, pos, name, rnd, edits):
    """TomatoBlock.performBonemeal（地上的和绳上的同一段逻辑）。"""
    onVine = isVine(name)
    newAge = _tomatoAge(name) + rnd.randint(2, 5) // 2
    if newAge <= TOMATO_MAX_AGE:
        edits.append(FarmEdits.block(pos, _tomatoName(onVine, newAge)))
        if rnd.random() < CLIMB_AFTER_GROWTH:
            _addClimb(world, pos, onVine, edits)
        return
    upPos = FarmEdits.above(pos)
    upName = world.nameAt(upPos)
    if canClimb(upName):
        _addClimb(world, pos, onVine, edits)
    elif isVine(upName) and isTomatoTarget(world, upPos, upName):
        _tomatoGrow(world, upPos, upName, rnd, edits)


def _addClimb(world, pos, onVine, edits):
    climb = climbEdit(world, pos, onVine)
    if climb is not None:
        edits.append(climb)


def _tomato(world, name, pos, rnd):
    prefix, stage = splitStage(name)
    if prefix == BASE_PREFIX and stage < BASE_FIRST_TOMATO_STAGE:
        # BuddingTomatoBlock：年龄轴 +1~4，超过 budding 的最大年龄就变成地上的番茄
        age = _randomAge(prefix, stage, rnd)
        newStage = stageOfAge(prefix, min(maxAge(prefix), age + rnd.randint(1, 4)))
        return True, [FarmEdits.block(pos, stageName(prefix, newStage))]
    if not isTomatoTarget(world, pos, name):
        return False, []
    edits = []
    _tomatoGrow(world, pos, name, rnd, edits)
    return True, edits


# ---------------- 稻米 ----------------

def _panicleRipe(name):
    prefix, stage = splitStage(name)
    return prefix == PANICLE_PREFIX and stage >= lastStage(prefix)


def _panicleEdits(name, pos, rnd):
    """RicePaniclesBlock（CropBlock）：+ nextInt(2, 5) / 3，也就是 0 或 1 个年龄。"""
    prefix, stage = splitStage(name)
    newStage = min(lastStage(prefix), stage + _inc("panicle", rnd))
    return [FarmEdits.block(pos, stageName(prefix, newStage))]


def _rice(world, name, pos, rnd):
    """RiceBlock：上面的稻穗已经熟了就不是合法目标；年龄 +1~4，超出的部分去催稻穗，还没有稻穗就长一个出来——
    要上面是空气、稻穗在那一格活得住（RiceBlock.performBonemeal 的 canSurvive）；长不出来骨粉照扣、什么都不变。"""
    upPos = FarmEdits.above(pos)
    upName = world.nameAt(upPos)
    hasPanicle = splitStage(upName)[0] == PANICLE_PREFIX
    if hasPanicle and _panicleRipe(upName):
        return False, []
    age = lastStage(RICE_PREFIX) if name == RICE_SUPPORTING else splitStage(name)[1]
    growth = min(age + rnd.randint(1, 4), 7)
    if growth <= lastStage(RICE_PREFIX):
        return True, [FarmEdits.block(pos, stageName(RICE_PREFIX, growth))]
    if hasPanicle:
        return True, _panicleEdits(upName, upPos, rnd)
    if upName == FarmEdits.AIR and not tooDark(PANICLE_PREFIX, 0, world.rawLightAt(upPos)):
        remaining = growth - lastStage(RICE_PREFIX) - 1
        return True, [FarmEdits.block(pos, RICE_SUPPORTING), FarmEdits.block(upPos, stageName(PANICLE_PREFIX, remaining))]
    return True, []


# ---------------- 南瓜 / 西瓜茎 ----------------

def _stem(world, prefix, stage, pos, rnd):
    """StemBlock.performBonemeal：年龄 + nextInt(2, 5) 封顶 7；到 7 就当场 randomTick 一次——原始亮度 ≥ 9、按公式掷中（JE 的一次随机刻，
    不换算），再挑方向结瓜（放得下才结）。没结出来就是满龄的茎。"""
    last = lastStage(prefix)
    if stage >= last:
        return False, []
    newStage = min(last, stage + rnd.randint(2, 5))
    grown = [FarmEdits.block(pos, stageName(prefix, newStage))]
    if newStage < last or world.rawLightAt(pos) < FAMILIES[prefix]["light"]:
        return True, grown
    if rnd.random() >= vanillaChance(cropSpeed(world, prefix, pos)):
        return True, grown
    return True, fruitEdits(world, prefix, pos, rnd) or grown


# ---------------- 入口 ----------------

def handles(name):
    """骨粉对这个方块有没有说法：本模组的作物、茎、番茄、稻、蘑菇菌落、野生作物（boneMeal 认得、会按 JE 判合法不合法的那些；
    熟了的也算——JE 里它不是合法目标，这一下什么都不发生，也不交给别的）。原版的、下游模组的方块是 False：boneMeal 对它们一律 (False, [])。"""
    if not name:
        return False
    return name in COLONY_BLOCKS or name in WILD_CROPS or name == WILD_RICE or name == SANDY_SHRUB or name == RICE_SUPPORTING \
        or splitStage(name)[0] is not None


def boneMeal(world, name, pos, rnd):
    if name in COLONY_BLOCKS:
        valid, growth = boneMealGrowth(world.growthAt(pos), rnd)
        return valid, ([FarmEdits.states(pos, {GROWTH_STATE: growth})] if valid else [])
    if name in WILD_CROPS or name == WILD_RICE or name == SANDY_SHRUB:
        return wildBoneMeal(world, name, pos, rnd)
    if name == RICE_SUPPORTING:
        return _rice(world, name, pos, rnd)
    prefix, stage = splitStage(name)
    if prefix is None:
        return False, []
    kind = FAMILIES[prefix]["bone"]
    if kind == "tomatoBase" or kind == "tomatoVine":
        return _tomato(world, name, pos, rnd)
    if kind == "rice":
        return _rice(world, name, pos, rnd)
    if kind == "stem":
        return _stem(world, prefix, stage, pos, rnd)
    if kind == "panicle":
        if _panicleRipe(name):
            return False, []
        return True, _panicleEdits(name, pos, rnd)
    return _ageCrop(prefix, stage, pos, kind, rnd)
