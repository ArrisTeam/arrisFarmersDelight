# -*- coding: utf-8 -*-
# runner: both
"""设备接口的煎锅（Server/DevicePan.py，经门面 ext.devices）：状态（热不热、含不含水、锅里那一叠、煎成什么、这一件还剩几秒）、放进去、取出来，
各个原因码、said、simulate。引擎是 deviceskit（fakeengine + skilletkit）里的假的。

放进去、取出来和经典右键是同一步（Server/SkilletStock 的 fill / takeOut）：这锅回到 FD 原样、广播、计时从头算、放进去响挂灯（锅原本空着又在热源上
先响下料）；煎不了 / 含水不收，said 是玩家那一下的提示。
"""
from __future__ import print_function

import deviceskit as K
import linkkit
from deviceskit import MAID, POS, devices, item, world

BEEF, COOKED = "minecraft:beef", "minecraft:cooked_beef"
INVALID, UNDERWATER = u"这东西可不能被烹饪……", u"被水泡着可没法烹饪啊……"


def _insert(stack, count=1, **extra):
    return devices.insert(MAID, POS, 0, "skillet.item", item=stack, count=count, **extra)


def _extract(count=None, **extra):
    return devices.extract(MAID, POS, 0, "skillet.item", count=count, **extra)


def testTheViewOfAPanCookingBeef():
    K.reset()
    data = K.placePan(pan=item(BEEF, 3), cookTimer=4.5)
    view = devices.view(POS, 0)
    assert (view["kind"], view["block"], view["heated"], view["waterlogged"], view["idle"]) == ("skillet", "arris:skillet", True, False, False)
    assert (view["item"]["newItemName"], view["item"]["count"]) == (BEEF, 3)
    assert view["result"] == {"newItemName": COOKED, "newAuxValue": 0, "count": 1}
    assert (view["remaining"], view["total"]) == (3.5, 6.0), "一件 6 秒，计时从 7 倒数到 1"
    data["skilletItem"] = item("arris:skillet_item", 1, enchantData=[(13, 1)])
    assert devices.view(POS, 0)["total"] == 4.0, "方块里那件煎锅带火焰附加 I：一件 4 秒"
    world.water.add((0,) + POS)
    assert devices.view(POS, 0)["waterlogged"] is True


def testAnEmptyColdPanAndAHandFriedBatch():
    K.reset()
    K.placePan(below=("minecraft:stone", None))
    view = devices.view(POS, 0)
    assert (view["heated"], view["item"], view["result"], view["remaining"], view["total"], view["idle"]) == (False, None, None, None, None, True)
    K.reset()
    data = K.placePan(pan=item(BEEF, 2))
    data["panFrying"] = {"byHand": True, "down": 0.5, "up": 0.0, "batch": 2}
    assert devices.view(POS, 0)["total"] == 6.0, "没联动沉浸式交互前置：存档里的手工进度不算数，锅照 FD 原样煎"
    linkkit.link()
    try:
        view = devices.view(POS, 0)
        assert view["result"]["newItemName"] == COOKED and (view["remaining"], view["total"]) == (None, None), "厨师颠过的那一锅：没有 FD 的计时"
        K.HandFrying.handOf(0, POS, data)
        assert devices.view(POS, 0)["total"] is None, "读回内存里的也一样"
    finally:
        linkkit.unlink()


def testPuttingFoodInIsTheClassicStepWithItsSounds():
    K.reset()
    data = K.placePan(cookTimer=2.0)
    answer = _insert(item(BEEF, 10), count=4)
    assert answer["ok"] and answer["moved"] == 4 and answer["error"] is None and answer["swing"] is True and answer["said"] == []
    assert data["cookingDict"]["count"] == 4 and data["cookTimer"] == 7.0, "这一件的计时从头算"
    assert [name for name, _pos in world.sounds] == ["ambient.skillet.addfood", "block.lantern.place"], "锅原本空着又在热源上：先下料，再挂灯"
    answer = _insert(item(BEEF, 70), count=70)
    assert answer["moved"] == 60 and answer["error"] == "full" and data["cookingDict"]["count"] == 64
    assert [name for name, _pos in world.sounds][2:] == ["block.lantern.place"]
    assert [p["items"]["0"]["count"] for p in K.published("skillet")] == [4, 64]
    assert _insert(item(BEEF, 1))["error"] == "full"


def testAddingFoodTakesTheBatchBackFromTheCook():
    K.reset()
    data = K.placePan(pan=item(BEEF, 1))
    hand = K.HandFrying.handOf(0, POS, data)
    hand.frying.toss(100.0)
    assert hand.frying.byHand is True
    assert _insert(item(BEEF, 1))["ok"] and hand.frying.byHand is False, "放进去：这锅回到 FD 原样（HandFrying.byFarmersDelight）"


def testWhatCannotBeCookedOrAFloodedPanIsRefusedWithThePlayersTip():
    K.reset()
    K.placePan()
    answer = _insert(item("minecraft:stick", 1))
    assert (answer["ok"], answer["error"], answer["said"], answer["swing"]) == (False, "wrong_item", [INVALID], False)
    world.water.add((0,) + POS)
    answer = _insert(item(BEEF, 1))
    assert (answer["error"], answer["said"]) == ("waterlogged", [UNDERWATER])
    world.water.clear()
    K.placePan(pan=item("minecraft:chicken", 1))
    assert _insert(item(BEEF, 1))["error"] == "occupied"
    assert world.sounds == [] and K.tips() == []


def testTakingThePanBack():
    K.reset()
    data = K.placePan(pan=item(BEEF, 5), cookTimer=3.0)
    answer = _extract(count=2)
    assert answer["ok"] and answer["moved"] == 2 and [(i["newItemName"], i["count"]) for i in answer["items"]] == [(BEEF, 2)]
    assert data["cookingDict"]["count"] == 3 and data["cookTimer"] == 3.0, "取一部分：接着煎这一件"
    answer = _extract()
    assert answer["moved"] == 3 and data["cookingDict"] is None and data["cookTimer"] == 7.0, "取空了：计时回到起点"
    assert world.sounds == [] and _extract()["error"] == "empty", "取回没有声音"


def testSimulateChangesNothing():
    K.reset()
    data = K.placePan(pan=item(BEEF, 60), cookTimer=3.0)
    sim = _insert(item(BEEF, 9), count=9, simulate=True)
    assert sim["ok"] and sim["moved"] == 4 and sim["error"] == "full"
    sim = _extract(count=10, simulate=True)
    assert sim["moved"] == 10 and data["cookingDict"]["count"] == 60 and data["cookTimer"] == 3.0
    assert world.calls == [] and world.sounds == []


if __name__ == "__main__":
    import fdtest
    raise SystemExit(fdtest.run(globals()))
