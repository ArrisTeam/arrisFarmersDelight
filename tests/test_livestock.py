# -*- coding: utf-8 -*-
# runner: both
"""狗粮 / 马饲料的喂食、马驴骡的吸引、狼的讨食（Server/Livestock.py + Shared/Data/Mobs.py），用假引擎驱动。
兔子被卷心菜吸引在 Server/AnimalFood.py（tests/test_animal_food.py）；喂食靠的那一条交互怎么并进生物的 minecraft:interact 在 tests/test_feed_interact.py。
处理函数照模块自己的登记（导入时挂上），不在这里另挂：喂食只接真点了才来的 PlayerDoInteractServerEvent，准星对上就来的 PlayerInteractServerEvent
什么都不做（2026-12-10 实机：拿着马饲料对准驯服的马、不点，原来就喂掉了一份）。

期望值抄自 JE：
- HorseFeedItem：马 / 骷髅马 / 僵尸马 / 驴 / 骡 / 羊驼（horse_feed_users），驯服的才行，回满血 + 速度 II 与跳跃提升 I 各 6000 刻；
- DogFoodItem：驯服的狼（dog_food_users），回满血 + 速度 I、力量 I、抗性 I 各 6000 刻，返还碗，创造模式不耗；
- CommonEvents.onAnimalsJoinWorld：马、驴、骡被马饲料吸引（horse_feed_tempted），兔子被卷心菜和卷心菜叶吸引。
"""
from __future__ import print_function

import json

import fakeengine
import fdtest

world = fakeengine.install()
world.sizes = {}            # 实体 id -> 碰撞箱 (宽, 高)
world._CollisionBox = lambda target: {"GetSize": lambda: world.sizes.get(target, (1.4, 1.6))}
Registry = fdtest.load("Server.EventRegistry")
Livestock = fdtest.load("Server.Livestock")
Mobs = fdtest.load("Shared.Data.Mobs")

HORSE_FEED = {"newItemName": "arris:horse_feed", "newAuxValue": 0, "count": 3}
DOG_FOOD = {"newItemName": "arris:dog_food", "newAuxValue": 0, "count": 3}


def _setUp(hand, creative=False):
    world.entities.clear()
    world.players.clear()
    world.modAttr.clear()
    world.timers = []
    world.sounds[:] = []
    world.components.clear()
    world.addPlayer("p1", hand=dict(hand), creative=creative)


def _interact(victim="v1", itemDict=None):
    """真点了一下（引擎发 PlayerDoInteractServerEvent：playerId、interactEntityId、点之前手里的东西；Server/ModServer 不给匹配键）。"""
    hand = world.players["p1"]["hand"]
    args = {"playerId": "p1", "interactEntityId": victim, "itemDict": world.readItem("p1", itemDict if itemDict is not None else hand, True)}
    Registry.dispatch("PlayerDoInteractServerEvent", args)
    world.runTimers()
    return args


def _aim(victim="v1"):
    """准星对上它、没点（引擎发 PlayerInteractServerEvent；原来 Server/ModServer 拿手里的物品名作匹配键）。"""
    hand = world.players["p1"]["hand"]
    args = {"playerId": "p1", "victimId": victim, "cancel": False, "itemDict": world.readItem("p1", hand, True)}
    Registry.dispatch("PlayerInteractServerEvent", args, hand["newItemName"])
    world.runTimers()
    return args


def _count():
    return world.players["p1"]["hand"]["count"]


# ---- 数据 ----

def testFeedUsersAreTheJeEntityTags():
    assert sorted(Mobs.FEED_USERS["arris:horse_feed"]) == sorted([
        "minecraft:horse", "minecraft:skeleton_horse", "minecraft:zombie_horse", "minecraft:donkey", "minecraft:mule",
        "minecraft:llama"])
    assert Mobs.FEED_USERS["arris:dog_food"] == ("minecraft:wolf",)


def testFeedEffectsAreFiveMinutes():
    # JE 6000 刻 = 300 秒；速度 II 的等级值是 1
    assert Mobs.FEED_EFFECTS["arris:horse_feed"] == (("speed", 300, 1), ("jump_boost", 300, 0))
    assert Mobs.FEED_EFFECTS["arris:dog_food"] == (("speed", 300, 0), ("strength", 300, 0), ("resistance", 300, 0))


def _json(text):
    return json.loads(text)


