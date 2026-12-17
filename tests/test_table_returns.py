# -*- coding: utf-8 -*-
# runner: both
"""前置包工作台站点上补还容器的规则（Shared/Rules/TableReturns，Compat/Diegesis/TableHooksLink 用）：
- cellReturns：九格里每格用掉的原料查剩余物表（Shared/Data/Remainders：主包的、原版的、下游经 ext.registerRemainder 登记的），没登记的不还；
- plainShapeless：这一份对上的引擎配方（产物是这件成品、原料一件对一格对得上的）全是无序、产物表只有一项才补——
  有序配方的容器归它的 result 数组（站点照引擎的规矩给了，和原版工作台一样不另还），带附带产物的、产物对上却读不懂的、一条都对不上的都不补。
引擎配方的写法、假的查询在 tests/enginebook.py。
"""
from __future__ import print_function

import enginebook as E
import fdtest

Rules = fdtest.load("Shared.Rules.TableReturns")
Remainders = fdtest.load("Shared.Data.Remainders")
BUCKET, BOTTLE, BOWL, STICK = "minecraft:bucket", "minecraft:glass_bottle", "minecraft:bowl", "minecraft:stick"
HONEY, MILK = "minecraft:honey_bottle", "minecraft:milk_bucket"
DOG, CLASSIC, SAUCE = "corn_delight:corn_dog", "corn_delight:classic_corn_dog", "arris:tomato_sauce"


def plain(recipes, product, *names):
    """九格里放 names（一格一件，数据值 0），成品 product（数据值 0）。"""
    return Rules.plainShapeless(recipes, (product, 0), [(name, 0) for name in names])


def testAShapelessRecipeThatFitsNeedsItsContainersBack():
    """玉米乐事的经典玉米热狗（无序）：站点只给成品，容器要补。摆在哪格、先放哪件都不要紧。"""
    recipes = [E.shapeless(CLASSIC, [DOG, SAUCE])]
    assert plain(recipes, CLASSIC, DOG, SAUCE) is True
    assert plain(recipes, CLASSIC, SAUCE, DOG) is True
    milk = E.shapeless("arris:milk_bottle", [MILK, BOTTLE, BOTTLE, BOTTLE, BOTTLE], count=4)
    assert plain([milk], "arris:milk_bottle", BOTTLE, BOTTLE, MILK, BOTTLE, BOTTLE) is True


def testShapedRecipesAreLeftToTheirResultArray():
    """有序配方：写了 result 数组的（原版蜂蜜块）站点自己给容器，没写的（原版工作台上也不还）站点照样不还：一律不补。
    同一件成品、同样的原料一条有序一条无序，分不出站点配上的是哪条：不补（宁可少还，不重复）。"""
    honey = E.shaped("minecraft:honey_block", ["XX", "XX"], {"X": HONEY}, extras=[(BOTTLE, 4)])
    assert plain([honey], "minecraft:honey_block", HONEY, HONEY, HONEY, HONEY) is False
    bare = E.shaped("test:milk_cake", ["M"], {"M": MILK})
    assert plain([bare], "test:milk_cake", MILK) is False
    assert plain([E.shapeless("test:milk_cake", [MILK]), bare], "test:milk_cake", MILK) is False
    assert plain([bare, E.shapeless("test:milk_cake", [MILK])], "test:milk_cake", MILK) is False, "先后不要紧"


def testOnlyRecipesForThisProductWithTheseIngredientsCount():
    """产物不是这件成品的、原料对不上的配方不相干；一条都对不上（前置包自己判断的多重配方、或者根本不是这样做的）不补。"""
    recipes = [E.shapeless(CLASSIC, [DOG, SAUCE]), E.shaped("test:other", ["DS"], {"D": DOG, "S": SAUCE})]
    assert plain(recipes, CLASSIC, DOG, SAUCE) is True, "别的成品的有序配方不相干"
    assert plain(recipes, CLASSIC, DOG, SAUCE, SAUCE) is False, "多一件对不上"
    assert plain(recipes, CLASSIC, DOG) is False, "少一件对不上"
    assert plain(recipes, CLASSIC, DOG, "minecraft:dirt") is False
    assert plain([], CLASSIC, DOG, SAUCE) is False and plain(None, CLASSIC, DOG, SAUCE) is False


def testExtrasOrAnUnreadableRecipeMeanNothingIsAdded():
    """引擎报了无序配方的附带产物（它加载时本该丢掉）：站点会照着给，不再补；产物是这件成品、配方却读不懂：可能就是它，不补。
    别的成品读不懂、熔炉配方这类不相干。"""
    assert plain([E.shapeless(CLASSIC, [DOG, SAUCE], extras=[(BOWL, 1)])], CLASSIC, DOG, SAUCE) is False
    broken = {"ingredients": [{"data": 0}], "result": [E.output(CLASSIC)]}
    assert plain([E.shapeless(CLASSIC, [DOG, SAUCE]), broken], CLASSIC, DOG, SAUCE) is False
    unknownKey = {"pattern": ["DZ"], "key": {"D": E.ingredient(DOG)}, "result": [E.output(CLASSIC)]}
    assert plain([E.shapeless(CLASSIC, [DOG, SAUCE]), unknownKey], CLASSIC, DOG, SAUCE) is False, "图案里有没定义的符号"
    other = {"ingredients": [{"data": 0}], "result": [E.output("test:other")]}
    furnace = {"input": DOG, "output": "minecraft:charcoal"}
    nameless = {"ingredients": [E.ingredient(DOG)], "result": [{"count": 1}]}
    assert plain([other, furnace, nameless, "junk", E.shapeless(CLASSIC, [DOG, SAUCE])], CLASSIC, DOG, SAUCE) is True


