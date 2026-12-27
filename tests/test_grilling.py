# -*- coding: utf-8 -*-
# runner: both
"""能煎烤什么、煎烤成什么（Shared/Rules/Grilling）：先查 CanCookedFoodDict（契约），表里没有的问引擎的营火配方。

锁的事：
  1. 表照旧是第一来源，下游追加的马上生效；没有引擎口时只认表（和以前一样）
  2. 口准备好了：表里没有的问营火配方（GetRecipesByInput(名字, "campfire", aux, -1)），按 (名字, aux) 缓存，没有配方的（[]）也记着；
     口没准备好（客户端进世界之前）只认表、不问；两个口按 SIDES 的先后挨个问，第一个不是 None 的答案算数（单机时引擎只在自己那一端的
     线程里答得出，另一端的口给 None，2026-11-26 实机）；口出错当答不了；都答不了当没有配方、不记；
     哪一端在这个线程里答得出记着、下次先问它（客户端线程里问服务端的口，引擎每次往日志里记两行 ERROR，2026-11-28 实机）
  3. 配方的形状：3.10 实机两端是 [{"input": 原料名, "output": 产物名}]（2026-11-26 量的）；别的写法也认（留给别的版本）：
     output / result、字符串 "名字" / "名字:aux"、dict 的名字键、列表、整份配方 JSON；认不出来当没有配方，不抛
  4. 煎锅 / 炉灶站点（PanStation / GrillStation）、EnginePort.campfireRecipes 都走这里
"""
from __future__ import print_function

import fdtest

Cooking = fdtest.load("Shared.Data.Cooking")
Grilling = fdtest.load("Shared.Rules.Grilling")
Pan = fdtest.load("Shared.Rules.PanStation")
Grill = fdtest.load("Shared.Rules.GrillStation")
TagPort = fdtest.load("Shared.Rules.TagPort")

RAW, STEAK = "kaleidoscope_cookery:raw_cow_offal", "kaleidoscope_cookery:cooked_cow_offal"


class RecipePort(object):
    """Grilling 的口：recipes = {物品名: GetRecipesByInput 的返回}，表里没有的是 []（没有配方，引擎在自己那一端的线程里就这么答）；
    answers=False 是在这个线程里答不了（单机时另一端的口：什么都给 None）；calls 记问了几次。"""

    def __init__(self, recipes, ready=True, error=None, answers=True):
        self.recipes = recipes
        self.isReady = ready
        self.error = error
        self.answers = answers
        self.calls = 0

    def ready(self):
        return self.isReady

    def campfireRecipes(self, itemName, aux=0):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.recipes.get(itemName, []) if self.answers else None


REAL_THREAD = Grilling._thread


def _reset():
    Grilling._thread = REAL_THREAD
    for side in Grilling.SIDES:
        Grilling.setPort(side, None)


def _onThread(name):
    """之后的问话算在名叫 name 的线程里（Grilling 按线程记"哪一端答得出"；离线只有一个线程，用名字顶替线程号）。"""
    Grilling._thread = lambda: name


def testTheTableComesFirstAndAloneWithoutAPort():
    _reset()
    assert Grilling.resultOf("minecraft:beef") == "minecraft:cooked_beef" and Grilling.canCook("arris:minced_beef")
    assert not Grilling.canCook(RAW) and Grilling.resultOf(None) is None and Grilling.resultOf("") is None
    Cooking.CanCookedFoodDict[RAW] = STEAK
    try:
        assert Grilling.resultOf(RAW) == STEAK, "下游往表里追加的马上生效"
    finally:
        del Cooking.CanCookedFoodDict[RAW]
    port = RecipePort({"minecraft:beef": [{"output": "mymod:other_steak"}]})
    Grilling.setPort("server", port)
    assert Grilling.resultOf("minecraft:beef") == "minecraft:cooked_beef" and port.calls == 0, "表里有的不问引擎"
    _reset()


