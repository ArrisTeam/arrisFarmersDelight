# -*- coding: utf-8 -*-
# runner: both
"""作物生长的游戏内自检（Server/Debug/McdkGrowthTest）离线跑一遍：不是测规则本身（那在 test_raw_light.py、test_farm_server_glue.py……），
是保证自检代码没有拼写错误、返回里的字段名和判定对得上文件头写的。假引擎是 tests/farmengine.py，再补上自检多用的几个接口。
"""
from __future__ import print_function

import fdtest
import farmengine

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, _PLAYER = farmengine.install(LEVEL)
FOOT = [20.5, 64.0, -30.5]
WORLD = {"dim": 0}


class _ServerApi(object):
    @staticmethod
    def GetPlayerList():
        return ["p1"]


ENGINE.compFactory.CreatePos = lambda target: type("Pos", (object,), {"GetFootPos": staticmethod(lambda: tuple(FOOT))})()
ENGINE.compFactory.CreateDimension = lambda target: type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: WORLD["dim"])})()
ENGINE.serverApi = _ServerApi()

SelfTest = fdtest.load("Server.Debug.McdkGrowthTest")


def _fresh(dim=0):
    LEVEL.__init__()
    WORLD["dim"] = dim
    LEVEL.put((20, 63, -31), "minecraft:grass_block", dim)        # 玩家脚下那一列最高的方块：上面一格露天
    return LEVEL


def testTheLightCheckPassesWhenTheReadingPlusTheDarkeningIsFifteen():
    level = _fresh()
    for time, raining, thundering, reading in ((6000, False, False, 15), (13000, False, False, 9), (18000, False, False, 4),
                                               (6000, True, False, 12), (6000, True, True, 10)):
        level.time, level.raining, level.thundering = time, raining, thundering
        level.light[(0, 20, 64, -31)] = reading
        result = SelfTest.mcdk_test_growth_light()
        assert result["ok"] is True, result
        assert result["cell"] == [20, 64, -31] and result["reading"] == reading and result["raw"] == 15, result
        assert result["reading_plus_darken"] == 15 and result["time_of_day"] == time, result
    level.time = 24000 * 2 + 13000
    level.raining = level.thundering = False
    level.light[(0, 20, 64, -31)] = 9
    result = SelfTest.mcdk_test_growth_light()
    assert result["ok"] is True and result["time"] == 24000 * 2 + 13000 and result["time_of_day"] == 13000, result


def testTheLightCheckFailsWhenTheEngineDarkensDifferently():
    level = _fresh()
    level.time = 18000
    level.light[(0, 20, 64, -31)] = 6                            # 引擎要是只压暗 9：对不上
    result = SelfTest.mcdk_test_growth_light()
    assert result["ok"] is False and result["darken"] == 11 and result["reading_plus_darken"] == 17, result


def testNoDarkeningInTheNether():
    level = _fresh(dim=1)
    level.time = 18000
    level.light[(1, 20, 64, -31)] = 4
    result = SelfTest.mcdk_test_growth_light()
    assert result["ok"] is True and result["raw"] == 4 and result["sky_light"] is False, result


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
