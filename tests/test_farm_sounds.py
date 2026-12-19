# -*- coding: utf-8 -*-
# runner: both
"""种植那边两处照 JE 放的声音：摘番茄（Server/Crops.OnTomatoUse）、锄沃土（Server/RichSoil.OnHoeRichSoil），用种植的假引擎驱动（tests/farmengine.py）。

摘番茄 JE TomatoBlock.use（java:65）：level.playSound(null, pos, BLOCK_TOMATOES_PICK_TOMATOES, 1.0, 0.8 + nextFloat() * 0.4)，FD 的 pick_tomatoes
就是原版甜浆果丛的采摘声（基岩版 block.sweet_berry_bush.pick，采样同是 pick_from_bush1-2），在方块中心放。原来音调固定 1、位置是掉落点（y 少半格）。
锄沃土 JE HoeItem.useOn（原版 1.20.1 HoeItem.java:54）：HOE_TILL 1.0 / 1.0，方块中心。基岩版没有 JE 锄地的采样，用 use.gravel（原版泥土一类
方块"拿东西用在上面"的那一声）；原来在方块的角上放。
"""
from __future__ import print_function

import fdtest
import farmengine
from farmkit import ScriptRng

LEVEL = farmengine.Level()
farmengine.install(LEVEL)

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")
RichSoil = fdtest.load("Server.RichSoil")
heard = []


def _record(dimensionId, pos, name, volume=None, pitch=None):
    heard.append((dimensionId, tuple(pos), name, volume, pitch))


Crops.ToAllPlayerPlaySound = RichSoil.ToAllPlayerPlaySound = _record


def _fresh():
    LEVEL.__init__()
    del heard[:]
    return LEVEL


def testPickingARipeTomatoSoundsLikeJavaWithItsRandomPitchAtTheBlockCentre():
    Crops.probability = lambda percent: False
    for roll, pitch in ((0.0, 0.8), (0.5, 1.0), (0.999999, 1.2)):
        _fresh().put((0, 1, 0), "arris:tomatoes_vine_stage3")
        Crops.random = ScriptRng(randoms=[roll], ints=[1])
        args = {"blockName": "arris:tomatoes_vine_stage3", "x": 0, "y": 1, "z": 0, "dimensionId": 0, "playerId": "p1", "face": 1}
        Registry.dispatch("ServerBlockUseEvent", args, "arris:tomatoes_vine_stage3")
        (dim, pos, name, volume, got), = heard
        assert (dim, pos, name, volume) == (0, (0.5, 1.5, 0.5), "block.sweet_berry_bush.pick", 1.0), heard
        assert abs(got - pitch) < 1e-5, (roll, got)


def testTillingRichSoilPlaysTheTillSoundAtFullVolumeAtTheBlockCentre():
    level = _fresh().put((2, 0, 2), "arris:rich_soil")
    level.hands["p1"] = {"newItemName": "minecraft:iron_hoe", "newAuxValue": 0, "count": 1}
    args = {"itemDict": level.readItem(level.hands["p1"], True), "blockName": "arris:rich_soil", "x": 2, "y": 0, "z": 2, "face": 1, "dimensionId": 0,
            "entityId": "p1"}
    Registry.dispatch("ItemUseOnAfterServerEvent", args, "arris:rich_soil")
    assert level.nameAt((2, 0, 2)) == "arris:rich_soil_farmland"
    assert heard == [(0, (2.5, 0.5, 2.5), "use.gravel", 1.0, 1.0)], heard


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