def testOtherModsCampfireRecipesCookOnTheSkilletAndStove():
    _reset()
    port = RecipePort({RAW: [{"input": RAW + ":0", "output": STEAK + ":0", "tags": ["campfire", "furnace"]}],
                       "minecraft:stick": []})
    Grilling.setPort("server", port)
    assert Grilling.resultOf(RAW) == STEAK and Grilling.canCook(RAW, 0)
    assert not Grilling.canCook("minecraft:stick")
    for _ in range(3):
        Grilling.resultOf(RAW)
        Grilling.canCook("minecraft:stick")
    assert port.calls == 2, "按 (名字, aux) 缓存，没有配方的也记着"
    assert Pan.canFry(RAW) and Pan.friedOf(RAW) == STEAK and Pan.usable(RAW)
    assert Grill.hasRecipe(RAW) and Grill.canGrill(RAW) and Grill.isDone(STEAK), "烤好的那件没有再烤的配方"
    assert port.calls == 3
    Grilling.refresh()
    Grilling.resultOf(RAW)
    assert port.calls == 4
    _reset()


def testANotReadyPortIsNotAsked():
    """客户端进世界之前配方还没到（和标签同一个时候）：只认表，不问、不缓存；准备好以后才问。"""
    _reset()
    port = RecipePort({RAW: [{"output": STEAK}]}, ready=False)
    Grilling.setPort("client", port)
    assert Grilling.resultOf(RAW) is None and port.calls == 0
    assert Grilling.resultOf("minecraft:cod") == "minecraft:cooked_cod"
    port.isReady = True
    assert Grilling.resultOf(RAW) == STEAK and port.calls == 1
    _reset()


def testTheServerPortComesFirstAndABrokenPortPassesToTheNext():
    _reset()
    Grilling.setPort("client", RecipePort({RAW: [{"output": "client:steak"}]}))
    Grilling.setPort("server", RecipePort({RAW: [{"output": "server:steak"}]}))
    assert Grilling.resultOf(RAW) == "server:steak"
    Grilling.setPort("server", RecipePort({}, error=RuntimeError("engine")))
    assert Grilling.resultOf(RAW) == "client:steak", "口出错当答不了，问下一个"
    Grilling.setPort("client", RecipePort({}, error=RuntimeError("engine")))
    assert Grilling.resultOf(RAW) is None and Grilling.resultOf("minecraft:beef") == "minecraft:cooked_beef", "都出错：只认表"
    try:
        Grilling.setPort("both", None)
    except ValueError:
        pass
    else:
        raise AssertionError("端只有 server / client")
    _reset()


def testEachThreadGetsItsOwnSidesAnswer():
    """2026-11-26 实机（单机，探针包的番茄只靠营火配方能烤）：GetRecipesByInput 只在自己那一端的线程里答得出——客户端线程里服务端的口给 None、
    客户端的口给配方列表。以前只问排在前面的服务端的口，客户端线程先问时把 None 记进缓存，服务端跟着不认，这一局都烤不了。
    现在挨个问，第一个不是 None 的答案算数：服务端的口给 None、客户端的给列表 -> 产物，缓存的也是产物；服务端的口给 []（没有配方）-> None；
    两个都给 None -> None，而且不记（换个线程问还答得出）。"""
    _reset()
    server = RecipePort({}, answers=False)                 # 客户端线程里的服务端口
    client = RecipePort({RAW: [{"input": RAW, "output": STEAK}]})
    Grilling.setPort("server", server)
    Grilling.setPort("client", client)
    _onThread("client")
    assert Grilling.resultOf(RAW) == STEAK and Grilling._cache[(RAW, 0)] == STEAK
    _onThread("server")
    server.answers = True                                  # 服务端线程：服务端的口答得出，读到的是记着的产物
    assert Grilling.resultOf(RAW) == STEAK and server.calls == 1 and client.calls == 1
    assert Grilling.resultOf("minecraft:dirt") is None and server.calls == 2, "服务端的口给 []：没有配方"
    assert Grilling._cache[("minecraft:dirt", 0)] is None
    server.answers = client.answers = False
    assert Grilling.resultOf("minecraft:stick") is None and ("minecraft:stick", 0) not in Grilling._cache, "都答不了：不记"
    _onThread("client")
    client.answers = True
    client.recipes["minecraft:stick"] = [{"output": "mymod:charcoal_stick"}]
    assert Grilling.resultOf("minecraft:stick") == "mymod:charcoal_stick", "换个线程问，答得出的那个口就算数"
    _reset()


