# -*- coding: utf-8 -*-
# runner: both
"""设备接口的炉灶（Server/DeviceStove.py，经门面 ext.devices）：状态（点着没有、盖没盖住、六个烤位、空几个）、把东西一件一件放上空烤位，
各个原因码、simulate。引擎是 deviceskit（fakeengine + skilletkit）里的假的。

放上去和经典右键是同一步（Server/Stove.placeFood）：一个烤位一件、FD 原样从头烤 30 秒、广播，世界外观关着时响一声放食物；
一次能放好几件；熄着的炉灶照样能放；放不上去照 JE 什么也不说（said 空的）。
"""
from __future__ import print_function

import deviceskit as K
import linkkit
from deviceskit import MAID, POS, devices, item, world

BEEF, COOKED, EGG = "minecraft:beef", "minecraft:cooked_beef", "minecraft:egg"
ABOVE = (POS[0], POS[1] + 1, POS[2])


def _insert(stack, count=1, **extra):
    return devices.insert(MAID, POS, 0, "stove.item", item=stack, count=count, **extra)


def testTheViewOfALitStoveWithTwoThingsOnIt():
    K.reset()
    K.placeStove(slots={0: (item(BEEF), 12.5), 3: (item("minecraft:stick"), 30)})
    view = devices.view(POS, 0)
    assert (view["kind"], view["block"], view["lit"], view["covered"], view["free"], view["idle"]) == ("stove", "arris:stove", True, False, 4, False)
    first = view["slots"][0]
    assert (first["item"]["newItemName"], first["result"], first["remaining"], first["total"], first["done"]) == \
        (BEEF, {"newItemName": COOKED, "newAuxValue": 0, "count": 1}, 12.5, 30.0, False)
    assert view["slots"][3]["result"] is None and view["slots"][3]["remaining"] == 30.0, "烤不了的照样记着计时（配方被删了的照原样退回）"
    assert view["slots"][1] == {"item": None, "result": None, "remaining": None, "total": None, "done": False}
    assert len(view["slots"]) == 6


def testAnUnlitCoveredStove():
    K.reset()
    K.placeStove(name="arris:stove_extinguish")
    world.setBlock(ABOVE[0], ABOVE[1], ABOVE[2], "minecraft:stone")
    view = devices.view(POS, 0)
    assert (view["kind"], view["lit"], view["covered"], view["idle"]) == ("stove", False, True, True)


def testAGrilledThingLeftOnTheStoveByTheCookIsDone():
    K.reset()
    data = K.placeStove(slots={2: (item(COOKED), 30)})
    data["handGrill"] = {"byHand": [0, 0, 1, 0, 0, 0], "down": [0.0] * 6, "up": [0.0] * 6}
    linkkit.link()
    try:
        slot = devices.view(POS, 0)["slots"][2]
        assert slot["done"] is True and (slot["remaining"], slot["total"]) == (None, None), "手动翻面模式里烤好的留在烤位上"
    finally:
        linkkit.unlink()


def testThingsGoOneByOneOntoTheEmptyPlaces():
    K.reset()
    data = K.placeStove(slots={1: (item(BEEF), 10)})
    answer = _insert(item(BEEF, 3), count=3)
    assert answer["ok"] and answer["moved"] == 3 and answer["error"] is None and answer["swing"] is True and answer["said"] == []
    assert K.Calls.KEYS == tuple(answer) or sorted(answer) == sorted(K.Calls.KEYS)
    assert [data[str(i)]["itemDict"] and data[str(i)]["itemDict"]["count"] for i in range(6)] == [1, 1, 1, 1, None, None]
    assert [data[str(i)]["cookTimer"] for i in (0, 2, 3)] == [30, 30, 30] and data["1"]["cookTimer"] == 10, "放上去的从头烤，原来的不动"
    assert [name for name, _pos in world.sounds] == ["block.lantern.place"], "世界外观关着：响一声放食物"
    assert len(K.published("stove")) == 1, "一次放几件也只广播一次"
    answer = _insert(item(BEEF, 5), count=5)
    assert answer["ok"] and answer["moved"] == 2 and answer["error"] == "full"
    assert _insert(item(BEEF, 1))["error"] == "full"


