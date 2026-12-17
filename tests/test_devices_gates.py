# -*- coding: utf-8 -*-
# runner: both
"""设备接口的服务端门（Server/DeviceApi.py，经门面 ext.devices）：blocks() 列的方块、view 什么时候是 None、动作的五道门按契约的先后
（not_a_device → bad_action → denied → wrong_dimension → too_far）、读状态没有副作用、被 ModServer 导入时就交进门面。
引擎是 deviceskit（fakeengine + skilletkit）里的假的。
"""
from __future__ import print_function

import copy

import deviceskit as K
import fdtest
import modserverkit
from deviceskit import MAID, POS, devices, item, world

TOMATO = "arris:tomato"


def _insert(actor=MAID, pos=POS, dim=0, action="pot.ingredient"):
    return devices.insert(actor, pos, dim, action, item=item(TOMATO, 1))


def testBlocksListsEveryBlockTheDeviceCodeKnowsAndIsANewDictEachTime():
    found = devices.blocks()
    assert found == {"cooking_pot": ["arris:cooking_pot"], "cutting_board": ["arris:cutting_board"], "skillet": ["arris:skillet"],
                     "stove": ["arris:stove", "arris:stove_extinguish"]}, found
    found["stove"].append("x")
    assert "x" not in devices.blocks()["stove"]
    Cooking = fdtest.load("Shared.Data.Cooking")
    Cooking.StoveList.append("mymod:brick_stove")
    try:
        assert devices.blocks()["stove"] == ["arris:stove", "mymod:brick_stove", "arris:stove_extinguish"], "registerStove 登记的也列"
        K.reset()
        K.placeStove(name="mymod:brick_stove")
        assert devices.view(POS, 0)["kind"] == "stove" and devices.view(POS, 0)["lit"] is True
    finally:
        Cooking.StoveList.remove("mymod:brick_stove")


def testViewIsNoneWhereThereIsNoDevice():
    K.reset()
    assert devices.view(POS, 0) is None, "空气"
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:stone")
    assert devices.view(POS, 0) is None, "不是设备"
    world.setBlock(POS[0], POS[1], POS[2], "arris:cooking_pot")
    assert devices.view(POS, 0) is None, "方块实体数据读不到"
    K.placePot()
    assert devices.view(POS, 0) is not None and devices.view(list(POS), 0)["pos"] == POS, "坐标给列表也收"
    assert devices.view(POS, 1) is None, "别的维度"
    for pos, dim in (((1, 2), 0), ((1.5, 2, 3), 0), (POS, "0"), (POS, None), ("1,2,3", 0), ((True, 2, 3), 0)):
        assert devices.view(pos, dim) is None, (pos, dim)
    K.unload(POS)
    assert devices.view(POS, 0) is None, "区块没加载"


def testReadingAStateChangesNothing():
    K.reset()
    data = K.placePot()
    world.containers[(0,) + POS][0] = item(TOMATO, 2)
    before = (copy.deepcopy(dict(data)), K.cells())
    devices.view(POS, 0)
    assert (dict(data), K.cells()) == before and world.calls == [] and world.sounds == []
    assert not K.HandCooking._hands, "也不建锅的烹饪状态"


def testTheGatesComeInTheContractsOrder():
    K.reset()
    K.placePot()
    assert _insert(pos=(0, 64, 0))["error"] == "not_a_device"
    assert _insert(pos=(0, 64, 0), action="nonsense")["error"] == "not_a_device", "不是设备排在认不出的 action 前面"
    assert _insert(action="board.item")["error"] == "bad_action"
    assert _insert(actor="ghost", action="board.item")["error"] == "bad_action", "action 对不上排在执行者前面"
    assert _insert(actor="ghost")["error"] == "denied"
    world.entities[MAID]["alive"] = False
    assert _insert()["error"] == "denied", "死了"
    world.entities[MAID]["alive"] = True
    world.entities[MAID]["dim"] = 1
    assert _insert()["error"] == "wrong_dimension"
    world.entities[MAID]["dim"] = 0
    world.entities[MAID]["pos"] = (10.5, 64.0, 17.4)
    assert _insert()["ok"] is True, "脚下离方块中心不到 7 格"
    world.entities[MAID]["pos"] = (10.5, 64.0, 17.6)
    answer = _insert()
    assert (answer["ok"], answer["error"], answer["moved"], answer["swing"]) == (False, "too_far", 0, False)
    K.unload(POS)
    assert _insert()["error"] == "not_a_device", "区块没加载"


def testAPlayerCanBeTheActorToo():
    K.reset()
    K.placePot()
    world.addPlayer("p1", pos=(10.5, 64.0, 9.5))
    assert devices.insert("p1", POS, 0, "pot.ingredient", item=item(TOMATO, 2), count=2)["moved"] == 2
    assert world.players["p1"]["hand"] is None and world.players["p1"]["given"] == [], "不碰执行者的背包和手"


def testTheServerEntryProvidesTheImplementationWhenModServerImportsIt():
    """契约：服务端的实现在模块导入时交进门面（ModServer 导入 DeviceApi），不等 LoadServerAddonScriptsAfter。"""
    wiring = modserverkit.run()
    assert "DeviceApi" in wiring.imported, wiring.imported
    Devices = fdtest.load("Api.ExtensionApi.Devices")
    assert set(Devices._services) == set(["blocks", "view", "heated", "act", "replaceStove"])


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