def testAThreadRemembersWhichSideAnswersThere():
    """2026-11-28 实机（单机）：客户端线程里去问服务端的口，引擎给 None 之外还往日志里记两行 ERROR（"Not on server thread" /
    "get_client_recipes_by_input error: level is null"），每问一种表里没有的东西两行。哪一端在这个线程里答得出记着，下次在这个线程里先问它：
    客户端线程一局里至多白问服务端的口一次（[] 也是答案，不再往下问）；服务端线程先问自己的口、不碰客户端的；记着的那一端后来答不了了
    照旧挨个问；换了口（setPort）记着的全丢。"""
    _reset()
    server = RecipePort({}, answers=False)                 # 客户端线程里的服务端口：什么都给 None
    client = RecipePort({RAW: [{"output": STEAK}], "mymod:fish": [{"output": "mymod:cooked_fish"}]})
    Grilling.setPort("server", server)
    Grilling.setPort("client", client)
    _onThread("client")
    assert Grilling.resultOf(RAW) == STEAK and (server.calls, client.calls) == (1, 1), "头一回照 SIDES 挨个问：服务端的口白问一次"
    assert Grilling.resultOf("mymod:fish") == "mymod:cooked_fish" and Grilling.resultOf("minecraft:dirt") is None
    assert (server.calls, client.calls) == (1, 3), "之后在这个线程里只问客户端的口"
    _onThread("server")
    server.answers = True                                  # 服务端线程里服务端的口答得出
    server.recipes["mymod:meat"] = [{"output": "mymod:cooked_meat"}]
    assert Grilling.resultOf("mymod:meat") == "mymod:cooked_meat" and (server.calls, client.calls) == (2, 3), "服务端线程先问自己的口"
    assert Grilling.resultOf("mymod:leaf") is None and (server.calls, client.calls) == (3, 3), "不碰客户端的口"
    _onThread("client")
    client.answers = False
    server.recipes["mymod:late"] = [{"output": "mymod:late_done"}]
    assert Grilling.resultOf("mymod:late") == "mymod:late_done" and (server.calls, client.calls) == (4, 4), "记着的那一端答不了了：照旧挨个问"
    _onThread("loader")
    Grilling.setPort("client", client)                     # 换了口（在别的线程里装的）：记着的全丢，照 SIDES 从头问
    _onThread("client")
    client.answers, server.answers = True, False
    assert Grilling.resultOf(RAW) == STEAK and (server.calls, client.calls) == (5, 5)
    _reset()


def testAThreadFirstAsksTheSideThatInstalledItsPortThere():
    """2026-12-17 第七轮 A 局：客户端线程头一回问一样表里没有的东西，还是先问了服务端的口，日志里记了那两行 ERROR 各一次。
    各端的口是它自己的入口在自己的线程里装的：记下装口的线程，这个线程还没记着谁答得出时先问在这里装口的那一端；
    别的线程照 SIDES；卸下一端的口，它装口的线程也不记了。"""
    _reset()
    server = RecipePort({}, answers=False)                 # 客户端线程里的服务端口：什么都给 None
    client = RecipePort({RAW: [{"output": STEAK}]})
    _onThread("server-thread")
    Grilling.setPort("server", server)
    _onThread("client-thread")
    Grilling.setPort("client", client)
    assert Grilling.resultOf(RAW) == STEAK and (server.calls, client.calls) == (0, 1), "客户端线程头一回就问客户端的口"
    _onThread("server-thread")
    server.answers = True
    server.recipes["mymod:meat"] = [{"output": "mymod:cooked_meat"}]
    assert Grilling.resultOf("mymod:meat") == "mymod:cooked_meat" and (server.calls, client.calls) == (1, 1), "服务端线程先问服务端的口"
    _onThread("someone-else")
    server.recipes["mymod:fish"] = [{"output": "mymod:cooked_fish"}]
    assert Grilling.resultOf("mymod:fish") == "mymod:cooked_fish" and (server.calls, client.calls) == (2, 1), "别的线程照 SIDES"
    Grilling.setPort("client", None)
    assert Grilling._homes == {"server-thread": "server"}, "卸下客户端的口：它装口的线程不记了"
    _reset()
    assert Grilling._homes == {}


def testTheRealThreadIdentityTellsThreadsApart():
    import threading
    seen = []
    worker = threading.Thread(target=lambda: seen.append(Grilling._thread()))
    worker.start()
    worker.join()
    here = Grilling._thread()
    assert here is not None and here == Grilling._thread() and seen and seen[0] is not None and seen[0] != here


