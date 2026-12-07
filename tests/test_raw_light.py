# -*- coding: utf-8 -*-
# runner: both
"""夜里的亮度（Shared/Rules/RawLight.py）：引擎给的亮度 + Java 的 skyDarken 估回 JE 的原始亮度 getRawBrightness。

MEASURED 是 2026-12-07 在游戏里量的（3.10.0.467018，单机，只加载农夫乐事）：天上摆了七块 8×8 的成熟洋葱（随机刻事件按块计数），
/time set 到各个时刻、/weather 换天气，每个阶段记下随机刻事件的 brightness 出现了几次。七块地：
    open     露天（夜里靠 torch 那一边的几格读到 5、6：torch 的火把隔 8 格漏过来一点方块光）
    torch    露天，地里插着九根火把
    roof     头顶 3 格高一层石板，四面敞开（天空光从侧面照进来）；旁边那块 torch 的火把隔 7–8 格漏过来一点方块光
    box      石盒（测的时候盒子底下漏光，表里留着、不拿来比）
    glass    头顶一层玻璃，四面围墙
    leaves   头顶一层橡树叶，四面围墙
    boxtorch 石盒里插火把（天空光照不进去，只有方块光）
JE 的原始亮度不随昼夜、天气变：前四种和玻璃、树叶都看得到天，原始亮度 15；boxtorch 是方块光 12–13；roof 是白天读到的那几个数（9–12）。
"""
from __future__ import print_function

import fdtest

RawLight = fdtest.load("Shared.Rules.RawLight")

