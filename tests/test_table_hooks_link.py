# -*- coding: utf-8 -*-
# runner: both
"""前置包的原版工作台站点（arrisDiegesis 的 Vanilla/Server/TableHooks：脚本合成，不发引擎的合成事件）上登的两条规则
（Compat/Diegesis/TableHooksLink.py）：砧板菜不让在那张工作台上做（dishVeto，和 DishCrafts 同一份 DishStation.isDishCraft），
做完还容器（returns）：本包的无序配方把容器放回原来那一格（和 Server/CraftReturns 同一张 Shared/Data/CraftReturns 表），下游包登记的成品
每份还一个，别的无序配方（附属包的、别的模组的）按每格用掉的原料查剩余物表（ext.registerRemainder 登的也算），有序配方的容器归它的 result 数组。
九格是前置包给的配方朝向的物品字典或 None，个数不影响认配方。不要前置包：它的接口模块由 linkkit 的假环境给（env.tableHooks），
"要不要补"问的引擎换成 tests/enginebook.py 的假配方；登在哪一步由 test_presence_boots.py 管，和前置包真的合成连起来数容器在
test_table_returns_station.py。
"""
from __future__ import print_function

import enginebook as E
import fdtest
import linkkit as L

env = L.install()
Link = fdtest.load("Compat.Diegesis.TableHooksLink")
Tips = fdtest.load("Shared.Data.Tips")
Dishes = fdtest.load("Shared.Rules.DishStation")
Food = fdtest.load("Shared.Data.Food")
Remainders = fdtest.load("Shared.Data.Remainders")
Registries = fdtest.load("Api.ExtensionApi.Registries")
BUCKET, BOTTLE, BOWL, STICK = "minecraft:bucket", "minecraft:glass_bottle", "minecraft:bowl", "minecraft:stick"
HONEY, MILK = "minecraft:honey_bottle", "minecraft:milk_bucket"
DOG, CLASSIC, SAUCE = "corn_delight:corn_dog", "corn_delight:classic_corn_dog", "arris:tomato_sauce"


def stack(name, count=1):
    return {"newItemName": name, "newAuxValue": 0, "count": count}


def cells(*names):
    """九格：前几格依次放 names（None 空一格），其余空着。"""
    out = [stack(name) if name else None for name in names]
    return out + [None] * (9 - len(out))


def returned(name, count=1):
    return {"newItemName": name, "newAuxValue": 0, "count": count}


class engine(object):
    """with engine(配方…) as book：TableHooksLink 问引擎（recipesByInput）问的是这本假配方；进出时都丢掉记着的"要不要补"。"""

    def __init__(self, *recipes):
        self.book = E.Book(*recipes)
        self.before = None

    def __enter__(self):
        self.before = Link.recipesByInput
        Link.recipesByInput = self.book.call
        Link.forget()
        return self.book

    def __exit__(self, *exc):
        Link.recipesByInput = self.before
        Link.forget()
        return False


class registered(object):
    """with registered(物品, 剩下的)：经新接口的登记口（ext.registerRemainder，服务端）登一条剩余物，出来时拿掉。"""

    def __init__(self, name, left):
        self.name, self.left = name, left

    def __enter__(self):
        assert Registries.Registries("server").registerRemainder(self.name, self.left)["ok"]

    def __exit__(self, *exc):
        del Remainders.CRAFT[self.name]
        return False


def testEveryBoardDishIsRefusedWithTheBoardTip():
    """菜谱表里每道菜的每条配方都拒，给的话是 Tips.DISH_ON_BOARD（语言键 + 中文：前置包的客户端按玩家的语言查）。"""
    for dish in Dishes.dishes():
        names = [kind[0] for kind in dish["ingredients"]]
        assert Link.dishVeto("p", stack(dish["result"][0]), cells(*names)) == Tips.DISH_ON_BOARD, dish["result"]
    assert Tips.DISH_ON_BOARD[0] == "arris_fd.tip.dish_on_board" and len(Tips.DISH_ON_BOARD) == 2


