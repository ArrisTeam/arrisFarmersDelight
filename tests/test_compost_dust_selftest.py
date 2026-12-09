# -*- coding: utf-8 -*-
# runner: both
"""有机肥冒菌丝的两个游戏内自检（Server/Debug/McdkCompostDustTest 铺场地、Client/Debug/McdkCompostDustTest 数事件和截图）离线跑一遍：
不是测规则（那在 test_compost_dust.py），是保证自检代码没有拼写错误、返回里的字段和文件头写的对得上。客户端那一个对着假的
QuModLibs.Client.ListenForEvent / Client.Engine 跑：只记有机肥的事件、按格数、puff 在每块有机肥顶上放一颗。
"""
from __future__ import print_function

import math
import sys
import types

import fakeengine
import fdtest

world = fakeengine.install()
listened = {}
created = []
BLOCKS = {}


class _Client(object):
    """客户端的假引擎：粒子、方块、玩家的位置。"""

    def CreateParticleSystem(self, target):
        return self

    def Create(self, name, offset=(0, 0, 0), rotation=(0, 0, 0)):
        created.append((name, offset))
        return len(created)

    def CreateBlockInfo(self, target):
        return self

    def GetBlock(self, pos):
        return BLOCKS.get(tuple(pos), ("minecraft:air", 0))

    def CreatePos(self, target):
        return self

    def GetFootPos(self):
        return (0.5, 64.0, 0.5)


def _install():
    quMod = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Client")
    quMod.ListenForEvent = lambda name, owner, func: listened.setdefault(name, []).append(func)
    engine = types.ModuleType(fdtest.SCRIPTS + ".Client.Engine")
    engine.compFactory, engine.levelId, engine.playerId = _Client(), "level", "player"
    sys.modules[quMod.__name__] = quMod
    sys.modules[engine.__name__] = engine
    return fdtest.load("Client.Debug.McdkCompostDustTest")


ClientTest = _install()
ServerTest = fdtest.load("Server.Debug.McdkCompostDustTest")
Compost = fdtest.load("Shared.Rules.CompostRules")
Dust = fdtest.load("Shared.Rules.CompostDust")


def testTheFieldIsFiveByFiveAndHoldsEveryStage():
    cells = [(dx, dz) for dx in ServerTest.XS for dz in ServerTest.ZS]
    assert len(cells) == 25 and all(abs(dx) <= 8 and abs(dz) <= 8 for dx, dz in cells), "玩家脚边"
    stages = set(Compost.COMPOST_STAGES[index % len(Compost.COMPOST_STAGES)] for index in range(len(cells)))
    assert stages == set(Compost.COMPOST_STAGES)
    assert ServerTest.mcdk_test_compost_dust_collect()["error"] == "not started"


def testTheClientCountsOnlyCompostEventsAndListensOnce():
    assert ClientTest.mcdk_test_compost_dust_read()["error"] == "not listening"
    ClientTest.mcdk_test_compost_dust_listen()
    ClientTest.mcdk_test_compost_dust_listen()
    handlers = listened["BlockAnimateRandomTickEvent"]
    assert len(handlers) == 1, "重复调只挂一次"
    for name, pos in ((Compost.COMPOST_STAGES[0], (3, 64, -4)), (Compost.COMPOST_STAGES[2], (3, 64, -4)),
                      (Compost.COMPOST_STAGES[3], (4, 64, -4)), ("arris:stove", (5, 64, -4))):
        handlers[0]({"blockName": name, "blockPos": pos, "auxData": 0})
    read = ClientTest.mcdk_test_compost_dust_read()
    assert read["ok"] and read["events"] == 3 and read["cells"] == 2, read
    assert ClientTest.mcdk_test_compost_dust_read()["events"] == 0, "读完清空"


def testPuffPutsOneDustOnTopOfEveryCompostAround():
    BLOCKS.clear()
    BLOCKS[(2, 64, -3)] = (Compost.COMPOST_STAGES[1], 0)
    BLOCKS[(-1, 63, 1)] = (Compost.COMPOST_STAGES[0], 0)
    BLOCKS[(1, 64, 1)] = ("minecraft:stone", 0)
    del created[:]
    done = ClientTest.mcdk_test_compost_dust_puff(3)
    assert done["ok"] and done["made"] == 2
    assert sorted((name, int(math.floor(at[0])), round(at[1], 3), int(math.floor(at[2]))) for name, at in created) == \
        [(Dust.DUST, -1, 64.1, 1), (Dust.DUST, 2, 65.1, -3)]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
