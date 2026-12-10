# -*- coding: utf-8 -*-
# runner: both
"""橱柜"开着门的样子"的探针自检（Server/Debug/McdkCabinetProbeTest）离线跑一遍没装探针包的那一路，和摆法：不是测橱柜（探针只量引擎），
是保证自检代码没有拼写错误、没装探针包时不往世界里写东西。"""
from __future__ import print_function

import fakeengine
import fdtest
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
T = fdtest.load("Server.Debug.McdkCabinetProbeTest")
_blockInfo = world._BlockInfo


def _withBasicInfo(target):
    # 引擎的 GetBlockBasicInfo：没注册的方块回 None（探针包没装）
    methods = _blockInfo(target)
    methods["GetBlockBasicInfo"] = lambda name: None
    return methods


world._BlockInfo = _withBasicInfo


def testWithoutTheProbePackNothingIsPlaced():
    world.players.clear()
    world.addPlayer("p1")
    world.blocks.clear()
    result = T.mcdk_test_cabinet_probe_start()
    assert result["ok"] is False and "探针包" in result["error"], result
    assert world.blocks == {}, "没装探针包时不动世界"


def testFourCabinetsOneForEveryFacingTwoBlocksApart():
    cells = T._cells((10, 64, 20))
    assert cells == [(10, 64, 20), (12, 64, 20), (14, 64, 20), (16, 64, 20)]
    assert T.AUXES == (2, 3, 4, 5), "原版箱子的 facing_direction：北 南 西 东（2026-12-09 实机：橱柜的 aux 就是它）"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
