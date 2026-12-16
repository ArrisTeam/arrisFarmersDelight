# -*- coding: utf-8 -*-
# runner: both
"""厨锅按配方记经验（Server/Helpers/PotUsed.py，经 Helpers/PotContainer 的 addUsed / rollExperience / pendingExperience / forgetExperience）。

JE 的 CookingPotBlockEntity 按配方 id 记用过的配方（usedRecipeTracker），给经验时按那条配方的 experience（awardUsedRecipes：按 id 找不到的不给）。
- 煮的时候知道是配方表哪一行：按那一行的 id 记进 potUsedRecipes（主包自带的、ext 登记的是写着的 Id；兼容入口追加、没写 Id 的是派生的 legacy: id），
  键是 str、值是 int；同一个成品两条配方经验不一样时按真用的那条给（玉米乐事的玉米面包填馅南瓜 0.5，主包原配方 2.0）；
- 给经验时按 id 找那一行：覆盖过的按覆盖以后的、删了的（墓碑）照它自己的、找不到的给 0；
- 旧存档的 potUsed（按成品）照旧按同成品第一条活配方；两个键都清。
"""
from __future__ import print_function

import copy
import random as realRandom

import fakeengine
import fdtest

world = fakeengine.install()
PotUsed = fdtest.load("Server.Helpers.PotUsed")
PotContainer = fdtest.load("Server.Helpers.PotContainer")
Pot = fdtest.load("Shared.Data.CookingPotRecipes")
CookingPot = fdtest.load("Shared.Rules.CookingPot")
RecipeIds = fdtest.load("Api.ExtensionApi.RecipeIds")
RECIPES = fdtest.load("Api.ExtensionApi.Facade").getExtensionApi("server").recipes

SAUCE, PUMPKIN = "arris:tomato_sauce", "arris:stuffed_pumpkin_block_stage0"
SAUCE_ID, PUMPKIN_ID = "farmersdelight:cooking/tomato_sauce", "farmersdelight:cooking/stuffed_pumpkin_block"
CORN_PUMPKIN = "corndelight:cooking/cornbread_stuffed_pumpkin"


class _Data(object):
    """方块实体数据：缺键读到 None；读写都拷贝（引擎的缓存只有整体赋值才会存档）。"""

    def __init__(self):
        self.d = {}

    def __getitem__(self, key):
        return copy.deepcopy(self.d.get(key))

    def __setitem__(self, key, value):
        self.d[key] = copy.deepcopy(value)


class _Rows(object):
    """进去时记下配方表（行对象和内容），出来时原样放回。"""

    def __enter__(self):
        self.rows = [(row, dict(row)) for row in Pot.CookingPotRecipeList]
        return self

    def __exit__(self, *exc):
        Pot.CookingPotRecipeList[:] = [row for row, _ in self.rows]
        for row, fields in self.rows:
            row.clear()
            row.update(fields)
        CookingPot.rebuildIndex()
        return False


def _row(recipeId):
    return RecipeIds.cookingIds(Pot.CookingPotRecipeList).index(recipeId)


def _cornPumpkin(experience):
    return {"type": "farmersdelight:cooking", "ingredients": [{"item": "corndelight:cornbread"}, {"item": "minecraft:pumpkin"}],
            "result": {"item": PUMPKIN}, "container": {"item": "minecraft:pumpkin"}, "experience": experience, "cookingtime": 400}


def testAServingIsRememberedByTheRecipeItWasCookedByAndTheKeysArePlainStrings():
    data = _Data()
    PotContainer.addUsed(data, u"arris:tomato_sauce", 2, _row(SAUCE_ID))
    PotContainer.addUsed(data, SAUCE, 1, _row(SAUCE_ID))
    assert data["potUsedRecipes"] == {SAUCE_ID: 3} and data["potUsed"] is None
    assert [type(key) for key in data["potUsedRecipes"]] == [str] and [type(value) for value in data["potUsedRecipes"].values()] == [int]
    assert abs(PotContainer.pendingExperience(data) - 3 * 0.35) < 1e-9
    PotContainer.addUsed(data, SAUCE, 2)                                       # 不知道是哪一行：照旧按成品记
    assert data["potUsed"] == {SAUCE: 2} and abs(PotContainer.pendingExperience(data) - 5 * 0.35) < 1e-9
    data["potUsedRecipes"] = dict([(u"farmersdelight:cooking/tomato_sauce", 1)])          # 存档里读回来的 unicode 键
    PotContainer.addUsed(data, SAUCE, 1, _row(SAUCE_ID))
    assert data["potUsedRecipes"] == {SAUCE_ID: 2} and [type(key) for key in data["potUsedRecipes"]] == [str]
    for index in (None, -1, len(Pot.CookingPotRecipeList), "3", 2.0):
        assert PotUsed.recipeIdOf(index) is None, index
    PotContainer.forgetExperience(data)
    assert (data["potUsed"], data["potUsedRecipes"]) == (None, None) and PotContainer.pendingExperience(data) == 0


