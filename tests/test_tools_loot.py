# -*- coding: utf-8 -*-
# runner: both
"""刀与洋葱的战利品事件（Server/Tools.py 的 OnMobLoot），用假引擎驱动（tests/fakeengine.py）。"""
from __future__ import print_function

import fakeengine
import fdtest

world = fakeengine.install()
Registry = fdtest.load("Server.EventRegistry")
Tools = fdtest.load("Server.Tools")
MobLoot = Tools.MobLoot

KNIFE = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1}
MAID = "ysm_maid:maid"
ALWAYS = lambda percent: True   # noqa: E731
_rolls = []


def _recording(percent):
    _rolls.append(percent)
    return True


def _setUp(hand=KNIFE, victimType="minecraft:cow", **victimFields):
    Registry.clearAll()
    Registry.registerHandler("EntityDieLoottableServerEvent")(Tools.OnMobLoot)
    del _rolls[:]
    del world.handReads[:]
    world.entities.clear()
    world.players.clear()
    world.addPlayer("p1", hand=hand)
    world.addEntity("victim", victimType, **victimFields)


def _die(attacker="p1", itemList=None):
    args = {"dieEntityId": "victim", "attacker": attacker, "itemList": itemList if itemList is not None else [
        {"newItemName": "minecraft:beef", "newAuxValue": 0, "count": 2}], "dirty": False}
    Registry.dispatch("EntityDieLoottableServerEvent", args)
    return args


def _names(args):
    return [(item["newItemName"], item["count"]) for item in args["itemList"]]


def _withRoll(roll):
    original = (MobLoot.knifeDrops, MobLoot.onionDrops)
    MobLoot.knifeDrops = lambda entity, burning, looting: original[0](entity, burning, looting, roll)
    MobLoot.onionDrops = lambda entity, looting: original[1](entity, looting, roll)
    return original


def _restore(original):
    MobLoot.knifeDrops, MobLoot.onionDrops = original


def testKnifeKillAddsLeatherAndLeavesVanillaDropsAlone():
    _setUp()
    args = _die()
    assert _names(args) == [("minecraft:beef", 2), ("minecraft:leather", 1)], _names(args)
    assert args["dirty"] is True


def testNoKnifeNoExtraDropsAndNoDirtyFlag():
    for hand in (None, {"newItemName": "minecraft:iron_sword", "newAuxValue": 0, "count": 1}):
        _setUp(hand=hand)
        args = _die()
        assert _names(args) == [("minecraft:beef", 2)] and args["dirty"] is False


def testAnyKillerHoldingAKnifeAddsTheExtraDrops():
    """JE 的 scavenging_* 只看击杀者（killer）的主手，没写是玩家：车万女仆的女仆、捡了刀的僵尸拿刀打死的一样多掉，空手、拿剑、幼年的一样不掉。"""
    for killer in (MAID, "minecraft:zombie"):
        _setUp()
        world.addEntity("killer", killer, hand=KNIFE)
        args = _die(attacker="killer")
        assert _names(args) == [("minecraft:beef", 2), ("minecraft:leather", 1)] and args["dirty"] is True, (killer, _names(args))
        assert world.handReads == [("killer", True)], world.handReads
        for hand in (None, {"newItemName": "minecraft:iron_sword", "newAuxValue": 0, "count": 1}):
            _setUp()                                            # 旁边的玩家拿着刀：不是他打死的，不看他
            world.addEntity("killer", killer, hand=hand)
            args = _die(attacker="killer")
            assert _names(args) == [("minecraft:beef", 2)] and args["dirty"] is False, (killer, hand)
        _setUp(baby=True)
        world.addEntity("killer", killer, hand=KNIFE)
        args = _die(attacker="killer", itemList=[])
        assert args["itemList"] == [] and args["dirty"] is False, killer


def testAMaidsKnifeRollsLikeAPlayers():
    """女仆刀上的抢夺一样抬高火腿的概率（JE random_chance_with_looting 看击杀者），着火的掉烟熏火腿；她拿着刀射出的箭算她打死的。"""
    original = _withRoll(_recording)
    try:
        _setUp(hand=None, victimType="minecraft:pig", fire=True)
        world.addEntity("maid", MAID, hand=dict(KNIFE, enchantData=[(14, 2)]))
        assert ("arris:smoked_ham", 1) in _names(_die(attacker="maid")) and _rolls == [70], _rolls
        world.addEntity("arrow", "minecraft:arrow", owner="maid")
        assert ("arris:smoked_ham", 1) in _names(_die(attacker="arrow"))
    finally:
        _restore(original)


def testAMobWithNothingToAddIsNotLookedInto():
    """什么生物死了都来：不会多掉东西的不问是谁打死的，没有击杀者（摔死、发射器射的箭）的不读主手。"""
    _setUp(victimType="minecraft:bat")
    assert _die()["dirty"] is False and world.handReads == []
    _setUp()
    world.addEntity("arrow", "minecraft:arrow", owner="-1")
    for attacker in ("arrow", None, "", "-1"):
        assert _die(attacker=attacker)["dirty"] is False and world.handReads == [], attacker


