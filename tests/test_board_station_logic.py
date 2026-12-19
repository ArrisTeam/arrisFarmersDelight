# -*- coding: utf-8 -*-
# runner: both
"""砧板站点的服务端逻辑（Compat/Diegesis/BoardLogic.py + BoardChop / BoardAssemble / BoardGive / BoardSlots，前置包的 Manager 是真的）：
放上去、一刀刀切、整叠切开、工具磨损、摆盘做成、取回、插工具、书里放料。引擎是 potfake 的假引擎（boardkit 补了物品类型和耐久）。
用例照 HoD 的 BoardTests：sixteenAreCutAtOnce、anEmptyHandCutsWithTheKnifeInTheInventory、aKnifeInTheOffHandCuts、marksAreCutInOrderAtNewPlaces、
anIgnoredChopIsAnswered、anotherCookKeepsTheMarks、aBurgerIsBuiltFromTheBreadUp、aSaladStartsFromItsBowl、theBookLaysADishFromTheInventory、
theTopLayerComesBack、aToolIsStuckIntoTheBoardFromTheStation、whatTheHandHeldStaysWhenTheBoardCannotTakeIt。
"""
from __future__ import print_function

import random

import prereq  # noqa: F401 - 前置包不在这个仓库里：旁边没有它就跳过（tests/prereq.py）
import dgtest
import boardkit as K
from boardkit import fake

KNIFE = "arris:iron_knife"
CABBAGE = "arris:cabbage"
Dishes = K.potfake.load("Shared.Rules.DishStation")


def _knife(slot, durability=100, playerId="a"):
    fake.give(playerId, slot, KNIFE, 1)
    fake.world.players[playerId]["inv"][slot]["durability"] = durability


def _chop(manager, mark, playerId="a", **extra):
    return K.do(manager, playerId, K.custom("chop", mark=mark, at=8.0, **extra))


def _logic(manager):
    return manager.stations[(0, K.BOARD)].logic


def _state(manager):
    return manager.stations[(0, K.BOARD)].state


def _names(events):
    return [name for name, _data in events]


def _inv(slot, playerId="a"):
    return fake.world.players[playerId]["inv"][slot]


def _place(manager, name, count, slot=3, **data):
    """背包放好、点托盘拿到光标栈上、点板放上去；返回 place 动作被不被接受。"""
    K.carry(manager, slot, name, count)
    return K.do(manager, "a", K.custom("place", **data))


def testAnOldPrerequisiteGetsNoBoardStation():
    assert K.BoardLogic.register(type("OldApi", (), {"API_VERSION": 2})) is None, "太旧的前置包：不登记，砧板走经典玩法"
    assert K.BoardLogic.register(type("NoVersion", (), {})) is None


def testOpeningBindsTheBoardAndLayerSlotsAndSendsTheMarks():
    manager, data = K.setup()
    data["cuttingDict"] = {"newItemName": "minecraft:beef", "newAuxValue": 0, "count": 3}
    payload = K.opened(manager)
    state = payload["state"]
    assert sorted(state["slots"]) == ["board", "layers"] and state["slots"]["board"]["0"]["count"] == 3
    shared = state["data"]
    assert shared["marks"] == 0 and shared["plan"] == 1 and shared["style"] == "across" and shared["stroke"] == "cut" and shared["dish"] == ""
    assert len(shared["spots"]) == 1 and len(shared["angles"]) == 1


def testAWholeStackIsCarriedToTheBoardAndLiesThereToBeCut():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 20)
    assert K.board(data) == (CABBAGE, 20) and K.hand(manager) is None and _inv(3) is None, "整叠放上去，不止 16 个"
    assert _names(K.effects()) == ["placed"]
    assert _state(manager).getItem(("board", 0))["count"] == 20, "站点的槽就是方块里的那份"
    broadcast = [c for c in fake.calls if c[1] == "OnBlockItems"][-1][2][0]
    assert broadcast["items"]["0"]["count"] == 20, "旁观的人靠这条广播画"


def testEveryClientIsToldOnceWhichSideTheCookStandsOn():
    """HoD 的场景谁都看得见：转向开站的人那一侧，关了站停在那一侧。没在站点里的人靠这条广播（side），开站后的头一刻发一次；后来内容变了的广播不带它。"""
    def sent():
        payloads = [c[2][0] for c in fake.calls if c[1] == "OnBlockItems"]
        del fake.calls[:]
        return [(payload.get("side"), payload["items"]["0"].get("count")) for payload in payloads]
    manager, data = K.setup()
    data["cuttingDict"] = {"newItemName": CABBAGE, "newAuxValue": 0, "count": 3}
    K.opened(manager)                                      # a 在板的北边
    sent()
    manager.tick(0.05)
    assert sent() == [(0, 3)]
    manager.tick(0.05)
    K.opened(manager, "b")                                 # b 在东边：一个站点一个朝向，跟着头一个人
    manager.tick(0.05)
    assert sent() == []
    assert _place(manager, CABBAGE, 2) and sent() == [(None, 5)]
    for player in ("a", "b"):
        manager.close(player)
    sent()
    K.opened(manager, "b")
    manager.tick(0.05)
    assert sent() == [(90, 5)], "换个人从东边开：朝东"


def testRightClickPutsOneAndShiftClickFromTheTrayPutsTheWholeSlot():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 5, one=True)
    assert K.board(data) == (CABBAGE, 1) and K.hand(manager)["count"] == 4
    fake.give("a", 5, CABBAGE, 7)
    assert K.do(manager, "a", K.custom("place", **{"from": 5}))
    assert K.board(data) == (CABBAGE, 8) and _inv(5) is None, "Shift 点托盘：那一格整叠放上去"
    assert K.hand(manager)["count"] == 4, "光标栈上的没动"
    fake.give("a", 6, "minecraft:bread", 2)
    K.do(manager, "a", K.custom("place", **{"from": 6}))
    assert _inv(6)["count"] == 2 and K.board(data) == (CABBAGE, 8), "面包不放在等着切的菜上"
    assert K.do(manager, "a", K.custom("place", **{"from": 99})) and K.do(manager, "a", K.custom("place", **{"from": 20}))
    assert K.board(data) == (CABBAGE, 8), "越界的格号、空的格子：什么也不放"


