# -*- coding: utf-8 -*-
# runner: both
"""煎锅、炉灶的结算（审计 2026-12-16 第 3、4、7、8、17、18、19 条的回归），玩家右键和设备接口都查。

- 先改设备的数据，再扣 / 给玩家手里的；手里的没写成（SetEntityItem 返回 False）就把设备改回去（Helpers/Settle）；声音、广播出错不影响结算；
- 锅里、烤位上的东西整件存（ItemData.stored：py2 的 unicode 换成 str），数据存不进方块实体数据的不收（设备接口 wrong_item、said 空；玩家那一下什么也不发生）；
- 炉灶只缺几个烤位键时逐格补，已有的烤位不动；
- 煎好 / 盖住了丢出来：先从方块里扣掉（落盘）再生成掉落物，设初速出错不会多弹一件，生成掉落物时有人来取锅里的也不会被旧数据写回；
- 炉灶换方块的快照还没写进来：设备接口当这一格读不到设备（view None、not_a_device），玩家右键不放；
- /setblock 放的煎锅（没有 heatEnable）第一次 tick 补上热源，放在岩浆块上照样煎。
py2 跑的时候 unicode 那几条才真的查到东西（引擎的 Python 是 2.7）。
"""
from __future__ import print_function

import fdtest
import deviceskit as K
from deviceskit import MAID, POS, devices, item, world

Skillet = fdtest.load("Server.Skillet")
Stove = fdtest.load("Server.Stove")
StoveSwap = fdtest.load("Server.StoveSwap")
Drops = fdtest.load("Server.Helpers.Drops")
BEEF, COOKED = "minecraft:beef", "minecraft:cooked_beef"
ABOVE = (POS[0], POS[1] + 1, POS[2])
TEXT = type(u"")


def _player(hand=None):
    world.addPlayer("p1", hand=dict(hand) if hand else None, pos=(10.5, 64.0, 8.5))
    return world.players["p1"]


def _hand():
    hand = world.players["p1"]["hand"]
    return (hand["newItemName"], hand["count"]) if hand else None


def _useSkillet():
    world.runTimers()
    Skillet.OnServerSkilletBlockUse({"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p1", "cancel": False})


def _useStove(hand):
    world.runTimers()
    Stove.OnServerStoveItemUse({"itemDict": world.readItem("p1", hand, True), "x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "entityId": "p1",
                                "ret": False})


def _pan(data):
    stack = data["cookingDict"]
    return (stack["newItemName"], stack["count"]) if stack else None


def _slots(data):
    return [data[str(index)]["itemDict"]["newItemName"] if data[str(index)] and data[str(index)]["itemDict"] else None for index in range(6)]


