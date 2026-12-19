# -*- coding: utf-8 -*-
# runner: both
"""村民、猪灵、蜜蜂认农夫乐事的东西的游戏内自检（Server/Debug/McdkMobFoodTest）离线跑一遍：不是测补组件本身（那在 test_animal_food.py），
是保证自检怎么生成、怎么找、什么时候换职业和读，判定和返回的字段对得上文件头写的。

假引擎照 3.10 实机的读数（2026-12-10 实机量的）：
- /summon minecraft:villager_v2 … 返回 False（带不带出生事件都一样）；
- /summon minecraft:villager x y z 0 0 minecraft:entity_spawned <名字> 一两秒后是 minecraft:villager_v2、名字还在、职业随机（这里给渔夫）。
  id 变不变没量过：这里换一个新 id（自检得按类型 + 名字重新找）；
- TriggerCustomEvent(…, minecraft:become_farmer / become_librarian / schedule_work_farmer) 返回 True；shareables 里本包的东西
  在最后一次这样的事件之后才补上：触发当场读还只有原版的，2 秒后读有了（这里取 PATCHED = 2 秒）；
- 猪灵、蜜蜂生出来就带着本包的东西（2026-12-10 实机两次读都有）。
AddTimer 照假时钟排，advance(秒) 按到点的先后跑。
"""
from __future__ import print_function

import json
import sys
import types

import fdtest
import farmengine

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, PLAYER = farmengine.install(LEVEL)
VILLAGER, VILLAGER_V2 = "minecraft:villager", "minecraft:villager_v2"
SUMMONABLE = (VILLAGER, "minecraft:piglin", "minecraft:bee")
PATCHED = 2.0
STICK = {"newItemName": "minecraft:stick", "newAuxValue": 0, "count": 5}
FD_SHARE = {"farmer": ["arris:cabbage", "arris:cabbage_seeds", "arris:rice", "arris:onion", "arris:tomato", "arris:tomato_seeds"],
            "librarian": ["arris:cabbage", "arris:rice", "arris:onion", "arris:tomato"],
            "fisherman": ["arris:cabbage", "arris:cabbage_seeds", "arris:rice"]}
VANILLA_SHARE = {"farmer": ["wheat_seeds", "bread"], "librarian": ["bread"], "fisherman": ["wheat_seeds", "bread"]}
PROFESSIONS = {"minecraft:become_farmer": "farmer", "minecraft:become_librarian": "librarian"}
_listeners = {}


class _World(object):
    def __init__(self, convert=1.5):
        self.now, self.order, self.convert = 0.0, 0, convert
        self.timers = []            # (到点的时刻, 序号, 函数, 参数)
        self.actors = {}            # 实体 id → {"identifier", "name", "pos", "baby", "profession", "changed"}
        self.commands = []          # (命令, 返回)
        self.triggered = []         # (时刻, 实体的名字, 事件名)
        self.reads = []             # (时刻, 实体的名字)：GetComponents
        self.destroyed = []
        self.items = set()

    def later(self, seconds, func, *params):
        self.order += 1
        self.timers.append((self.now + seconds, self.order, func, params))

    def advance(self, seconds):
        end = self.now + seconds
        while [timer for timer in self.timers if timer[0] <= end]:
            timer = min(timer for timer in self.timers if timer[0] <= end)
            self.timers.remove(timer)
            self.now = timer[0]
            timer[2](*timer[3])
        self.now = end

    def spawn(self, identifier, name, pos, baby=False, profession=None):
        self.order += 1
        entityId = "-%d" % self.order
        self.actors[entityId] = {"identifier": identifier, "name": name, "pos": pos, "baby": baby, "profession": profession,
                                 "changed": self.now}
        return entityId

    def summon(self, text, playerId):
        parts = text.split()
        done = len(parts) == 9 and parts[0] == "/summon" and parts[1] in SUMMONABLE
        if done:
            pos = tuple(float(value) for value in parts[2:5])
            entityId = self.spawn(parts[1], parts[8], pos, baby=parts[7] == "minecraft:entity_born")
            if parts[1] == VILLAGER:
                self.later(self.convert, self.transform, entityId)
        self.commands.append((text, done))
        return done

    def transform(self, entityId):
        old = self.actors.pop(entityId, None)
        if old:
            self.spawn(VILLAGER_V2, old["name"], old["pos"], profession="fisherman")

    def trigger(self, entityId, event):
        actor = self.actors.get(entityId)
        if not actor or actor["identifier"] != VILLAGER_V2:
            return False
        self.triggered.append((self.now, actor["name"], event))
        actor["profession"] = PROFESSIONS.get(event, actor["profession"])
        actor["changed"] = self.now
        return True

    def components(self, entityId):
        actor = self.actors.get(entityId)
        if not actor:
            return None
        self.reads.append((self.now, actor["name"]))
        if actor["identifier"] == VILLAGER_V2:
            items = VANILLA_SHARE[actor["profession"]]
            if self.now >= actor["changed"] + PATCHED:
                items = items + FD_SHARE[actor["profession"]]
            return {"minecraft:shareables": {"items": [{"item": item} for item in items]}}
        if actor["identifier"] == "minecraft:piglin":
            return {"minecraft:shareables": {"items": [{"item": "golden_sword"}, {"item": "arris:golden_knife"}]}}
        if actor["identifier"] == "minecraft:bee" and actor["baby"]:
            return {"minecraft:behavior.tempt": {"items": ["arris:wild_onions"]}, "minecraft:ageable": {"feed_items": ["arris:wild_carrots"]}}
        if actor["identifier"] == "minecraft:bee":
            return {"minecraft:behavior.tempt": {"items": ["arris:wild_carrots"]}, "minecraft:breedable": {"breed_items": ["arris:wild_rice"]}}
        return {}


