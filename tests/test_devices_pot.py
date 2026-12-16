# -*- coding: utf-8 -*-
# runner: both
"""设备接口的厨锅（Server/DevicePot.py，经门面 ext.devices）：状态的各个键、放料（原料格 / 容器格）、取东西（成品格带经验 / 原料格 / 容器格）、
各个原因码、simulate 什么都不改。引擎是 deviceskit（fakeengine + skilletkit）里的假的，不要沉浸式交互前置。

契约（D:/tmp/fd-maid/CONTRACT-DEVICES.md §3、§4）：原料格放进一格（给了 slot 放那一格，没给放序号最小的空格、不往有东西的格子上叠），
容器格同样的东西叠上去；成品格取走照经典界面算经验（记着的份数一次给完、清零，不生成经验球）；放了一部分 ok 为真、error 是 full。
"""
from __future__ import print_function

import random as realRandom

import deviceskit as K
from deviceskit import MAID, POS, devices, item, world

TOMATO, BOWL, SAUCE, BEEF = "arris:tomato", "minecraft:bowl", "arris:tomato_sauce", "minecraft:beef"


class _Roll(object):
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


def _insert(action, stack, count=1, **extra):
    return devices.insert(MAID, POS, 0, action, item=stack, count=count, **extra)


def _extract(action, count=None, **extra):
    return devices.extract(MAID, POS, 0, action, count=count, **extra)


def testTheViewOfAnEmptyHotPotHasEveryKeyAndIsIdle():
    K.reset()
    K.placePot()
    view = devices.view(POS, 0)
    for key in ("kind", "block", "pos", "dimensionId", "idle", "heated", "inputs", "container", "output", "pending", "cooking", "match"):
        assert key in view, key
    assert (view["kind"], view["block"], view["pos"], view["dimensionId"]) == ("cooking_pot", "arris:cooking_pot", POS, 0)
    assert view["inputs"] == [None] * 6 and view["container"] is None and view["output"] is None and view["pending"] is None
    assert view["heated"] is True and view["cooking"] is None and view["match"] is None and view["idle"] is True


def testTheViewTellsWhatIsCookingAndHowLongThisServingHasLeft():
    K.reset()
    data = K.placePot(timer=3.5, timerTotal=5.0)
    _insert("pot.ingredient", item(TOMATO, 2), count=2)
    _insert("pot.ingredient", item(TOMATO, 2), count=2)
    view = devices.view(POS, 0)
    assert [cell and (cell["newItemName"], cell["count"]) for cell in view["inputs"]] == [(TOMATO, 2), (TOMATO, 2), None, None, None, None]
    assert view["match"]["id"] == "farmersdelight:cooking/tomato_sauce" and view["match"]["container"] == (BOWL, 0)
    cooking = view["cooking"]
    assert cooking["result"]["newItemName"] == SAUCE and cooking["recipeId"] == "farmersdelight:cooking/tomato_sauce"
    assert (cooking["remaining"], cooking["total"], cooking["container"]) == (3.5, 5.0, (BOWL, 0)), cooking
    assert view["idle"] is False
    data["previewItemSlot"] = [item(SAUCE, 2)]
    view = devices.view(POS, 0)
    assert view["pending"]["count"] == 2 and view["cooking"] is not None, "预览槽是同一道菜：接着煮"
    data["previewItemSlot"] = [item("arris:beef_stew", 1)]
    assert devices.view(POS, 0)["cooking"] is None, "预览槽被别的菜占着：不煮"
    data["previewItemSlot"] = [item(SAUCE, 64)]
    assert devices.view(POS, 0)["cooking"] is None, "成品放不下：不煮"