def testBurningPigDropsSmokedHamOtherwiseHam():
    original = _withRoll(ALWAYS)
    try:
        _setUp(victimType="minecraft:pig", fire=True)
        assert ("arris:smoked_ham", 1) in _names(_die())
        _setUp(victimType="minecraft:pig", fire=False)
        assert ("arris:ham", 1) in _names(_die())
        _setUp(victimType="minecraft:hoglin", fire=False)
        assert ("arris:ham", 1) in _names(_die())
    finally:
        _restore(original)


def testBabyAnimalsDropNothingMoreButBabyZombiesStillDropOnions():
    """JE 幼年动物不掷战利品表（shouldDropLoot 是 !isBaby()），刀杀的皮革、羽毛、火腿也没有；Monster 一系照掷，小僵尸还会掉洋葱。"""
    original = _withRoll(ALWAYS)
    try:
        for victim in ("minecraft:cow", "minecraft:chicken", "minecraft:pig", "minecraft:hoglin"):
            _setUp(victimType=victim, baby=True)
            args = _die(itemList=[])
            assert args["itemList"] == [] and args["dirty"] is False, victim
        _setUp(victimType="minecraft:zombie", baby=True)
        assert _names(_die(itemList=[])) == [("arris:onion", 1)]
    finally:
        _restore(original)


def testLootingLevelOfTheKnifeRaisesTheHamChance():
    original = _withRoll(_recording)
    try:
        knife = dict(KNIFE, enchantData=[(14, 2)])
        _setUp(hand=knife, victimType="minecraft:pig")
        _die()
        assert _rolls == [70], _rolls
    finally:
        _restore(original)


def testOnionFromZombieWithAnyWeapon():
    original = _withRoll(ALWAYS)
    try:
        _setUp(hand=None, victimType="minecraft:zombie")
        assert ("arris:onion", 1) in _names(_die())
        _setUp(hand={"newItemName": "minecraft:iron_sword", "newAuxValue": 0, "count": 1}, victimType="minecraft:evocation_illager")
        assert ("arris:onion", 1) in _names(_die())
        _setUp(hand=KNIFE, victimType="minecraft:husk")
        assert _names(_die()).count(("arris:onion", 1)) == 1
    finally:
        _restore(original)


def testAMaidGetsTheOnionLikeAPlayer():
    """洋葱 JE 写着 killed_by_player：驯服的动物打死的算它主人打死的（Forge 1.20.1 里是所有 TamableAnimal，车万女仆的 EntityMaid 就是）。
    女仆和玩家一样：用什么武器都行、小僵尸也掉，抢夺看她手里那把，射的箭算她的。"""
    original = _withRoll(_recording)
    try:
        for victim, baby in (("minecraft:zombie", False), ("minecraft:zombie", True), ("minecraft:pillager", False)):
            for hand, percent in ((None, 2), (KNIFE, 2), (dict(KNIFE, enchantData=[(14, 3)]), 5)):
                for attacker in ("maid", "arrow"):
                    _setUp(hand=None, victimType=victim, baby=baby)
                    world.addEntity("maid", MAID, hand=hand)
                    world.addEntity("arrow", "minecraft:arrow", owner="maid")
                    assert _names(_die(attacker=attacker, itemList=[])) == [("arris:onion", 1)] and _rolls == [percent], (victim, hand, attacker, _rolls)
    finally:
        _restore(original)


def testNobodyElseGetsTheOnion():
    """别的非玩家打死的没有：拿着刀的僵尸、骷髅和它射的箭、驯服的狼（JE 也算，这边没做），没有击杀者的也没有。"""
    original = _withRoll(ALWAYS)
    try:
        _setUp(victimType="minecraft:zombie")
        world.addEntity("skeleton", "minecraft:skeleton")
        world.addEntity("arrow", "minecraft:arrow", owner="skeleton")
        world.addEntity("husk", "minecraft:husk", hand=KNIFE)
        world.addEntity("wolf", "minecraft:wolf", tamed=True, owner="p1")
        for attacker in ("skeleton", "arrow", "husk", "wolf", None, "", "-1"):
            args = _die(attacker=attacker)
            assert _names(args) == [("minecraft:beef", 2)] and args["dirty"] is False, attacker
    finally:
        _restore(original)


def testArrowShotByAPlayerCountsForTheOnion():
    original = _withRoll(ALWAYS)
    try:
        _setUp(hand={"newItemName": "minecraft:bow", "newAuxValue": 0, "count": 1}, victimType="minecraft:pillager")
        world.addEntity("arrow1", "minecraft:arrow", owner="p1")
        assert ("arris:onion", 1) in _names(_die(attacker="arrow1"))
        world.addEntity("arrow2", "minecraft:arrow", owner="skeleton")
        world.addEntity("skeleton", "minecraft:skeleton")
        assert _die(attacker="arrow2")["dirty"] is False
    finally:
        _restore(original)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
