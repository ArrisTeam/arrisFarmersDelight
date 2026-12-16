# -*- coding: utf-8 -*-
# runner: both
"""设备接口的砧板（Server/DeviceBoard.py，经门面 ext.devices）：状态、放上去、取下来、切一件，各个原因码、said / swing / toolDamage、simulate。
引擎是 deviceskit（fakeengine + skilletkit）里的假的。

放上去、取下来、切一件和经典右键是同一步（Server/CuttingBoard 的 putOn / takeOff / cutOne）：声音、碎屑、广播一样；和玩家不同的是只收切得了的东西、
工具是调用方给的字典（不扣耐久，只报 toolDamage）、产物进回答的 items 不弹到世界里、提示收进 said 不发给谁。
"""
from __future__ import print_function

import deviceskit as K
import fdtest
from deviceskit import MAID, POS, devices, item, world

BoardSounds = fdtest.load("Shared.Rules.BoardSounds")
recipes = K.Facade.getExtensionApi("server").recipes

CABBAGE, LEAF, KNIFE, AXE, LOG = "arris:cabbage", "arris:cabbage_leaf", "arris:iron_knife", "minecraft:iron_axe", "minecraft:oak_log"
INVALID_ITEM, INVALID_TOOL, UNSTORABLE = u"这东西可不能切啊……", u"或许得换个工具……", u"这东西放不上砧板……"


def _knife(durability=100, **extra):
    return item(KNIFE, 1, durability=durability, **extra)


def _cut(tool, **extra):
    return devices.operate(MAID, POS, 0, "board.cut", item=tool, **extra)


def _shape(items):
    return [(i["newItemName"], i["count"]) for i in items]


def testTheViewTellsWhatIsOnTheBoardAndHowItIsCut():
    K.reset()
    K.placeBoard()
    view = devices.view(POS, 0)
    assert (view["kind"], view["item"], view["carved"], view["recipe"], view["idle"]) == ("cutting_board", None, False, None, True)
    data = K.placeBoard(board=item(CABBAGE, 3))
    view = devices.view(POS, 0)
    assert (view["item"]["newItemName"], view["item"]["count"], view["carved"]) == (CABBAGE, 3, False) and view["idle"] is False
    assert view["recipe"] == recipes.findRecipe("cutting", CABBAGE, 0) and view["recipe"]["result"][0]["item"] == LEAF, view["recipe"]
    data["cuttingDict"], data["isItemCarved"] = _knife(), 1
    view = devices.view(POS, 0)
    assert view["carved"] is True and view["recipe"] is None, "插着的工具：不能切"
    data["cuttingDict"], data["isItemCarved"] = None, None
    data["dishLayers"] = [item("minecraft:bread", 1)]
    assert devices.view(POS, 0)["idle"] is False, "摆着站点的菜：不空闲"


def testPuttingCuttableThingsOnTheBoardStacksThemLikeThePlayer():
    K.reset()
    data = K.placeBoard()
    world.maxStack[CABBAGE] = 16
    answer = devices.insert(MAID, POS, 0, "board.item", item=item(CABBAGE, 10), count=10)
    assert answer["ok"] and answer["moved"] == 10 and answer["swing"] is True and answer["said"] == []
    answer = devices.insert(MAID, POS, 0, "board.item", item=item(CABBAGE, 10), count=10)
    assert answer["ok"] and answer["moved"] == 6 and answer["error"] == "full", "叠到堆叠上限"
    assert data["cuttingDict"]["count"] == 16 and data["isItemCarved"] == 0, "放上去的是躺着的"
    sounds = [name for name, _pos in world.sounds]
    assert sounds == [BoardSounds.FD_PLACE[0]] * 2, sounds
    assert [p["items"]["0"]["count"] for p in K.published("board")] == [10, 16], "和玩家放一下一样广播"
    assert devices.insert(MAID, POS, 0, "board.item", item=item(CABBAGE, 1))["error"] == "full"


def testTheBoardTakesOnlyWhatItCanCut():
    K.reset()
    K.placeBoard()
    answer = devices.insert(MAID, POS, 0, "board.item", item=item("minecraft:stick", 1))
    assert answer["ok"] is False and answer["error"] == "no_recipe" and answer["said"] == [], "玩家放上去不弹提示"
    odd = item(CABBAGE, 1, userData={"bad": {1: 2}})
    answer = devices.insert(MAID, POS, 0, "board.item", item=odd)
    assert answer["error"] == "wrong_item" and answer["said"] == [UNSTORABLE], "数据存不进方块：玩家那一下的提示"