def testWhatTheBoardRefusesBouncesBackAndTheHandKeepsIt():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "arris:tomato", 4)
    assert K.hand(manager)["count"] == 4 and K.board(data) is None
    assert K.effects() == [("refused", {"stack": {"newItemName": "arris:tomato", "newAuxValue": 0, "count": 1}})], "手上的留着，弹回的带一个当样子"


def testTheStackHeldAsTheBoardIsOpenedStaysQuietlyWhenTheBoardCannotTakeIt():
    manager, data = K.setup()
    K.opened(manager)
    fake.give("a", 0, "minecraft:cobblestone", 5)
    assert K.do(manager, "a", K.custom("place", **{"from": 0, "by_use": True}))
    assert _inv(0)["count"] == 5 and K.board(data) is None and K.effects() == [], "方块：一声不吭"
    fake.give("a", 1, CABBAGE, 4)
    K.do(manager, "a", K.custom("place", **{"from": 1, "by_use": True}))
    assert K.board(data) == (CABBAGE, 4) and _inv(1) is None, "食物整叠放下"
    K.effects()
    fake.give("a", 2, "minecraft:beef", 2)
    K.do(manager, "a", K.custom("place", **{"from": 2, "by_use": True}))
    assert _inv(2)["count"] == 2 and K.effects() == [], "别的食物留在手里，没有弹回也没有响"


def testOneChopCutsTheWholeStackOfCabbagesAndThePiecesGoToTheCook():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 2)
    K.effects()
    _knife(5)
    K.do(manager, "a", K.click(K.inv(5)))                    # 刀拿到光标栈上
    assert _chop(manager, 0)
    assert K.board(data) is None and K.count("arris:cabbage_leaf") == 4, "一刀把两个卷心菜都切开，叶子给厨师"
    assert K.hand(manager)["durability"] == 98, "每切一个磨损一次"
    events = K.effects()
    assert _names(events) == ["chopped"] and events[0][1]["tool"] == KNIFE and events[0][1]["item"] == CABBAGE
    assert events[0][1]["count"] == 2 and events[0][1]["done"] is True and events[0][1]["at"] == 8.0 and events[0][1]["yaw"] == 0


def testAnEmptyHandCutsWithTheKnifeInTheInventoryAndItStaysInItsSlot():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 2)
    _knife(7)
    assert K.hand(manager) is None
    assert _chop(manager, 0)
    assert K.board(data) is None and K.count("arris:cabbage_leaf") == 4
    assert _inv(7)["newItemName"] == KNIFE and _inv(7)["durability"] == 98, "刀留在原来的格子里"
    assert K.hand(manager) is None, "手上还是空的"


def testAToolWithNothingLeftStillCutsOnceAndOnlyThenBreaks():
    """和经典玩法、引擎一样，剩余耐久降到 0 以下才碎：剩 1 的切一件剩 0、还在；剩 0 的还能切最后一件，切完碎、响一声；一刀切一批时在碎的那一件停下。
    2026-12-20 以前站点里剩 0 的刀一件也切不了（最后一刀总被拒），剩 1 的切一件就碎。"""
    for left, count, cut, after in ((1, 1, 1, 0), (0, 1, 1, None), (0, 3, 1, None), (1, 3, 2, None), (2, 2, 2, 0)):
        manager, data = K.setup()
        K.opened(manager)
        assert _place(manager, CABBAGE, count)
        K.effects()
        _knife(7, left)
        del fake.calls[:]
        assert _chop(manager, 0) and _names(K.effects()) == ["chopped"], (left, count)
        assert K.count("arris:cabbage_leaf") == 2 * cut and K.board(data) == ((CABBAGE, count - cut) if count > cut else None), (left, count)
        knife = _inv(7)
        assert (knife["durability"] if knife and knife["newItemName"] == KNIFE else None) == after and K.count(KNIFE) == (after is not None), (left, count, knife)
        broken = [args[0]["soundName"] for _player, key, args in fake.calls if key == "OnPlaySound" and args[0]["soundName"] == "random.break"]
        assert len(broken) == (after is None), (left, count, broken)


def testTheSelectedSlotsKnifeIsPickedBeforeTheOffHandAndTheRest():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 1)
    _knife(2, 50)
    _knife(7, 60)
    fake.world.players["a"]["offhand"] = {"newItemName": KNIFE, "newAuxValue": 0, "count": 1, "durability": 70}
    fake.world.players["a"]["selected"] = 7
    assert _chop(manager, 0)
    assert _inv(7)["durability"] == 59 and _inv(2)["durability"] == 50, "先选中的快捷栏格"
    assert fake.world.players["a"]["offhand"]["durability"] == 70


def testAKnifeInTheOffHandCutsWhenNothingElseHasOne():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 2)
    fake.world.players["a"]["offhand"] = {"newItemName": KNIFE, "newAuxValue": 0, "count": 1, "durability": 70}
    assert _chop(manager, 0)
    assert K.board(data) is None and K.count("arris:cabbage_leaf") == 4
    assert fake.world.players["a"]["offhand"]["durability"] == 68, "刀留在副手"


def testNoKnifeNoCutAndAWrongToolDoesNotCutEither():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 1)
    K.effects()
    assert _chop(manager, 0) and _names(K.effects()) == ["refused"] and K.board(data) == (CABBAGE, 1), "没刀：refused，菜还在"
    K.advance(0.2)
    fake.give("a", 6, "minecraft:iron_axe", 1)
    assert _chop(manager, 0) and _names(K.effects()) == ["refused"] and K.board(data) == (CABBAGE, 1), "斧切不了卷心菜"
    K.advance(0.2)
    _knife(7)
    K.do(manager, "a", K.click(K.inv(6)))                    # 光标栈上拿着斧，背包里有刀
    assert _chop(manager, 0) and _names(K.effects()) == ["refused"], "光标栈上拿着不对的工具：不去背包里找（HoD 一样当没有刀）"
    K.do(manager, "a", K.click(K.inv(6)))
    K.advance(0.2)
    assert _chop(manager, 0) and K.board(data) is None, "手空了：背包里的刀切"