def testTemptComponentsKeepTheVanillaItemsAndAddOurs():
    vanillaHorse = ["golden_apple", "appleEnchanted", "golden_carrot"]
    for table in (Mobs.horseComponentsDict, Mobs.donkeyComponentsDict, Mobs.muleComponentsDict):
        tempt = _json(table["minecraft:behavior.tempt"])
        assert tempt["priority"] == 5 and tempt["speed_multiplier"] == 1.2
        assert tempt["items"] == ["arris:horse_feed"] + vanillaHorse
    # 兔子被卷心菜吸引改成运行时读定义追加（Server/AnimalFood.py，tests/test_animal_food.py），不再是写死的 JSON
    assert not hasattr(Mobs, "rabbitComponentsDict") and "minecraft:rabbit" not in Mobs.livestockComponents
    assert ("minecraft:behavior.tempt", "items", Mobs.RABBIT_FOOD) in Mobs.ANIMAL_FOOD["minecraft:rabbit"]
    beg = _json(Mobs.wolfComponentsDict["minecraft:behavior.beg"])
    assert beg["items"][0] == "arris:dog_food" and "bone" in beg["items"] and len(beg["items"]) == 23
    # JE 的狼对所有 isMeat 的食物讨食：农夫乐事的十种肉接在原版的后面
    assert beg["items"][-10:] == ["arris:minced_beef", "arris:beef_patty", "arris:chicken_cuts", "arris:cooked_chicken_cuts", "arris:bacon",
                                  "arris:cooked_bacon", "arris:mutton_chops", "arris:cooked_mutton_chops", "arris:ham", "arris:smoked_ham"]


def testLinkageContractTablesStayNonEmptyJsonStrings():
    # linkage 契约：obtain("horseComponentsDict") / ("wolfComponentsDict") 是同一批活字典，值是 JSON 串，下游可以往里加
    for table in (Mobs.horseComponentsDict, Mobs.wolfComponentsDict):
        assert table
        for name, value in table.items():
            assert name.startswith("minecraft:") and isinstance(_json(value), dict)
    assert Mobs.livestockComponents["minecraft:horse"] is Mobs.horseComponentsDict
    assert Mobs.livestockComponents["minecraft:wolf"] is Mobs.wolfComponentsDict


# ---- 喂食 ----

def testTheModuleFeedsOnTheRealInteractionOnly():
    assert ("%s.Server.Livestock" % fdtest.SCRIPTS, "OnFeedTamedAnimal") in Registry.handlerNames("PlayerDoInteractServerEvent")
    assert not any(module.endswith("Livestock") for module, _name in Registry.handlerNames("PlayerInteractServerEvent"))


def testAimingAtATamedAnimalDoesNotFeedIt():
    # 2026-12-10 实机：准星对上驯服的马、没点，PlayerInteractServerEvent 来了一次、饲料 16 -> 15；也不能置 cancel（会把真交互挡掉）
    for hand, entityType in ((HORSE_FEED, "minecraft:horse"), (DOG_FOOD, "minecraft:wolf")):
        _setUp(hand)
        world.calls[:] = []
        world.addEntity("v1", entityType, tamed=True, health=2.0)
        args = _aim()
        assert args["cancel"] is False and _count() == 3, entityType
        assert world.entities["v1"]["health"] == 2.0 and world.entities["v1"]["effects"] == [] and world.sounds == [], entityType
        assert _stars() == [] and world.players["p1"]["given"] == [], entityType


def testWhatIsInTheHandIsReadOnTheServer():
    # 事件里的 itemDict 不算数：手里现在是什么才算
    _setUp({"newItemName": "minecraft:wheat", "newAuxValue": 0, "count": 1})
    world.addEntity("v1", "minecraft:horse", tamed=True, health=1.0)
    _interact(itemDict=HORSE_FEED)
    assert world.entities["v1"]["effects"] == [] and world.players["p1"]["hand"]["count"] == 1
    _setUp(HORSE_FEED)
    world.addEntity("v1", "minecraft:horse", tamed=True, health=1.0)
    _interact(itemDict={})
    assert len(world.entities["v1"]["effects"]) == 2 and _count() == 2
    _setUp(HORSE_FEED)
    world.players["p1"]["hand"] = None                                       # 点完手里空了（比如别的东西先把它用掉了）
    world.addEntity("v1", "minecraft:horse", tamed=True, health=1.0)
    _interact(itemDict=HORSE_FEED)
    assert world.entities["v1"]["effects"] == []


def testTamedHorseIsHealedBuffedAndTheItemEaten():
    _setUp(HORSE_FEED)
    world.addEntity("v1", "minecraft:horse", tamed=True, health=3.0, maxHealth=30.0)
    _interact()
    horse = world.entities["v1"]
    assert horse["health"] == 30.0
    assert horse["effects"] == [("speed", 300, 1), ("jump_boost", 300, 0)]
    assert _count() == 2 and world.players["p1"]["given"] == []
    assert [name for name, pos in world.sounds] == ["mob.horse.eat"]