def testAnotherThingACarvedToolOrADishOccupiesTheBoard():
    K.reset()
    data = K.placeBoard(board=item(CABBAGE, 1))
    assert devices.insert(MAID, POS, 0, "board.item", item=item("minecraft:beef", 1))["error"] == "occupied"
    data["cuttingDict"], data["isItemCarved"] = item(AXE, 1), 1
    assert devices.insert(MAID, POS, 0, "board.item", item=item(CABBAGE, 1))["error"] == "occupied"
    data["cuttingDict"], data["isItemCarved"] = None, None
    data["dishLayers"] = [item("minecraft:bread", 1)]
    assert devices.insert(MAID, POS, 0, "board.item", item=item(CABBAGE, 1))["error"] == "occupied"
    assert world.calls == [] and world.sounds == []


def testTakingTheBoardBack():
    K.reset()
    data = K.placeBoard(board=item(CABBAGE, 5))
    answer = devices.extract(MAID, POS, 0, "board.item", count=2)
    assert answer["ok"] and answer["moved"] == 2 and _shape(answer["items"]) == [(CABBAGE, 2)] and data["cuttingDict"]["count"] == 3
    answer = devices.extract(MAID, POS, 0, "board.item")
    assert answer["moved"] == 3 and data["cuttingDict"] is None
    assert [name for name, _pos in world.sounds] == [BoardSounds.FD_TAKE[0]] * 2, "取回那一声"
    assert world.players == {} and devices.extract(MAID, POS, 0, "board.item")["error"] == "empty", "不进谁的背包"
    data["cuttingDict"], data["isItemCarved"] = item(AXE, 1, durability=200), 1
    answer = devices.extract(MAID, POS, 0, "board.item")
    assert _shape(answer["items"]) == [(AXE, 1)] and answer["items"][0]["durability"] == 200 and data["isItemCarved"] is None, \
        "插着的工具也取得下来，数据原样，插着的标记清掉"


def testCuttingOneGivesItsProductsAndTellsWhatThePlayerWouldHear():
    K.reset()
    data = K.placeBoard(board=item(CABBAGE, 2))
    answer = _cut(_knife(100))
    assert answer["ok"] and answer["result"] == "cut" and answer["swing"] is True and answer["moved"] == 0, answer
    assert _shape(answer["items"]) == [(LEAF, 2)] and answer["toolDamage"] == 1 and answer["said"] == [u"还剩1个……"]
    assert data["cuttingDict"]["count"] == 1 and world.spawned == [], "产物不弹到世界里"
    assert [call[1] for call in world.calls if call[1] in ("PlayCrumbs", "OnBlockItems")] == ["PlayCrumbs", "OnBlockItems"]
    assert len(world.sounds) == 1, "切一件响一声（刀声）"
    answer = _cut(_knife(100))
    assert answer["said"] == [] and data["cuttingDict"] is None and data["isItemCarved"] is None, "最后一件：不提示还剩几个"
    assert _cut(_knife(100))["error"] == "empty"
    assert K.tips() == [], "提示不发给谁"


def testTheWrongToolOrNoRecipeIsRefusedWithThePlayersTip():
    K.reset()
    data = K.placeBoard(board=item(CABBAGE, 2))
    answer = _cut(item(AXE, 1, durability=10))
    assert (answer["ok"], answer["error"], answer["said"], answer["swing"]) == (False, "need_tool", [INVALID_TOOL], False)
    assert _cut(None)["error"] == "need_tool", "没给工具"
    data["cuttingDict"] = item("minecraft:stick", 1)
    answer = _cut(_knife())
    assert (answer["error"], answer["said"]) == ("no_recipe", [INVALID_ITEM])
    data["cuttingDict"], data["isItemCarved"] = _knife(), 1
    assert _cut(_knife())["error"] == "occupied", "插着的工具不能切"
    data["cuttingDict"], data["isItemCarved"] = item(LOG, 1), 0
    answer = _cut(item(AXE, 1, durability=10))
    assert answer["ok"] and _shape(answer["items"]) == [("minecraft:stripped_oak_log", 1), ("arris:tree_bark", 1)], "原木要斧头削"


