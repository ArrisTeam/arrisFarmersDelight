# -*- coding: utf-8 -*-
# runner: both
"""JEI 几类的游戏内自检（Client/Debug/McdkJeiTest.mcdk_test_jei_pages / mcdk_test_jei_open）离线跑一遍：不是测查法（那在
test_jei_station_pages.py、test_jei_board_assembly.py），是保证自检代码没有拼写错误、对着照 arrisJei 查法的假注册表答 ok，
登错了（少一类、在催化剂上按 U 查不到、炉灶站点在时炉灶那一类还有蛋）答不 ok。
"""
from __future__ import print_function

import sys

import jeikit
import fdtest

jeikit.install()
ENGINE = sys.modules[fdtest.SCRIPTS + ".Client.Engine"]
_fakeJei = ENGINE.clientApi.ImportModule


def _importModule(path):
    """引擎的 ImportModule：农夫乐事自己的模块照包路径取，arrisJei 用 jeikit 的假的。"""
    if path.startswith(fdtest.SCRIPTS + "."):
        return fdtest.load(path[len(fdtest.SCRIPTS) + 1:])
    return _fakeJei(path)


ENGINE.clientApi.ImportModule = staticmethod(_importModule)
Test = fdtest.load("Client.Debug.McdkJeiTest")
Options = fdtest.load("Shared.Rules.HandsOnOptions")
Mode = fdtest.load("Shared.Rules.HandsOnMode")
Board = jeikit.load("BoardAssembly")
NAMES = ("CookingPot", "CuttingBoard", "Skillet", "Stove", "Decomposition")


class FullRegistry(object):
    """照 arrisJei core/registry.py 的查法：每类两个方向的静态表 + 懒加载函数（不缓存的答了就不看静态的），
    getAllRecipeByInput 按登记的先后挨类问（JEI 里按 U 用的就是它）。"""

    def __init__(self):
        self.order, self.static, self.loaders, self.opened = [], {}, {}, []

    def registerRecipeType(self, name, *args):
        if name not in self.order:
            self.order.append(name)
        return True

    def getRecipeType(self, name):
        return name if name in self.order else None

    def _set(self, name, direction, item, found):
        if found:
            self.static[(name, direction, tuple(item[:2]))] = list(found)
        return bool(found)

    def setRecipeByResult(self, name, item, found):
        return self._set(name, "result", item, found)

    def setRecipeByInput(self, name, item, found):
        return self._set(name, "input", item, found)

    def setLazyLoaderByResult(self, name, loader, cache=True):
        self.loaders[(name, "result")] = (loader, cache)

    def setLazyLoaderByInput(self, name, loader, cache=True):
        self.loaders[(name, "input")] = (loader, cache)

    def _query(self, name, direction, item):
        if name not in self.order:
            return None
        static = self.static.get((name, direction, tuple(item[:2])), [])
        loader, cache = self.loaders.get((name, direction), (None, None))
        extra = list(loader((item[0], item[1], False, {})) or ()) if loader else []
        return extra if extra and not cache else static + extra

    def getRecipeByResult(self, name, item):
        return self._query(name, "result", item)

    def getRecipeByInput(self, name, item):
        return self._query(name, "input", item)

    def getAllRecipeByInput(self, item):
        found = ((name, self._query(name, "input", item)) for name in self.order)
        return dict((name, recipes) for name, recipes in found if recipes)

    def openJeiItemRecipeUI(self, item, mode="RecipesByResult", autoClose=False, recipeType=None):
        self.opened.append((item[0], mode, recipeType))
        return mode == "RecipesByInput" and bool(self.getAllRecipeByInput(item))


def _registered():
    registry = FullRegistry()
    jeikit.current["registry"] = registry
    for name in NAMES:
        getattr(jeikit.load(name), "Register%sRecipes" % name)()
    return registry


class _Patched(object):
    """临时换掉几个模块属性（联动、站点开关），出来时换回去。"""

    def __init__(self, *changes):
        self.changes, self.kept = changes, []

    def __enter__(self):
        for module, name, value in self.changes:
            self.kept.append((module, name, getattr(module, name)))
            setattr(module, name, value)

    def __exit__(self, *exc):
        for module, name, value in reversed(self.kept):
            setattr(module, name, value)


def testTheSelfTestPassesOnTheRealRegistrations():
    _registered()
    result = Test.mcdk_test_jei_pages()
    assert result["ok"] and result["installed"], result
    assert sorted(result["categories"]) == sorted(Test.TYPES) and result["assemblyShown"] is False
    assert result["eggs"] == {"skillet": 1, "stove": 1}, "没有炉灶站点：照 JE 两类都有蛋"
    stove = result["categories"]["stove"]
    assert sorted(stove["uses"]) == ["arris:stove", "arris:stove_extinguish"] and set(stove["uses"].values()) == {stove["want"]}
    assert result["categories"]["skillet"]["uses"] == {"arris:skillet_item": stove["want"], "arris:skillet": stove["want"]}


def testWithTheStationsOnTheStoveHasNoEggAndTheBoardOpensTheAssemblyToo():
    registry = _registered()
    with _Patched((Options, "stove", lambda: True), (Options, "cuttingBoard", lambda: True), (Mode, "linked", lambda: True)):
        Board._done["registered"] = False
        Board.RegisterBoardAssemblyRecipes(False)
        result = Test.mcdk_test_jei_pages()
        assert result["ok"], result
        assert result["eggs"] == {"skillet": 1, "stove": 0} and result["categories"]["stove"]["want"] == result["categories"]["skillet"]["want"] - 1
        assert result["assemblyShown"] and result["categories"][Test.ASSEMBLY]["ok"]
        assert {"cutting_board", Test.ASSEMBLY} <= set(registry.getAllRecipeByInput(("arris:cutting_board", 0))), "在砧板上按 U：两类都有"
    Board._done["registered"] = False


def testAWrongRegistrationIsReported():
    registry = _registered()
    registry.order.remove("skillet")
    result = Test.mcdk_test_jei_pages()
    assert not result["ok"] and result["categories"]["skillet"] == {"registered": False, "ok": False}
    registry = _registered()
    registry.loaders[("stove", "input")] = (lambda item: [], False)
    stove = Test.mcdk_test_jei_pages()["categories"]["stove"]
    assert not stove["ok"] and stove["uses"]["arris:stove"] == 0 and "arris:stove" in stove["notOpening"]
    registry = _registered()
    registry.loaders[("stove", "result")] = registry.loaders[("skillet", "result")]
    with _Patched((Options, "stove", lambda: True)):
        result = Test.mcdk_test_jei_pages()
    assert not result["ok"] and result["eggs"]["stove"] == 1 and result["categories"]["stove"]["ok"], "只有蛋那一样不对"


def testOpeningAndWithoutJei():
    registry = _registered()
    assert Test.mcdk_test_jei_open("arris:stove", "stove")["opened"] is True
    assert Test.mcdk_test_jei_open("test:nothing")["opened"] is False
    assert registry.opened == [("arris:stove", "RecipesByInput", "stove"), ("test:nothing", "RecipesByInput", None)]
    jeikit.current["registry"] = None
    assert Test.mcdk_test_jei_pages() == {"case": "jei_pages", "ok": True, "installed": False}
    assert Test.mcdk_test_jei_open()["ok"] is False


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