WORLD = _World()


def _object(**methods):
    return type("Comp", (object,), dict((name, staticmethod(func)) for name, func in methods.items()))()


class _Factory(object):
    @staticmethod
    def CreatePos(target):
        return _object(GetFootPos=lambda: (12.5, 70.0, -3.5) if target == "p1" else (WORLD.actors.get(target) or {}).get("pos"))

    @staticmethod
    def CreateDimension(target):
        return _object(GetEntityDimensionId=lambda: 0)

    @staticmethod
    def CreateName(target):
        return _object(GetName=lambda: (WORLD.actors.get(target) or {}).get("name"))

    @staticmethod
    def CreateEngineType(target):
        return _object(GetEngineTypeStr=lambda: (WORLD.actors.get(target) or {}).get("identifier"))

    @staticmethod
    def CreateEntityEvent(target):
        return _object(GetComponents=lambda: WORLD.components(target), TriggerCustomEvent=WORLD.trigger)

    @staticmethod
    def CreateEntityDefinitions(target):
        actor = WORLD.actors.get(target) or {}
        return _object(GetEntityDefinitions=lambda: ["+" + actor.get("identifier", "")] + (
            ["+" + actor["profession"]] if actor.get("profession") else []))

    @staticmethod
    def CreateCommand(levelId):
        return _object(SetCommand=WORLD.summon)

    @staticmethod
    def CreateGame(levelId):
        return _object(AddTimer=WORLD.later)

    @staticmethod
    def CreateBlockInfo(playerId):
        def feed(entityId):
            if entityId not in WORLD.actors:
                return False
            _listeners["PlayerFeedEntityServerEvent"]({"entityId": entityId, "itemDict": LEVEL.readItem(LEVEL.hands["p1"], True)})
            return True
        return _object(PlayerUseItemToEntity=feed)


class _ServerApi(object):
    @staticmethod
    def GetPlayerList():
        return ["p1"]

    @staticmethod
    def GetEngineActor():
        return dict((entityId, {"identifier": actor["identifier"], "dimensionId": 0}) for entityId, actor in WORLD.actors.items())


class _System(object):
    @staticmethod
    def CreateEngineItemEntity(itemDict, dimensionId, pos):
        WORLD.order += 1
        WORLD.items.add("item%d" % WORLD.order)
        return "item%d" % WORLD.order


def _destroy(entityId):
    WORLD.destroyed.append(entityId)
    WORLD.actors.pop(entityId, None)
    WORLD.items.discard(entityId)
    return True