def testTwoRecipesForTheSameDishGiveTheExperienceOfTheOneThatWasCooked():
    """同一个成品两条配方：主包的填馅南瓜 2.0，下游登记的玉米面包填馅南瓜 0.5（玉米乐事 P10）。以前都按第一条活的（2.0）给。"""
    with _Rows():
        assert RECIPES.registerFromJson(_cornPumpkin(0.5), CORN_PUMPKIN)["ok"]
        data = _Data()
        PotContainer.addUsed(data, PUMPKIN, 3, _row(CORN_PUMPKIN))
        assert data["potUsedRecipes"] == {CORN_PUMPKIN: 3} and abs(PotContainer.pendingExperience(data) - 1.5) < 1e-9
        PotContainer.addUsed(data, PUMPKIN, 1, _row(PUMPKIN_ID))
        assert abs(PotContainer.pendingExperience(data) - 3.5) < 1e-9, "两条各按各的"
        PotContainer.random = _Fixed(0.99)
        try:
            assert PotContainer.rollExperience(data) == 1 + 2, "1.5 的零头 0.5 没掷中给 1，2.0 给 2"
        finally:
            PotContainer.random = realRandom
        assert CookingPot.servingExperienceOf(PUMPKIN) == 2.0, "按成品问的照旧是第一条活的"


def testAnOverriddenRecipeGivesTheNewExperienceAndARemovedOneStillGivesItsOwn():
    """ext 覆盖过的：同一个 id 就地换成新的那一行，记着的份数按新的给；删了的（墓碑）照它自己的给；id 找不到的照 JE 给 0。"""
    with _Rows():
        assert RECIPES.registerFromJson(_cornPumpkin(0.5), CORN_PUMPKIN)["ok"]
        index = _row(CORN_PUMPKIN)
        data = _Data()
        PotContainer.addUsed(data, PUMPKIN, 2, index)
        assert RECIPES.registerFromJson(_cornPumpkin(1.25), CORN_PUMPKIN)["ok"] and _row(CORN_PUMPKIN) == index, "覆盖是原地换"
        assert abs(PotContainer.pendingExperience(data) - 2.5) < 1e-9, "按覆盖以后的那一行"
        assert RECIPES.removeRecipe(CORN_PUMPKIN)["ok"] and Pot.CookingPotRecipeList[index].get("Disabled") is True
        assert abs(PotContainer.pendingExperience(data) - 2.5) < 1e-9, "墓碑也认，照它自己的经验"
        data["potUsedRecipes"] = {"gone:cooking/stew": 4, CORN_PUMPKIN: 2}
        assert abs(PotContainer.pendingExperience(data) - 2.5) < 1e-9, "找不到的 id 给 0（JE 的 awardUsedRecipes）"
        PotContainer.random = _Fixed(0.0)
        try:
            assert PotContainer.rollExperience(data) == 3, "2.5：零头掷 0.0 进一；找不到的那笔 0 份经验不掷出东西"
        finally:
            PotContainer.random = realRandom


def testALegacyRowWithoutAnIdIsRememberedByItsDerivedId():
    """兼容入口追加、没写 Id 的一行：按派生的 legacy: id 记（RecipeIds.cookingIds），经验照这一行的。"""
    with _Rows():
        Pot.CookingPotRecipeList.append({"Recipe": [[("legacymod:corn", 0), ("minecraft:pumpkin", 0)]], "CookResult": (PUMPKIN, 0),
                                         "Vessel": ("minecraft:pumpkin", 0), "PushItem": [], "text": "老填馅南瓜", "Experience": 0.75})
        CookingPot.rebuildIndex()
        index = len(Pot.CookingPotRecipeList) - 1
        recipeId = PotUsed.recipeIdOf(index)
        assert recipeId == "legacy:cooking/arris/stuffed_pumpkin_block_stage0", recipeId
        data = _Data()
        PotContainer.addUsed(data, PUMPKIN, 4, index)
        assert data["potUsedRecipes"] == {recipeId: 4} and abs(PotContainer.pendingExperience(data) - 3.0) < 1e-9


def testAnOldSaveKeepsItsCountsByDish():
    data = _Data()
    data["potUsed"] = dict([(u"arris:tomato_sauce", 2)])
    assert abs(PotContainer.pendingExperience(data) - 0.7) < 1e-9, "按成品第一条活配方：2 x 0.35"
    PotContainer.random = _Fixed(0.0)
    try:
        assert PotContainer.takeExperience(data) == 1 and data["potUsed"] is None
    finally:
        PotContainer.random = realRandom


class _Fixed(object):
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
