# -*- coding: utf-8 -*-
# runner: both
"""砧板上照 JE 平躺的方块物品那份游戏内自检（Server/Debug/McdkFlatDisplayTest）离线跑一遍：登记的每一件和三块对照排成一排、每块板上放好并广播给客户端，
登记写错的（物品没有定义、不是方块物品、显示用的不对）在 wrong 里报得出来，collect 把板上的清掉、方块放回原来的。画成什么样在 test_extension_flat_display.py。
"""
from __future__ import print_function

import fakeengine
import fdtest
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
T = fdtest.load("Server.Debug.McdkFlatDisplayTest")
Data = fdtest.load("Shared.Data.FlatBlockItems")
ext = fdtest.load("Api.ExtensionApi.Facade").getExtensionApi("server")
BLOCKS = ("minecraft:poppy", "minecraft:oak_log", "arris:brown_mushroom_colony", "arris:red_mushroom_colony", "x:coconut", "x:wild_corn", "x:block_look")
ITEMS = ("minecraft:beef", "arris:brown_mushroom_colony_look", "arris:red_mushroom_colony_look", "x:coconut_look", "x:apple")


def _install():
    """物品类型照 BLOCKS / ITEMS，别的引擎不认识；放下砧板建方块实体数据。"""
    baseItem, baseBlockInfo = world._Item, world._BlockInfo

    def _Item(target):
        methods = dict(baseItem(target))
        methods["GetItemBasicInfo"] = lambda name, aux=0: {"itemType": "block" if name in BLOCKS else ""} if name in BLOCKS + ITEMS else None
        return methods

    def _BlockInfo(target):
        methods = dict(baseBlockInfo(target))
        setBlock = methods["SetBlockNew"]

        def setBlockNew(pos, blockDict, handling=0, dim=fakeengine.DIMENSION, *rest):
            setBlock(pos, blockDict, handling, dim)
            if blockDict["name"] == T.BOARD:
                world.blocks[(dim,) + tuple(pos)]["data"] = skilletkit.EngineData()
            return True
        methods["SetBlockNew"] = setBlockNew
        return methods

    world._Item, world._BlockInfo = _Item, _BlockInfo


_install()


def _start(*rows):
    """登记 rows = [(物品, 显示用的) ...] 再摆：返回 start 的回答。"""
    world.reset()
    T._run.clear()
    world.addPlayer("p1", pos=(0.5, 64.0, 0.5))
    world.setBlock(0, 64, -4, "minecraft:dirt")
    for name, shown in rows:
        assert ext.registerFlatDisplay(name, shown)["ok"]
    return T.mcdk_test_flat_display_start()


def _published():
    return [(tuple(call[2]["pos"]), call[2]["items"]["0"].get("newItemName")) for call in world.calls if call[1] == "OnBlockItems"]


def testEveryRegisteredThingLiesOnItsOwnBoardNextToTheControls():
    kept = dict(Data.ShownAs)
    try:
        started = _start(("x:coconut", "x:coconut_look"), ("x:wild_corn", None))
        names = ["arris:brown_mushroom_colony", "arris:red_mushroom_colony", "x:coconut", "x:wild_corn"] + list(T.CONTROLS)
        assert started["ok"] and started["wrong"] == [] and started["missing"] == [], started
        assert [row["item"] for row in started["boards"]] == names and [row["pos"] for row in started["boards"]] == [[x, 64, -4] for x in range(-3, 4)]
        assert [row["shown"] for row in started["boards"]][2:4] == ["x:coconut_look", "x:wild_corn"]
        assert _published() == [((x, 64, -4), name) for x, name in zip(range(-3, 4), names)], "每块都广播给客户端画"
        assert all(world.blockName(x, 63, -4) == T.STONE and world.blockName(x, 64, -4) == T.BOARD for x in range(-3, 4))
        assert T.mcdk_test_flat_display_start()["error"] == "already running"
        collected = T.mcdk_test_flat_display_collect()
        assert collected["ok"] and collected["not_restored"] == [], collected
        assert world.blockName(0, 64, -4) == "minecraft:dirt" and world.blockName(1, 64, -4) == "minecraft:air", "方块放回原来的"
        assert _published()[-1][1] is None and T.mcdk_test_flat_display_collect()["error"] == "not started"
    finally:
        Data.ShownAs.clear()
        Data.ShownAs.update(kept)


def testALongListGoesOnInRowsFurtherNorth():
    kept = dict(Data.ShownAs)
    try:
        started = _start(*[("x:wild_corn%d" % index, None) for index in range(12)])
        spots = [tuple(row["pos"]) for row in started["boards"]]
        assert len(spots) == len(set(spots)) == 17 and spots[:12] == [(x, 64, -4) for x in range(-6, 6)] and spots[12:] == [(x, 64, -6) for x in range(-6, -1)], spots
        assert started["missing"] == [] and T.mcdk_test_flat_display_collect()["ok"]
    finally:
        Data.ShownAs.clear()
        Data.ShownAs.update(kept)


def testWrongRegistrationsAreReported():
    kept = dict(Data.ShownAs)
    try:
        started = _start(("x:nothing", None), ("x:apple", None), ("x:coconut", "x:typo_look"), ("x:wild_corn", "x:block_look"))
        assert not started["ok"] and started["missing"] == [], started
        assert started["wrong"] == ["x:apple：不是方块物品，用不着登记", "x:coconut：显示用的 x:typo_look 没有定义", "x:nothing：引擎不认识这件物品",
                                    "x:wild_corn：显示用的 x:block_look 也是方块物品"], started["wrong"]
        assert T.mcdk_test_flat_display_collect()["ok"]
    finally:
        Data.ShownAs.clear()
        Data.ShownAs.update(kept)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