def testOnlyTheBoardRecipeIsRefused():
    """拦配方不拦成品（和 DishCrafts 一样）：少一样、多一样就是别的合成；切片拼回整个派、牛奶瓶照常。"""
    salad = ["minecraft:crimson_fungus", "minecraft:warped_fungus", BOWL]
    assert Link.dishVeto("p", stack("arris:nether_salad"), cells(*salad)) == Tips.DISH_ON_BOARD
    assert Link.dishVeto("p", stack("arris:nether_salad"), cells(*salad[:2])) is None
    assert Link.dishVeto("p", stack("arris:nether_salad"), cells(*(salad + [BOWL]))) is None
    assert Link.dishVeto("p", stack("arris:apple_pie_item"), cells(*(["arris:apple_pie_slice"] * 4))) is None
    assert Link.dishVeto("p", stack("arris:milk_bottle", 4), cells(MILK, BOTTLE, BOTTLE, BOTTLE, BOTTLE)) is None
    spread = [stack("minecraft:crimson_fungus", 5), None, stack("minecraft:warped_fungus", 3), None, stack(BOWL, 9)] + [None] * 4
    assert Link.dishVeto("p", stack("arris:nether_salad"), spread) == Tips.DISH_ON_BOARD, "摆在哪几格、每格几个都不要紧"


def testShapelessContainersGoBackToTheirOwnCell():
    """本包的无序配方（JE 的合成剩余物）：每份每格还一件，放回那一格（前置包那边放不回再进背包、掉脚下）。不问引擎。"""
    with engine() as book:
        grid = cells(None, MILK, BOTTLE, BOTTLE, BOTTLE, BOTTLE)
        assert Link.returns("p", stack("arris:milk_bottle", 4), grid) == [(1, returned(BUCKET))]
        ham = cells("arris:cooked_rice", HONEY, "arris:cooked_rice", BOWL, "arris:smoked_ham",
                    "minecraft:sweet_berries", "minecraft:sweet_berries", "minecraft:sweet_berries", "minecraft:sweet_berries")
        assert sorted(Link.returns("p", stack("arris:honey_glazed_ham_block_stage0"), ham)) == \
            [(0, returned(BOWL)), (1, returned(BOTTLE)), (2, returned(BOWL))], "米饭两格各还一只碗、蜂蜜瓶还空瓶；碗本身不是剩余物"
        dough = cells("minecraft:wheat", None, "minecraft:water_bucket")
        assert Link.returns("p", stack("arris:wheat_dough"), dough) == [(2, returned("minecraft:water_bucket"))], "JE 的 DoughRecipe：水桶原样留下"
        assert book.asked == []


def testNothingComesBackWhenTheGridIsNotOneOfOurRecipes():
    """本包有这件成品、九格却对不上本包的那条，引擎里也没有这样做的配方：不还。"""
    with engine(E.shapeless("arris:milk_bottle", [MILK, BOTTLE, BOTTLE, BOTTLE, BOTTLE], count=4)) as book:
        assert Link.returns("p", stack("arris:milk_bottle", 4), cells(MILK, "minecraft:dirt")) == []
        assert book.asked == [(MILK, 0)], "九格里有带剩余物的东西：问了引擎，对不上"
        assert Link.returns("p", stack("minecraft:bread"), cells("minecraft:wheat", "minecraft:wheat", "minecraft:wheat")) == []
        assert Link.returns("p", stack("arris:milk_bottle", 4), [None] * 9) == []
        assert book.asked == [(MILK, 0)]


def testTheDownstreamContainerDictStillGivesOnePerCraft():
    """下游包在 Food.shapedRecipeContainerDict 登记的成品（契约）：每份还一个容器，进背包（格写 None）；不再按原料另还。"""
    Food.shapedRecipeContainerDict["test:toast"] = {"itemName": BOTTLE, "auxValue": 0, "perCraft": 2}
    try:
        with engine(E.shapeless("test:toast", ["test:jam", HONEY], count=2)) as book:
            assert Link.returns("p", stack("test:toast", 2), cells("test:jam")) == [(None, returned(BOTTLE))]
            assert Link.returns("p", stack("test:toast", 2), cells("test:jam", HONEY)) == [(None, returned(BOTTLE))], "蜂蜜瓶不另还"
            assert book.asked == []
    finally:
        del Food.shapedRecipeContainerDict["test:toast"]