def testTheShapeMeasuredInGame():
    """3.10 实机（两端一样）：GetRecipesByInput("minecraft:beef", "campfire", 0, 1) 的原样返回值。"""
    measured = [{'input': 'minecraft:beef', 'output': 'minecraft:cooked_beef'}]
    assert Grilling.cookedOf(measured, "minecraft:beef") == "minecraft:cooked_beef"
    assert Grilling.cookedOf([{'input': 'arris:minced_beef', 'output': 'arris:beef_patty'}], "arris:minced_beef") == "arris:beef_patty"
    for egg in ("minecraft:egg", "minecraft:blue_egg", "minecraft:brown_egg"):
        assert Grilling.cookedOf([{'input': egg, 'output': 'arris:fried_egg'}], egg) == "arris:fried_egg", egg


def testBrewingIsNotGrilling():
    """药水按营火问，引擎把酿造配方也带回来（多一个 reagent）：不能煎；同一份里真有营火配方的照样认。"""
    potion = "minecraft:potion"
    brewing = [{"input": "minecraft:potion:0", "output": "minecraft:splash_potion:0", "reagent": "minecraft:gunpowder:0"},
               {"input": "minecraft:potion:0", "output": "minecraft:potion:4", "reagent": "minecraft:nether_wart:0"}]
    assert Grilling.cookedOf(brewing, potion) is None
    assert Grilling.cookedOf(brewing + [{"input": potion, "output": STEAK}], potion) == STEAK
    _reset()
    Grilling.setPort("server", RecipePort({potion: brewing}))
    assert Grilling.resultOf(potion, 0) is None and not Grilling.canCook(potion, 5)
    _reset()


def testTheShapesItReads():
    shapes = [
        [{"output": "mymod:steak"}],
        [{"output": "mymod:steak:0"}],
        [{"output": {"item": "mymod:steak", "count": 2}}],
        [{"output": {"itemName": "mymod:steak", "auxValue": 0}}],
        [{"result": [{"item": "mymod:steak", "data": 0}]}],
        [{"result": {"newItemName": "mymod:steak"}}],
        [{"minecraft:recipe_furnace": {"input": {"item": RAW}, "output": {"item": "mymod:steak"}, "tags": ["campfire"]}}],
        [{"output": {"item": ["mymod:steak", "mymod:other"]}}],
        [{"output": 7}, {"output": "mymod:steak"}],
        ({"output": "mymod:steak"},),
    ]
    for recipes in shapes:
        assert Grilling.cookedOf(recipes, RAW) == "mymod:steak", recipes
    assert Grilling.cookedOf([{"output": "steak"}]) == "minecraft:steak", "没写命名空间的是原版"
    for recipes in (None, "mymod:steak", 3, [], [None], [42], [{"output": None}], [{"output": 3}], [{"tags": ["campfire"]}],
                    [{"output": ""}], [{"output": "a:b:c"}], [{"output": RAW}], {"output": "mymod:steak"}):
        assert Grilling.cookedOf(recipes, RAW) is None, recipes


class FakeRecipeComp(object):
    def __init__(self):
        self.asked = []

    def GetRecipesByInput(self, inputIdentifier, tag, aux=0, maxResultNum=-1):
        self.asked.append((inputIdentifier, tag, aux, maxResultNum))
        return [{"output": STEAK}] if inputIdentifier == RAW else []


def testTheEnginePortAsksForCampfireRecipes():
    comp = FakeRecipeComp()
    port = TagPort.EnginePort(lambda: object(), recipes=lambda: comp)
    assert port.campfireRecipes(RAW, 0) == [{"output": STEAK}] and port.campfireRecipes("minecraft:stick") == []
    assert comp.asked == [(RAW, "campfire", 0, -1), ("minecraft:stick", "campfire", 0, -1)]
    assert TagPort.EnginePort(lambda: object()).campfireRecipes(RAW) is None, "没有配方组件"

    class Odd(object):
        def GetRecipesByInput(self, *args):
            return "not a list"
    assert TagPort.EnginePort(lambda: object(), recipes=Odd).campfireRecipes(RAW) is None


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
