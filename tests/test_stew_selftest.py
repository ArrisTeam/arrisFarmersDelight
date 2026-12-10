# -*- coding: utf-8 -*-
# runner: both
"""野生作物做迷之炖菜的游戏内自检（Server/Debug/McdkStewTest.mcdk_test_wild_stews）离线跑一遍：判据认得出附加值。
2026-12-10 主会话实机：三条都查得到，GetRecipesByInput 读回的成品是 {'item': 'minecraft:suspicious_stew', 'data': 7 / 4 / 12}
（洋葱 / 番茄 / 土豆），附加值读得回来，所以附加值也算进 ok；成品对了、附加值不对要报出来。下面的读回照那次的原样写。
"""
from __future__ import print_function

import fakeengine
import fdtest

world = fakeengine.install()
T = fdtest.load("Server.Debug.McdkStewTest")
READ = {}


def _recipe(crop, data):
    return [{"result": [{"item": "minecraft:suspicious_stew", "data": data}],
             "ingredients": [{"item": "minecraft:brown_mushroom", "data": 0}, {"item": "minecraft:red_mushroom", "data": 0},
                             {"item": "minecraft:bowl", "data": 0}, {"item": crop, "data": 0}]}]


world._Recipe = lambda target: {"GetRecipesByInput": lambda name, tag, aux=0, maxCount=-1: READ.get(name, [])}


def testTheMeasuredReadBackPasses():
    READ.clear()
    READ.update(dict((crop, _recipe(crop, aux)) for crop, aux in T.STEWS))
    result = T.mcdk_test_wild_stews()
    assert result["ok"] is True and result["problems"] == [], result
    assert result["data"] == {"arris:wild_onions": [7], "arris:wild_tomatoes": [4], "arris:wild_potatoes": [12]}, result


def testAWrongAuxValueOrNoRecipeIsReported():
    READ.clear()
    READ.update(dict((crop, _recipe(crop, aux)) for crop, aux in T.STEWS))
    READ["arris:wild_tomatoes"] = _recipe("arris:wild_tomatoes", 0)
    del READ["arris:wild_potatoes"]
    result = T.mcdk_test_wild_stews()
    assert result["ok"] is False and sorted(result["problems"]) == ["arris:wild_potatoes", "arris:wild_tomatoes"], result


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