def testDownstreamShapelessRecipesGiveBackWhatIsRegistered():
    """附属包的无序配方（玉米乐事的经典玉米热狗：玉米热狗 + 番茄酱）：每格用掉的原料查剩余物表，放回原格。
    主包的番茄酱一直还碗；玉米热狗剩的木棍经 ext.registerRemainder 登了才还，没登的不还。"""
    grid = cells(None, DOG, None, SAUCE)
    with engine(E.shapeless(CLASSIC, [DOG, SAUCE])):
        assert Link.returns("p", stack(CLASSIC), grid) == [(3, returned(BOWL))]
        with registered(DOG, STICK):
            assert Link.returns("p", stack(CLASSIC), grid) == [(1, returned(STICK)), (3, returned(BOWL))]
        assert Link.returns("p", stack(CLASSIC), grid) == [(3, returned(BOWL))]


def testVanillaAndOurContainersInDownstreamShapelessRecipes():
    """原版的、主包的带容器原料在附属包的无序配方里也还：下界乐事的早餐拼盘（蜂蜜瓶）、农夫暇事的红茶炖鳕鱼（熟米饭的碗）。"""
    sampler = ["arris:tohru_roasted_sausage", "arris:tohru_roasted_sausage", BOWL, HONEY, "minecraft:bread", "arris:fried_egg", "arris:fried_egg"]
    cod = ["minecraft:cooked_cod", "arris:black_tea_leaves", BOWL, "arris:cabbage", "arris:cooked_rice"]
    with engine(E.shapeless("arris:breakfast_sampler", sampler), E.shapeless("arris:black_cod", cod)):
        assert Link.returns("p", stack("arris:breakfast_sampler"), cells(*sampler)) == [(3, returned(BOTTLE))]
        assert Link.returns("p", stack("arris:black_cod"), cells(*cod)) == [(4, returned(BOWL))]


def testShapedRecipesAreLeftToTheirResultArray():
    """有序配方的容器写在 result 数组里，前置包的站点自己给（原版的蜂蜜块、蜂蜜瓶换糖）：这里不再补。没写 result 数组的有序配方
    原版工作台上也不还，站点上照样不还（不给有序配方开脚本还容器的路）。"""
    honey = E.shaped("minecraft:honey_block", ["XX", "XX"], {"X": HONEY}, extras=[(BOTTLE, 4)])
    sugar = E.shaped("minecraft:sugar", ["#"], {"#": HONEY}, count=3, extras=[(BOTTLE, 1)])
    bare = E.shaped("test:milk_cake", ["M"], {"M": MILK})
    with engine(honey, sugar, bare) as book:
        assert Link.returns("p", stack("minecraft:honey_block"), cells(HONEY, HONEY, None, HONEY, HONEY)) == []
        assert Link.returns("p", stack("minecraft:sugar", 3), cells(None, HONEY)) == []
        assert Link.returns("p", stack("test:milk_cake"), cells(MILK)) == []
        assert len(book.asked) == 3


def testAnotherRecipeForOneOfOurProducts():
    """本包表里有这件成品、九格却不是本包的那条（别的模组的蜂蜜曲奇无序配方）：照别的配方的规矩，按剩余物表还。"""
    flour = "test:flour"
    with engine(E.shapeless("arris:honey_cookie", [HONEY, flour, flour], count=8)):
        assert Link.returns("p", stack("arris:honey_cookie", 8), cells(flour, HONEY, flour)) == [(1, returned(BOTTLE))]


def testTheEngineIsOnlyAskedWhenAContainerIsInTheGrid():
    """九格里没有带剩余物的东西（面包）：不问引擎。"""
    with engine(E.shapeless("test:mash", ["minecraft:wheat", "minecraft:carrot"])) as book:
        assert Link.returns("p", stack("test:mash"), cells("minecraft:wheat", "minecraft:carrot")) == []
        assert book.asked == []