def _stars():
    return [data for target, endpoint, data in world.calls if endpoint == "PlayUseBurst"]


def testAFedAnimalShowsFiveStarsAroundItLikeJava():
    # C-039 / C-257：JE 喂成功时 5 颗 STAR，在 (getRandomX(1.0), getRandomY() + 0.5, getRandomZ(1.0))，Factory 再往上 0.3；没驯服的不冒
    for hand, entityType, size in ((HORSE_FEED, "minecraft:horse", (1.4, 1.6)), (DOG_FOOD, "minecraft:wolf", (0.6, 0.8))):
        _setUp(hand)
        world.calls[:] = []
        world.addEntity("v1", entityType, tamed=True, health=2.0, pos=(4.5, 64.0, -2.5))
        world.sizes["v1"] = size
        _interact()
        bursts = _stars()
        assert len(bursts) == 1 and bursts[0]["particle"] == "arris:star" and bursts[0]["dimensionId"] == 0, entityType
        width, height = size
        for x, y, z in bursts[0]["positions"]:
            assert 4.5 - width <= x <= 4.5 + width and -2.5 - width <= z <= -2.5 + width, (entityType, x, z)
            assert 64.0 + 0.8 <= y <= 64.0 + height + 0.8, (entityType, y)
        assert len(bursts[0]["positions"]) == 5
    _setUp(DOG_FOOD)
    world.calls[:] = []
    world.addEntity("v1", "minecraft:wolf", tamed=False, health=2.0)
    _interact()
    assert _stars() == [], "没驯服：不冒"


def testEveryJeHorseFeedUserAcceptsTheFeedAndTheTraderLlamaDoesNot():
    for entityType in Mobs.FEED_USERS["arris:horse_feed"]:
        _setUp(HORSE_FEED)
        world.addEntity("v1", entityType, tamed=True, health=1.0)
        _interact()
        assert _count() == 2 and len(world.entities["v1"]["effects"]) == 2, entityType
    for entityType in ("minecraft:trader_llama", "minecraft:wolf", "minecraft:cow", "minecraft:pig"):
        _setUp(HORSE_FEED)
        world.addEntity("v1", entityType, tamed=True, health=1.0)
        _interact()
        assert _count() == 3 and world.entities["v1"]["effects"] == [], entityType


def testWildAnimalsGetNothingAndTheItemIsNotEaten():
    # 没驯服：这边什么都不发生（JE 落到原版：野马发怒、成年野狼吃掉狗粮，没做，C-041）。点到它是因为并进去的那一条没有"驯服"的过滤
    # （Shared/Data/Mobs.FEED_INTERACTIONS）：没有它的话点没驯服的狼，玩家会开始吃狗粮（2026-12-10 实机）
    for hand, entityType in ((HORSE_FEED, "minecraft:horse"), (DOG_FOOD, "minecraft:wolf")):
        _setUp(hand)
        world.addEntity("v1", entityType, tamed=False, health=2.0)
        _interact()
        assert _count() == 3
        assert world.entities["v1"]["health"] == 2.0 and world.entities["v1"]["effects"] == []
        assert world.players["p1"]["given"] == [] and world.sounds == []


def testDogFoodHealsTamedWolfGivesThreeEffectsAndReturnsTheBowl():
    _setUp(DOG_FOOD)
    world.addEntity("v1", "minecraft:wolf", tamed=True, health=2.0, maxHealth=40.0)
    _interact()
    wolf = world.entities["v1"]
    assert wolf["health"] == 40.0
    assert wolf["effects"] == [("speed", 300, 0), ("strength", 300, 0), ("resistance", 300, 0)]
    assert _count() == 2
    assert [(item["itemName"], item["count"]) for item in world.players["p1"]["given"]] == [("minecraft:bowl", 1)]
    assert [name for name, pos in world.sounds] == ["random.eat"]


def testFeedingSoundsLikeJavaInTheMiddleOfTheAnimalsBlock():
    """JE DogFoodItem / HorseFeedItem（java:66）：level.playSound(null, target.blockPosition(), GENERIC_EAT / HORSE_EAT, 0.8, 0.8)：
    动物所在那一格（坐标向下取整）的中心。原来不给音量音调（1.0 / 1.0）、在动物脚下。"""
    for hand, entityType, sound in ((DOG_FOOD, "minecraft:wolf", "random.eat"), (HORSE_FEED, "minecraft:horse", "mob.horse.eat")):
        _setUp(hand)
        world.soundArgs[:] = []
        world.addEntity("v1", entityType, tamed=True, health=2.0, pos=(7.8, 64.0, -3.2))
        _interact()
        call, = world.soundArgs
        assert (call["soundName"], call["pos"], call["volume"], call["pitch"]) == (sound, (7.5, 64.5, -3.5), 0.8, 0.8), call


