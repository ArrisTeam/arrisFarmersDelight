# -*- coding: utf-8 -*-
# runner: both
"""喂狗粮 / 马饲料的游戏内自检（Server/Debug/McdkFeedTest：start 摆一只成年的、驯服、切生存、换上饲料、背对着；aim 转过去对准；
mark("hover") / mark("click") / mark("vanilla") 记读数；collect 交回、换回来）离线整条跑一遍：不是测喂食本身（tests/test_livestock.py）、
也不是测并交互（tests/test_feed_interact.py），是保证自检代码没有拼写错误、判据认得出"对准不喂、点一下喂一次、没驯服的不喂也不吃"，
collect 把游戏模式、饥饿值、手里的东西、广播都换回去。
假引擎：生成实体时照引擎发 AddEntityServerEvent（Server/AnimalFood 晚两拍把那一条交互并进去）；触发 on_tame 往定义栈上压驯服的组；
"对准"是调一下自检经 ListenForEvent 挂的 PlayerInteractServerEvent 监听，"点一下"是照引擎发一次 PlayerDoInteractServerEvent（手里的东西是玩家手里现在的）。
照 2026-12-10 主会话实机量到的引擎做了三处：
- SetEntityItem(CARRIED) 换不上马铠 / 狼铠（返回 False、手里不变），SpawnItemToPlayerCarried 换得上；
- 加一个带 minecraft:interact 的组件组，栈上的 +##netease::minecraft:interact 当场没了、读回的就是那一组的；
- 我们 AddActorComponent 打上去以后，只带这一个组件的组（狼的 minecraft:wolf_armorable）不在定义栈的列表里了（马的 horse_tamed 带着很多组件，照旧列着）。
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
ARMOR = [{"on_interact": {"filters": {"test": "has_equipment", "subject": "other", "domain": "hand", "value": what}}, "interact_text": text}
         for what, text in (("wolf_armor", "action.interact.equipwolfarmor"), ("shears", "action.interact.removewolfarmor"),
                            ("armadillo_scute", "action.interact.repairwolfarmor"))]
DEFINITIONS = {
    "entities/horse.json": {"minecraft:entity": {"description": {"identifier": "minecraft:horse"}, "components": {}, "component_groups": {
        "minecraft:horse_wild": {"minecraft:rideable": {}},
        "minecraft:horse_tamed": {"minecraft:interact": {"interactions": [SADDLE]}, "minecraft:rideable": {}}},
        "events": {"minecraft:on_tame": {"remove": {"component_groups": ["minecraft:horse_wild"]},
                                         "add": {"component_groups": ["minecraft:horse_tamed"]}}}}},
    "entities/wolf.json": {"minecraft:entity": {"description": {"identifier": "minecraft:wolf"}, "components": {}, "component_groups": {
        "minecraft:wolf_wild": {"minecraft:rideable": {}}, "minecraft:wolf_tame": {"minecraft:sittable": {}},
        "minecraft:wolf_armorable": {"minecraft:interact": {"interactions": ARMOR}}},
        "events": {"minecraft:on_tame": {"remove": {"component_groups": ["minecraft:wolf_wild"]},
                                         "add": {"component_groups": ["minecraft:wolf_tame", "minecraft:wolf_armorable"]}}}}},
}
GROUPS = dict((name, body) for path, definition in DEFINITIONS.items() for name, body in definition["minecraft:entity"]["component_groups"].items())
TAMES = {"minecraft:horse": ["-minecraft:horse_wild", "+minecraft:horse_tamed"],
         "minecraft:wolf": ["-minecraft:wolf_wild", "+minecraft:wolf_tame", "+minecraft:wolf_armorable"]}
REFUSED = ("minecraft:iron_horse_armor", "minecraft:wolf_armor")      # SetEntityItem(CARRIED) 换不上的（2026-12-10 实机）
NETEASE = "+##netease::"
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


def _components(target):
    """读回的组件：栈上最后一个带它的那一项说了算（组件组的写定义里的值，打过的写打下去的）；只管 minecraft:interact。"""
    found = {}
    for entry in world.stacks.get(target, ()):
        name = entry[1:]
        if entry.startswith(NETEASE):
            found[name[len("##netease::"):]] = world.netease[target][name[len("##netease::"):]]
        elif "minecraft:interact" in GROUPS.get(name, {}):
            if entry[0] == "+":
                found["minecraft:interact"] = GROUPS[name]["minecraft:interact"]
            else:
                found.pop("minecraft:interact", None)
    return found


def _install():
    world.stacks, world.netease, world.rots = {}, {}, {}

    def _EntityEvent(target):
        def trigger(entityId, name):
            if name == "minecraft:on_tame":
                world.entities[entityId]["tamed"] = True
                pushed = TAMES[world.entities[entityId]["type"]]
                if any("minecraft:interact" in GROUPS.get(entry[1:], {}) for entry in pushed):     # 带它的组加上来：打过的那一项当场没了
                    world.stacks[entityId] = [entry for entry in world.stacks[entityId] if entry != NETEASE + "minecraft:interact"]
                world.stacks[entityId] += pushed
                Registry.dispatch("EntityDefinitionsEventServerEvent", {"entityId": entityId, "eventName": name}, name)
            return True

        def add(name, value):
            world.netease.setdefault(target, {})[name] = json.loads(value)
            stack = [entry for entry in world.stacks[target] if entry != NETEASE + name]
            # 只带这一个组件的组被盖住以后不在列表里了（狼的 wolf_armorable；马的 horse_tamed 带别的组件，照旧在）
            world.stacks[target] = [entry for entry in stack if set(GROUPS.get(entry[1:], {"x": 1})) != {name}] + [NETEASE + name]
            return True

        def remove(name):
            world.netease.get(target, {}).pop(name, None)
            world.stacks[target].append("-##netease::" + name)
            return True
        return {"TriggerCustomEvent": trigger, "AddActorComponent": add, "RemoveActorComponent": remove,
                "GetComponents": lambda: _components(target)}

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

    baseItem = world._Item

    def _Item(target):
        methods = dict(baseItem(target))
        setEntityItem = methods["SetEntityItem"]

        def refusing(posType, itemDict, slot):
            if itemDict and itemDict.get("newItemName") in REFUSED:
                return False
            return setEntityItem(posType, itemDict, slot)

        def carried(itemDict, playerId):
            world.players[playerId]["hand"] = dict(itemDict)
            return True
        methods["SetEntityItem"], methods["SpawnItemToPlayerCarried"] = refusing, carried
        return methods

    def spawnEntity(typeStr, pos, rot, dim=0, isNpc=False):
        STATE["spawned"] += 1
        entityId = "mob%d" % STATE["spawned"]
        world.addEntity(entityId, typeStr, pos=tuple(pos))
        grown = STATE["spawned"] > STATE["babies"]
        world.stacks[entityId] = ["+" + typeStr, "+%s_%s" % (typeStr, "adult" if grown else "baby"), "+%s_wild" % typeStr]
        Registry.dispatch("AddEntityServerEvent", {"id": entityId, "engineTypeStr": typeStr}, typeStr)
        return entityId

    world._EntityEvent, world._EntityDefinitions, world._Player, world._Item = _EntityEvent, _EntityDefinitions, _Player, _Item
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


def _click(mob):
    """投递的右键：引擎发 PlayerDoInteractServerEvent，itemDict 是点之前手里的东西。"""
    hand = world.players["p1"]["hand"] or {}
    Registry.dispatch("PlayerDoInteractServerEvent", {"playerId": "p1", "interactEntityId": mob, "itemDict": world.readItem("p1", hand, True)})


def _tamedRound(kind, food, armor, count):
    start = T.mcdk_test_feed_start(kind)
    assert start["ok"] is True, start
    mob = start["mob"]
    _settle()
    aim = T.mcdk_test_feed_aim()
    assert aim["interact"] == {"count": count, "ours": True, "first": True, "expected": count}, (kind, aim)
    LISTENERS["PlayerInteractServerEvent"]({"victimId": mob, "playerId": "p1", "itemDict": {"newItemName": food}})
    hover = T.mcdk_test_feed_mark("hover")
    assert hover["ok"] is True and hover["aim_events"] == 1 and hover["fed"] == 0, hover
    _click(mob)
    click = T.mcdk_test_feed_mark("click")
    assert click["ok"] is True and click["hand"] == [food, 15] and click["bursts"] == [("arris:star", 5)], click
    assert click["armor_in_hand"] is True and world.players["p1"]["hand"]["newItemName"] == armor, "换铠甲用的是 SpawnItemToPlayerCarried"
    assert world.players["p1"]["creative"] is True and world.players["p1"]["hunger"] == 20.0, "读完当场切回"
    _settle()
    _click(mob)
    vanilla = T.mcdk_test_feed_mark("vanilla")
    assert vanilla["ok"] is True and vanilla["fed"] == 1 and vanilla["interacts"] == [food, armor], vanilla
    return mob


def testATamedHorseIsNotFedByAimingButByOneClickAndEverythingIsPutBack():
    _fresh(babies=2)                                                     # 头两只是幼年的：删了重来
    start = T.mcdk_test_feed_start("horse")
    assert start["ok"] is True and start["tries"] == 3 and world.destroyed == ["mob1", "mob2"], start
    assert world.players["p1"]["creative"] is False and world.players["p1"]["hunger"] == T.HUNGRY and world.rots["p1"] == (-60.0, 180.0)
    assert world.players["p1"]["hand"] == {"newItemName": "arris:horse_feed", "newAuxValue": 0, "count": 16}
    T.mcdk_test_feed_collect()
    _fresh()
    mob = _tamedRound("horse", "arris:horse_feed", "minecraft:iron_horse_armor", 2)
    result = T.mcdk_test_feed_collect()
    assert result["ok"] is True and result["final"]["bribeable"] is False, result
    assert Livestock.ToAllPlayerBurst is T.ToAllPlayerBurst and Livestock.ToAllPlayerPlaySound is T.ToAllPlayerPlaySound
    assert world.destroyed[-1] == mob and world.players["p1"]["hand"] == APPLE


def testATamedWolfsExpectedCountComesFromItsArmorGroupEvenWhenTheStackNoLongerListsIt():
    # 2026-12-10 实机：驯服的狼并过以后 4 条（本包 1 + 狼铠 3），定义栈里已经没有 +minecraft:wolf_armorable，原来照栈折算出的 expected 是 1
    _fresh()
    mob = _tamedRound("wolf", "arris:dog_food", "minecraft:wolf_armor", 4)
    assert "+minecraft:wolf_armorable" not in world.stacks[mob]
    assert T.mcdk_test_feed_collect()["ok"] is True


def testTheVanillaStepSaysSoWhenTheArmorCouldNotBeHandedOver():
    _fresh()
    mob = T.mcdk_test_feed_start("horse")["mob"]
    _settle()
    T.mcdk_test_feed_aim()
    T.mcdk_test_feed_mark("hover")
    _click(mob)
    original = world._Item
    world._Item = lambda target: dict(original(target), SpawnItemToPlayerCarried=lambda itemDict, playerId: False)
    try:
        click = T.mcdk_test_feed_mark("click")
    finally:
        world._Item = original
    assert click["armor_in_hand"] is False and "没换上" in click["next"], click
    _click(mob)                                                           # 手里还是饲料：又喂了一次
    vanilla = T.mcdk_test_feed_mark("vanilla")
    assert vanilla["ok"] is False and "没换上" in vanilla["why"], vanilla
    T.mcdk_test_feed_collect()


def testFeedingOnAimWouldFailTheHoverStep():
    _fresh()
    mob = T.mcdk_test_feed_start("wolf")["mob"]
    _settle()
    T.mcdk_test_feed_aim()
    _click(mob)                                                           # 当成"对准就喂了"
    assert T.mcdk_test_feed_mark("hover")["ok"] is False
    result = T.mcdk_test_feed_collect()
    assert result["ok"] is False and world.players["p1"]["creative"] is True


def testAWildWolfIsNotFedAndThePlayerDoesNotStartEating():
    _fresh()
    start = T.mcdk_test_feed_start("wild_wolf")
    mob = start["mob"]
    assert start["tame_event"] is None and world.entities[mob]["tamed"] is False
    _settle()
    assert T.mcdk_test_feed_aim()["interact"] == {"count": 1, "ours": True, "first": True, "expected": 1}
    assert T.mcdk_test_feed_mark("hover")["ok"] is True
    _click(mob)
    click = T.mcdk_test_feed_mark("click")
    assert click["ok"] is True and click["hand"] == ["arris:dog_food", 16] and click["fed"] == 0 and "next" in click, click
    assert T.mcdk_test_feed_collect()["ok"] is True
    # 点歪了、玩家开始吃：判据认得出
    _fresh()
    T.mcdk_test_feed_start("wild_wolf")
    _settle()
    T.mcdk_test_feed_aim()
    LISTENERS["ServerItemTryUseEvent"]({"playerId": "p1", "itemDict": {"newItemName": "arris:dog_food"}})
    assert T.mcdk_test_feed_mark("click")["ok"] is False
    T.mcdk_test_feed_collect()


def testAnotherPacksDefinitionWithoutThatPlaceGivesNoExpectedCount():
    _fresh()
    mob = T.mcdk_test_feed_start("horse")["mob"]
    _settle()
    AnimalFood._feeds["minecraft:horse"].places.pop("minecraft:horse_tamed")      # 别的包改了马的定义，没有 horse_tamed 那一组
    assert T.mcdk_test_feed_aim()["interact"]["expected"] is None
    assert T.mcdk_test_feed_mark("hover")["ok"] is True
    _click(mob)
    assert T.mcdk_test_feed_mark("click")["ok"] is True
    result = T.mcdk_test_feed_collect()
    assert result["ok"] is False and result["final"]["interact"]["expected"] is None, "该有几条说不出来就不算过"


def testNothingIsLeftHalfDoneWhenTheSceneCannotBeBuilt():
    _fresh(babies=99)
    start = T.mcdk_test_feed_start("horse")
    assert start["ok"] is False and start["tries"] == T.TRIES and len(world.destroyed) == T.TRIES
    assert world.players["p1"]["creative"] is True and world.players["p1"]["hand"] == APPLE
    assert T.mcdk_test_feed_aim()["ok"] is False and T.mcdk_test_feed_start("cow")["ok"] is False


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
