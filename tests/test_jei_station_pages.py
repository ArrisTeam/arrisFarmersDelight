# -*- coding: utf-8 -*-
# runner: both
"""JEI（arrisJei）里"烹饪""砧板""煎锅""炉灶"四类的页怎么查（Compat/Jei/CookingPot、CuttingBoard、CookPages、Skillet、Stove）。

以前界面就绪那一刻登记一次："烹饪""煎锅""炉灶"按 arrisJei 的物品表（getAllRegisteredItems）走一遍、一件件登记——它的说明里写着进世界的
头几秒那张表可能只有原版物品，那时农夫乐事和附属包的菜都没有页（末地乐事那条线查出来的）；"砧板"按自己的表登，可那一刻标签的引擎口
没准备好的话，附属包自己的标签（玉米乐事的 common:corn、common:tortilla）不在农夫乐事的静态词表里，整条不登；联机进来的客户端，
表同步比界面就绪晚，附属包经 JSON 登记的配方也整页缺（玉米乐事那条线报的）。现在四类都登懒加载函数（setLazyLoaderBy*，不缓存）：
查一件东西的那一刻照农夫乐事现在的表和标签算，不再碰物品表。
"""
from __future__ import print_function

import jeikit
import fdtest

jeikit.install()
CookingPot = jeikit.load("CookingPot")
CookPages = jeikit.load("CookPages")
CuttingBoard = jeikit.load("CuttingBoard")
Skillet = jeikit.load("Skillet")
Stove = jeikit.load("Stove")
Cooking = fdtest.load("Shared.Data.Cooking")
Cutting = fdtest.load("Shared.Data.Cutting")
PotTable = fdtest.load("Shared.Data.CookingPotRecipes")
PotRules = fdtest.load("Shared.Rules.CookingPot")
ItemTags = fdtest.load("Shared.Rules.ItemTags")
Options = fdtest.load("Shared.Rules.HandsOnOptions")
TAGS = ("cooking_pot", "cutting_board", "skillet", "stove")


class LazyRegistry(jeikit.Registry):
    """arrisJei 的注册表，加上懒加载函数（照 arrisJei core/registry.py：不缓存的每次查都调）。"""

    def __init__(self):
        jeikit.Registry.__init__(self)
        self.loaders = {}

    def setLazyLoaderByResult(self, tag, loader, cache=True):
        self.loaders[(tag, "result")] = (loader, cache)
        return True

    def setLazyLoaderByInput(self, tag, loader, cache=True):
        self.loaders[(tag, "input")] = (loader, cache)
        return True

    @staticmethod
    def getAllRegisteredItems():
        raise AssertionError("不该再按 arrisJei 的物品表走一遍：进世界的头几秒那张表可能只有原版物品")

    def ask(self, tag, direction, name, aux=0):
        """照 arrisJei 的查法：懒加载函数收到的物品是现行写法 (名字, aux, 附没附魔, userData)。"""
        loader, _cache = self.loaders[(tag, direction)]
        return loader((name, aux, False, {}))


def _registered():
    registry = LazyRegistry()
    jeikit.current["registry"] = registry
    CookingPot.RegisterCookingPotRecipes()
    CuttingBoard.RegisterCuttingBoardRecipes()
    Skillet.RegisterSkilletRecipes()
    Stove.RegisterStoveRecipes()
    return registry


def _livePot():
    return [recipe for recipe in PotTable.CookingPotRecipeList if PotRules.isLive(recipe) and PotRules.framesOf(recipe)]


def testTheFourCategoriesLookPagesUpWhenAskedWithoutCaching():
    registry = _registered()
    assert [entry[0] for entry in registry.types] == list(TAGS)
    assert sorted(registry.loaders) == sorted((tag, direction) for tag in TAGS for direction in ("result", "input"))
    assert all(cache is False for _loader, cache in registry.loaders.values()), "不缓存：表变了下次查就是新的"
    assert registry.byResult == {} and registry.byInput == {}, "不再一件件登记"


