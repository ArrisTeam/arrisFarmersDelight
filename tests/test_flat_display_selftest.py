# -*- coding: utf-8 -*-
# runner: both
"""砧板上照 JE 平躺的方块物品那份游戏内自检（Server/Debug/McdkFlatDisplayTest）离线跑一遍：登记的每一件、名单里砧板不切的 18 种和三块对照排成一排、每块板上放好并广播给客户端，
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
UNCUT = tuple("minecraft:" + name for name in ("bamboo", "brown_mushroom", "crimson_fungus", "crimson_roots", "glow_lichen", "hanging_roots", "red_mushroom", "sea_pickle",
                                               "seagrass", "twisting_vines", "warped_fungus", "warped_roots"))
FEASTS = tuple("arris:%s_block_stage0" % name for name in ("gleaming_salad", "honey_glazed_ham", "rice_roll_medley", "roast_chicken", "shepherds_pie", "stuffed_pumpkin"))
COLONIES = ("arris:brown_mushroom_colony", "arris:red_mushroom_colony")
BLOCKS = ("minecraft:poppy", "minecraft:oak_log", "x:coconut", "x:wild_corn", "x:block_look") + COLONIES + UNCUT + FEASTS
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


def _spots(count):
    """玩家在 (0.5, 64, 0.5)：一行 12 块从西往东，排满了往北隔一格再排。"""
    return [(index % 12 - 6, 64, -4 - 2 * (index // 12)) for index in range(count)]


def testEveryRegisteredThingLiesOnItsOwnBoardNextToTheControls():
    kept = dict(Data.ShownAs)
    try:
        started = _start(("x:coconut", "x:coconut_look"), ("x:wild_corn", None))
        names = sorted(COLONIES + UNCUT + FEASTS) + ["x:coconut", "x:wild_corn"] + list(T.CONTROLS)
        spots = _spots(2 + 12 + 6 + 2 + 3)
        assert started["ok"] and started["wrong"] == [] and started["missing"] == [], started
        assert [row["item"] for row in started["boards"]] == names and [tuple(row["pos"]) for row in started["boards"]] == spots
        assert dict((row["item"], row["shown"]) for row in started["boards"] if row["shown"] != row["item"]) == dict(
            [(name, name + "_look") for name in COLONIES] + [("x:coconut", "x:coconut_look")])
        assert _published() == list(zip(spots, names)), "每块都广播给客户端画"
        assert all(world.blockName(x, y - 1, z) == T.STONE and world.blockName(x, y, z) == T.BOARD for x, y, z in spots)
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
        assert len(set(spots)) == 2 + 12 + 6 + 12 + 3 and spots == _spots(35) and spots[24:] == [(x, 64, -8) for x in range(-6, 5)], spots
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