def testAChopWithGarbageIsRefusedNotARaise():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 1)
    _knife(7)
    K.effects()
    for bad in (None, "0", -1, 5, True, 1.5):
        assert K.do(manager, "a", K.custom("chop", mark=bad, at=8.0)) and _names(K.effects()) == ["refused"], bad
        K.advance(0.2)
    assert K.do(manager, "a", K.custom("chop", mark=0, at="x", yaw=7)), "位置、朝向是坏的：夹成缺省，照切"
    assert K.board(data) is None
    look = K.effects()[0][1]
    assert look["at"] == 8.0 and look["yaw"] == 0 and "at_x" not in look


def testSixteenAreCutAtOnceAndTheRestWaitsForTheNextChop():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 20)
    _knife(7, 250)
    assert _chop(manager, 0)
    assert K.board(data) == (CABBAGE, 4) and K.count("arris:cabbage_leaf") == 32, "一刀切 16 个，每个两片叶子"
    assert _logic(manager).cut.marks == 0, "下一个有自己的刀口"
    K.advance(0.2)
    assert _chop(manager, 0) and K.board(data) is None and K.count("arris:cabbage_leaf") == 40


def testHamTakesTwoChopsOneAtATimeInOrderAndNeverTwoInOneInstant():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "arris:ham", 2)
    _knife(7, 250)
    K.effects()
    assert _chop(manager, 1) and _names(K.effects()) == ["refused"], "第二刀在第一刀之前：拒绝"
    K.advance(0.2)
    assert _chop(manager, 0) and _names(K.effects()) == ["chopped"] and K.board(data) == ("arris:ham", 2), "一刀切不开火腿"
    assert _chop(manager, 1) and _names(K.effects()) == ["refused"], "两刀间隔不到 0.15 秒"
    K.advance(0.2)
    assert _chop(manager, 0) and _names(K.effects()) == ["refused"], "同一刀不能再落"
    K.advance(0.2)
    assert _chop(manager, 1) and K.board(data) is None
    assert K.count("minecraft:porkchop") == 4 and K.count("minecraft:bone") == 2, "产物和骨头都给厨师"


def testTwoRawChickensFallIntoTwoMarksFourCutsAndTwoBoneMeal():
    """JE rawChickenFallsIntoItsCuts（站点层）：两只生鸡躺在板上（两块鸡肉加一块骨粉：两刀），一刀切不开，最后一刀把两只都切开：
    4 块鸡肉、2 个骨粉给厨师（FD 的鸡一件切成 2 块 + 骨粉）。"""
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "minecraft:chicken", 2)
    assert K.board(data) == ("minecraft:chicken", 2), "生鸡躺着等切"
    assert _state(manager).getData()["plan"] == 2, "两块鸡肉加一块骨粉：两刀，不是一刀也不是三刀"
    _knife(7, 250)
    assert _chop(manager, 0)
    assert K.board(data) == ("minecraft:chicken", 2) and K.count("arris:chicken_cuts") == 0, "一刀切不开"
    K.advance(0.2)
    assert _chop(manager, 1)
    assert K.board(data) is None, "最后一刀把两只都切开"
    assert K.count("arris:chicken_cuts") == 4, "两只鸡的鸡肉给厨师"
    assert K.count("minecraft:bone_meal") == 2, "和它们的骨粉"
    assert _inv(7)["durability"] == 248, "每只鸡磨一次刀"


def _tool(slot, name, durability=250):
    fake.give("a", slot, name, 1)
    fake.world.players["a"]["inv"][slot]["durability"] = durability


def _cutAll(manager):
    """板上这件东西的每一刀依次落下（站点数据 plan 说几刀，两刀间隔 >= 0.15 秒）。"""
    for mark in range(_state(manager).getData()["plan"]):
        K.advance(0.2)
        assert _chop(manager, mark), mark


def testAnAxeStripsTwoLogsAndShearsCutLeatherArmourAtTheStation():
    """JE everyCutIsTheStations（站点层）：FD 的每一种切法都走站点，不只是做菜的：两根橡木用铁斧削成两根去皮橡木、给厨师树皮；
    一件皮胸甲用剪刀剪成皮革。"""
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "minecraft:oak_log", 2)
    assert K.board(data) == ("minecraft:oak_log", 2), "原木躺下等着削"
    assert _state(manager).getData()["stroke"] == "strip", "斧削皮"
    _tool(6, "minecraft:iron_axe")
    _cutAll(manager)
    assert K.board(data) is None
    assert K.count("minecraft:stripped_oak_log") == 2 and K.count("arris:tree_bark") >= 2, "削好的两根去皮原木，加树皮给厨师"
    assert _inv(6)["durability"] == 248, "每根磨一次斧"
    K.advance(0.2)
    assert _place(manager, "minecraft:leather_chestplate", 1, slot=4)
    assert K.board(data) == ("minecraft:leather_chestplate", 1), "皮甲躺下等着剪"
    assert _state(manager).getData()["stroke"] == "snip", "剪刀剪"
    _tool(8, "minecraft:shears")
    _cutAll(manager)
    assert K.board(data) is None and K.count("minecraft:leather") >= 1, "剪成了皮革"


def testTheChoppedEffectCallsOnlyWhatIsDrawnAsABlockABlockNotFlowersAndWildCrops():
    """chopped 的 block 是 JE 里 chopped 的 block（ItemVoxels.icon(worked).isEmpty()，画成立着的方块）：碎屑从方块顶面起飞、最后一刀在方块中心炸开、
    食物不飘走。花、野生作物、蘑菇丛基岩版的 itemType 也是 block，JE 里却是一张平面图标、像食物一样平躺：block 是假的。原木是真的方块。"""
    for name, tool, block in (("minecraft:poppy", "arris:iron_knife", False), ("arris:wild_cabbages", "arris:iron_knife", False),
                              ("minecraft:oak_log", "minecraft:iron_axe", True)):
        manager, data = K.setup()
        K.opened(manager)
        assert _place(manager, name, 1)
        _tool(6, tool)
        K.effects()
        K.advance(0.2)
        assert _chop(manager, 0)
        chopped = [payload for effect, payload in K.effects() if effect == "chopped"]
        assert len(chopped) == 1 and chopped[0]["block"] is block and chopped[0]["item"] == name, (name, chopped)


