# -*- coding: utf-8 -*-
# runner: both
"""喂狗粮 / 马饲料的游戏内自检（Server/Debug/McdkFeedTest：start 摆一只成年的、驯服、切生存、换上饲料、背对着；aim 转过去对准；
mark("hover") / mark("click") / mark("vanilla") 记读数；collect 交回、换回来）离线整条跑一遍：不是测喂食本身（tests/test_livestock.py）、
也不是测并交互（tests/test_feed_interact.py），是保证自检代码没有拼写错误、判据认得出"对准不喂、点一下喂一次、没驯服的不喂也不吃"，
collect 把游戏模式、饥饿值、手里的东西、广播都换回去。
假引擎：生成实体时照引擎发 AddEntityServerEvent（Server/AnimalFood 晚两拍把那一条交互并进去）；触发 on_tame 往定义栈上压驯服那一组；
"对准"是调一下自检经 ListenForEvent 挂的 PlayerInteractServerEvent 监听，"点一下"是照引擎发一次 PlayerDoInteractServerEvent。
"""
from __future__ import print_function

import json
import sys
import types

import fakeengine
import fdtest

world = fakeengine.install()
engine = sys.modules[fakeengine.ENGINE_MODULE]
LISTENERS = {}
_server = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Server")
_server.ListenForEvent = lambda event, parent, func: LISTENERS.__setitem__(event, func)
sys.modules[_server.__name__] = _server

SADDLE = {"on_interact": {"filters": {"test": "has_equipment", "subject": "other", "domain": "hand", "value": "saddle"}},
          "interact_text": "action.interact.saddle"}
DEFINITIONS = {
    "entities/horse.json": {"minecraft:entity": {"description": {"identifier": "minecraft:horse"}, "components": {}, "component_groups": {
        "minecraft:horse_tamed": {"minecraft:interact": {"interactions": [SADDLE]}}},
        "events": {"minecraft:on_tame": {"add": {"component_groups": ["minecraft:horse_tamed"]}}}}},
    "entities/wolf.json": {"minecraft:entity": {"description": {"identifier": "minecraft:wolf"}, "components": {}, "component_groups": {},
                                                "events": {}}},
}
STATE = {"babies": 0, "spawned": 0}


class _Resource(object):
    @staticmethod
    def load_server_file(path):
        return json.dumps(DEFINITIONS[path]).encode("utf-8") if path in DEFINITIONS else b""

    @staticmethod
    def list_server_directory(path):
        return []


_resource = types.ModuleType("server_resource")
_resource.load_server_file, _resource.list_server_directory = _Resource.load_server_file, _Resource.list_server_directory
sys.modules["server_resource"] = _resource
Registry = fdtest.load("Server.EventRegistry")
Mobs = fdtest.load("Shared.Data.Mobs")
T = fdtest.load("Server.Debug.McdkFeedTest")
Livestock = fdtest.load("Server.Livestock")
AnimalFood = fdtest.load("Server.AnimalFood")


def _install():
    world.stacks, world.netease, world.rots = {}, {}, {}

    def _EntityEvent(target):
        def trigger(entityId, name):
            if name == "minecraft:on_tame":
                world.entities[entityId]["tamed"] = True
                world.stacks[entityId] += ["-%s_wild" % world.entities[entityId]["type"], "+%s_tamed" % world.entities[entityId]["type"]]
                Registry.dispatch("EntityDefinitionsEventServerEvent", {"entityId": entityId, "eventName": name}, name)
            return True

        def add(name, value):
            world.netease.setdefault(target, {})[name] = json.loads(value)
            world.stacks[target] = [entry for entry in world.stacks[target] if entry != "+##netease::" + name] + ["+##netease::" + name]
            return True

        def remove(name):
            world.netease.get(target, {}).pop(name, None)
            world.stacks[target].append("-##netease::" + name)
            return True
        return {"TriggerCustomEvent": trigger, "AddActorComponent": add, "RemoveActorComponent": remove,
                "GetComponents": lambda: dict(world.netease.get(target, {}))}

    def _EntityDefinitions(target):
        return {"IsTamed": lambda: world.entities[target]["tamed"], "GetEntityDefinitions": lambda: list(world.stacks.get(target, ()))}

    def _Player(target):
        def setMode(mode):
            world.players[target]["creative"] = mode == 1
            return True

        def setHunger(value):
            world.players[target]["hunger"] = value
            return True
        return {"SetPlayerGameType": setMode, "GetPlayerHunger": lambda: world.players[target]["hunger"], "SetPlayerHunger": setHunger}

    def spawnEntity(typeStr, pos, rot, dim=0, isNpc=False):
        STATE["spawned"] += 1
        entityId = "mob%d" % STATE["spawned"]
        world.addEntity(entityId, typeStr, pos=tuple(pos))
        grown = STATE["spawned"] > STATE["babies"]
        world.stacks[entityId] = ["+" + typeStr, "+%s_%s" % (typeStr, "adult" if grown else "baby"), "+%s_wild" % typeStr]
        Registry.dispatch("AddEntityServerEvent", {"id": entityId, "engineTypeStr": typeStr}, typeStr)
        return entityId

    world._EntityEvent, world._EntityDefinitions, world._Player = _EntityEvent, _EntityDefinitions, _Player
    world._ControlAi = lambda target: {"SetBlockControlAi": lambda isBlock, freezeAnim=False: True}
    world._Tame = lambda target: {"SetEntityTamed": lambda playerId, entityId: False}
    world._Rot = lambda target: {"SetRot": lambda rot: world.rots.__setitem__(target, tuple(rot)) or True}
    world._CollisionBox = lambda target: {"GetSize": lambda: (1.4, 1.6)}
    engine.System.CreateEngineEntityByTypeStr = spawnEntity


