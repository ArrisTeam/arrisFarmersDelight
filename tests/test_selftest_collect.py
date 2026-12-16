# -*- coding: utf-8 -*-
# runner: both
"""游戏内自检 McdkSelfTest 的收尾（mcdk_test_collect）：照原样放回摆过的格子、再删掉那一片新出来的掉落物。

原来 collect 把摆过的每一格一律换回空气：地面那一层（耕地、石头、岩浆块下面的）也成了空气，留下坑；拆厨锅、煎锅时掉出来的锅和里面的东西、
切出来、煎出来的东西都没收（第三轮实机后核对员指出）。现在每一格第一次放东西之前记下方块名和方块状态（Server/Debug/SceneUndo），
collect 倒着放回；run 之前记下那一片已有的掉落物，collect 只删新出来的。假引擎是 fakeengine + skilletkit，再补上 GetEngineActor。
"""
from __future__ import print_function

import sys

import fakeengine
import fdtest
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
Engine = sys.modules[fakeengine.ENGINE_MODULE]
ITEM = "minecraft:item"
LEAVES = {"persistent_bit": False, "update_bit": True}


def _actors():
    return dict((entityId, {"identifier": entity["type"], "dimensionId": 0}) for entityId, entity in world.entities.items()
                if entityId not in world.destroyed)


Engine.serverApi = fakeengine._Comp({"GetPlayerList": lambda: sorted(world.players), "GetEngineActor": _actors})
T = fdtest.load("Server.Debug.McdkSelfTest")


def testCollectPutsTheGroundBackAndSweepsOnlyWhatTheRunDropped():
    world.reset()
    del T._placed[:]
    T._area.clear()
    world.addPlayer("p1", pos=(0.5, 64.0, 0.5))
    world.setBlock(6, 63, 6, "minecraft:grass_block")
    world.setBlock(8, 63, 6, "minecraft:oak_leaves", states=dict(LEAVES), aux=1)     # 置了 update_bit 的树叶：按 aux 放回会变成别的树叶
    world.entities["before"] = {"type": ITEM, "pos": (7.5, 64.0, 7.5)}              # run 之前就在那里的掉落物：不删
    T._remember("p1")
    T._set((6, 63, 6), "minecraft:farmland", 0)
    T._set((6, 64, 6), "arris:cabbages_stage0", 0)
    T._set((8, 63, 6), "minecraft:stone", 0)
    T._set((8, 64, 6), "arris:cutting_board", 0)
    T._set((6, 63, 6), "minecraft:dirt", 0)                                          # 同一格再放一次：原来的样子只记第一次的
    assert [pos for pos, _dim, _block in T._placed] == [(6, 63, 6), (6, 64, 6), (8, 63, 6), (8, 64, 6)]
    world.entities["cut"] = {"type": ITEM, "pos": (8.5, 64.2, 6.5)}                 # 切出来的卷心菜叶、拆锅掉的东西……
    world.entities["far"] = {"type": ITEM, "pos": (40.5, 64.0, 40.5)}               # 那一片外面的：不归自检
    result = T.mcdk_test_collect()
    assert world.blockName(6, 63, 6) == "minecraft:grass_block" and world.blockName(6, 64, 6) == "minecraft:air", "地面照原样，不留坑"
    assert world.blockName(8, 63, 6) == "minecraft:oak_leaves" and world.blocks[(0, 8, 63, 6)]["states"] == LEAVES, "按方块状态放回"
    assert world.blockName(8, 64, 6) == "minecraft:air"
    assert result["not_restored"] == [] and result["swept_items"] == 1 and world.destroyed == ["cut"], (result, world.destroyed)
    assert T._placed == [] and T._area == {}


def testARunThatWasNeverCollectedKeepsWhatItFirstSaw():
    """上一次 run 没 collect 又 run：不重记那一片的掉落物，格子原来的样子也照第一次的（第二次 run 看到的是测试方块）。"""
    world.reset()
    del T._placed[:]
    T._area.clear()
    world.addPlayer("p1", pos=(0.5, 64.0, 0.5))
    T._remember("p1")
    T._set((6, 63, 6), "minecraft:farmland", 0)
    world.entities["cut"] = {"type": ITEM, "pos": (6.5, 64.2, 6.5)}
    T._remember("p1")
    T._set((6, 63, 6), "minecraft:farmland", 0)
    result = T.mcdk_test_collect()
    assert world.blockName(6, 63, 6) == "minecraft:air" and result["swept_items"] == 1 and result["not_restored"] == []


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
