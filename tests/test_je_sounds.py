# -*- coding: utf-8 -*-
# runner: both
"""几处方块 / 物品照 JE 放的声音（Shared/Rules/JeSounds.py，和放它们的 Server/Storage、FoodBlocks、Livestock、Backstabbing），用假引擎驱动。

每一条：声音名、音量、音调（随机的看范围）、在哪放，出处是 JE 调 level.playSound 的那一行（JeSounds 里逐条注明）。
交给引擎的数是 Fx 经 SoundMix 换过的：这几条原版定义什么都不自带（3.10 原版 sound_definitions.json），交给引擎的就是 JE 的数，
只有背刺的暴击声（game.player.attack.critical）原版每个采样自带 0.2（JE 的 entity.player.attack.crit 自带 0.7）。
"""
from __future__ import print_function

import sys

import fakeengine
import fdtest

world = fakeengine.install()
sys.modules[fakeengine.ENGINE_MODULE].GetLoadedEntities = lambda: {}        # Storage 导入篮子（篮子的轮询要它，这里用不到）
Registry = fdtest.load("Server.EventRegistry")
Storage = fdtest.load("Server.Storage")
Sounds = fdtest.load("Shared.Rules.JeSounds")

POS = (3, 64, 3)
CENTER = (3.5, 64.5, 3.5)


class _Roll(object):
    """随机数定成 value。"""

    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


def testTheRulesAreJavasNumbers():
    assert (Sounds.CABINET_OPEN, Sounds.CABINET_VOLUME) == ("block.barrel.open", 0.5)
    assert abs(Sounds.cabinetPitch(0.0) - 0.9) < 1e-12 and abs(Sounds.cabinetPitch(0.999999) - 1.0) < 1e-5, "CabinetBlockEntity.java:131 nextFloat() * 0.1 + 0.9"
    assert Sounds.PIE_EAT == ("random.eat", 0.8, 0.8), "PieBlock.java:148 GENERIC_EAT 0.8 / 0.8"
    assert (Sounds.FEED_VOLUME, Sounds.FEED_PITCH) == (0.8, 0.8), "DogFoodItem / HorseFeedItem java:66"
    assert Sounds.center((3, 64, -2)) == (3.5, 64.5, -1.5), "Level.playSound(BlockPos) 在方块中心"
    assert Sounds.blockCenterOf((3.9, 64.0, -1.2)) == (3.5, 64.5, -1.5), "entity.blockPosition()：坐标向下取整那一格的中心"


def _setUp():
    for table in (world.players, world.entities, world.blocks, world.modAttr):
        table.clear()
    world.timers = []
    world.sounds[:] = []
    world.soundArgs[:] = []
    world.addPlayer("p1", hand=None)


def testOpeningACabinetPlaysTheBarrelSoundAtHalfVolumeAndAPitchFromPointNineToOne():
    """JE CabinetBlockEntity.playSound（java:124-131）：block.cabinet.open（= 原版木桶开门声）0.5、音调 0.9 ~ 1.0。
    原来不给音量音调（1.0 / 1.0）、在方块的整数坐标（角上）放。JE 在柜门那一面的中心放：这边朝向读不到，放在方块中心（差半格）。"""
    Registry.clearAll()
    Registry.registerHandler("ServerBlockUseEvent", match=Storage.cabinetList)(Storage.OnOpenCabinet)
    original = Storage.random
    try:
        for roll, pitch in ((0.0, 0.9), (0.5, 0.95), (0.999999, 1.0)):
            _setUp()
            Storage.random = _Roll(roll)
            world.setBlock(POS[0], POS[1], POS[2], "arris:oak_cabinet")
            args = {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p1", "blockName": "arris:oak_cabinet", "aux": 0,
                    "cancel": False}
            Registry.dispatch("ServerBlockUseEvent", args, "arris:oak_cabinet")
            call, = world.soundArgs
            assert (call["soundName"], call["pos"], call["volume"]) == ("block.barrel.open", CENTER, 0.5), call
            assert abs(call["pitch"] - pitch) < 1e-5 and args["cancel"] is False, call
    finally:
        Storage.random = original


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