def testAxeAndShearsDoNotCutWhatTheyDoNotCutAtTheStation():
    """板上是原木、手里是剪刀，或者板上是皮甲、手里是斧：刀口拒绝，板上的东西原样。"""
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "minecraft:oak_log", 2)
    _tool(8, "minecraft:shears")
    K.effects()
    assert _chop(manager, 0) and _names(K.effects()) == ["refused"] and K.board(data) == ("minecraft:oak_log", 2), "剪刀削不了原木"
    K.do(manager, "a", K.custom("take"))
    K.advance(0.2)
    assert _place(manager, "minecraft:leather_chestplate", 1, slot=4)
    _tool(6, "minecraft:iron_axe")
    fake.world.players["a"]["inv"][8] = None
    K.effects()
    assert _chop(manager, 0) and _names(K.effects()) == ["refused"] and K.board(data) == ("minecraft:leather_chestplate", 1), "斧剪不了皮甲"


def testAKnifeThatBreaksStopsTheBatchAndLeavesItsSlotEmpty():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 12)
    _knife(7, 5)
    sounds = len([c for c in fake.calls if c[1] == "OnPlaySound"])
    assert _chop(manager, 0)
    assert K.board(data) == (CABBAGE, 6) and K.count("arris:cabbage_leaf") == 12, "刀还剩 5 点耐久：切 5 个剩 0，第 6 个上碎（降到 0 以下才碎）"
    assert _inv(7) is None, "刀坏了，那一格是空的（产物没有落进去被盖掉）"
    heard = [c[2][0]["soundName"] for c in fake.calls if c[1] == "OnPlaySound"][sounds:]
    assert heard == ["random.break"], "服务端只放刀坏了的破碎声；刀声由站点两边的客户端按声音表放（BoardSounds）"


def _unbreaking(slot, level, picks):
    """背包第 slot 格的刀带上"耐久"附魔；picks 是耐久附魔掷骰子的结果（换掉 random.randint）。"""
    fake.world.players["a"]["inv"][slot]["enchantData"] = [(17, level)]
    saved = random.randint
    random.randint = lambda low, high: picks(low, high)
    return saved


def testAnUnbreakingKnifeCutsPastItsDurabilityAndLosesNoneOfIt():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 12)
    _knife(7, 5)
    saved = _unbreaking(7, 3, lambda low, high: high)               # 每一下都免磨
    try:
        assert _chop(manager, 0)
    finally:
        random.randint = saved
    assert K.board(data) is None and K.count("arris:cabbage_leaf") == 24, "耐久只剩 5 的刀把 12 个都切了"
    assert _inv(7)["durability"] == 5, "一点没磨"


def testAnUnbreakingKnifeStillBreaksWhenTheRollsSayWear():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 12)
    _knife(7, 5)
    saved = _unbreaking(7, 3, lambda low, high: low)                # 每一下都要磨
    try:
        assert _chop(manager, 0)
    finally:
        random.randint = saved
    assert K.board(data) == (CABBAGE, 6) and K.count("arris:cabbage_leaf") == 12 and _inv(7) is None, "和没有附魔一样：切 6 个、刀碎了"


def testCreativeModeWearsNothing():
    manager, data = K.setup(creative=True)
    K.opened(manager)
    assert _place(manager, CABBAGE, 2)
    _knife(7, 100)
    assert _chop(manager, 0)
    assert _inv(7)["durability"] == 100


def testAnotherCookKeepsTheMarksAndTheLastOneLeavingStartsOver():
    manager, data = K.setup()
    K.opened(manager)
    K.opened(manager, "b")
    assert _place(manager, "arris:ham", 2)
    _knife(7, 250)
    assert _chop(manager, 0) and _logic(manager).cut.marks == 1
    manager.close("a")
    assert _logic(manager).cut.marks == 1, "一个人离开不动刀口"
    assert _state(manager).getItem(("board", 0))["count"] == 2
    manager.close("b")
    K.opened(manager)
    assert _logic(manager).cut.marks == 0, "最后一个人离开，刀口重布"


def testTheMarksStartOverWhenTheBoardIsChangedFromOutsideButNotWhenOnlyTheCountIs():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "arris:ham", 2)
    _knife(7, 250)
    assert _chop(manager, 0) and _logic(manager).cut.marks == 1
    data["cuttingDict"] = {"newItemName": "arris:ham", "newAuxValue": 0, "count": 5}           # 往一叠上接着放（经典玩法 / 漏斗）
    manager.tick(0.3)
    assert _logic(manager).cut.marks == 1, "数量变了不重布刀口"
    data["cuttingDict"] = {"newItemName": "minecraft:beef", "newAuxValue": 0, "count": 1}      # 换了东西
    manager.tick(0.3)
    assert _logic(manager).cut.marks == 0 and _logic(manager).cut.plan.marks == 1


def testAChopOnABoardSwappedBetweenTwoRechecksIsRefusedAndNeverCutByTheOldRecipe():
    """板在 tick 的两次复查（0.25 秒一次）之间被外面换了（经典玩法、漏斗）：缓存的刀口和配方是上一件东西的。
    原来最后一刀拿着缓存的卷心菜配方切稻穗：稻穗换成了卷心菜叶。现在这一刀不算、重布刀口，下一刀按现在板上的东西切。"""
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, CABBAGE, 16)
    _knife(7, 250)
    K.effects()
    data["cuttingDict"] = {"newItemName": "arris:rice_panicle", "newAuxValue": 0, "count": 16}      # 外面换了板，tick 还没来复查
    assert _logic(manager).itemKey == (CABBAGE, 0), "还没复查：缓存的还是卷心菜"
    assert _chop(manager, 0) and _names(K.effects()) == ["refused"], "这一刀不算"
    assert K.board(data) == ("arris:rice_panicle", 16), "板上的没动"
    assert K.count("arris:cabbage_leaf") == 0 and K.count("arris:rice") == 0 and K.count("arris:straw") == 0, "没有按旧配方发产物，也没发新的"
    assert _inv(7)["durability"] == 250, "刀没磨"
    assert _logic(manager).itemKey == ("arris:rice_panicle", 0) and _logic(manager).cut.marks == 0, "刀口按现在的东西重布了"
    K.advance(0.2)
    assert _chop(manager, 0) and K.board(data) is None
    assert K.count("arris:rice") == 16 and K.count("arris:straw") == 16 and K.count("arris:cabbage_leaf") == 0, "再来一刀按稻穗的配方切"
    # 换成切不了的东西：同样拒绝，不抛、不发东西
    assert _place(manager, CABBAGE, 3)
    K.effects()
    data["cuttingDict"] = {"newItemName": "minecraft:diamond", "newAuxValue": 0, "count": 3}
    K.advance(0.2)
    assert _chop(manager, 0) and _names(K.effects()) == ["refused"] and K.board(data) == ("minecraft:diamond", 3)
    assert K.count("arris:cabbage_leaf") == 0 and _logic(manager).recipe is None, "换成没有配方的东西：缓存的配方也清了"


