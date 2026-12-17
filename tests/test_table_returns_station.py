# -*- coding: utf-8 -*-
# runner: both
"""前置包的工作台站点真的合一份时，容器一共还了几个：沉浸式交互前置的 Vanilla/Shared/Rules/Crafting.craftOnce（站点照配方产物表给附带产物）
+ Vanilla/Server/TableHooks.remainders（问登记的钩子：农夫乐事的 Compat/Diegesis/TableHooksLink.returns），和它的 Server/GridCraft._step 一样先问钩子再扣料。
每格用掉的原料还它的剩余物（Shared/Data/Remainders，JE 的 getCraftingRemainingItem），正好一次：
- 有序配方的容器是站点照 result 数组给的（原版蜂蜜块、蜂蜜瓶换糖，主包的海带卷、派皮），农夫乐事不另还；
- 无序配方的是农夫乐事补的（主包自己的奶瓶配方，附属包的经典玉米热狗、红茶炖鳕鱼、早餐拼盘），站点不给（引擎加载无序配方只留 result 的第一项）；
- 有序配方没写 result 数组的两边都不还（和原版工作台一样：不给有序配方开脚本还容器的路）；附属包没登记的东西不还。
前置包配配方、农夫乐事问"要不要补"查的是同一本假引擎配方（tests/enginebook.py）。要前置包的源码（tests/prereq.py）。
"""
from __future__ import print_function

import collections

import prereq  # noqa: F401 - 前置包不在这个仓库里：旁边没有它就跳过（tests/prereq.py）
import dgtest
import enginebook as E
import fdtest
import linkkit as L

env = L.install()
Link = fdtest.load("Compat.Diegesis.TableHooksLink")
Remainders = fdtest.load("Shared.Data.Remainders")
Hooks = dgtest.load("Vanilla.Server.TableHooks")
Crafting = dgtest.load("Vanilla.Shared.Rules.Crafting")
Books = dgtest.load("Vanilla.Shared.Rules.CraftBooks")
Facts = dgtest.load("Vanilla.Shared.Rules.ItemFacts")
Stacks = dgtest.load("Vanilla.Shared.Rules.Stacks")
BUCKET, BOTTLE, BOWL, STICK = "minecraft:bucket", "minecraft:glass_bottle", "minecraft:bowl", "minecraft:stick"
HONEY, MILK, RICE = "minecraft:honey_bottle", "minecraft:milk_bucket", "arris:cooked_rice"
DOG, CLASSIC, SAUCE = "corn_delight:corn_dog", "corn_delight:classic_corn_dog", "arris:tomato_sauce"
VEGETABLES = ["arris:cabbage", "minecraft:carrot", "minecraft:potato"]          # common:vegetable 展开的几个成员（引擎报成名字列表）
WHEAT = ["minecraft:wheat", "arris:wheat_dough"]
SAMPLER = ["arris:tohru_roasted_sausage", "arris:tohru_roasted_sausage", BOWL, HONEY, "minecraft:bread", "arris:fried_egg", "arris:fried_egg"]
COD = ["minecraft:cooked_cod", "arris:black_tea_leaves", BOWL, "arris:cabbage", RICE]
BOOK = E.Book(
    E.shaped("minecraft:honey_block", ["XX", "XX"], {"X": HONEY}, extras=[(BOTTLE, 4)]),
    E.shaped("minecraft:sugar", ["#"], {"#": HONEY}, count=3, extras=[(BOTTLE, 1)]),
    E.shaped("arris:kelp_roll", ["CBC", "FFF"], {"C": (RICE, 0), "B": VEGETABLES, "F": ("minecraft:dried_kelp", 0)}, extras=[(BOWL, 2)]),
    E.shaped("arris:pie_crust", ["DBD", " D "], {"B": (MILK, 0), "D": WHEAT}, extras=[(BUCKET, 1)]),
    E.shapeless("arris:milk_bottle", [(MILK, 0)] + [(BOTTLE, 0)] * 4, count=4),
    E.shapeless(CLASSIC, [(DOG, 0), (SAUCE, 0)]),
    E.shapeless("arris:black_cod", COD),
    E.shapeless("arris:breakfast_sampler", SAMPLER),
    E.shaped("test:milk_cake", ["M"], {"M": (MILK, 0)}),
    E.shapeless("test:jam_toast", ["minecraft:bread", "test:jam_jar"]),
)


def stack(name):
    return Stacks.make(name, 1)