def testThePotPagesComeFromTheRecipeTable():
    registry = _registered()
    recipe = _livePot()[0]
    result = recipe["CookResult"]
    assert recipe in registry.ask("cooking_pot", "result", result[0], result[1])
    for kind in PotRules.usesOf(recipe):
        assert recipe in registry.ask("cooking_pot", "input", kind[0], kind[1]), kind
    assert registry.ask("cooking_pot", "result", "minecraft:dirt") == [] and registry.ask("cooking_pot", "input", "minecraft:dirt") == []


def testTheSkilletAndStovePagesComeFromTheCampfireTable():
    registry = _registered()
    for tag in ("skillet", "stove"):
        pages = registry.ask(tag, "result", "minecraft:cooked_beef")
        assert [page["inputs"] for page in pages] == [["minecraft:beef"]], (tag, pages)
        assert registry.ask(tag, "input", "minecraft:beef") == pages
        assert registry.ask(tag, "input", "minecraft:dirt") == []


def testWhatTheTablesGainAfterRegisteringIsFound():
    """登记以后才追加的（下游晚到的、表同步来的）也查得到：每次查都照现在的表算。"""
    registry = _registered()
    Cooking.CanCookedFoodDict["test:raw_thing"] = "test:cooked_thing"
    twin = dict(_livePot()[0], CookResult=("test:late_soup", 0))
    PotTable.CookingPotRecipeList.append(twin)
    PotRules.rebuildIndex()
    try:
        for tag in ("skillet", "stove"):
            assert [page["inputs"] for page in registry.ask(tag, "result", "test:cooked_thing")] == [["test:raw_thing"]], tag
            assert registry.ask(tag, "input", "test:raw_thing")
        assert registry.ask("cooking_pot", "result", "test:late_soup") == [twin]
    finally:
        del Cooking.CanCookedFoodDict["test:raw_thing"]
        PotTable.CookingPotRecipeList.remove(twin)
        PotRules.rebuildIndex()
    assert registry.ask("skillet", "result", "test:cooked_thing") == [] and registry.ask("cooking_pot", "result", "test:late_soup") == []


def testTheBoardPagesComeFromTheCuttingTablesAndTheTools():
    registry = _registered()
    for inputs, data in CuttingBoard.records():
        output = data["itemList"][0]
        assert any(page["recipe"]["output"] is data for page in registry.ask("cutting_board", "result", output["itemName"], output.get("itemAux", 0)))
        assert any(page["recipe"]["output"] is data for page in registry.ask("cutting_board", "input", inputs[0][0], inputs[0][1]))
    knife = registry.ask("cutting_board", "input", "arris:iron_knife")
    assert len(knife) == len([data for _inputs, data in CuttingBoard.records() if "arris:iron_knife" in data.get("tool", ())]) > 10
    assert registry.ask("cutting_board", "input", "arris:iron_knife", 3) == [], "工具照旧只认 aux 0"


def testEachStationShowsItsWholeCategoryWhenAskedForItsUses():
    """JE 的催化剂（JEIPlugin.registerRecipeCatalysts：厨锅、砧板、炉灶、煎锅）：arrisJei 没有这个口，按它查用途（JEI 里在它上面按 U）
    给那一类现在的全部页；炉灶是 StoveList 里的和熄着的，下游后来登记的也算。"""
    registry = _registered()
    pot = registry.ask("cooking_pot", "input", "arris:cooking_pot")
    assert pot == CookingPot.livePages() and len(pot) > 20
    board = registry.ask("cutting_board", "input", "arris:cutting_board")
    assert board == CuttingBoard.pages() and len(board) > 100
    every = CookPages.records()
    assert len(every) > 10
    for name in ("arris:skillet_item", "arris:skillet"):
        assert registry.ask("skillet", "input", name) == every, name
    for name in ("arris:stove", "arris:stove_extinguish"):
        assert registry.ask("stove", "input", name) == every, name
    Cooking.StoveList.append("test:other_stove")
    Cooking.StoveUnlitDict["test:other_stove"] = "test:other_stove_off"
    try:
        assert registry.ask("stove", "input", "test:other_stove") == every, "下游登记的炉灶也算"
        assert registry.ask("stove", "input", "test:other_stove_off") == every, "它熄着的那个也算"
    finally:
        Cooking.StoveList.remove("test:other_stove")
        del Cooking.StoveUnlitDict["test:other_stove"]
    assert registry.ask("stove", "input", "test:other_stove") == []
    assert registry.ask("skillet", "input", "arris:stove") == [] and registry.ask("stove", "input", "arris:skillet_item") == []
    assert registry.ask("cooking_pot", "input", "arris:cutting_board") == [] and registry.ask("cutting_board", "input", "arris:cooking_pot") == []