def testWithoutHeatOrWithoutAMatchNothingIsCooking():
    K.reset()
    K.placePot(below=("minecraft:stone", None))
    _insert("pot.ingredient", item(TOMATO, 1))
    _insert("pot.ingredient", item(TOMATO, 1))
    view = devices.view(POS, 0)
    assert view["heated"] is False and view["match"] is not None and view["cooking"] is None
    K.reset()
    K.placePot()
    _insert("pot.ingredient", item("minecraft:dirt", 1))
    view = devices.view(POS, 0)
    assert view["match"] is None and view["cooking"] is None and view["idle"] is False


def testAnIngredientGoesIntoTheLowestEmptySlotAndNeverOntoAnotherOne():
    K.reset()
    K.placePot()
    answer = _insert("pot.ingredient", item(TOMATO, 5), count=3)
    assert answer["ok"] and answer["moved"] == 3 and answer["error"] is None and answer["swing"] is True, answer
    assert sorted(answer) == sorted(K.Calls.KEYS) and answer["items"] == [] and answer["said"] == []
    answer = _insert("pot.ingredient", item(TOMATO, 5), count=2)
    assert answer["moved"] == 2 and K.cells()[:2] == [(TOMATO, 3), (TOMATO, 2)], "没给 slot：放下一个空格，不叠到 0 号格上"
    for _ in range(4):
        _insert("pot.ingredient", item(BEEF, 1))
    answer = _insert("pot.ingredient", item(BEEF, 1))
    assert answer["ok"] is False and answer["error"] == "full" and answer["moved"] == 0 and answer["swing"] is False


def testAGivenSlotTakesTheSameThingOnTopOrRefusesAnotherOne():
    K.reset()
    K.placePot()
    world.maxStack[TOMATO] = 16
    assert _insert("pot.ingredient", item(TOMATO, 10), count=10, slot=4)["moved"] == 10
    answer = _insert("pot.ingredient", item(TOMATO, 10), count=10, slot=4)
    assert answer["ok"] and answer["moved"] == 6 and answer["error"] == "full", "放了一部分：ok 为真、error 是 full"
    assert K.cells()[4] == (TOMATO, 16)
    assert _insert("pot.ingredient", item(TOMATO, 1), slot=4)["error"] == "full"
    assert _insert("pot.ingredient", item(BEEF, 1), slot=4)["error"] == "occupied"
    renamed = item(TOMATO, 1, userData={"display": {"Name": {"__type__": 8, "__value__": "x"}}})
    assert _insert("pot.ingredient", renamed, slot=4)["error"] == "occupied", "数据不一样的不算同一种"


def testRunningOutOfTheItemIsNotAnError():
    K.reset()
    K.placePot()
    answer = _insert("pot.ingredient", item(TOMATO, 2), count=5)
    assert answer["ok"] and answer["moved"] == 2 and answer["error"] is None, "手上那件只有 2 个：放完了停下，不是满了"


def testTheCallersItemIsNeverChanged():
    K.reset()
    K.placePot()
    given = item(TOMATO, 4, userData={"tag": {"__type__": 8, "__value__": "a"}})
    before = repr(sorted(given.items()))
    _insert("pot.ingredient", given, count=3)
    assert repr(sorted(given.items())) == before
    stored = world.containers[(0,) + POS][0]
    assert stored["count"] == 3 and stored["userData"] == given["userData"], "数据跟着放进去"


def testTheContainerSlotStacksTheSameThing():
    K.reset()
    K.placePot()
    assert _insert("pot.container", item(BOWL, 4), count=4)["moved"] == 4
    assert _insert("pot.container", item(BOWL, 4), count=2)["moved"] == 2
    assert K.cells()[6] == (BOWL, 6)
    assert _insert("pot.container", item("minecraft:glass_bottle", 1))["error"] == "occupied"