def testOnlyGrillableThingsAndOnlyAnUncoveredStove():
    K.reset()
    K.placeStove()
    answer = _insert(item("minecraft:stick", 1))
    assert (answer["ok"], answer["error"], answer["said"]) == (False, "wrong_item", []), "照 JE 什么也不说"
    assert _insert(item(EGG, 1))["ok"], "蛋照原玩法能放（站点的烤架才不收）"
    world.setBlock(ABOVE[0], ABOVE[1], ABOVE[2], "arris:cutting_board")
    assert _insert(item(BEEF, 1))["error"] == "covered"
    world.clips["minecraft:stone_slab"] = (0.0, 0.5, 0.0, 1.0, 1.0, 1.0)
    world.setBlock(ABOVE[0], ABOVE[1], ABOVE[2], "minecraft:stone_slab")
    assert _insert(item(BEEF, 1))["ok"], "上半砖不盖住烤架"


def testOnlyAStoveThatChecksForACoverIsCoveredLikeJava():
    """JE 的 isStoveTopCovered 开头是 instanceof StoveBlock：下游的炉灶上面放着砧板也照样收东西，view 的 covered 一直是 False；
    registerStove(..., coverCheck=True) 登记过的照农夫乐事自己的判（熄着的跟着点着的）。"""
    Cooking = K.fdtest.load("Shared.Data.Cooking")
    ext = K.Facade.getExtensionApi("server")
    lit, unlit = "addon:end_stove", "addon:end_stove_extinguish"
    saved = (list(Cooking.StoveList), dict(Cooking.StoveUnlitDict), list(Cooking.StoveCoverList))
    try:
        assert ext.registerStove(lit, unlit=unlit)["ok"]
        for name in (lit, unlit):
            K.reset()
            K.placeStove(name=name)
            world.setBlock(ABOVE[0], ABOVE[1], ABOVE[2], "arris:cutting_board")
            view = devices.view(POS, 0)
            assert view["covered"] is False and view["lit"] is (name == lit), name
            assert _insert(item(BEEF, 1))["ok"], name
        assert sorted(devices.blocks()["stove"]) == sorted(["arris:stove", lit, "arris:stove_extinguish", unlit]), "熄灭版也是炉灶"
        assert ext.registerStove(lit, coverCheck=True)["ok"]
        K.reset()
        K.placeStove(name=unlit)
        world.setBlock(ABOVE[0], ABOVE[1], ABOVE[2], "arris:cutting_board")
        assert devices.view(POS, 0)["covered"] is True and _insert(item(BEEF, 1))["error"] == "covered"
    finally:
        Cooking.StoveList[:], Cooking.StoveCoverList[:] = saved[0], saved[2]
        Cooking.StoveUnlitDict.clear()
        Cooking.StoveUnlitDict.update(saved[1])


def testAnUnlitStoveStillTakesFood():
    K.reset()
    K.placeStove(name="arris:stove_extinguish")
    assert _insert(item(BEEF, 1))["ok"]
    assert devices.view(POS, 0)["lit"] is False


def testSimulateChangesNothing():
    K.reset()
    data = K.placeStove()
    answer = _insert(item(BEEF, 9), count=9, simulate=True)
    assert answer["ok"] and answer["moved"] == 6 and answer["error"] == "full"
    assert all(data[str(i)]["itemDict"] is None for i in range(6)) and world.calls == [] and world.sounds == []


def testAStoveWithoutItsDefaultData():
    """/setblock、结构放出来的炉灶没走放置事件：六个烤位的键还没有，看起来是空的，放上去之前补上默认数据。"""
    K.reset()
    world.setBlock(POS[0], POS[1], POS[2], "arris:stove", data=K.skilletkit.EngineData())
    assert devices.view(POS, 0)["free"] == 6
    assert _insert(item(BEEF, 2), count=2)["moved"] == 2
    data = world.blocks[(0,) + POS]["data"]
    assert data["0"]["itemDict"]["newItemName"] == BEEF and data["5"] == {"itemDict": None, "cookTimer": 30}


if __name__ == "__main__":
    import fdtest
    raise SystemExit(fdtest.run(globals()))
