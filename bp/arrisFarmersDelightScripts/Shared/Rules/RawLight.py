# -*- coding: utf-8 -*-
"""RawLight - 引擎给的亮度（带昼夜、天气）估回 JE 的原始亮度 getRawBrightness（双端，纯规则）

JE 的作物看 ``level.getRawBrightness(pos, 0)``（LevelLightEngine.getRawBrightness）：方块光和天空光取大的那个，天空光是存着的 0–15，
**不随昼夜、天气变**，所以露天的作物夜里照长（作物要 ≥ 9，稻苗看上面一格 ≥ 6）。canSurvive 的"原始亮度 ≥ 8 或者看得到天"里，
看得到天（canSeeSky）是天空光满 15，那时原始亮度也是 15，所以这个条件就是"原始亮度 ≥ 8"。

网易给的亮度（随机刻事件的 brightness，GetBlockLightLevel 读到的是同一个数）是 max(方块光, 天空光 − 变暗量)，没有单独读天空光的接口；
变暗量和 Java 的 Level.updateSkyBrightness 算的 skyDarken 一样：白天 0，傍晚 12500 / 13000 / 13500 刻是 3 / 6 / 9，夜里 11，
天亮时倒着回来；正午下雨 3、打雷 5，夜里下雨还是 11；玻璃、树叶不挡天空光（2026-12-07 实机，3.10.0.467018，见 tests/test_raw_light.py 的实测表）。
所以 JE 的原始亮度估成 min(15, 引擎给的亮度 + 变暗量)，只在有天空光的维度加（下界、末地没有天空光，引擎给的就是方块光；别的维度按主世界）：
- 天空光占上风（天空光 − 变暗量 ≥ 方块光：露天、玻璃顶、树叶顶下面、屋檐下）时正好是原始亮度；变暗量是 0（白天、不下雨）时就是引擎给的那个数；
- 别的格子估高，最多高出变暗量：方块光 B、天空光 S 时估的是 max(min(15, B + 变暗量), S)，不会比 max(B, S) 低——夜里完全黑的格子估成 11、
  只有火把照着的地窖估成 15。所以"估出来不够"一定是真的不够（变暗量和引擎的一样时）；"够"夜里可能是估高了：这种格子在 JE 里作物不长也活不住，
  这边夜里照长，要等白天的随机刻才掉（CropTick）。
时刻和天气由调用的一端读（服务端 FarmWorld：CreateTime.GetTime、CreateWeather.IsRaining / IsThunder），这里只算。
"""
import math

MAX_LIGHT = 15
DAY_TICKS = 24000
NO_SKY_DIMENSIONS = (1, 2)          # 下界、末地：没有天空光


def timeOfDay(time):
    """DimensionType.timeOfDay：世界时间（刻，可以是从建档起的总刻数）→ 太阳转过的比例 0..1（正午 6000 刻是 0，午夜 18000 刻是 0.5）。"""
    phase = time / float(DAY_TICKS) - 0.25
    phase -= math.floor(phase)
    eased = 0.5 - math.cos(phase * math.pi) / 2.0
    return (phase * 2.0 + eased) / 3.0


def skyDarken(time, raining=False, thundering=False):
    """Level.updateSkyBrightness：这一刻天空光被压暗几级（0..11）。打雷照 Java 的 getThunderLevel 乘上下雨的程度：不下雨时打雷不算。"""
    rain = 1.0 if raining else 0.0
    thunder = (1.0 if thundering else 0.0) * rain
    rainFactor = 1.0 - rain * 5.0 / 16.0
    thunderFactor = 1.0 - thunder * 5.0 / 16.0
    daylight = 0.5 + 2.0 * max(-0.25, min(0.25, math.cos(timeOfDay(time) * math.pi * 2.0)))
    return int((1.0 - daylight * rainFactor * thunderFactor) * 11.0)


def hasSkyLight(dimensionId):
    return dimensionId not in NO_SKY_DIMENSIONS


def rawBrightness(light, darken, dimensionId):
    """引擎给的亮度 light → JE 的原始亮度（估的，见文件头）；darken 是这一刻的 skyDarken。"""
    if not hasSkyLight(dimensionId):
        return light
    return min(MAX_LIGHT, light + darken)