def testAnswersAreRememberedPerProductAndIngredients():
    """同一件成品、同样的原料（摆法不同也算）只问一次引擎：Shift 连做每一份都问钩子。换一件成品再问；记着的种类有上限。"""
    with engine(E.shapeless(CLASSIC, [DOG, SAUCE])) as book:
        for grid in (cells(DOG, SAUCE), cells(SAUCE, None, DOG), cells(DOG, SAUCE)):
            assert Link.returns("p", stack(CLASSIC), grid) != []
        assert book.asked == [(DOG, 0)], "九格里第一件（前置包配配方也是这样问的）"
        assert Link.returns("p", stack("test:other"), cells(DOG, SAUCE)) == []
        assert len(book.asked) == 2
        for index in range(Link.KINDS_MOST + 5):
            Link.returns("p", stack("test:x%d" % index), cells(SAUCE))
        assert 0 < len(Link._kinds) <= Link.KINDS_MOST


def testAnEngineThatCannotAnswerGivesNothingAndIsAskedAgain():
    """引擎答不了（None）：这一份不补，也不记着，下一份再问。"""
    with engine(E.shapeless(CLASSIC, [DOG, SAUCE])) as book:
        book.answer = [None]
        assert Link.returns("p", stack(CLASSIC), cells(DOG, SAUCE)) == []
        book.answer = None
        assert Link.returns("p", stack(CLASSIC), cells(DOG, SAUCE)) == [(1, returned(BOWL))]
        assert len(book.asked) == 2


def testFourCellsOfTheInventoryGrid():
    """背包场景的 2×2 也问这个钩子，那时"九格"是四格（配方次序）：格就是四格里的下标。"""
    with engine(E.shapeless(CLASSIC, [DOG, SAUCE])):
        assert Link.returns("p", stack(CLASSIC), [None, None, stack(SAUCE), stack(DOG)]) == [(2, returned(BOWL))]


class _Recipes(object):
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def GetRecipesByInput(self, *args):
        self.calls.append(args)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class _Factory(object):
    def __init__(self, recipes):
        self.recipes = recipes

    def CreateRecipe(self, levelId):
        return self.recipes


def testTheEngineQueryAsksTheCraftingTableTagAndNeverRaises():
    """GetRecipesByInput(名字, "crafting_table", aux, -1)（只收 str）；抛异常、给的不是列表（离线的替身）都当答不了。"""
    before = Link.compFactory
    try:
        recipes = _Recipes([{"ingredients": []}])
        Link.compFactory = _Factory(recipes)
        assert Link.recipesByInput(u"minecraft:honey_bottle", 2) == [{"ingredients": []}]
        assert recipes.calls == [("minecraft:honey_bottle", "crafting_table", 2, -1)] and type(recipes.calls[0][0]) is str
        for answer in (RuntimeError("引擎出错"), None, {"x": 1}):
            Link.compFactory = _Factory(_Recipes(answer))
            assert Link.recipesByInput(HONEY, 0) is None, answer
    finally:
        Link.compFactory = before
    assert Link.recipesByInput(HONEY, 0) is None, "离线的引擎替身给的不是列表"


class Hooks(object):
    def __init__(self, version):
        self.API_VERSION = version
        self.vetoes, self.remainders = [], []

    def addVeto(self, fn):
        self.vetoes.append(fn)

    def addRemainder(self, fn):
        self.remainders.append(fn)


def testItRegistersOnlyOnATableHooksModuleThatIsNewEnough():
    """接口模块在、版本够：登上；前置包太旧（没有这个模块）、版本不够：什么都不登，回 False（步骤记成 skipped）。"""
    hooks = env.tableHooks["server"] = Hooks(1)
    assert Link.addReturns() is True and Link.addDishVeto() is True
    assert hooks.remainders == [Link.returns] and hooks.vetoes == [Link.dishVeto]
    assert env.asked["server"][-1] == L.TABLE_HOOKS == Link.HOOKS
    old = env.tableHooks["server"] = Hooks(0)
    assert Link.addReturns() is False and Link.addDishVeto() is False and old.remainders == old.vetoes == []
    env.tableHooks["server"] = None
    assert Link.hooks() is None and Link.addReturns() is False


def testTheGridIsReadTheWayTheCraftingRulesReadIt():
    grid = Link.gridOf(cells(MILK, None, BOTTLE))
    assert grid == {0: (MILK, 1), 2: (BOTTLE, 1)}
    assert Link.gridOf(None) == {} and Link.gridOf([None] * 9) == {}
    assert Link.gridOf([{"itemName": "minecraft:stick", "count": 3}]) == {0: ("minecraft:stick", 3)}, "旧写法的物品字典也认"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
