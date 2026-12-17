# -*- coding: utf-8 -*-
# runner: both
"""新的 arrisJei（ALL_RECIPES）上，五个懒加载的类别各登一个交出全部配方的函数（Compat/Jei/Registry.SetAllRecipes）：
取一类的全部配方、对催化剂按 U 时它现给，不再把物品表逐件问一遍不缓存的懒加载函数。给的就是这一类现在的全部页，表变了跟着变；
旧版 arrisJei 上不调这个口。
"""
from __future__ import print_function

import jeikit
import fdtest

jeikit.install()
Board = jeikit.load("BoardAssembly")
CookingPot = jeikit.load("CookingPot")
CuttingBoard = jeikit.load("CuttingBoard")
CookPages = jeikit.load("CookPages")
Cooking = fdtest.load("Shared.Data.Cooking")
Options = fdtest.load("Shared.Rules.HandsOnOptions")
NAMES = ("CookingPot", "CuttingBoard", "Skillet", "Stove", "Decomposition")


def _registered(*flags):
    registry = jeikit.Jei(*flags)
    jeikit.current["registry"] = registry
    for name in NAMES:
        getattr(jeikit.load(name), "Register%sRecipes" % name)()
    Board._done["registered"] = False
    Board.RegisterBoardAssemblyRecipes(False)
    Board._done["registered"] = False
    return registry


def testEachLazyCategoryHandsOverAllItsPages():
    registry = _registered("ALL_RECIPES", "RECIPE_CATALYSTS")
    assert sorted(registry.providers) == ["board_assembly", "cooking_pot", "cutting_board", "skillet", "stove"], "分解是静态的一页，不用登"
    assert registry.getAllRecipes("cooking_pot") == CookingPot.livePages() and len(CookingPot.livePages()) > 20
    assert registry.getAllRecipes("cutting_board") == CuttingBoard.pages() and len(CuttingBoard.pages()) > 100
    assert registry.getAllRecipes("skillet") == CookPages.records() == registry.getAllRecipes("stove"), "没有炉灶站点：两类一样，蛋都在"
    assert registry.getAllRecipes("board_assembly") == Board.pages()
    assert registry.getAllRecipes("decomposition") and len(registry.getAllRecipes("decomposition")) == 1


def testWhatItHandsOverFollowsTheTablesAndTheStation():
    registry = _registered("ALL_RECIPES")
    Cooking.CanCookedFoodDict["test:raw_thing"] = "test:cooked_thing"
    try:
        assert {"input": "test:raw_thing", "inputs": ["test:raw_thing"], "output": "test:cooked_thing"} in registry.getAllRecipes("skillet")
    finally:
        del Cooking.CanCookedFoodDict["test:raw_thing"]
    real = Options.stove
    Options.stove = lambda: True
    try:
        stove = registry.getAllRecipes("stove")
        assert len(stove) == len(registry.getAllRecipes("skillet")) - 1 and all(page["input"] != "minecraft:egg" for page in stove), \
            "炉灶站点在：蛋那一页不给"
    finally:
        Options.stove = real


def testAnOldArrisJeiIsNotAskedForIt():
    registry = _registered()
    assert registry.providers == {}, "旧版没有 ALL_RECIPES：不调（假注册表上调了就算错）"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