def testTagsCountsAndDataValues():
    """标签格是成员名字的列表（不限数据值）；一格写 count 是要几件；数据值写死的格只认那个数据值，没写、-1、32767 不限；
    产物的数据值要和成品的一样（迷之炖菜）；py2 里引擎给 unicode 名字也认。"""
    milk, eggs = [MILK, "arris:milk_bottle"], ["minecraft:egg", "minecraft:brown_egg"]
    batter = E.shapeless("corn_delight:cornbread_batter", ["test:corn", "test:corn", milk, eggs], count=3)
    assert plain([batter], "corn_delight:cornbread_batter", "test:corn", "arris:milk_bottle", "test:corn", "minecraft:brown_egg") is True
    counted = {"ingredients": [{"item": BOTTLE, "data": 0, "count": 4}, {"item": MILK, "data": 0}], "result": {"item": "arris:milk_bottle", "count": 4}}
    assert plain([counted], "arris:milk_bottle", MILK, BOTTLE, BOTTLE, BOTTLE, BOTTLE) is True, "主包奶瓶配方 JSON 的写法：4 个瓶写一格、result 是对象"
    assert plain([counted], "arris:milk_bottle", MILK, BOTTLE, BOTTLE, BOTTLE) is False
    potion = E.shapeless("test:tonic", [("minecraft:potion", 5), HONEY])
    assert Rules.plainShapeless([potion], ("test:tonic", 0), [("minecraft:potion", 5), (HONEY, 0)]) is True
    assert Rules.plainShapeless([potion], ("test:tonic", 0), [("minecraft:potion", 0), (HONEY, 0)]) is False
    for data in (None, -1, E.ANY):
        loose = {"ingredients": [{"item": HONEY, "data": data}], "result": [E.output("test:syrup")]}
        assert Rules.plainShapeless([loose], ("test:syrup", 0), [(HONEY, 3)]) is True, data
    stew = E.shapeless("minecraft:suspicious_stew", ["minecraft:bowl", HONEY], data=7)
    assert Rules.plainShapeless([stew], ("minecraft:suspicious_stew", 7), [(BOWL, 0), (HONEY, 0)]) is True
    assert Rules.plainShapeless([stew], ("minecraft:suspicious_stew", 0), [(BOWL, 0), (HONEY, 0)]) is False
    wide = {"ingredients": [{"item": u"corn_delight:corn_dog", "data": 0}, {"item": [u"arris:tomato_sauce"]}],
            "result": [{"item": u"corn_delight:classic_corn_dog", "count": 1, "data": 0}]}
    assert plain([wide], CLASSIC, SAUCE, DOG) is True
    assert Rules.plainShapeless([wide], (u"corn_delight:classic_corn_dog", 0), [(u"corn_delight:corn_dog", 0), (SAUCE, 0)]) is True


def testShapedPatternsWithGapsAndKeysAsUnicode():
    """有序配方按图案里不是空格的符号数件数（主包海带卷 CBC / FFF：两格米饭、三格海带、一格蔬菜标签）。"""
    kelp = {"pattern": [u"CBC", u"FFF"], "key": {u"B": {"item": ["arris:cabbage", "minecraft:carrot"]}, u"C": {"item": "arris:cooked_rice", "data": 0},
                                                u"F": {"item": "minecraft:dried_kelp", "data": 0}},
            "result": [E.output("arris:kelp_roll"), E.output(BOWL, 2)]}
    shapelessTwin = E.shapeless("arris:kelp_roll", ["arris:cooked_rice", "arris:cooked_rice", "minecraft:carrot"] + ["minecraft:dried_kelp"] * 3)
    names = ["arris:cooked_rice", "minecraft:carrot", "arris:cooked_rice"] + ["minecraft:dried_kelp"] * 3
    assert plain([shapelessTwin], "arris:kelp_roll", *names) is True
    assert plain([shapelessTwin, kelp], "arris:kelp_roll", *names) is False, "有序那条也对得上：容器归它的 result 数组"
    assert plain([shapelessTwin, kelp], "arris:kelp_roll", *names[:-1]) is False, "少一件：两条都对不上"
    gap = E.shaped("test:pie", ["H H", " H "], {"H": HONEY})
    assert plain([gap, E.shapeless("test:pie", [HONEY] * 3)], "test:pie", HONEY, HONEY, HONEY) is False


def testCellReturnsFollowTheRemainderTable():
    """九格里每格用掉一件、查剩余物表，有的那格列一件；没登记的（玉米热狗）不列，登记了就列（ext.registerRemainder 写的就是这张表）。"""
    cells = [HONEY, None, DOG, SAUCE, "minecraft:wheat", "arris:milk_bottle", MILK]
    assert Rules.cellReturns(cells) == [(0, BOTTLE), (3, BOWL), (5, BOTTLE), (6, BUCKET)]
    assert DOG not in Remainders.CRAFT
    Remainders.CRAFT[DOG] = STICK
    try:
        assert Rules.cellReturns(cells) == [(0, BOTTLE), (2, STICK), (3, BOWL), (5, BOTTLE), (6, BUCKET)]
    finally:
        del Remainders.CRAFT[DOG]
    assert Rules.cellReturns([]) == [] and Rules.cellReturns(None) == [] and Rules.cellReturns([None, "", "minecraft:dirt"]) == []


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