def testAChopOnABoardWithBothAnItemAndLayersIsRefusedNotARaise():
    """方块实体数据里板上的东西（有配方）和摆盘的层同时有（/setblock、旧存档、别的路径）：站点重布刀口时没有刀口（cut.spots 是空的），
    原来 chop 序号 0 通得过 accept、到 _look 里取 spots[0] 抛 IndexError 把整站的人踢掉。现在有层时一律拒绝，序号超出刀口数也拒绝。"""
    manager, data = K.setup()
    data["cuttingDict"] = {"newItemName": CABBAGE, "newAuxValue": 0, "count": 4}
    data["dishLayers"] = [{"newItemName": "minecraft:bread", "newAuxValue": 0, "count": 1}]
    K.opened(manager)
    _knife(7, 250)
    assert _logic(manager).recipe is not None and _logic(manager).cut.spots == [], "前提：有配方，但因为有层没有刀口"
    for mark in (0, 1, 5):
        K.effects()
        assert _chop(manager, mark) and _names(K.effects()) == ["refused"], mark
        K.advance(0.2)
    assert K.board(data) == (CABBAGE, 4) and K.layers(data) == [("minecraft:bread", 1)], "板和层原样"
    assert K.count("arris:cabbage_leaf") == 0 and _inv(7)["durability"] == 250
    assert "a" in manager.sessions, "没有把人踢出站点"
    assert _state(manager).getItem(("board", 0))["count"] == 4, "站点照常"


def testTheTopLayerComesBackAndThenWhatLiesOnTheBoard():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "minecraft:bread", 1)
    assert _place(manager, "arris:tomato", 1, slot=4)
    assert K.layers(data) == [("minecraft:bread", 1), ("arris:tomato", 1)]
    K.effects()
    assert K.do(manager, "a", K.custom("take"))
    assert K.layers(data) == [("minecraft:bread", 1)] and K.count("arris:tomato") == 1, "最上一层回到厨师手里"
    assert K.effects() == [("taken", {"stack": {"newItemName": "arris:tomato", "newAuxValue": 0, "count": 1}, "at": 1, "carved": False})]
    K.do(manager, "a", K.custom("take"))
    assert K.layers(data) == [] and K.count("minecraft:bread") == 1 and K.board(data) is None
    assert _place(manager, CABBAGE, 3, slot=5)
    K.do(manager, "a", K.custom("take"))
    assert K.board(data) is None and K.count(CABBAGE) == 3, "没有层：板上的整个还回去"


def testABurgerIsBuiltFromTheBreadUpAndTheBreadNotUsedGoesBack():
    manager, data = K.setup()
    K.opened(manager)
    for slot, (name, count) in enumerate((("minecraft:bread", 3), ("arris:beef_patty", 1), ("arris:cabbage_leaf", 1), ("arris:tomato", 1))):
        assert _place(manager, name, count, slot=10 + slot)
    assert K.layers(data) == [("minecraft:bread", 3), ("arris:beef_patty", 1), ("arris:cabbage_leaf", 1), ("arris:tomato", 1)]
    assert [c["count"] for c in manager.stations[(0, K.BOARD)].state.getItems("layers") if c] == [3, 1, 1, 1]
    K.effects()
    assert _place(manager, "minecraft:carrot", 1, slot=20)
    assert len(K.layers(data)) == 4 and _names(K.effects()) == ["refused"], "胡萝卜不属于任何汉堡"
    K.do(manager, "a", K.click(K.inv(0), kind="PUT_AWAY"))
    assert _place(manager, "arris:onion", 1, slot=21)
    events = _names(K.effects())
    assert K.layers(data) == [] and K.board(data) == ("arris:hamburger", 1), "最后一层放对：直接做成，一份"
    assert "assembled" in events and K.count("minecraft:bread") == 2, "没用上的面包还给厨师"
    K.do(manager, "a", K.custom("take"))
    assert K.count("arris:hamburger") == 1 and K.board(data) is None, "点一下拿走"


def testTheAssembledEventSaysHowTheDishWasFinished():
    # JE BoardTests.everyFoodCraftComesToTheBoard：碗里有肉的菜是"摆"不是"拌"，盛宴 / 蛋糕是整块（block）
    for name, finish, block, layers in (
            ("arris:steak_and_potatoes", "arrange", False, ("minecraft:bowl", "arris:cooked_rice", "minecraft:cooked_beef", "minecraft:baked_potato", "arris:onion")),
            ("arris:mixed_salad", "toss", False, ("minecraft:bowl", "arris:cabbage", "minecraft:beetroot", "arris:tomato")),
            ("minecraft:cake", "press", True, ("minecraft:wheat", "arris:milk_bottle", "arris:milk_bottle", "arris:milk_bottle", "minecraft:sugar", "minecraft:egg",
                                               "minecraft:sugar", "minecraft:wheat", "minecraft:wheat"))):
        manager, data = K.setup()
        K.opened(manager)
        K.effects()
        for index, layer in enumerate(layers):
            assert _place(manager, layer, 1, slot=10 + index), (name, layer)
        if K.layers(data):                       # 还能长成更大的菜（沙拉长成闪耀沙拉）：等厨师点一下（JE 的 finishIfItWaits）
            assert K.do(manager, "a", K.custom("assemble")), name
        assert K.board(data) == (name, 1), name
        assembled = [payload for event, payload in K.effects() if event == "assembled"]
        assert len(assembled) == 1 and assembled[0]["finish"] == finish and assembled[0]["block"] is block, (name, assembled)