ENGINE.compFactory = _Factory()
ENGINE.serverApi = _ServerApi()
ENGINE.System = _System
ENGINE.DestroyEntity = _destroy
_qu = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Server")
_qu.ListenForEvent = lambda event, system, func: _listeners.__setitem__(event, func)
fdtest.load("QuModLibs")
sys.modules[_qu.__name__] = _qu
SelfTest = fdtest.load("Server.Debug.McdkMobFoodTest")
NAMES = ("farmer", "librarian", "piglin", "bee_adult", "bee_baby")


def _fresh(convert=1.5):
    WORLD.__init__(convert)
    LEVEL.hands["p1"] = dict(STICK)


def _run():
    started = SelfTest.mcdk_test_mob_food_start()
    WORLD.advance(started.get("collect_after_seconds", 7))       # 改之前没给这一项，文件头写的是"约 6 秒后"
    return started, SelfTest.mcdk_test_mob_food_collect()


def _leftovers():
    return sorted(actor["name"] for actor in WORLD.actors.values() if actor["name"].startswith("fdtest_mob_")) + sorted(WORLD.items)


def testVillagersAreSummonedAsOldVillagersTurnedIntoFarmerAndLibrarianAndPass():
    # 改之前：/summon minecraft:villager_v2 返回 False，农民、图书管理员两次都读不到
    _fresh()
    started, collected = _run()
    assert started["summoned"] == dict((name, True) for name in NAMES), started
    assert [text.split()[1] for text, _done in WORLD.commands] == [VILLAGER, VILLAGER, "minecraft:piglin", "minecraft:bee", "minecraft:bee"]
    assert collected["ok"] is True and collected["problems"] == [], collected
    results = collected["results"]
    assert results["farmer"]["become"] is True and results["librarian"]["become"] is True and results["farmer"]["work"] is True, results
    assert [event for _at, name, event in WORLD.triggered if name == "fdtest_mob_farmer"] == [
        "minecraft:become_farmer", "minecraft:schedule_work_farmer"], WORLD.triggered
    assert results["librarian"]["after"]["stack"][-1] == "+librarian", results["librarian"]
    assert collected["feeds"] == {"bee_adult": ["arris:wild_carrots"], "bee_baby": ["arris:wild_carrots"]}, collected["feeds"]
    assert _leftovers() == [] and LEVEL.hands["p1"] == STICK, (_leftovers(), LEVEL.hands)


def testVillagersAreOnlyReadOnceTheirNewShareablesCanBeThere():
    # 换职业 / 上班以后当场读不到本包的东西：村民的两次读都在最后一次触发的 PATCHED 秒之后，猪灵、蜜蜂在 15 秒内收完
    _fresh()
    started, collected = _run()
    for name in ("fdtest_mob_farmer", "fdtest_mob_librarian"):
        last = max(at for at, who, _event in WORLD.triggered if who == name)
        assert min(at for at, who in WORLD.reads if who == name) >= last + PATCHED, (name, WORLD.reads, WORLD.triggered)
    assert started["collect_after_seconds"] < 15, "猪灵在主世界 15 秒后变成僵尸猪灵（原版 piglin.json 的计时器）"
    assert collected["ok"] is True, collected


def testAVillagerThatTurnsLateIsFoundOnTheSecondTry():
    _fresh(convert=3.0)
    _started, collected = _run()
    assert collected["ok"] is True and collected["results"]["farmer"]["become"] is True, collected


def testVillagersThatNeverTurnAreReportedAndStillCleanedUp():
    _fresh(convert=30.0)
    _started, collected = _run()
    assert collected["ok"] is False, collected
    assert [problem for problem in collected["problems"] if problem.startswith(("farmer", "librarian"))] == collected["problems"], collected
    assert _leftovers() == [], _leftovers()


def testTheCheckCatchesSeedsInTheLibrariansShareables():
    _fresh()
    FD_SHARE["librarian"].append("arris:cabbage_seeds")
    try:
        _started, collected = _run()
    finally:
        FD_SHARE["librarian"].remove("arris:cabbage_seeds")
    assert collected["ok"] is False and [problem for problem in collected["problems"] if "librarian" in problem
                                          and "arris:cabbage_seeds" in problem], collected["problems"]
    assert json.dumps(collected["results"])        # 结果能原样交回 execute_code


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