def station(names):
    """站点合一份：names 是配方朝向的九格（None 空一格）。返回 (成品名, Counter({物品名: 个数}))：站点给的附带产物 + 钩子还的，
    以及照 JE 应该还的（每格用掉一件的剩余物）。"""
    cells = [stack(name) if name else None for name in names] + [None] * (9 - len(names))
    facts = Facts.ItemFacts(lambda name, aux: {"maxStackSize": 64})
    matcher = Books.Matcher([Books.EngineBook(BOOK.query)], 3, 3, facts)
    match = matcher.match(cells)
    assert match is not None, names
    given = collections.Counter()
    for index, item in Hooks.remainders("p", match.result(), cells):        # GridCraft._step：先问钩子
        assert index is None or Stacks.nameOf(cells[index]) is not None, "放回的是用掉原料的那一格"
        given[Stacks.nameOf(item)] += Stacks.countOf(item)
    bag = []
    crafted = Crafting.craftOnce(matcher, cells, facts, bag.append)         # 再扣料、放附带产物（先叠到网格里同种的堆上，再进背包：都放得下）
    assert crafted is not None and crafted.drops == []
    for extra in match.extras():
        given[Stacks.nameOf(extra)] += Stacks.countOf(extra)
    owed = collections.Counter(Remainders.craftRemainderOf(name) for name in names if name and Remainders.craftRemainderOf(name))
    return Stacks.nameOf(match.result()), given, owed


class hooked(object):
    """with hooked()：table 那一步把农夫乐事的 returns 登到前置包真的接口上（经 linkkit 的 ImportModule 交出它的 TableHooks 模块），
    农夫乐事问引擎问的是 BOOK；出来时撤掉。"""

    def __init__(self):
        self.before = None

    def __enter__(self):
        Hooks.clear()
        env.tableHooks["server"] = Hooks
        assert Link.addReturns() is True and Hooks._remainders == [Link.returns]
        self.before = Link.recipesByInput
        Link.recipesByInput = BOOK.call
        Link.forget()

    def __exit__(self, *exc):
        Hooks.clear()
        env.tableHooks.pop("server", None)
        Link.recipesByInput = self.before
        Link.forget()
        return False


def check(names, product):
    found, given, owed = station(names)
    assert found == product, (found, product)
    assert given == owed, "%s：还了 %r，照 JE 该还 %r" % (product, dict(given), dict(owed))
    return given


def testShapedRecipesGetTheirContainersFromTheStationOnly():
    """有序配方：容器是站点照 result 数组给的，农夫乐事一个都不另还——原版蜂蜜块 4 个瓶、蜂蜜瓶换糖 1 个瓶，主包的海带卷 2 只碗、派皮 1 个桶。"""
    with hooked():
        assert check([HONEY, HONEY, None, HONEY, HONEY], "minecraft:honey_block") == {BOTTLE: 4}
        assert check([None, HONEY], "minecraft:sugar") == {BOTTLE: 1}
        assert check([RICE, "minecraft:carrot", RICE, "minecraft:dried_kelp", "minecraft:dried_kelp", "minecraft:dried_kelp"], "arris:kelp_roll") == {BOWL: 2}
        assert check(["minecraft:wheat", MILK, "minecraft:wheat", None, "minecraft:wheat"], "arris:pie_crust") == {BUCKET: 1}


def testShapelessRecipesGetTheirContainersFromUs():
    """无序配方：站点不给（引擎只留 result 的第一项），农夫乐事补——主包的奶瓶（本包的表）、附属包的红茶炖鳕鱼（熟米饭的碗）、早餐拼盘（蜂蜜瓶）。"""
    with hooked():
        assert check([BOTTLE, BOTTLE, MILK, BOTTLE, BOTTLE], "arris:milk_bottle") == {BUCKET: 1}
        assert check(COD, "arris:black_cod") == {BOWL: 1}
        assert check(list(reversed(SAMPLER)), "arris:breakfast_sampler") == {BOTTLE: 1}


def testWhatADownstreamPackRegisteredComesBackToo():
    """附属包自己的东西经 ext.registerRemainder 登了才还（玉米热狗剩木棍），没登的不还（果酱罐：两边都不还，站点上和原版工作台上一样）。"""
    with hooked():
        assert check([DOG, SAUCE], CLASSIC) == {BOWL: 1}
        Remainders.CRAFT[DOG] = STICK
        try:
            assert check([SAUCE, None, DOG], CLASSIC) == {BOWL: 1, STICK: 1}
        finally:
            del Remainders.CRAFT[DOG]
        assert check(["test:jam_jar", "minecraft:bread"], "test:jam_toast") == {}


def testAShapedRecipeWithoutAResultArrayGivesNothingBack():
    """有序配方没写 result 数组（奶桶做的 test:milk_cake）：原版工作台不还，站点也不还——和 JE 不一样的地方，容器要写进 result 数组。"""
    with hooked():
        found, given, owed = station([MILK])
        assert (found, dict(given), dict(owed)) == ("test:milk_cake", {}, {BUCKET: 1})


def testWithoutOurHookTheStationKeepsShapelessContainers():
    """没登农夫乐事的钩子时（前置包旧、table 那一步没登上）：无序配方的容器站点不还——这就是要补的。"""
    Hooks.clear()
    found, given, owed = station([DOG, SAUCE])
    assert (found, dict(given), dict(owed)) == (CLASSIC, {}, {BOWL: 1})


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