def testASaladStartsFromItsBowlAndTheThinnestLayerSaysHowManyAreMade():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "minecraft:crimson_fungus", 5)
    assert K.layers(data) == [] and K.board(data) is None and K.hand(manager)["count"] == 5, "菌不是碗"
    K.do(manager, "a", K.click(K.inv(0), kind="PUT_AWAY"))
    assert _place(manager, "minecraft:bowl", 3, slot=4)
    assert K.do(manager, "a", K.custom("place", **{"from": 3}))
    assert K.layers(data) == [("minecraft:bowl", 3), ("minecraft:crimson_fungus", 3)] and _inv(3)["count"] == 2, "三个碗，三个菌；剩 2"
    fake.give("a", 6, "minecraft:warped_fungus", 2)
    assert K.do(manager, "a", K.custom("place", **{"from": 6}))
    assert K.layers(data) == [] and K.board(data) == ("arris:nether_salad", 2), "最后一个做成：两份，和最少的一层一样多"
    assert K.count("minecraft:bowl") == 1 and K.count("minecraft:crimson_fungus") == 3, "一个碗和一个菌还回来（另外 2 个菌本来就没放）"


def testADishThatCouldGrowBiggerWaitsForTheCooksWordUnlessItIsThePicked():
    Dishes.rebuildIndex([{"ingredients": [("minecraft:bowl", 0), ("x:a", 0)], "result": ("x:small", 0)},
                         {"ingredients": [("minecraft:bowl", 0), ("x:a", 0), ("x:b", 0)], "result": ("x:big", 0)}])
    try:
        manager, data = K.setup()
        K.opened(manager)
        assert _place(manager, "minecraft:bowl", 2)
        assert _place(manager, "x:a", 2, slot=4)
        assert K.layers(data) == [("minecraft:bowl", 2), ("x:a", 2)] and "assembled" not in _names(K.effects()), "还能长成更大的：等厨师点一下"
        assert _state(manager).getData()["dish"] == "x:small", "站点数据里写着层现在能做成哪道"
        assert K.do(manager, "a", K.custom("assemble"))
        assert K.board(data) == ("x:small", 2) and K.layers(data) == []
        assert not K.do(manager, "a", K.custom("assemble")) and "refused" in _names(K.effects()), "没有层凑不成菜：拒绝"
        K.do(manager, "a", K.custom("take"))
        fake.world.players["a"]["inv"][:] = [None] * 36
        fake.give("a", 8, "minecraft:bowl", 2)
        fake.give("a", 9, "x:a", 2)
        assert K.do(manager, "a", K.custom("bookFill", key="d:x:small", sets=1)), "书里点的那道：层一凑齐就做成，哪怕还能长"
        assert K.board(data) == ("x:small", 1) and K.layers(data) == []
    finally:
        Dishes.rebuildIndex()


def testAnAssembledDishThatDoesNotFitTheBoardGoesToTheCook():
    manager, data = K.setup()
    K.opened(manager)
    fake.give("a", 5, "minecraft:honey_bottle", 16)
    fake.give("a", 6, "minecraft:wheat", 40)
    assert K.do(manager, "a", K.custom("bookFill", key="d:arris:honey_cookie", sets=16))
    assert K.board(data) == ("arris:honey_cookie", 64) and K.count("arris:honey_cookie") == 64, "16 份 x 8 块 = 128：板上放一叠，其余给厨师"
    assert K.count("minecraft:glass_bottle") == 16 and K.count("minecraft:wheat") == 8, "每份的空瓶还回来，小麦用了 32"


def testTheBookLaysADishFromTheInventoryAndADishMadeBeforeIsTakenOff():
    manager, data = K.setup()
    K.opened(manager)
    fake.give("a", 5, "minecraft:bowl", 20)
    fake.give("a", 6, "minecraft:crimson_fungus", 20)
    fake.give("a", 7, "minecraft:warped_fungus", 20)
    assert K.do(manager, "a", K.custom("bookFill", key="d:arris:nether_salad", sets=16))
    assert K.board(data) == ("arris:nether_salad", 16), "Shift 点书：16 份"
    assert K.count("minecraft:bowl") == 4 and K.count("minecraft:warped_fungus") == 4, "料从背包里取"
    assert K.do(manager, "a", K.custom("bookFill", key="d:arris:nether_salad", sets=1))
    assert K.board(data) == ("arris:nether_salad", 1) and K.count("arris:nether_salad") == 16, "再点一份：做好的 16 份还给厨师"
    fake.world.players["a"]["inv"][:] = [None] * 36
    K.do(manager, "a", K.custom("take"))
    assert not K.do(manager, "a", K.custom("bookFill", key="d:arris:nether_salad", sets=1)), "背包里什么也没有：板上也什么都没有"
    assert K.board(data) is None and K.layers(data) == []
    assert _place(manager, "minecraft:bowl", 3, slot=1)
    fake.give("a", 2, "minecraft:crimson_fungus", 5)
    fake.give("a", 3, "minecraft:warped_fungus", 5)
    assert K.do(manager, "a", K.custom("bookFill", key="d:arris:nether_salad", sets=1))
    assert K.board(data) == ("arris:nether_salad", 3), "已经摆着三个碗：书里补齐三份"


def testTheBookLeavesFoodWaitingToBeCutAndTakesAnyKeyOnlyAsARequest():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "minecraft:beef", 2)
    fake.give("a", 5, "minecraft:bowl", 4)
    fake.give("a", 6, "minecraft:crimson_fungus", 4)
    fake.give("a", 7, "minecraft:warped_fungus", 4)
    assert not K.do(manager, "a", K.custom("bookFill", key="d:arris:nether_salad", sets=16))
    assert K.board(data) == ("minecraft:beef", 2), "等着切的牛肉留着板"
    for key in (None, 3, "d:nothing", "c:minecraft:beef:0", {"x": 1}):
        assert not K.do(manager, "a", K.custom("bookFill", key=key, sets=1)), key
    assert K.board(data) == ("minecraft:beef", 2)


