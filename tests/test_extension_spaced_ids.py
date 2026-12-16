# -*- coding: utf-8 -*-
# runner: both
"""名字末尾带空格的物品 / 方块 ID 原样收下（Shared/Rules/ItemIds；和 9e71af0 给 ext.crops 定的同一条规则）。

农夫暇事旧包里写成 "arris:tea_seeds " 的茶籽、"arris:green_tea_cookie " 的绿茶饼干，引擎就是带着末尾空格注册的（老存档里也是它），去掉空格就对不上：
- 新接口的登记口（Registries._name：registerKnife / registerHeatSource / registerStove / registerCompostable / registerRemainder / registerVillagerFood）
  收下、存进表里的是原样（不 strip）；开头、中间有空格的照旧 invalid_name；
- 配方 JSON 的物品名（RecipeJson._name）、厨锅配方格子里的物品名（PotSlots.parseOption）也一样：厨锅配得上、砧板认得出；中间有空格的照旧 invalid_recipe。
"""
from __future__ import print_function

import fdtest

Facade = fdtest.load("Api.ExtensionApi.Facade")
ItemIds = fdtest.load("Shared.Rules.ItemIds")
PotSlots = fdtest.load("Shared.Rules.PotSlots")
CookingPot = fdtest.load("Shared.Rules.CookingPot")
Cooking = fdtest.load("Shared.Data.Cooking")
Cutting = fdtest.load("Shared.Data.Cutting")
Farming = fdtest.load("Shared.Data.Farming")
Remainders = fdtest.load("Shared.Data.Remainders")
Pot = fdtest.load("Shared.Data.CookingPotRecipes")
SERVER = Facade.getExtensionApi("server")
SEEDS, COOKIE = "arris:tea_seeds ", "arris:green_tea_cookie "


class Saved(object):
    """进去时记下会被写到的几张表，出来时原样放回（就地改，对象不换）。"""

    def __enter__(self):
        self.lists = [(table, list(table)) for table in (Cutting.knifeList, Cooking.StoveList, Cooking.CanProvideHeatBlockList, Pot.CookingPotRecipeList)]
        self.dicts = [(table, dict(table)) for table in (Farming.ComposterItemDict, Remainders.CRAFT, Cooking.StoveUnlitDict, Cutting.CuttingBoardDict)]
        return self

    def __exit__(self, *exc):
        for table, saved in self.lists:
            table[:] = saved
        for table, saved in self.dicts:
            table.clear()
            table.update(saved)
        CookingPot.rebuildIndex()
        return False


def testTheRule():
    for good in (SEEDS, COOKIE, "arris:tea_seeds", "arris:tea_seeds   "):
        assert ItemIds.wellFormed(good), good
    for bad in (" arris:tea_seeds", "arris :tea_seeds", "arris:tea seeds", "arris: ", "arris:", ":x ", "tea ", "a:b:c", None, 3, ["arris:x"]):
        assert not ItemIds.wellFormed(bad), bad
    assert not ItemIds.spaced(SEEDS) and ItemIds.spaced("arris:tea seeds") and ItemIds.spaced(" arris:x")


def testTheRegistriesKeepTheTrailingSpace():
    with Saved():
        assert SERVER.registerCompostable(SEEDS, 30) == {"ok": True, "error": None, "id": SEEDS}
        assert Farming.ComposterItemDict[(SEEDS, 0)] == 30 and (SEEDS.strip(), 0) not in Farming.ComposterItemDict, "存的是原样，不去掉空格"
        assert SERVER.registerCompostable(COOKIE, 85)["ok"] and Farming.ComposterItemDict[(COOKIE, 0)] == 85
        assert SERVER.registerKnife("mymod:old_knife ")["ok"] and "mymod:old_knife " in Cutting.knifeList
        assert SERVER.registerRemainder("mymod:tea ", "minecraft:glass_bottle")["ok"] and SERVER.remainderOf("mymod:tea ") == "minecraft:glass_bottle"
        assert SERVER.registerStove("mymod:stove ", unlit="mymod:stove_off ")["ok"] and Cooking.StoveUnlitDict["mymod:stove "] == "mymod:stove_off "
        assert SERVER.registerHeatSource("mymod:brazier ")["ok"] and "mymod:brazier " in Cooking.CanProvideHeatBlockList
        for bad in (" arris:tea_seeds", "arris :tea_seeds", "arris:tea seeds", "arris: "):
            assert SERVER.registerCompostable(bad, 30)["error"] == "invalid_name", bad
            assert SERVER.registerVillagerFood(bad)["error"] == "invalid_name", bad


def testRecipesTakeTheTrailingSpaceToo():
    with Saved():
        recipes = SERVER.recipes
        cooking = recipes.createBuilder("farmersrespite:cooking/tea_cookie", "cooking").ingredient(SEEDS).ingredient("minecraft:wheat") \
            .output(COOKIE).register()
        assert cooking["ok"], cooking
        assert PotSlots.parseOption(SEEDS) == ("item", (SEEDS, 0)) and PotSlots.parseOption((SEEDS, 1)) == ("item", (SEEDS, 1))
        match = recipes.matchCooking([SEEDS, "minecraft:wheat"])
        assert match["id"] == "farmersrespite:cooking/tea_cookie" and match["result"]["newItemName"] == COOKIE
        assert recipes.getRecipeById("farmersrespite:cooking/tea_cookie")["result"] == {"item": COOKIE}
        cut = recipes.registerFromJson({"type": "farmersdelight:cutting", "ingredients": [{"item": COOKIE}], "tool": {"type": "farmersdelight:tool_action",
                                        "action": "knife_dig"}, "result": [{"item": SEEDS, "count": 2}]}, "farmersrespite:cutting/cookie")
        assert cut["ok"] and Cutting.CuttingBoardDict[(COOKIE, 0)]["itemList"] == [{"itemName": SEEDS, "count": 2}]
        assert recipes.findRecipe("cutting", COOKIE)["id"] == "farmersrespite:cutting/cookie"
        bad = recipes.createBuilder("farmersrespite:cooking/bad", "cooking").ingredient("arris:tea seeds").output(COOKIE).register()
        assert bad["error"] == "invalid_recipe" and PotSlots.parseOption("arris:tea seeds") is None, "中间有空格的照旧不认"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
