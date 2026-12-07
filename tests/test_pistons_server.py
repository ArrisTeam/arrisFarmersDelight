# -*- coding: utf-8 -*-
# runner: both
"""活塞推 / 拉厨锅、煎锅、炉灶、砧板、橱柜、篮子时取消（Server/Pistons.py，假引擎 tests/fakeengine.py，经真的事件注册表）。

PistonActionServerEvent 在方块挪动之前来：blockList 上有一个推不动的（Shared/Rules/PistonPush）就把 cancel 置真，伸出（expanding）、
缩回（retracting）一样；别的方块照推照拉。只看 blockList（breakBlockList 是被推碎的那些，不归它管），只读 blockList 上那几格的名字、
碰到第一个推不动的就停：被挡住的活塞通着电每秒重试约 10 次（2026-12-07 实机），处理函数要便宜。
"""
from __future__ import print_function

import sys

import fakeengine
import fdtest

world = fakeengine.install()
READS = []                                     # 处理函数读了哪几格的名字：(坐标, 维度)
_engine = sys.modules[fakeengine.ENGINE_MODULE]
_blockName = _engine.GetBlockName


def _counted(pos, dim):
    READS.append((pos, dim))
    return _blockName(pos, dim)


_engine.GetBlockName = _counted                # 在导入 Pistons 之前换上，它按名字拿走的就是这个
Registry = fdtest.load("Server.EventRegistry")
Pistons = fdtest.load("Server.Pistons")

PISTON = (4, 64, 4)
# JE 里带方块实体的方块在这边的样子（全部 18 个见 test_piston_push.py 的 EXPECTED）
UNPUSHABLE = ("arris:cooking_pot", "arris:skillet", "arris:stove", "arris:stove_extinguish", "arris:cutting_board", "arris:oak_cabinet",
              "arris:mangrove_cabinet", "arris:basket", "arris:wooden_basket")
PUSHABLE = ("minecraft:stone", "minecraft:slime", "arris:apple_pie", "arris:tatami", "arris:carrot_crate", "arris:rich_soil", "arris:rope")


def _event(action, names, dim=0, breaking=()):
    """朝上的活塞（pistonFacing 1）要挪的一列：names 依次摆在活塞上面第 1、2……格（缩回时从第 2 格起），blockList 就是这几格。
    breaking 是 (坐标, 方块名)：摆上去、写进 breakBlockList。经真的注册表分发（ModServer 转这个事件不带匹配键），返回参数字典。"""
    del READS[:]
    world.blocks.clear()
    first = PISTON[1] + (1 if action == "expanding" else 2)
    cells = []
    for index, name in enumerate(names):
        world.setBlock(PISTON[0], first + index, PISTON[2], name, dim=dim)
        cells.append([PISTON[0], first + index, PISTON[2]])
    for pos, name in breaking:
        world.setBlock(pos[0], pos[1], pos[2], name, dim=dim)
    args = {"action": action, "blockList": cells, "breakBlockList": [list(pos) for pos, _name in breaking], "entityList": [],
            "cancel": False, "dimensionId": dim, "pistonFacing": 1, "pistonMoveFacing": 1 if action == "expanding" else 0,
            "pistonX": PISTON[0], "pistonY": PISTON[1], "pistonZ": PISTON[2]}
    Registry.dispatch("PistonActionServerEvent", args)
    return args


def testTheHandlerIsRegisteredForEveryPistonEvent():
    assert Registry.handlerNames("PistonActionServerEvent") == [(Pistons.__name__, "OnPistonAction")]


def testPushingOrPullingABlockWithABlockEntityInJavaIsCancelled():
    for action in ("expanding", "retracting"):
        for name in UNPUSHABLE:
            assert _event(action, [name])["cancel"] is True, (action, name)


def testOtherBlocksArePushedAndPulledAsBefore():
    for action in ("expanding", "retracting"):
        for name in PUSHABLE:
            assert _event(action, [name])["cancel"] is False, (action, name)


def testOneUnpushableBlockAnywhereInTheLineStopsTheWholePushAndTheRestIsNotRead():
    args = _event("expanding", ["minecraft:stone", "minecraft:slime", "arris:cooking_pot", "minecraft:dirt", "arris:skillet"])
    assert args["cancel"] is True
    assert READS == [(tuple(cell), 0) for cell in args["blockList"][:3]], "读到厨锅就停：%r" % READS


def testAnEmptyLineReadsNothing():
    """引擎不拉的（煎锅、炉灶缩回时 blockList 是空的）、空着伸出的活塞：什么都不读、不取消。"""
    for action in ("expanding", "retracting"):
        args = _event(action, [])
        assert args["cancel"] is False and READS == [], (action, READS)


def testOnlyTheBlocksToBeMovedCount():
    args = _event("expanding", ["minecraft:stone"], breaking=[((PISTON[0], PISTON[1] + 2, PISTON[2]), "arris:cooking_pot")])
    assert args["cancel"] is False and READS == [((PISTON[0], PISTON[1] + 1, PISTON[2]), 0)], READS


def testTheEventsDimensionIsTheOneRead():
    args = _event("retracting", ["minecraft:stone", "arris:basket"], dim=1)
    assert args["cancel"] is True and [dim for _pos, dim in READS] == [1, 1], READS
    world.blocks.clear()
    world.setBlock(PISTON[0], PISTON[1] + 1, PISTON[2], "arris:basket", dim=1)
    args = {"action": "expanding", "blockList": [[PISTON[0], PISTON[1] + 1, PISTON[2]]], "breakBlockList": [], "entityList": [], "cancel": False,
            "dimensionId": 0, "pistonFacing": 1, "pistonMoveFacing": 1, "pistonX": PISTON[0], "pistonY": PISTON[1], "pistonZ": PISTON[2]}
    Registry.dispatch("PistonActionServerEvent", args)
    assert args["cancel"] is False, "主世界那一格是空气：别的维度的篮子不算"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