def testTakingTheOutputGivesTheExperienceTheClassicScreenGivesWithoutAnOrb():
    K.reset()
    data = K.placePot()
    world.containers[(0,) + POS][7] = item(SAUCE, 5)
    K.PotContainer.addUsed(data, SAUCE, 8)                 # 煮了 8 份番茄酱：8 x 0.35 = 2.8
    sim = _extract("pot.output", count=2, simulate=True)
    assert sim["ok"] and sim["moved"] == 2 and abs(sim["experience"] - 2.8) < 1e-9, "simulate：不掷零头的期望"
    assert K.cells()[7] == (SAUCE, 5) and data["potUsed"] == {SAUCE: 8}, "simulate 什么都不改"
    K.PotContainer.random = _Roll(0.0)
    try:
        answer = _extract("pot.output", count=2)
    finally:
        K.PotContainer.random = realRandom
    assert answer["ok"] and answer["moved"] == 2 and [(i["newItemName"], i["count"]) for i in answer["items"]] == [(SAUCE, 2)]
    assert answer["experience"] == 3.0 and isinstance(answer["experience"], float), "整数 2 加零头 0.8 掷中进一"
    assert data["potUsed"] is None and K.cells()[7] == (SAUCE, 3), "记着的份数一次给完、清零"
    assert world.spawned == [] and world.calls == [], "不生成经验球，不发什么"
    answer = _extract("pot.output")
    assert answer["moved"] == 3 and answer["experience"] == 0.0 and K.cells()[7] is None
    assert _extract("pot.output")["error"] == "empty"


def testTakingIngredientsBackBySlotOrAllAndPiledUp():
    K.reset()
    K.placePot()
    world.maxStack[TOMATO] = 16
    for slot, count in ((0, 10), (2, 10), (3, 1)):
        _insert("pot.ingredient", item(TOMATO, count), count=count, slot=slot)
    _insert("pot.ingredient", item(BEEF, 2), count=2, slot=5)
    answer = _extract("pot.ingredient", slot=2, count=4)
    assert answer["moved"] == 4 and K.cells()[2] == (TOMATO, 6)
    answer = _extract("pot.ingredient")
    assert answer["moved"] == 19 and K.cells()[:6] == [None] * 6
    assert [(i["newItemName"], i["count"]) for i in answer["items"]] == [(TOMATO, 16), (TOMATO, 1), (BEEF, 2)], "同样的东西叠在一起，每叠不超过上限"
    assert _extract("pot.ingredient")["error"] == "empty" and _extract("pot.ingredient", slot=1)["error"] == "empty"


def testTakingTheContainerBack():
    K.reset()
    K.placePot()
    _insert("pot.container", item(BOWL, 3), count=3)
    answer = _extract("pot.container", count=1)
    assert answer["moved"] == 1 and K.cells()[6] == (BOWL, 2) and answer["experience"] == 0.0
    assert _extract("pot.container")["moved"] == 2 and _extract("pot.container")["error"] == "empty"


def testSimulateChangesNothing():
    K.reset()
    K.placePot()
    _insert("pot.ingredient", item(TOMATO, 3), count=3)
    before = K.cells()
    for answer in (_insert("pot.ingredient", item(BEEF, 2), count=2, simulate=True),
                   _insert("pot.container", item(BOWL, 2), count=2, simulate=True),
                   _extract("pot.ingredient", simulate=True)):
        assert answer["ok"] and answer["moved"] in (2, 3), answer
    assert K.cells() == before and world.calls == []
    assert _insert("pot.ingredient", item(BEEF, 1), slot=0, simulate=True)["error"] == "occupied", "预测的原因码照真做的给"


def testOnlyThePotActionsFitAPot():
    K.reset()
    K.placePot()
    for verb, action in (("insert", "board.item"), ("insert", "pot.output"), ("extract", "stove.item"), ("extract", "nonsense")):
        answer = getattr(devices, verb)(MAID, POS, 0, action, **({"item": item(TOMATO)} if verb == "insert" else {}))
        assert answer["error"] == "bad_action", (verb, action, answer)
    assert devices.operate(MAID, POS, 0, "board.cut", item=item("arris:iron_knife"))["error"] == "bad_action"


if __name__ == "__main__":
    import fdtest
    raise SystemExit(fdtest.run(globals()))