# 阶段（时刻, 天气）→ {块: {引擎给的亮度: 随机刻次数}}
MEASURED = {
    (6000, None): {"open": {15: 35}, "torch": {15: 28}, "roof": {10: 13, 11: 21, 12: 16, 9: 4}, "box": {10: 20, 7: 2, 8: 14, 9: 11},
                   "glass": {15: 40}, "leaves": {15: 33}, "boxtorch": {12: 12, 13: 14}},
    (11500, None): {"open": {15: 28}, "torch": {15: 30}, "roof": {10: 3, 11: 6, 12: 12, 9: 3}, "box": {10: 8, 8: 5, 9: 13},
                    "glass": {15: 30}, "leaves": {15: 39}, "boxtorch": {12: 9, 13: 20}},
    (12000, None): {"open": {15: 42}, "torch": {15: 31}, "roof": {10: 4, 11: 8, 12: 10, 9: 2}, "box": {10: 12, 7: 2, 8: 3, 9: 12},
                    "glass": {15: 40}, "leaves": {15: 37}, "boxtorch": {12: 12, 13: 10}},
    (12500, None): {"open": {12: 34}, "torch": {12: 15, 13: 15}, "roof": {6: 2, 7: 11, 8: 15, 9: 15}, "box": {4: 2, 5: 8, 6: 14, 7: 17},
                    "glass": {12: 34}, "leaves": {12: 32}, "boxtorch": {12: 13, 13: 15}},
    (13000, None): {"open": {9: 28}, "torch": {12: 12, 13: 19}, "roof": {3: 2, 4: 9, 5: 7, 6: 15, 7: 2}, "box": {1: 3, 2: 8, 3: 12, 4: 18},
                    "glass": {9: 33}, "leaves": {9: 34}, "boxtorch": {12: 16, 13: 13}},
    (13500, None): {"open": {6: 39}, "torch": {12: 9, 13: 17}, "roof": {1: 4, 2: 6, 3: 9, 4: 5, 5: 2, 6: 3, 7: 2}, "box": {0: 22, 1: 16},
                    "glass": {6: 32}, "leaves": {6: 38}, "boxtorch": {12: 12, 13: 15}},
    (14000, None): {"open": {4: 36, 5: 2, 6: 2}, "torch": {12: 12, 13: 19}, "roof": {0: 3, 1: 10, 2: 12, 3: 3, 4: 4, 5: 3, 6: 7, 7: 3},
                    "box": {0: 34}, "glass": {4: 38}, "leaves": {4: 39}, "boxtorch": {12: 15, 13: 15}},
    (18000, None): {"open": {4: 23, 5: 5, 6: 1}, "torch": {12: 13, 13: 6}, "roof": {0: 1, 1: 5, 2: 9, 3: 9, 4: 6, 5: 2, 6: 4, 7: 2},
                    "box": {0: 40}, "glass": {4: 34}, "leaves": {4: 39}, "boxtorch": {12: 15, 13: 11}},
    (22000, None): {"open": {4: 28, 5: 2, 6: 1}, "torch": {12: 12, 13: 11}, "roof": {0: 1, 1: 15, 2: 5, 3: 1, 4: 8, 5: 3, 6: 5, 7: 2},
                    "box": {0: 29}, "glass": {4: 39}, "leaves": {4: 32}, "boxtorch": {12: 16, 13: 18}},
    (22500, None): {"open": {6: 28}, "torch": {12: 15, 13: 19}, "roof": {1: 2, 2: 7, 3: 8, 4: 5, 5: 7, 6: 9, 7: 2}, "box": {0: 23, 1: 18},
                    "glass": {6: 30}, "leaves": {6: 36}, "boxtorch": {12: 15, 13: 14}},
    (23000, None): {"open": {9: 34}, "torch": {12: 14, 13: 11}, "roof": {4: 5, 5: 10, 6: 22}, "box": {1: 3, 2: 6, 3: 8, 4: 15},
                    "glass": {9: 26}, "leaves": {9: 35}, "boxtorch": {12: 14, 13: 14}},
    (23500, None): {"open": {12: 25}, "torch": {12: 19, 13: 16}, "roof": {6: 1, 7: 4, 8: 5, 9: 8}, "box": {5: 4, 6: 6, 7: 13},
                    "glass": {12: 32}, "leaves": {12: 38}, "boxtorch": {12: 9, 13: 11}},
    (0, None): {"open": {15: 24}, "torch": {15: 27}, "roof": {10: 5, 11: 7, 12: 21, 9: 2}, "box": {10: 22, 8: 5, 9: 13},
                "glass": {15: 30}, "leaves": {15: 39}, "boxtorch": {12: 11, 13: 11}},
    (6000, "rain"): {"open": {12: 38}, "torch": {12: 16, 13: 18}, "roof": {6: 2, 7: 5, 8: 14, 9: 13}, "box": {4: 2, 5: 3, 6: 6, 7: 10},
                     "glass": {12: 30}, "leaves": {12: 29}, "boxtorch": {12: 14, 13: 18}},
    (18000, "rain"): {"open": {4: 35, 5: 7, 6: 1}, "torch": {12: 11, 13: 12}, "roof": {0: 3, 1: 8, 2: 3, 3: 6, 4: 2, 5: 2, 6: 6, 7: 3},
                      "box": {0: 38}, "glass": {4: 25}, "leaves": {4: 25}, "boxtorch": {12: 5, 13: 15}},
    (6000, "thunder"): {"open": {10: 33}, "torch": {12: 12, 13: 10}, "roof": {5: 6, 6: 10, 7: 17}, "box": {2: 3, 3: 1, 4: 10, 5: 13},
                        "glass": {10: 37}, "leaves": {10: 25}, "boxtorch": {12: 14, 13: 23}},
}
# 同一次量的 GetBlockLightLevel（露天块里两格，读到的和随机刻事件的 brightness 一样）：各阶段 open 那一格
OPEN_READING = {6000: 15, 11500: 15, 12000: 15, 12500: 12, 13000: 9, 13500: 6, 14000: 4, 18000: 4, 22000: 4, 22500: 6, 23000: 9,
                23500: 12, 0: 15}
SKY = ("open", "glass", "leaves")            # 看得到天：JE 的原始亮度 15
WALLED = ("glass", "leaves")                 # 看得到天、四面围墙挡着别处的火把：引擎给的亮度全是 15 − 变暗量
NOON, MIDNIGHT = 6000, 18000


def _darken(phase):
    time, weather = phase
    return RawLight.skyDarken(time, weather in ("rain", "thunder"), weather == "thunder")


def testDarkeningAtTheMeasuredTimes():
    # 主会话手算过 12500 / 13000 / 13500 / 14000 四个点；整张表：0–12000 是 0，夜里封顶 11，天亮时倒着回来
    expected = {0: 0, 6000: 0, 11500: 0, 12000: 0, 12500: 3, 13000: 6, 13500: 9, 14000: 11, 18000: 11, 22000: 11,
                22500: 9, 23000: 6, 23500: 3, 24000: 0}
    for time, darken in sorted(expected.items()):
        assert RawLight.skyDarken(time) == darken, (time, RawLight.skyDarken(time), darken)
    for time, reading in sorted(OPEN_READING.items()):
        assert reading + RawLight.skyDarken(time) == RawLight.MAX_LIGHT, time