def testTheStoveCategoryHasNoEggPageWhileItsStationRefusesEggs():
    """炉灶站点在时（联动上、HoD 配置里开着）烤架不收蛋（HoD 的 NOT_ON_GRILL）：炉灶那一类没有蛋那一页，按炉灶查用途也没有；煎锅照列。
    没有站点时农夫乐事自己的右键照 JE 收蛋：蛋那一页留着。"""
    registry = _registered()
    every = CookPages.records()
    eggs = [record for record in every if record["input"] == "minecraft:egg"]
    assert len(eggs) == 1 and eggs[0]["inputs"] == ["minecraft:egg", "minecraft:blue_egg", "minecraft:brown_egg"]
    assert registry.ask("stove", "result", "arris:fried_egg") == eggs, "没有站点：照 JE 留着"
    real = Options.stove
    Options.stove = lambda: True
    try:
        assert registry.ask("stove", "result", "arris:fried_egg") == [] and registry.ask("stove", "input", "minecraft:blue_egg") == []
        assert registry.ask("stove", "input", "arris:stove") == [record for record in every if record not in eggs]
        assert registry.ask("stove", "input", "minecraft:beef") != [], "别的照列"
        assert registry.ask("skillet", "result", "arris:fried_egg") == eggs, "煎锅照收蛋"
    finally:
        Options.stove = real
    assert registry.ask("stove", "result", "arris:fried_egg") == eggs


class TagPort(object):
    """标签的引擎口：members 是 {标签: [成员]}；isReady 假时 ItemTags 只按静态词表答。"""

    def __init__(self, members):
        self.members, self.isReady = members, False

    def ready(self):
        return self.isReady

    def itemsOf(self, tag):
        return list(self.members.get(tag, ()))


def testATagOnlyAnotherPackKnowsIsFoundOnceTheTagPortIsReady():
    """玉米乐事的 common:corn 不在农夫乐事的静态词表里：口没准备好时这条按标签的砧板配方查不到，准备好以后（或者换代以后）再查就有，不用重登。"""
    registry = _registered()
    port = TagPort({"common:corn": ["corn_delight:corn"]})
    Cutting.CuttingTagDict["common:corn"] = {"itemList": [{"itemName": "corn_delight:kernels", "count": 2}], "tool": Cutting.knifeList}
    ItemTags.setPort("client", port)
    try:
        assert registry.ask("cutting_board", "input", "corn_delight:corn") == [], "口没准备好：只看静态词表"
        port.isReady = True
        pages = registry.ask("cutting_board", "input", "corn_delight:corn")
        assert [page["recipe"]["inputs"] for page in pages] == [[("corn_delight:corn", 0)]], pages
        assert registry.ask("cutting_board", "result", "corn_delight:kernels") == pages
    finally:
        del Cutting.CuttingTagDict["common:corn"]
        ItemTags.setPort("client", None)
    assert registry.ask("cutting_board", "result", "corn_delight:kernels") == []


def testWithoutJeiNothingIsRegistered():
    jeikit.current["registry"] = None
    CookingPot.RegisterCookingPotRecipes()
    CuttingBoard.RegisterCuttingBoardRecipes()
    Skillet.RegisterSkilletRecipes()
    Stove.RegisterStoveRecipes()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