def testAToolIsStuckIntoTheBareBoardAndPulledOutByAClick():
    manager, data = K.setup()
    K.opened(manager)
    _knife(3, 77)
    K.do(manager, "a", K.click(K.inv(3)))
    K.effects()
    assert K.do(manager, "a", K.custom("carve"))
    assert K.board(data) == (KNIFE, 1) and K.hand(manager) is None and data["cuttingDict"]["durability"] == 77
    assert _names(K.effects()) == ["carved"]
    K.do(manager, "a", K.custom("take"))
    assert K.board(data) is None and K.count(KNIFE) == 1 and _inv(0)["durability"] == 77, "拔出来：耐久还在"
    assert K.effects()[0] == ("taken", {"stack": {"newItemName": KNIFE, "newAuxValue": 0, "count": 1, "durability": 77}, "at": -1, "carved": True})


def testTheCarvedFlagFollowsCarveTakeAndPlaceAndReachesTheClient():
    """FD 的 IsItemCarved：站点里 Shift 点空板插进去的才是插着的，放上去的是躺着的；标记存在方块实体数据里，也经站点数据给客户端（照它画、照它认取回的动作）。"""
    manager, data = K.setup()
    K.opened(manager)
    assert data["isItemCarved"] is None and "carved" not in _state(manager).getData(), "空板：没有标记"
    _knife(3, 77)
    K.do(manager, "a", K.click(K.inv(3)))
    assert K.do(manager, "a", K.custom("carve"))
    assert data["isItemCarved"] == 1 and _state(manager).getData()["carved"] is True
    K.do(manager, "a", K.custom("take"))
    assert data["isItemCarved"] is None and "carved" not in _state(manager).getData(), "拔出来：标记清掉"
    assert _place(manager, CABBAGE, 3)
    assert data["isItemCarved"] == 0 and _state(manager).getData()["carved"] is False, "放上去的：躺着"


def testAKnifeLyingFlatFromTheClassicBoardIsNotPulledOutLikeACarvedOne():
    """经典玩法不潜行放上去的刀是躺着的（标记为假）：站点里取回它不带"拔出来"，它也不挡着往板上放同一种。"""
    manager, data = K.setup()
    data["cuttingDict"] = {"newItemName": KNIFE, "newAuxValue": 0, "count": 1}
    data["isItemCarved"] = 0
    K.opened(manager)
    K.effects()
    K.do(manager, "a", K.custom("take"))
    assert K.effects()[0][1]["carved"] is False and K.board(data) is None and data["isItemCarved"] is None


def testFoodLaidNextToACarvedKnifeSendsTheKnifeToTheCook():
    manager, data = K.setup()
    data["cuttingDict"] = {"newItemName": KNIFE, "newAuxValue": 0, "count": 1}
    K.opened(manager)
    assert _place(manager, CABBAGE, 3)
    assert K.board(data) == (CABBAGE, 3) and K.count(KNIFE) == 1


def testAFinishedDishFromBeforeGivesWayToFood():
    manager, data = K.setup()
    data["cuttingDict"] = {"newItemName": "arris:hamburger", "newAuxValue": 0, "count": 2}
    K.opened(manager)
    assert _place(manager, "minecraft:beef", 3)
    assert K.board(data) == ("minecraft:beef", 3) and K.count("arris:hamburger") == 2, "做好的菜挪给厨师，牛肉躺下等切"


def _give(slot, name, count=1, **data):
    """背包第 slot 格放一件带数据（附魔、改名……）的东西，不点它。"""
    fake.give("a", slot, name, count)
    _inv(slot).update(data)


def _stacks(name):
    """玩家背包里所有 name 的格子（物品字典）。"""
    return [item for item in fake.world.players["a"]["inv"] if item and item["newItemName"] == name]


def testAnEnchantedAndDyedItemLiesOnTheBoardWholeAndComesBackWhole():
    manager, data = K.setup()
    K.opened(manager)
    _give(5, "minecraft:leather_chestplate", enchantData=[(0, 3)], userData={"customColor": 123}, customTips="mine", extraId="id7")
    assert K.do(manager, "a", K.click(K.inv(5)))
    assert K.do(manager, "a", K.custom("place")) and K.board(data) == ("minecraft:leather_chestplate", 1)
    saved = data["cuttingDict"]
    assert saved["enchantData"] == [[0, 3]] and saved["userData"] == {"customColor": 123} and saved["extraId"] == "id7", "方块实体数据里是列表、字典，不是元组"
    assert saved["customTips"] == "mine"
    assert _state(manager).getItem(("board", 0))["enchantData"] in ([[0, 3]], [(0, 3)]), "站点的槽也带着"
    assert K.do(manager, "a", K.custom("take")) and K.board(data) is None
    back = _stacks("minecraft:leather_chestplate")
    assert len(back) == 1 and back[0]["enchantData"] == [(0, 3)] and back[0]["userData"] == {"customColor": 123} and back[0]["extraId"] == "id7",         "取回的还是那件：附魔换回元组交给引擎"
    assert back[0]["customTips"] == "mine"


def testAnEnchantedKnifeIsStuckIntoTheBoardAndPulledOutAgainWithItsEnchantsAndExtraId():
    manager, data = K.setup()
    K.opened(manager)
    _knife(3, 77)
    _inv(3).update(enchantData=[(9, 2), (17, 1)], extraId="knife-1")
    K.do(manager, "a", K.click(K.inv(3)))
    assert K.do(manager, "a", K.custom("carve")) and K.board(data) == (KNIFE, 1), "附魔的刀也插得进"
    assert data["cuttingDict"]["extraId"] == "knife-1" and data["cuttingDict"]["durability"] == 77
    K.do(manager, "a", K.custom("take"))
    knife = _stacks(KNIFE)[0]
    assert knife["durability"] == 77 and knife["enchantData"] == [(9, 2), (17, 1)] and knife["extraId"] == "knife-1", "拔出来：耐久、附魔、extraId 都在（审查 B7）"