def testDarkeningWithWeather():
    assert RawLight.skyDarken(NOON, raining=True) == 3
    assert RawLight.skyDarken(NOON, raining=True, thundering=True) == 5
    assert RawLight.skyDarken(MIDNIGHT, raining=True) == 11
    assert RawLight.skyDarken(MIDNIGHT, raining=True, thundering=True) == 11
    # Java 的 getThunderLevel 乘了 getRainLevel：不下雨时打雷不算
    assert RawLight.skyDarken(NOON, raining=False, thundering=True) == 0


def testTheWorldTimeIsTakenModuloADay():
    # GetTime 给的是从建档起的总刻数（官方文档）：换天不影响
    for days in (1, 5, 123):
        for time in (0, 6000, 12500, 13000, 13500, 18000, 23500):
            assert RawLight.skyDarken(days * RawLight.DAY_TICKS + time) == RawLight.skyDarken(time), (days, time)


def testEveryOpenSkyReadingPlusTheDarkeningIsFifteen():
    # 玻璃顶、树叶顶下面：每一个阶段、每一次随机刻都是 15 − 变暗量（引擎的变暗量和 Java 的公式一样）；
    # 露天那块边上有隔壁漏过来的一点方块光，最小的那个读数是 15 − 变暗量
    for phase, patches in sorted(MEASURED.items(), key=lambda item: (item[0][0], item[0][1] or "")):
        darken = _darken(phase)
        for patch in WALLED:
            for reading in patches[patch]:
                assert reading + darken == RawLight.MAX_LIGHT, (phase, patch, reading, darken)
        assert min(patches["open"]) + darken == RawLight.MAX_LIGHT, (phase, sorted(patches["open"]), darken)


def testOpenSkyCropsAreFifteenAtAnyTimeAsInJe():
    # JE 露天恒 15（夜里照长）：估回来的原始亮度也都是 15，插着火把的露天地也是
    for phase, patches in MEASURED.items():
        darken = _darken(phase)
        for patch in SKY + ("torch",):
            for reading in patches[patch]:
                assert RawLight.rawBrightness(reading, darken, 0) == RawLight.MAX_LIGHT, (phase, patch, reading)


def testTheEstimateNeverFallsBelowTheDaylightReading():
    # 不会估低：天空光照不进去的 boxtorch、只有侧面天空光的 roof，每个阶段估出来的最小值都不比正午晴天（变暗量 0，读到的就是原始亮度）的最小值低
    for patch in ("roof", "boxtorch"):
        daylight = min(MEASURED[(NOON, None)][patch])
        for phase, patches in MEASURED.items():
            darken = _darken(phase)
            estimate = min(RawLight.rawBrightness(reading, darken, 0) for reading in patches[patch])
            assert estimate >= daylight, (phase, patch, estimate, daylight)


def testTheEstimateIsExactWhereSkyLightStillWins():
    # 傍晚 12500（变暗量 3）屋檐下读到 6–9，估回来 9–12，正好是白天读到的那几个数；石盒里的火把（只有方块光）夜里估成 15：这是会估高的那一种
    roofAtDusk = MEASURED[(12500, None)]["roof"]
    assert sorted(set(RawLight.rawBrightness(r, 3, 0) for r in roofAtDusk)) == sorted(MEASURED[(NOON, None)]["roof"])
    assert all(RawLight.rawBrightness(r, 11, 0) == 15 for r in MEASURED[(MIDNIGHT, None)]["boxtorch"])
    assert RawLight.rawBrightness(0, 11, 0) == 11          # 夜里完全黑的格子估成 11（JE 是 0）


def testNoSkyLightInTheNetherAndTheEnd():
    for dimension in (1, 2):
        assert not RawLight.hasSkyLight(dimension)
        assert RawLight.rawBrightness(4, 11, dimension) == 4
    for dimension in (0, 3, 7):                                # 别的维度按主世界
        assert RawLight.hasSkyLight(dimension)
        assert RawLight.rawBrightness(4, 11, dimension) == 15


def testTimeOfDayFollowsJava():
    # DimensionType.timeOfDay：正午 0、午夜 0.5、整天一圈
    assert abs(RawLight.timeOfDay(NOON)) < 1e-12
    assert abs(RawLight.timeOfDay(MIDNIGHT) - 0.5) < 1e-12
    assert abs(RawLight.timeOfDay(0) - RawLight.timeOfDay(RawLight.DAY_TICKS)) < 1e-12
    assert 0.0 <= RawLight.timeOfDay(5999) < 1.0


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
