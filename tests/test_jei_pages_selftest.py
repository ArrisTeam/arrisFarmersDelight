# -*- coding: utf-8 -*-
# runner: both
"""JEI 几类的游戏内自检（Client/Debug/McdkJeiTest.mcdk_test_jei_pages / mcdk_test_jei_open）离线跑一遍：不是测查法（那在
test_jei_station_pages.py、test_jei_catalysts.py 这些），是保证自检代码没有拼写错误、对着照 arrisJei 查法的假注册表（tests/jeikit.Jei）答 ok——
旧版（没有新口）和新版（正式的催化剂、交出全部配方、说明页、堆肥页、物品列表到齐）两种都答 ok，登错了（少一类、在催化剂上按 U 打不开、
炉灶站点在时炉灶那一类还有蛋、营火上没挂炉灶、少了说明页、堆肥概率不对）答不 ok。
"""
from __future__ import print_function

import sys
import types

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
_quPackage = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs")
_quPackage.__path__ = []
_quClient = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Client")
_quClient.AllowCall = lambda fn: fn
_quClient.Listen = lambda name: (lambda fn: fn)
sys.modules[_quPackage.__name__], sys.modules[_quClient.__name__] = _quPackage, _quClient
Test = fdtest.load("Client.Debug.McdkJeiTest")
Options = fdtest.load("Shared.Rules.HandsOnOptions")
Mode = fdtest.load("Shared.Rules.HandsOnMode")
Farming = fdtest.load("Shared.Data.Farming")
SyncTables = fdtest.load("Shared.Rules.SyncTables")
Board = jeikit.load("BoardAssembly")
Client = jeikit.load("JeiClient")
NAMES = ("CookingPot", "CuttingBoard", "Skillet", "Stove", "Decomposition")
NEW = ("RECIPE_CATALYSTS", "ALL_RECIPES", "INGREDIENT_INFO", "COMPOSTING_RECIPES", "ITEM_LIST_READY")


def _registered(*flags):
    """照界面就绪那一刻登一遍（JeiClient：五类 + _extras）。"""
    registry = jeikit.Jei(*flags)
    jeikit.current["registry"] = registry
    for name in NAMES:
        getattr(jeikit.load(name), "Register%sRecipes" % name)()
    Client._extras()
    del SyncTables.WATCHERS[:]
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


def testTheSelfTestPassesOnAnOldAndOnANewArrisJei():
    for flags in ((), NEW):
        _registered(*flags)
        result = Test.mcdk_test_jei_pages()
        assert result["ok"] and result["installed"], (flags, result)
        assert sorted(result["categories"]) == sorted(Test.TYPES) and result["assemblyShown"] is False
        assert result["eggs"] == {"skillet": 1, "stove": 1}, "没有炉灶站点：照 JE 两类都有蛋"
        stove = result["categories"]["stove"]
        shown = ["arris:stove"] if flags else ["arris:stove", "arris:stove_extinguish"]     # 新版的栏里只有点着的；旧版按用途近似时熄着的也算
        assert sorted(stove["uses"]) == shown and set(stove["uses"].values()) == {stove["want"]}
        skillet = result["categories"]["skillet"]["uses"]
        assert sorted(skillet) == (["arris:skillet_item"] if flags else ["arris:skillet", "arris:skillet_item"])
        assert all(row["formal"] is bool(flags) for row in result["categories"].values())
        for name in ("campfire", "hidden", "info", "compost"):
            assert result[name]["available"] is bool(flags) and result[name]["ok"], (name, result[name])
        assert result["looks"] == {"available": True, "items": 5, "notHidden": [], "ok": True}, result["looks"]
    assert result["info"]["items"] == 25 and result["compost"]["entries"] == len(Farming.ComposterItemDict) and result["itemListReady"] is True


def testWithTheStationsOnTheStoveHasNoEggAndTheBoardHasTheAssemblyToo():
    for flags in ((), NEW):
        registry = _registered(*flags)
        with _Patched((Options, "stove", lambda: True), (Options, "cuttingBoard", lambda: True), (Mode, "linked", lambda: True)):
            Board._done["registered"] = False
            Board.RegisterBoardAssemblyRecipes(False)
            result = Test.mcdk_test_jei_pages()
            assert result["ok"], (flags, result)
            assert result["eggs"] == {"skillet": 1, "stove": 0} and result["categories"]["stove"]["want"] == result["categories"]["skillet"]["want"] - 1
            assert result["assemblyShown"] and result["categories"][Test.ASSEMBLY]["ok"]
            assert registry.openJeiItemRecipeUI(("arris:cutting_board", 0), "RecipesByInput")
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
    registry = _registered(*NEW)
    registry.unregisterRecipeCatalyst("arris:stove")
    result = Test.mcdk_test_jei_pages()
    assert not result["ok"] and result["categories"]["stove"]["notOpening"] == ["arris:stove"]
    assert result["campfire"]["missing"] == ["arris:stove"]
    registry = _registered(*NEW)
    registry.registerRecipeCatalyst("arris:skillet", "skillet")
    registry.registerRecipeCatalyst("arris:stove_extinguish", "campfire")
    result = Test.mcdk_test_jei_pages()
    assert not result["ok"] and result["hidden"]["shown"] == ["arris:skillet", "arris:stove_extinguish"], "放下的煎锅、熄着的炉灶进了栏"
    assert result["categories"]["skillet"]["ok"] and result["campfire"]["ok"], "只有 hidden 那一样不对"
    registry = _registered(*NEW)
    registry.info = [entry for entry in registry.info if "arris:straw" not in entry[0]]
    registry.compost[("arris:straw", 0)] = 99
    result = Test.mcdk_test_jei_pages()
    assert not result["ok"] and result["info"]["missing"] == ["arris:straw"] and result["compost"]["wrong"] == [repr(("arris:straw", 0))]
    registry = _registered(*NEW)
    registry.hiddenNames.discard("arris:egg_look_1")
    result = Test.mcdk_test_jei_pages()
    assert not result["ok"] and result["looks"]["notHidden"] == ["arris:egg_look_1"], "只用来显示的物品漏藏了一件"
    registry = _registered()
    registry.loaders[("stove", "result")] = registry.loaders[("skillet", "result")]
    with _Patched((Options, "stove", lambda: True)):
        result = Test.mcdk_test_jei_pages()
    assert not result["ok"] and result["eggs"]["stove"] == 1 and result["categories"]["stove"]["ok"], "只有蛋那一样不对"


def testOpeningAndWithoutJei():
    for flags in ((), NEW):
        registry = _registered(*flags)
        assert Test.mcdk_test_jei_open("arris:stove", "stove")["opened"] is True
        assert Test.mcdk_test_jei_open("test:nothing")["opened"] is False
        assert registry.opened == [("arris:stove", "RecipesByInput", "stove"), ("test:nothing", "RecipesByInput", None)]
    jeikit.current["registry"] = None
    assert Test.mcdk_test_jei_pages() == {"case": "jei_pages", "ok": True, "installed": False}
    assert Test.mcdk_test_jei_open()["ok"] is False


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
