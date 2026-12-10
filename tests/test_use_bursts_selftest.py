# -*- coding: utf-8 -*-
# runner: both
"""喂食星星的游戏内演示（Server/Debug/McdkUseBurstsTest：start 摆一只、驯服、换上饲料；人投递右键；collect 交回记下的东西）离线整条跑一遍：
不是测喂食本身（那在 test_livestock.py），是保证自检代码没有拼写错误、驯服走了原版的 minecraft:on_tame 事件（2026-12-10 实机：
脚本 SetEntityTamed 的狼 IsTamed() 还是 False）、Livestock 广播的星星和右键事件都记下了、collect 把记账换回去。
假引擎：触发 on_tame 就算驯服了；"投递的右键"就是照引擎的样子发一次 PlayerInteractServerEvent。
"""
from __future__ import print_function

import sys

import fakeengine
import fdtest

world = fakeengine.install()
engine = sys.modules[fakeengine.ENGINE_MODULE]
world.sizes, world.events, world.rots = {}, [], {}


def _install():
    baseEntityEvent, baseEffect, baseEntityDefinitions = world._EntityEvent, world._Effect, world._EntityDefinitions

    def _EntityEvent(target):
        methods = dict(baseEntityEvent(target))

        def trigger(entityId, name):
            world.events.append((entityId, name))
            world.entities[entityId]["tamed"] = name == "minecraft:on_tame" or world.entities[entityId]["tamed"]
            return True
        methods["TriggerCustomEvent"] = trigger
        return methods

    def _Effect(target):
        methods = dict(baseEffect(target))
        methods["GetAllEffects"] = lambda: [{"effectName": name, "duration": seconds, "amplifier": level}
                                            for name, seconds, level in world.entities[target]["effects"]]
        return methods

    def _EntityDefinitions(target):
        methods = dict(baseEntityDefinitions(target))
        methods["GetEntityDefinitions"] = lambda: ["+minecraft:horse", "+minecraft:horse_tamed"] if world.entities[target]["tamed"] else []
        return methods

    def spawnEntity(typeStr, pos, rot, dim=0, isNpc=False):
        world.addEntity("mob1", typeStr, pos=tuple(pos))
        return "mob1"

    world._EntityEvent, world._Effect, world._EntityDefinitions = _EntityEvent, _Effect, _EntityDefinitions
    world._ControlAi = lambda target: {"SetBlockControlAi": lambda isBlock, freezeAnim=False: True}
    world._Tame = lambda target: {"SetEntityTamed": lambda playerId, entityId: False}
    world._Rot = lambda target: {"SetRot": lambda rot: world.rots.__setitem__(target, tuple(rot)) or True, "GetRot": lambda: (0.0, 0.0)}
    world._CollisionBox = lambda target: {"GetSize": lambda: (1.4, 1.6)}
    engine.System.CreateEngineEntityByTypeStr = spawnEntity


_install()
Registry = fdtest.load("Server.EventRegistry")
Livestock = fdtest.load("Server.Livestock")
Mobs = fdtest.load("Shared.Data.Mobs")
T = fdtest.load("Server.Debug.McdkUseBurstsTest")


def testTheFeedStarsDemoTamesByTheVanillaEventAndRecordsTheClickAndTheStars():
    Registry.clearAll()
    Registry.registerHandler("PlayerInteractServerEvent", match=Mobs.FEED_USERS)(Livestock.OnFeedTamedAnimal)
    Registry.registerHandler("PlayerInteractServerEvent", priority=-100)(T._noteInteract)
    world.addPlayer("p1", hand={"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 2}, creative=True, pos=(4.5, 64.0, 7.5))
    start = T.mcdk_test_feed_stars_start("horse")
    assert start["ok"] is True and world.events == [("mob1", "minecraft:on_tame")], start
    assert world.entities["mob1"]["pos"] == (4.5, 64.0, 7.5 + T.GAP) and world.rots["p1"] == (12.0, 0.0)
    assert world.players["p1"]["hand"]["newItemName"] == "arris:horse_feed"
    world.runTimers()                                                       # 0.5 秒：读 IsTamed()
    hand = world.players["p1"]["hand"]
    Registry.dispatch("PlayerInteractServerEvent", {"playerId": "p1", "victimId": "mob1", "cancel": False, "itemDict": dict(hand)},
                      hand["newItemName"])
    result = T.mcdk_test_feed_stars_collect()
    assert result["ok"] is True, result
    assert [burst[1:] for burst in result["bursts"]] == [("arris:star", 5)] and [note[1:] for note in result["interacts"]] == [("arris:horse_feed", True)]
    assert Livestock.ToAllPlayerBurst is T.ToAllPlayerBurst, "collect 把记账换回原来的广播"
    assert world.destroyed == ["mob1"] and world.players["p1"]["hand"]["newItemName"] == "minecraft:apple"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