def testTheToolPicksWhichRecipeOfTheSameThingCutsAndTheViewListsThemAll():
    """同一样原料按工具分几条配方：board.cut 按给的工具挑那条（和玩家同一个判法，CuttingStation.recipeForTool），两条都不认是 need_tool；
    view 的 recipe 照旧是第一条，recipes 是全部几条（findRecipes 的样子）。"""
    Cutting = fdtest.load("Shared.Data.Cutting")
    pearl = ("minecraft:ender_pearl", 0)
    first = {"itemList": [{"itemName": "ends_delight:ender_pearl_grain", "count": 4}], "tool": Cutting.knifeList, "id": "ends_delight:cutting/ender_pearl"}
    second = {"itemList": [{"itemName": "endersdelight:ender_shard", "count": 2}], "tool": ["minecraft:cobblestone"], "id": "endersdelight:cutting/ender_pearl"}
    Cutting.CuttingBoardDict[pearl], Cutting.CuttingVariantDict[pearl] = first, [second]
    try:
        K.reset()
        data = K.placeBoard(board=item(pearl[0], 3))
        view = devices.view(POS, 0)
        assert view["recipe"]["id"] == first["id"] and [one["id"] for one in view["recipes"]] == [first["id"], second["id"]]
        assert view["recipes"] == recipes.findRecipes("cutting", pearl[0], 0)
        answer = _cut(item("minecraft:cobblestone", 1))
        assert answer["ok"] and _shape(answer["items"]) == [("endersdelight:ender_shard", 2)] and answer["toolDamage"] == 0, answer
        answer = _cut(_knife(10))
        assert answer["ok"] and _shape(answer["items"]) == [("ends_delight:ender_pearl_grain", 4)] and answer["toolDamage"] == 1
        answer = _cut(item("minecraft:stone", 1))
        assert (answer["ok"], answer["error"], answer["said"]) == (False, "need_tool", [INVALID_TOOL]) and data["cuttingDict"]["count"] == 1
        assert _cut(item("minecraft:cobblestone", 1), simulate=True)["items"] == [{"newItemName": "endersdelight:ender_shard", "newAuxValue": 0, "count": 2}]
    finally:
        Cutting.CuttingBoardDict.pop(pearl, None)
        Cutting.CuttingVariantDict.pop(pearl, None)
    K.reset()
    K.placeBoard()
    assert devices.view(POS, 0)["recipes"] == [], "空着：没有配方"


def testToolDamageFollowsTheBoardsOwnRules():
    K.reset()
    K.placeBoard(board=item(CABBAGE, 8))
    assert _cut(_knife(0))["toolDamage"] == 1, "剩 0 也掉（降到 0 以下才碎，调用方自己判）"
    assert _cut(item(KNIFE, 1))["toolDamage"] == 0, "没有耐久的字典：不掉"
    world.addPlayer("p1", creative=True, pos=(10.5, 64.0, 8.5))
    answer = devices.operate("p1", POS, 0, "board.cut", item=_knife(50))
    assert answer["ok"] and answer["toolDamage"] == 0, "执行者是创造模式的玩家：不磨"
    world.players["p1"]["creative"] = False
    assert devices.operate("p1", POS, 0, "board.cut", item=_knife(50))["toolDamage"] == 1
    assert K.tips() == [] and world.players["p1"]["given"] == [] and world.players["p1"]["hand"] is None, "玩家当执行者也不碰他的背包和手"


def testSimulateCutsNothingAndPredictsTheExpectedShare():
    K.reset()
    data = K.placeBoard(board=item(CABBAGE, 3))
    answer = _cut(_knife(100), simulate=True)
    assert answer["ok"] and _shape(answer["items"]) == [(LEAF, 2)] and answer["toolDamage"] == 1 and answer["said"] == [u"还剩2个……"]
    assert data["cuttingDict"]["count"] == 3 and world.calls == [] and world.sounds == []
    sim = devices.insert(MAID, POS, 0, "board.item", item=item(CABBAGE, 70), count=70, simulate=True)
    assert sim["moved"] == 61 and sim["error"] == "full" and data["cuttingDict"]["count"] == 3
    sim = devices.extract(MAID, POS, 0, "board.item", count=2, simulate=True)
    assert sim["moved"] == 2 and data["cuttingDict"]["count"] == 3 and world.sounds == []


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