def _plain(value):
    """value 里（键和值）有没有 py2 的 unicode：方块实体数据不收它（py3 里 str 就是 unicode，查不出东西）。"""
    if isinstance(value, dict):
        return all(_plain(key) and _plain(item) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return all(_plain(item) for item in value)
    return not (isinstance(value, TEXT) and TEXT is not str)


# ---------------------------------------------------------------- 煎锅

def testPuttingFoodInAPanKeepsThePanWhenTheHandCannotBeWritten():
    K.reset()
    data = K.placePan()
    _player(item(BEEF, 5))
    with K.refusingHand():
        _useSkillet()
    assert _pan(data) is None and _hand() == (BEEF, 5) and world.sounds == [], "手里的没扣成：锅改回去、不响"
    with K.failingCalls("OnPlaySound", "OnBlockItems"):
        _useSkillet()
    assert _pan(data) == (BEEF, 5) and _hand() is None, "声音、广播出错：照样结算"


def testTakingAPanBackKeepsItWhenTheHandCannotBeWritten():
    K.reset()
    data = K.placePan(pan=item(BEEF, 3))
    _player()
    with K.refusingHand():
        _useSkillet()
    assert _pan(data) == (BEEF, 3), "塞不进手里：锅里的还在（原来整叠吞掉）"
    with K.failingCalls("OnBlockItems"):
        _useSkillet()
    assert _pan(data) is None and _hand() == (BEEF, 3)


def testThePanInterfaceSettlesEvenWhenTheShowFails():
    K.reset()
    data = K.placePan()
    with K.failingCalls("OnPlaySound", "OnBlockItems"):
        put = devices.insert(MAID, POS, 0, "skillet.item", item=item(BEEF, 4), count=4)
        took = devices.extract(MAID, POS, 0, "skillet.item", count=1)
    assert put["ok"] and put["moved"] == 4 and took["ok"] and took["moved"] == 1 and _pan(data) == (BEEF, 3)


def testThePanStoresTheWholeItemAsPlainData():
    """第 7 条：customTips / userData 里的 unicode（键和值）存进方块实体数据前换成 str；取出来换回物品字典的样子（附魔是元组）。"""
    K.reset()
    data = K.placePan()
    given = item(BEEF, 2, customTips=u"好牛肉", enchantData=[(9, 1)], userData={u"名": {u"__type__": 8, u"__value__": u"小红"}})
    assert devices.insert(MAID, POS, 0, "skillet.item", item=given, count=2)["ok"]
    stored = data["cookingDict"]
    assert _plain(stored) and stored["enchantData"] == [[9, 1]], stored
    back = devices.extract(MAID, POS, 0, "skillet.item")["items"][0]
    tips = back["customTips"].decode("utf-8") if isinstance(back["customTips"], bytes) else back["customTips"]
    assert back["enchantData"] == [(9, 1)] and tips == u"好牛肉" and back["count"] == 2, back


def testWhatTheBlockCannotHoldStaysOutOfThePan():
    K.reset()
    data = K.placePan()
    odd = item(BEEF, 1, userData={"bad": {1: 2}})
    answer = devices.insert(MAID, POS, 0, "skillet.item", item=odd)
    assert (answer["ok"], answer["error"], answer["said"]) == (False, "wrong_item", []) and _pan(data) is None
    _player(odd)
    _useSkillet()
    assert _pan(data) is None and _hand() == (BEEF, 1), "玩家那一下也放不进去"


def testACookedPieceLeavesThePanBeforeItIsThrown():
    """第 17 条：设初速抛异常时一件牛肉原来会弹两次（锅里的数没写回去）；现在先扣再弹，只弹一次。"""
    K.reset()
    data = K.placePan(pan=item(BEEF, 1), cookTimer=1.25)

    def motion(target):
        def push(value):
            raise RuntimeError("注入：初速设不上")
        return {"SetMotion": push}
    K.Settle._reported.clear()
    with K.patched(Skillet, "_pacer", K.EveryStep()), K.patched(world, "_ActorMotion", motion):
        for _ in range(40):
            Skillet.OnSkilletTick({"dimension": 0, "posX": POS[0], "posY": POS[1], "posZ": POS[2], "blockName": "arris:skillet"})
    assert world.spawnedNames() == [(COOKED, 1)] and _pan(data) is None


def testTakingWhatIsLeftWhileAPieceIsThrownIsNotWrittenBack():
    """第 17 条：生成掉落物的时候有人取锅里剩下的，原来锅的这一步最后把旧数据写回去（取走的又回到锅里）。"""
    K.reset()
    data = K.placePan(pan=item(BEEF, 3), cookTimer=1.25)
    taken = []
    real = Drops.System.CreateEngineItemEntity

    def spawn(itemDict, dimensionId, pos):
        if not taken:
            taken.append(devices.extract(MAID, POS, 0, "skillet.item"))
        return real(itemDict, dimensionId, pos)
    with K.patched(Skillet, "_pacer", K.EveryStep()), K.patched(Drops.System, "CreateEngineItemEntity", spawn):
        Skillet.OnSkilletTick({"dimension": 0, "posX": POS[0], "posY": POS[1], "posZ": POS[2], "blockName": "arris:skillet"})
    assert taken[0]["moved"] == 2 and world.spawnedNames() == [(COOKED, 1)] and _pan(data) is None, (taken, _pan(data))


def testAPanSetByCommandGetsItsHeatOnTheFirstTick():
    """第 19 条：/setblock 放的煎锅没走放置事件、没有 heatEnable；原来 view 说热、锅却一直不煎。"""
    K.reset()
    world.setBlock(POS[0], POS[1], POS[2], "arris:skillet", data=K.skilletkit.EngineData({"cookingDict": item(BEEF, 1)}))
    world.setBlock(POS[0], POS[1] - 1, POS[2], "minecraft:magma")
    assert devices.view(POS, 0)["heated"] is True
    with K.patched(Skillet, "_pacer", K.EveryStep()):
        for _ in range(40):
            Skillet.OnSkilletTick({"dimension": 0, "posX": POS[0], "posY": POS[1], "posZ": POS[2], "blockName": "arris:skillet"})
    data = world.blocks[(0,) + POS]["data"]
    assert data["heatEnable"] is True and world.spawnedNames() == [(COOKED, 1)]


# ---------------------------------------------------------------- 炉灶

def testPuttingFoodOnAStoveKeepsTheGrillWhenTheHandCannotBeWritten():
    K.reset()
    data = K.placeStove()
    _player(item(BEEF, 2))
    with K.refusingHand():
        _useStove(item(BEEF, 2))
    assert _slots(data) == [None] * 6 and _hand() == (BEEF, 2) and world.sounds == [], "手里的没扣成：烤位改回去"
    with K.failingCalls("OnPlaySound", "OnBlockItems"):
        _useStove(item(BEEF, 2))
    assert _slots(data)[0] == BEEF and _hand() == (BEEF, 1), "声音、广播出错：照样结算"


def testTheStoveInterfaceSettlesEvenWhenTheShowFails():
    K.reset()
    data = K.placeStove()
    with K.failingCalls("OnPlaySound", "OnBlockItems"):
        answer = devices.insert(MAID, POS, 0, "stove.item", item=item(BEEF, 2), count=2)
    assert answer["ok"] and answer["moved"] == 2 and _slots(data)[:2] == [BEEF, BEEF]


def testTheStoveStoresPlainDataAndRefusesWhatItCannotHold():
    K.reset()
    data = K.placeStove()
    given = item(BEEF, 1, customTips=u"烤", userData={u"k": [u"a", u"b"]})
    assert devices.insert(MAID, POS, 0, "stove.item", item=given)["ok"] and _plain(data["0"]["itemDict"]), data["0"]
    odd = item(BEEF, 1, userData={"mixed": [1, "a"]})
    answer = devices.insert(MAID, POS, 0, "stove.item", item=odd)
    assert (answer["ok"], answer["error"], answer["said"]) == (False, "wrong_item", []) and _slots(data)[1] is None
    _player(odd)
    _useStove(odd)
    assert _slots(data)[1] is None and _hand() == (BEEF, 1), "玩家那一下也放不上去"


def testAStoveMissingOnlySomeKeysKeepsWhatIsOnIt():
    """第 8 条：只缺 "5" 的炉灶，原来补默认数据时六格全清（0 号位的牛肉没了）；现在逐格补。设备接口和玩家右键都查。"""
    for put in (lambda: devices.insert(MAID, POS, 0, "stove.item", item=item(BEEF, 1)), lambda: _useStove(item(BEEF, 1))):
        K.reset()
        data = K.placeStove(slots={0: (item("minecraft:porkchop"), 12)})
        data["5"] = None
        _player(item(BEEF, 1))
        put()
        assert _slots(data)[:2] == ["minecraft:porkchop", BEEF] and data["0"]["cookTimer"] == 12 and data["5"] == {"itemDict": None, "cookTimer": 30}


def testACoveredStoveThrowsEachThingOnceEvenWhenItsMotionFails():
    """第 17 条：盖住了丢出来的，原来先丢再清烤位，丢的时候出错下一步再丢一遍；现在先清（落盘）再丢。"""
    K.reset()
    data = K.placeStove(slots={0: (item(BEEF), 20), 3: (item(BEEF), 20)})
    world.setBlock(ABOVE[0], ABOVE[1], ABOVE[2], "minecraft:stone")

    def motion(target):
        def push(value):
            raise RuntimeError("注入：初速设不上")
        return {"SetMotion": push}
    with K.patched(Stove, "_pacer", K.EveryStep()), K.patched(world, "_ActorMotion", motion):
        for _ in range(3):
            Stove.OnStoveTick({"dimension": 0, "posX": POS[0], "posY": POS[1], "posZ": POS[2], "blockName": "arris:stove"})
    assert world.spawnedNames() == [(BEEF, 1), (BEEF, 1)] and _slots(data) == [None] * 6


def testAStoveWaitingForItsSwappedThingsTakesNothing():
    """第 18 条：点火 / 灭火换了方块、快照还没写进新方块实体：这时放上去的会被快照盖掉。设备接口当读不到设备，玩家右键不放。"""
    K.reset()
    data = K.placeStove(name="arris:stove_extinguish")
    snapshot = {"0": {"itemDict": item("minecraft:porkchop"), "cookTimer": 10}}
    StoveSwap._swaps[(0, POS)] = StoveSwap.Swap("arris:stove", "arris:stove_extinguish", snapshot, 0.0)
    try:
        assert devices.view(POS, 0) is None
        assert devices.insert(MAID, POS, 0, "stove.item", item=item(BEEF, 1))["error"] == "not_a_device"
        _player(item(BEEF, 1))
        _useStove(item(BEEF, 1))
        assert _slots(data) == [None] * 6 and _hand() == (BEEF, 1)
        assert StoveSwap.apply(0, POS) and _slots(data)[0] == "minecraft:porkchop", "快照写进来了"
        assert devices.insert(MAID, POS, 0, "stove.item", item=item(BEEF, 1))["ok"] and _slots(data)[:2] == ["minecraft:porkchop", BEEF]
    finally:
        StoveSwap._swaps.clear()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
