# -*- coding: utf-8 -*-
# runner: both
"""设备接口的厨锅出岔子的时候（审计 2026-12-16 第 1、2、15 条的回归）。

- 引擎没把格子写进去（SpawnItemToContainer 返回 False、格子不变）：按读回来的实际数算，放料回 internal、moved 0；取成品回 internal，
  锅里的经验记着的份数不动（原来照样回成功、经验先清掉，再取一次又成功，锅里还是那么多）；
- 取好几格：先读完、算好再写，哪一格没写成 / 写的时候抛了，停在那一格，前面取成的照样交出去（ok 为真、error internal）；
  读格子抛了（还没写任何一格）什么都不改；够数了就不再往下读；
- 接口放进原料格的料记成自动放进来的（HandCooking.fedAutomatically）：同一步里厨师也手放了料、或者取空又放回一样多，锅都按 FD 原样煮，
  不等勺子；锅在等厨师搅的时候 view 的 cooking 是 None。
"""
from __future__ import print_function

import sys
import time

import fdtest
import linkkit
import deviceskit as K
from deviceskit import MAID, POS, devices, item, world

PotCooking = fdtest.load("Shared.Rules.HandsOn.PotCooking")
TOMATO, SAUCE = "arris:tomato", "arris:tomato_sauce"


class _Quiet(object):
    """接住这一段打的日志（引擎没照做时打的），测试输出干净些；text() 看打了什么。"""

    def __init__(self):
        self.parts, self.saved = [], None

    def write(self, text):
        self.parts.append(text if isinstance(text, str) else text.encode("utf-8"))

    def flush(self):
        pass

    def __enter__(self):
        self.saved = (sys.stdout, sys.stderr)
        sys.stdout = sys.stderr = self
        return self

    def __exit__(self, *exc):
        sys.stdout, sys.stderr = self.saved
        return False

    def text(self):
        return "".join(self.parts)


def _container(refuse=(), raiseOn=(), unreadable=()):
    """换掉容器格的读写：refuse 里的格子写不进去（返回 False、格子不变），raiseOn 里的写的时候抛，unreadable 里的读的时候抛。"""
    base = world._Item

    def _Item(target):
        methods = dict(base(target))
        read, write = methods["GetContainerItem"], methods["SpawnItemToContainer"]

        def getContainerItem(pos, slot, dim=0, getUserData=False):
            if slot in unreadable:
                raise RuntimeError("注入：读不了格子 %d" % slot)
            return read(pos, slot, dim, getUserData)

        def spawnToContainer(stack, slot, pos, dim=0):
            if slot in raiseOn:
                raise RuntimeError("注入：写格子 %d 抛了" % slot)
            return False if slot in refuse else write(stack, slot, pos, dim)
        methods["GetContainerItem"], methods["SpawnItemToContainer"] = getContainerItem, spawnToContainer
        return methods
    return K.patched(world, "_Item", _Item)


def _cells():
    return K.cells()


def testAWriteTheEngineRefusesIsNotCountedAsDone():
    K.reset()
    data = K.placePot()
    world.containers[(0,) + POS][7] = item(SAUCE, 5)
    K.PotContainer.addUsed(data, SAUCE, 8)
    with _container(refuse=(0, 1, 2, 3, 4, 5, 6, 7)), _Quiet() as out:
        for _ in range(2):
            answer = devices.extract(MAID, POS, 0, "pot.output", count=3)
            assert (answer["ok"], answer["error"], answer["moved"], answer["items"], answer["experience"]) == (False, "internal", 0, [], 0.0), answer
        put = devices.insert(MAID, POS, 0, "pot.ingredient", item=item(TOMATO, 2), count=2)
        vessel = devices.insert(MAID, POS, 0, "pot.container", item=item("minecraft:bowl", 2), count=2)
    assert (put["ok"], put["error"], put["moved"]) == (False, "internal", 0) and (vessel["ok"], vessel["moved"]) == (False, 0)
    assert _cells()[7] == (SAUCE, 5) and _cells()[:7] == [None] * 7 and data["potUsed"] == {SAUCE: 8}, "什么都没改：成品还在、经验记着的份数不动"
    assert "[arrisFarmersDelight] ext.devices" in out.text() and "File" in out.text(), "打了带调用栈的日志"
    answer = devices.extract(MAID, POS, 0, "pot.output", count=3)
    assert answer["ok"] and answer["moved"] == 3 and answer["experience"] >= 2.0 and data["potUsed"] is None and _cells()[7] == (SAUCE, 2)


