# -*- coding: utf-8 -*-
# runner: both
"""假引擎读出来的物品和真引擎一个样（tests/engineitem.py）：没设置的键也都在，写回去不留下它们，剩 0 耐久的工具和不会坏的东西分得开。

真引擎的样子是 2026-12-20 第二十一轮实机从服务端背包里读的一格面包（要 userData 18 个键，不要时少两个）。经典玩法的假世界手里、副手、合成格、掉落物、给进背包的都走它；
站点（potfake）、设备（deviceskit）、种地（farmengine）的假引擎读写也走它，由各自的测试跑到。
"""
from __future__ import print_function

import engineitem
import fakeengine
import skilletkit

BREAD = {"newItemName": "minecraft:bread", "newAuxValue": 0, "count": 3}
SEEN = {"enchantData": [], "newItemName": "minecraft:bread", "canPlaceOn": [], "durability": 0, "extraId": "", "modEnchantData": [], "canDestroy": [],
        "isDiggerItem": False, "auxValue": 0, "count": 1, "modItemId": "", "itemId": 297, "customTips": "", "newAuxValue": 0, "modId": "", "userData": None,
        "itemName": "minecraft:bread", "showInHand": True}
KNIFE = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1}


def testAPlainItemReadsLikeTheEnginesOwn():
    found = engineitem.read(dict(BREAD, count=1))
    assert set(found) == set(SEEN) and dict(found, itemId=297) == SEEN, sorted(set(found) ^ set(SEEN))
    assert set(SEEN) - set(engineitem.read(BREAD, userData=False)) == {"userData", "isDiggerItem"}
    assert engineitem.read(None) is None and engineitem.read({}) is None
    again = engineitem.read(BREAD)
    again["enchantData"].append((9, 1))
    assert engineitem.read(BREAD)["enchantData"] == [], "每次一份新的：改了读出来的，不动引擎里的"


def testWritingBackWhatWasReadChangesNothing():
    marked = dict(BREAD, enchantData=[(9, 1)], modEnchantData=[("x:y", 1)], customTips="t", extraId="id", userData={"display": {"Name": "n"}})
    for item, full in ((BREAD, 0), (marked, 0), (KNIFE, 250), (dict(KNIFE, durability=100), 250), (dict(KNIFE, durability=0), 250)):
        assert engineitem.written(engineitem.read(item, full=full), full) == item, (item, full)
    assert engineitem.written(None) is None and engineitem.written({"count": 0}) is None
    assert engineitem.written({"itemName": "minecraft:bread", "auxValue": 2, "count": 1}) == {"itemName": "minecraft:bread", "auxValue": 2, "count": 1}, "只写了旧名字的原样"


def testAToolThatWearsIsFullUntilSaidOtherwise():
    assert engineitem.read(KNIFE, full=250)["durability"] == 250 and engineitem.read(dict(KNIFE, durability=0), full=250)["durability"] == 0
    assert engineitem.written(dict(KNIFE, durability=0), 250) == dict(KNIFE, durability=0), "剩 0 还能用一次，要记着"


def testTheClassicFakeWorldReadsAndWritesThatWay():
    world = skilletkit.extend(fakeengine.install())
    world.addPlayer("p1", hand=dict(BREAD))
    world.offhand["p1"] = dict(BREAD, count=2)
    item = world.comp("Item", "p1")
    for posType, count in ((skilletkit.ItemPos.CARRIED, 3), (skilletkit.ItemPos.OFFHAND, 2)):
        held = item.GetPlayerItem(posType, 0, True)
        assert set(held) == set(SEEN) and held["count"] == count, held
        assert item.SetEntityItem(posType, dict(held, count=1), 0)
    assert world.players["p1"]["hand"] == world.offhand["p1"] == dict(BREAD, count=1), "写回去的只剩要紧的键"
    entityId = world.drop(dict(BREAD), 0, (0.5, 64.0, 0.5))
    assert set(item.GetDroppedItem(entityId, True)) == set(SEEN) and world.itemEntities[entityId] == BREAD
    item.SpawnItemToPlayerInv(item.GetDroppedItem(entityId, True), "p1")
    assert world.players["p1"]["given"] == [BREAD]


if __name__ == "__main__":
    import fdtest
    raise SystemExit(fdtest.run(globals()))