_install()
APPLE = {"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 2}


def _fresh(babies=0):
    for table in (AnimalFood._plans, AnimalFood._feeds, AnimalFood._events, AnimalFood._unread):
        table.clear()
    world.entities.clear()
    world.players.clear()
    world.timers, world.destroyed, world.calls = [], [], []
    world.modAttr.clear()
    STATE.update(babies=babies, spawned=0)
    world.addPlayer("p1", hand=dict(APPLE), creative=True, pos=(4.5, 64.0, 7.5))
    world.players["p1"]["hunger"] = 20.0


def _settle():
    for _round in range(3):              # 并交互（晚两拍）、交互冷却到点
        world.runTimers()


def _click(mob, item):
    Registry.dispatch("PlayerDoInteractServerEvent", {"playerId": "p1", "interactEntityId": mob, "itemDict": {"newItemName": item, "count": 1}})


def testATamedHorseIsNotFedByAimingButByOneClickAndEverythingIsPutBack():
    _fresh(babies=2)                                                     # 头两只是幼年的：删了重来
    start = T.mcdk_test_feed_start("horse")
    assert start["ok"] is True and start["tries"] == 3 and world.destroyed == ["mob1", "mob2"], start
    mob = start["mob"]
    assert world.players["p1"]["creative"] is False and world.players["p1"]["hunger"] == T.HUNGRY and world.rots["p1"] == (-60.0, 180.0)
    assert world.players["p1"]["hand"] == {"newItemName": "arris:horse_feed", "newAuxValue": 0, "count": 16}
    _settle()
    aim = T.mcdk_test_feed_aim()
    assert world.rots["p1"] == (12.0, 0.0) and aim["interact"] == {"count": 2, "ours": True, "expected": 2}, aim
    LISTENERS["PlayerInteractServerEvent"]({"victimId": mob, "playerId": "p1", "itemDict": {"newItemName": "arris:horse_feed"}})
    Registry.dispatch("PlayerInteractServerEvent", {"victimId": mob, "playerId": "p1", "cancel": False, "itemDict": {"newItemName": "arris:horse_feed"}},
                      "arris:horse_feed")
    hover = T.mcdk_test_feed_mark("hover")
    assert hover["ok"] is True and hover["aim_events"] == 1 and hover["fed"] == 0, hover
    _click(mob, "arris:horse_feed")
    click = T.mcdk_test_feed_mark("click")
    assert click["ok"] is True and click["hand"] == ["arris:horse_feed", 15] and click["bursts"] == [("arris:star", 5)], click
    assert world.players["p1"]["creative"] is True and world.players["p1"]["hunger"] == 20.0, "读完当场切回"
    assert world.players["p1"]["hand"]["newItemName"] == "minecraft:iron_horse_armor"
    _settle()
    _click(mob, "minecraft:iron_horse_armor")
    assert T.mcdk_test_feed_mark("vanilla")["ok"] is True
    result = T.mcdk_test_feed_collect()
    assert result["ok"] is True and result["final"]["bribeable"] is False, result
    assert Livestock.ToAllPlayerBurst is T.ToAllPlayerBurst and Livestock.ToAllPlayerPlaySound is T.ToAllPlayerPlaySound
    assert world.destroyed[-1] == mob and world.players["p1"]["hand"] == APPLE


def testFeedingOnAimWouldFailTheHoverStep():
    _fresh()
    mob = T.mcdk_test_feed_start("wolf")["mob"]
    _settle()
    T.mcdk_test_feed_aim()
    _click(mob, "arris:dog_food")                                         # 当成"对准就喂了"
    assert T.mcdk_test_feed_mark("hover")["ok"] is False
    result = T.mcdk_test_feed_collect()
    assert result["ok"] is False and world.players["p1"]["creative"] is True


def testAWildWolfIsNotFedAndThePlayerDoesNotStartEating():
    _fresh()
    start = T.mcdk_test_feed_start("wild_wolf")
    mob = start["mob"]
    assert start["tame_event"] is None and world.entities[mob]["tamed"] is False
    _settle()
    T.mcdk_test_feed_aim()
    assert T.mcdk_test_feed_mark("hover")["ok"] is True
    _click(mob, "arris:dog_food")
    click = T.mcdk_test_feed_mark("click")
    assert click["ok"] is True and click["hand"] == ["arris:dog_food", 16] and click["fed"] == 0 and "next" in click, click
    assert T.mcdk_test_feed_collect()["ok"] is True
    # 点歪了、玩家开始吃：判据认得出
    _fresh()
    mob = T.mcdk_test_feed_start("wild_wolf")["mob"]
    _settle()
    T.mcdk_test_feed_aim()
    LISTENERS["ServerItemTryUseEvent"]({"playerId": "p1", "itemDict": {"newItemName": "arris:dog_food"}})
    assert T.mcdk_test_feed_mark("click")["ok"] is False
    T.mcdk_test_feed_collect()


def testNothingIsLeftHalfDoneWhenTheSceneCannotBeBuilt():
    _fresh(babies=99)
    start = T.mcdk_test_feed_start("horse")
    assert start["ok"] is False and start["tries"] == T.TRIES and len(world.destroyed) == T.TRIES
    assert world.players["p1"]["creative"] is True and world.players["p1"]["hand"] == APPLE
    assert T.mcdk_test_feed_aim()["ok"] is False and T.mcdk_test_feed_start("cow")["ok"] is False


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