def testTakingSeveralSlotsStopsWhereAWriteFailsAndHandsOverWhatCameOut():
    K.reset()
    K.placePot()
    world.containers[(0,) + POS][0] = item(TOMATO, 2)
    world.containers[(0,) + POS][1] = item(TOMATO, 3)
    with _container(refuse=(1,)), _Quiet():
        answer = devices.extract(MAID, POS, 0, "pot.ingredient")
    assert (answer["ok"], answer["error"], answer["moved"]) == (True, "internal", 2), answer
    assert [(i["newItemName"], i["count"]) for i in answer["items"]] == [(TOMATO, 2)] and _cells()[:2] == [None, (TOMATO, 3)]
    world.containers[(0,) + POS][0] = item(TOMATO, 2)
    with _container(raiseOn=(1,)), _Quiet() as out:
        answer = devices.extract(MAID, POS, 0, "pot.ingredient")
    assert (answer["ok"], answer["error"], answer["moved"]) == (True, "internal", 2) and _cells()[:2] == [None, (TOMATO, 3)], answer
    assert "Traceback" in out.text(), "写的时候抛的那个异常打了调用栈"


def testAReadThatFailsBeforeAnyWriteChangesNothing():
    K.reset()
    K.placePot()
    world.containers[(0,) + POS][0] = item(TOMATO, 2)
    world.containers[(0,) + POS][1] = item(TOMATO, 3)
    with _container(unreadable=(1,)), _Quiet():
        answer = devices.extract(MAID, POS, 0, "pot.ingredient")
        assert (answer["ok"], answer["error"], answer["items"]) == (False, "internal", []) and _cells()[:2] == [(TOMATO, 2), (TOMATO, 3)], \
            "读到第二格才出错：第一格还没写，什么都不改（原来第一格已经清空、回答却是空的）"
        answer = devices.extract(MAID, POS, 0, "pot.ingredient", count=1)
    assert answer["ok"] and answer["moved"] == 1 and _cells()[:2] == [(TOMATO, 1), (TOMATO, 3)], "够数了就不往下读"


def _step(hand, data, now):
    hand.clock.attend(now)                       # 厨师站在工位上（站点每刻报一次）
    K.HandCooking.cook(hand, 0, POS, data, K.PotContainer.inputs(0, POS), now, 0.2)


def testIngredientsFromTheInterfaceCookTheFarmersDelightWayEvenBesideTheCook():
    linkkit.link()                               # 联动了沉浸式交互前置：厨师手放的料要等勺子（stirring_required）
    try:
        K.reset()
        data = K.placePot(heatEnable=True)
        hand = K.HandCooking.handOf(0, POS, data)
        _step(hand, data, 100.0)
        world.containers[(0,) + POS][0] = item(TOMATO, 1)
        hand.clock.feedByHand()                  # 厨师在工位放了一个番茄
        assert devices.insert(MAID, POS, 0, "pot.ingredient", item=item(TOMATO, 1))["ok"]       # 同一步里接口也放了一个
        _step(hand, data, 100.2)
        assert hand.clock.byHand is False and hand.mode == PotCooking.FD_WAY, "接口放的料不等勺子（原来沿用手放的标记，锅一直等搅）"
        hand.clock.feedByHand()
        world.containers[(0,) + POS][0] = item(TOMATO, 2)
        _step(hand, data, 100.4)
        assert hand.clock.byHand is True and hand.mode == PotCooking.WAITING, "只有厨师手放的那一步：照旧等勺子"
        assert devices.extract(MAID, POS, 0, "pot.ingredient")["moved"] == 3
        for slot, count in ((0, 2), (1, 1)):     # 取空又照原样放回去（件数没变）
            assert devices.insert(MAID, POS, 0, "pot.ingredient", item=item(TOMATO, count), count=count, slot=slot)["moved"] == count
        _step(hand, data, 100.6)
        assert hand.clock.byHand is False and hand.mode == PotCooking.FD_WAY, "接口放回去的照样按自动的算"
    finally:
        linkkit.unlink()


def testAPotWithoutItsCookingStateYetForgetsTheSavedHandFlag():
    K.reset()
    data = K.placePot(handsOnByHand=True)
    assert devices.insert(MAID, POS, 0, "pot.ingredient", item=item(TOMATO, 1))["ok"]
    assert data["handsOnByHand"] is False and not K.HandCooking._hands, "还没建 PotHand：改存档里的那一项，不建"
    devices.insert(MAID, POS, 0, "pot.ingredient", item=item(TOMATO, 1), simulate=True)
    assert data["handsOnByHand"] is False


def testTheViewSaysNothingIsCookingWhileThePotWaitsForAStir():
    linkkit.link()
    try:
        K.reset()
        data = K.placePot(heatEnable=True, timer=5.0)
        world.containers[(0,) + POS][0] = item(TOMATO, 1)
        world.containers[(0,) + POS][1] = item(TOMATO, 1)
        assert devices.view(POS, 0)["cooking"]["remaining"] == 5.0, "没人在工位：FD 原样煮"
        hand = K.HandCooking.handOf(0, POS, data)
        hand.clock.byHand = True
        hand.clock.attend(time.time())
        view = devices.view(POS, 0)
        assert view["cooking"] is None and view["match"] is not None and view["heated"] is True, "厨师放的料在等勺子：不算在煮"
        hand.clock.stir(time.time())
        assert devices.view(POS, 0)["cooking"] is not None, "搅着：在煮"
    finally:
        linkkit.unlink()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