def testCreativePlayersKeepTheItemAndGetNoBowl():
    _setUp(DOG_FOOD, creative=True)
    world.addEntity("v1", "minecraft:wolf", tamed=True, health=2.0)
    _interact()
    assert world.entities["v1"]["health"] == world.entities["v1"]["maxHealth"] and len(world.entities["v1"]["effects"]) == 3
    assert _count() == 3 and world.players["p1"]["given"] == []


def testHorseFeedDoesNotReturnABowl():
    _setUp(HORSE_FEED)
    world.addEntity("v1", "minecraft:donkey", tamed=True)
    _interact()
    assert world.players["p1"]["given"] == []


def testTwoInteractionsWithinTheCooldownFeedOnce():
    _setUp(HORSE_FEED)
    world.addEntity("v1", "minecraft:horse", tamed=True, health=1.0)
    hand = world.players["p1"]["hand"]
    for _click in range(2):
        Registry.dispatch("PlayerDoInteractServerEvent", {"playerId": "p1", "interactEntityId": "v1", "itemDict": world.readItem("p1", hand, True)})
    assert _count() == 2 and len(world.entities["v1"]["effects"]) == 2
    world.runTimers()
    Registry.dispatch("PlayerDoInteractServerEvent", {"playerId": "p1", "interactEntityId": "v1", "itemDict": world.readItem("p1", hand, True)})
    assert _count() == 1


def testOwnerIsTheFallbackWhenTheEngineCannotTellIfTamed():
    _setUp(HORSE_FEED)
    world.addEntity("v1", "minecraft:horse", tamed=None, owner="p9", health=1.0)
    _interact()
    assert _count() == 2 and len(world.entities["v1"]["effects"]) == 2
    for owner in (None, "", "-1"):
        _setUp(HORSE_FEED)
        world.addEntity("v1", "minecraft:horse", tamed=None, owner=owner, health=1.0)
        _interact()
        assert _count() == 3 and world.entities["v1"]["effects"] == [], repr(owner)


def testOtherItemsDoNothing():
    # 驯服的马、狼原版的 interact（马铠、鞍、狼铠……）点上了也来 PlayerDoInteractServerEvent：手里不是饲料就不管
    _setUp({"newItemName": "minecraft:wheat", "newAuxValue": 0, "count": 1})
    world.addEntity("v1", "minecraft:horse", tamed=True, health=1.0)
    _interact()
    assert world.entities["v1"]["effects"] == [] and world.players["p1"]["hand"]["count"] == 1 and world.sounds == []


# ---- 吸引组件 ----

def _addEntity(entityType):
    args = {"id": "e1", "engineTypeStr": entityType}
    Registry.dispatch("AddEntityServerEvent", args, entityType)
    return world.components.get("e1", {})


def testComponentsAreAddedToTheJeTemptedAnimals():
    _setUp(HORSE_FEED)
    for entityType in ("minecraft:horse", "minecraft:donkey", "minecraft:mule"):
        world.components.clear()
        assert "arris:horse_feed" in _json(_addEntity(entityType)["minecraft:behavior.tempt"])["items"], entityType
    world.components.clear()
    assert "arris:dog_food" in _json(_addEntity("minecraft:wolf")["minecraft:behavior.beg"])["items"]
    for entityType in ("minecraft:cow", "minecraft:cat", "minecraft:trader_llama", "minecraft:pig", "minecraft:rabbit"):
        world.components.clear()
        assert _addEntity(entityType) == {}, entityType


def testNoFeedUserGetsTheOldMarker():
    # 原来挂的 bribeable 记号（让引擎把饲料当成"能对它用"）不挂了：点一下引擎自己会多扣一个（2026-12-10 实机）；喂食靠的那一条交互由
    # Server/AnimalFood 晚两拍并进 minecraft:interact（tests/test_feed_interact.py）
    _setUp(HORSE_FEED)
    for itemName, entityTypes in Mobs.FEED_USERS.items():
        for entityType in entityTypes:
            world.components.clear()
            assert "minecraft:bribeable" not in _addEntity(entityType), entityType


def testOnlyTheJeTemptedAnimalsAreTemptedByHorseFeed():
    _setUp(HORSE_FEED)
    for entityType in ("minecraft:llama", "minecraft:skeleton_horse", "minecraft:zombie_horse"):
        world.components.clear()
        assert "minecraft:behavior.tempt" not in _addEntity(entityType), entityType


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
