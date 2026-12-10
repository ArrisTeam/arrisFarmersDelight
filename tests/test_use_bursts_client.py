# -*- coding: utf-8 -*-
# runner: both
"""物品用出去时冒的一小撮粒子，客户端那一半（Client/UseBursts.PlayUseBurst）：服务端（Helpers/Fx.ToAllPlayerBurst）广播位置，
这里只放自己维度里的、认得的粒子（喂狗粮 / 马饲料的星星 arris:star、堆肥桶的 arris:composter_fill），每一处一颗。要前置包的假客户端引擎（tests/boardclient.py），没有它就跳过。
"""
from __future__ import print_function

import boardclient
import fdtest

Bursts = fdtest.load("Shared.Rules.UseBursts")
Client = fdtest.load("Client.UseBursts")
engine = boardclient.engine


def testTheClientPutsOneStarAtEachPlaceInItsOwnDimensionOnly():
    engine.reset()
    Client.PlayUseBurst({"dimensionId": 0, "particle": Bursts.STAR, "positions": [[1.0, 65.0, 2.0], [1.5, 65.5, 2.5]]})
    assert [(particle["id"], particle["pos"]) for particle in engine.particles] == [(Bursts.STAR, (1.0, 65.0, 2.0)), (Bursts.STAR, (1.5, 65.5, 2.5))]
    engine.reset()
    Client.PlayUseBurst({"dimensionId": 1, "particle": Bursts.STAR, "positions": [[1.0, 65.0, 2.0]]})
    Client.PlayUseBurst({"dimensionId": 0, "particle": "minecraft:huge_explosion_emitter", "positions": [[1.0, 65.0, 2.0]]})
    assert engine.particles == [], "别的维度的、不认识的粒子名都不放"


def testTheComposterSpecksArePlacedToo():
    engine.reset()
    Client.PlayUseBurst({"dimensionId": 0, "particle": Bursts.COMPOSTER, "positions": [[3.2, 64.7, 3.5]] * 10})
    assert [particle["id"] for particle in engine.particles] == [Bursts.COMPOSTER] * 10


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