def testWhatCannotBeKeptStaysInTheHandAndTheBoardTakesNoLeftovers():
    manager, data = K.setup()
    K.opened(manager)
    _give(5, CABBAGE, 3, userData={"weird": [1, "a"]})
    assert K.do(manager, "a", K.custom("place", **{"from": 5, "by_use": True}))
    assert K.board(data) is None and _inv(5)["count"] == 3 and K.effects() == [], "开站时手里的：存不住就一声不吭留在手里"
    assert K.do(manager, "a", K.click(K.inv(5)))
    assert K.do(manager, "a", K.custom("place")) and K.board(data) is None and K.hand(manager)["count"] == 3
    assert _names(K.effects()) == ["refused"], "拿在光标栈上点板：弹回"


def testTheBreadNotUsedGoesBackWithItsOwnData():
    manager, data = K.setup()
    K.opened(manager)
    _give(10, "minecraft:bread", 3, customTips="fresh")
    assert K.do(manager, "a", K.click(K.inv(10))) and K.do(manager, "a", K.custom("place"))
    assert data["dishLayers"][0]["customTips"] == "fresh" and K.layers(data) == [("minecraft:bread", 3)]
    for slot, (name, count) in enumerate((("arris:beef_patty", 1), ("arris:cabbage_leaf", 1), ("arris:tomato", 1), ("arris:onion", 1))):
        assert _place(manager, name, count, slot=11 + slot)
    assert K.board(data) == ("arris:hamburger", 1)
    bread = _stacks("minecraft:bread")
    assert len(bread) == 1 and bread[0]["count"] == 2 and bread[0]["customTips"] == "fresh", "没用上的面包带着自己的数据还回来"


def testTheBookDoesNotUseTheItemsThatCarryDataItWouldLose():
    """改过名的、附了魔的、带说明的那一格不拿去当料。普通的料引擎读出来也带着全套空的键、耐久 0（假背包照它给，tests/engineitem.py），那样的照用——
    2026-12-16 到 12-20 把耐久 0 当成带着数据，背包里什么都不算料，书里点哪道菜都放不上去。"""
    for extra in ({"customTips": "special"}, {"userData": {"display": {"Name": "mine"}}}, {"enchantData": [(9, 1)]}):
        manager, data = K.setup()
        K.opened(manager)
        for slot, name in enumerate(("minecraft:bowl", "minecraft:crimson_fungus", "minecraft:warped_fungus")):
            fake.give("a", 5 + slot, name, 4)
        _inv(6).update(extra)
        assert not K.do(manager, "a", K.custom("bookFill", key="d:arris:nether_salad", sets=1)), "料不够（带数据的那格不算）：什么也没放"
        assert K.board(data) is None and _inv(6) == dict({"newItemName": "minecraft:crimson_fungus", "newAuxValue": 0, "count": 4}, **extra)
        fake.give("a", 9, "minecraft:crimson_fungus", 4)
        assert K.do(manager, "a", K.custom("bookFill", key="d:arris:nether_salad", sets=1)) and K.board(data) == ("arris:nether_salad", 1), extra
        assert _inv(6)["count"] == 4 and _inv(9)["count"] == 3, "用的是不带数据的那格"


def testAKnifeIsNoLayerAndKnocksWithoutAnythingHappening():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "minecraft:bowl", 1)
    _knife(5)
    K.do(manager, "a", K.click(K.inv(5)))
    K.effects()
    assert K.do(manager, "a", K.custom("place"))
    assert K.layers(data) == [("minecraft:bowl", 1)] and K.hand(manager)["newItemName"] == KNIFE and K.effects() == [], "刀留在手里，什么事件也没有"


def testALegacyFinishedDishIsMovedOntoTheBoardWhenItIsOpened():
    manager, data = K.setup()
    data["dishDone"] = {"newItemName": "arris:hamburger", "newAuxValue": 0, "count": 3}
    K.opened(manager)
    assert K.board(data) == ("arris:hamburger", 3) and data["dishDone"] is None


def testTheStateFollowsTheBlocksDataWhetherTheStationOrAnotherPathChangedIt():
    manager, data = K.setup()
    K.opened(manager)
    data["cuttingDict"] = {"newItemName": "minecraft:beef", "newAuxValue": 0, "count": 2}
    manager.tick(0.3)
    sent = fake.world.take("a", K.Protocol.EP_STATE)
    assert sent and sent[-1][2]["state"]["slots"]["board"]["0"]["newItemName"] == "minecraft:beef", "漏斗 / 经典玩法改的，使用者也马上看到"
    assert _logic(manager).cut.plan.marks == 1


def testTheKernelCanTakeFromTheBoardSlotButNeverPutIntoIt():
    manager, data = K.setup()
    data["cuttingDict"] = {"newItemName": "minecraft:beef", "newAuxValue": 0, "count": 2}
    K.opened(manager)
    slot = {"kind": "station", "group": "board", "index": 0}
    assert K.do(manager, "a", K.click(slot))
    assert K.hand(manager)["count"] == 2 and K.board(data) is None, "mayTake：整叠拿到光标栈上"
    assert not K.do(manager, "a", K.click(slot)) and K.board(data) is None and K.hand(manager)["count"] == 2, "什么也放不进去：mayPlace 一律 false"
    layer = {"kind": "station", "group": "layers", "index": 0}
    assert not K.do(manager, "a", K.click(layer)), "层的槽也不收"


def testPlacingOnAnUnfinishedStackOfLayersTakesOnlyWhatContinuesADish():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "minecraft:bread", 2)
    K.effects()
    assert _place(manager, "minecraft:beef", 2, slot=4)
    assert K.board(data) is None and K.hand(manager)["count"] == 2 and _names(K.effects()) == ["refused"], "有层了：生牛肉不是汉堡的料，不躺下等切"
    assert len(K.layers(data)) == 1


def testTheLayersAreBroadcastToEveryoneAndTheBoardItemIsOnlyDrawnWithoutLayers():
    manager, data = K.setup()
    K.opened(manager)
    assert _place(manager, "minecraft:bread", 2)
    last = [c for c in fake.calls if c[1] == "OnBlockItems"][-1][2][0]
    assert last["items"]["L0"]["count"] == 2 and not last["items"].get("0"), "有层画层"
    K.do(manager, "a", K.custom("take"))
    last = [c for c in fake.calls if c[1] == "OnBlockItems"][-1][2][0]
    assert not last["items"].get("L0") and not last["items"].get("0"), "拿空了：什么也不画"


if __name__ == "__main__":
    raise SystemExit(dgtest.run(globals()))
