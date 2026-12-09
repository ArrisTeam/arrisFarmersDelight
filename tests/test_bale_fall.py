# -*- coding: utf-8 -*-
# runner: both
"""稻草捆、稻米捆的摔落减伤（对照表 A-159；Server/RopeAndNet.py 的 OnFallOnBale + Shared/Rules/BaleFall.py）。

JE：HayBlock.fallOn / RiceBaleBlock.fallOn 都是 causeFallDamage(fallDistance, 0.2F)：伤害 = ceil((距离 − 3 − 跳跃提升) × 0.2)。
网易：OnBeforeFallOnBlockServerEvent 里改 fallDistance，引擎拿它算 ceil(距离 − 3 − 跳跃提升)；交回去的距离要让引擎算出 JE 的伤害。
两种捆的方块 JSON 要开 netease:on_before_fall_on，不然事件不来。
"""
from __future__ import print_function

import io
import json
import math
import os
import sys
import types

import fakeengine
import fdtest

world = fakeengine.install()
quMod = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Server")
quMod.AllowCall = lambda func: func
quMod.InjectHttpPlayerId = lambda func: func
sys.modules[quMod.__name__] = quMod
sys.modules[fakeengine.ENGINE_MODULE].IsLiving = lambda entityId: entityId in world.entities
_baseEffect = world._Effect


def _effect(target):
    methods = dict(_baseEffect(target))
    effects = (world.entities.get(target) or {}).get("effects") or []
    methods["GetAllEffects"] = lambda: [{"effectName": name, "duration": seconds, "amplifier": amplifier}
                                        for name, seconds, amplifier in effects] or None
    return methods


world._Effect = _effect

Registry = fdtest.load("Server.EventRegistry")
RopeAndNet = fdtest.load("Server.RopeAndNet")
BaleFall = fdtest.load("Shared.Rules.BaleFall")


def _engineDamage(fallDistance, jumpBoost=0):
    """引擎拿交回去的距离算的伤害（Strata 知识库读的 Player::causeFallDamageToActor，倍率 1.0）。"""
    return int(math.ceil(fallDistance - 3 - jumpBoost))


def _land(entityId, fallDistance, blockName):
    Registry.clearAll()
    Registry.registerHandler("OnBeforeFallOnBlockServerEvent", match=BaleFall.BALES)(RopeAndNet.OnFallOnBale)
    args = {"entityId": entityId, "blockX": 0, "blockY": 64, "blockZ": 0, "blockName": blockName, "fallDistance": fallDistance, "cancel": False}
    Registry.dispatch("OnBeforeFallOnBlockServerEvent", args, blockName)
    return args


def testJavasDamageIsOneFifthRoundedUp():
    assert BaleFall.javaDamage(10.0) == 2                    # ceil(7 × 0.2) = ceil(1.4)
    assert BaleFall.javaDamage(8.0) == 1                     # ceil(5 × 0.2F)：float 里正好 1
    assert BaleFall.javaDamage(23.0) == 4 and BaleFall.javaDamage(23.5) == 5
    assert BaleFall.javaDamage(3.5) == 1 and BaleFall.javaDamage(3.0) == 0 and BaleFall.javaDamage(1.0) == 0
    assert BaleFall.javaDamage(10.0, 2) == 1                 # 跳跃提升 II：ceil(5 × 0.2)
    assert BaleFall.jumpBoostOf([{"effectName": "speed", "amplifier": 3}, {"effectName": "jump_boost", "amplifier": 1}]) == 2
    assert BaleFall.jumpBoostOf(None) == 0 and BaleFall.jumpBoostOf([]) == 0


def testTheEngineGetsADistanceThatComesOutAsJavasDamage():
    for tenths in range(0, 400):
        distance = tenths / 10.0
        for jump in (0, 1, 2):
            handed = BaleFall.cushioned(distance, jump)
            assert isinstance(handed, float), "官方文档：回传的一定要是浮点"
            assert max(0, _engineDamage(handed, jump)) == max(0, BaleFall.javaDamage(distance, jump)), (distance, jump, handed)
    assert BaleFall.cushioned(2.5) == 2.5, "摔得不够伤人的原样给"


def testBothBalesCushionAndOtherBlocksAreLeftAlone():
    world.entities.clear()
    world.addPlayer("p1")
    for bale in BaleFall.BALES:
        args = _land("p1", 10.0, bale)
        assert args["cancel"] is False and _engineDamage(args["fallDistance"]) == 2, (bale, args)
    assert _land("p1", 10.0, "minecraft:stone")["fallDistance"] == 10.0
    world.entities["p1"]["effects"].append(("jump_boost", 30, 1))
    assert _engineDamage(_land("p1", 10.0, "arris:straw_bale")["fallDistance"], 2) == 1


def testTheBalesSendTheFallEvent():
    for bale in BaleFall.BALES:
        path = os.path.join(fdtest.BP, "netease_blocks", bale.replace("arris:", "arris_") + ".json")
        with io.open(path, encoding="utf-8") as handle:
            block = json.load(handle)["minecraft:block"]
        assert block["description"]["identifier"] == bale
        assert block["components"].get("netease:on_before_fall_on") == {"send_python_event": True}, bale


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
