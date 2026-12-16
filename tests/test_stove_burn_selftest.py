# -*- coding: utf-8 -*-
# runner: both
"""炉灶烫伤的游戏内自检（Server/Debug/McdkStoveBurnTest：start 摆三个点燃的炉灶、玩家 / 猪 / 炽足兽各站一个，之后定时器两段各 2 秒记掉血、
当场还原）离线整条跑一遍：不是测烫伤本身（那在 test_stove_burn.py），是保证自检代码没有拼写错误、游戏规则 / 难度 / 模式改了都改回去、
场地还原、两只生物删掉。假引擎：每段 2 秒里玩家、猪各站 40 刻（每刻一次站立事件，经 Server/Stove 的 HurtPacer——外面套着自检数数的壳），
放行的那几刻掉 1 点、发一次伤害事件（放行前读一次脚上那件：经 Stove._frostWalker，也套着壳）；炽足兽不掉。
"""
from __future__ import print_function

import sys

import fakeengine
import fdtest

world = fakeengine.install()
engine = sys.modules[fakeengine.ENGINE_MODULE]
world.modes, world.feet, world.health, world.effects2, world.commands = {}, {}, {}, {}, []
world.game = {"regen": True, "difficulty": 0}
HEALTH = 7


class _Enum(object):
    class AttrType(object):
        HEALTH = HEALTH

    class ItemPosType(object):
        ARMOR = 3


def _install():
    basePlayer, basePos, baseGame, baseItem = world._Player, world._Pos, world._Game, world._Item

    def _Player(target):
        methods = dict(basePlayer(target))
        methods["SetPlayerGameType"] = lambda mode: world.modes.__setitem__(target, mode) or True
        return methods

    def _Pos(target):
        methods = dict(basePos(target))
        methods["GetFootPos"] = lambda: world.feet.get(target, (10.3, 64.0, 20.7))
        methods["SetFootPos"] = lambda pos: world.feet.__setitem__(target, tuple(pos)) or True
        return methods

    def _Game(target):
        methods = dict(baseGame(target))
        methods.update(
            GetPlayerGameType=lambda playerId: world.modes.get(playerId, 1),
            GetGameRulesInfoServer=lambda: {"option_info": {"natural_regeneration": world.game["regen"]}},
            SetGameRulesInfoServer=lambda rules: world.game.__setitem__("regen", rules["option_info"]["natural_regeneration"]) or True,
            GetGameDiffculty=lambda: world.game["difficulty"],
            SetGameDifficulty=lambda value: world.game.__setitem__("difficulty", value) or True,
            GetEntitiesInSquareArea=lambda entityId, low, high, dim=0: [eid for eid, foot in world.feet.items()
                                                                         if all(low[i] <= foot[i] <= high[i] for i in range(3))])
        return methods

    def _Attr(target):
        return {"GetAttrValue": lambda attrType: world.health.get(target, 20.0), "GetAttrMaxValue": lambda attrType: 20.0,
                "SetAttrValue": lambda attrType, value, setDefault=1: world.health.__setitem__(target, value) or True}

    def _Effect(target):
        return {"AddEffectToEntity": lambda name, duration, amplifier, showParticles=True: world.effects2.setdefault(target, set()).add(name) or True,
                "RemoveEffectFromEntity": lambda name: world.effects2.setdefault(target, set()).discard(name) or True}

    def _Item(target):
        methods = dict(baseItem(target))
        methods["GetPlayerAllItems"] = lambda posType, getUserData=False: [None, None, None, None]
        methods["GetEntityItem"] = lambda posType, slot, getUserData=False: None          # 脚上没东西
        return methods

    def _Command(target):
        def run(command, playerId=None, showOutput=False):
            world.commands.append(command)
            words = command.split()
            entityId = "strider1"
            world.addEntity(entityId, words[1])
            world.feet[entityId] = (float(words[2]), float(words[3]), float(words[4]))
            return True
        return {"SetCommand": run}

    def spawnEntity(typeStr, pos, rot, dim=0, isNpc=False):
        world.addEntity("pig1", typeStr)
        world.feet["pig1"] = tuple(pos)
        return "pig1"

    world._Player, world._Pos, world._Game, world._Attr, world._Effect, world._Item, world._Command = \
        _Player, _Pos, _Game, _Attr, _Effect, _Item, _Command
    engine.System.CreateEngineEntityByTypeStr = spawnEntity
    engine.serverApi = fakeengine._Comp({"GetPlayerList": lambda: sorted(world.players), "GetMinecraftEnum": lambda: _Enum})


_install()
engine.IsLiving = lambda entityId: True
Registry = fdtest.load("Server.EventRegistry")
T = fdtest.load("Server.Debug.McdkStoveBurnTest")
CLOCK = [1000.0]


def _burn(who, cause="campfire"):
    world.health[who] = world.health.get(who, 20.0) - 1.0
    Registry.dispatch("DamageEvent", {"entityId": who, "cause": cause, "damage": 1.0, "knock": False})


def _stand(ticks=40):
    """玩家、猪在各自的炉灶上站 ticks 刻：每刻一次站立事件交给 Stove._burns.step（这一刻都烫），放行了才真挨一下。"""
    for _ in range(ticks):
        CLOCK[0] += 0.05
        for who in ("p1", "pig1"):
            if T.Stove._burns.step(who, CLOCK[0], True, lambda who=who: not T.Stove._frostWalker(who)):
                _burn(who)


def testTheSelfTestRunsEndToEndAndPutsTheWorldBack():
    Registry.clearAll()
    Registry.registerHandler("DamageEvent", priority=-100)(T._noteStoveHurts)
    world.addPlayer("p1")
    world.feet["p1"] = (10.3, 64.0, 20.7)
    world.setBlock(12, 94, 20, "minecraft:dirt", states={"dirt_type": "coarse"}, aux=1)    # 砂土：收场时按方块状态放回（SceneUndo），不按 aux
    feet = T.Stove._frostWalker
    start = T.mcdk_test_stove_burn_start()
    assert start["ok"] is True and start["stoves"] == [(12, 94, 20), (16, 94, 20), (20, 94, 20)], start
    assert world.modes["p1"] == 0 and world.game == {"regen": False, "difficulty": T.EASY} and world.feet["p1"] == (12.5, 95.0, 20.5)
    assert world.blockName(16, 95, 21) == T.GLASS and world.blockName(20, 97, 20) == T.GLASS and world.commands[0].split()[1] == T.STRIDER
    assert "step" in T.Stove._burns.__dict__ and T.Stove._frostWalker is not feet, "start 给 HurtPacer.step、_frostWalker 套上数数的壳"
    _stand()
    world.runTimers()                                                       # 2 秒：记一次、加抗火、回满血
    assert world.effects2["p1"] == {T.RESISTANCE} and world.effects2["pig1"] == {T.RESISTANCE} and world.health["p1"] == 20.0
    _stand()
    assert T.mcdk_test_stove_burn_collect()["error"] == "too early"
    world.runTimers()                                                       # 4 秒：再记一次、全部还原
    assert world.modes["p1"] == 1 and world.game == {"regen": True, "difficulty": 0} and world.feet["p1"] == (10.3, 64.0, 20.7)
    assert sorted(world.destroyed) == ["pig1", "strider1"] and world.blockName(12, 94, 20) == "minecraft:dirt" and world.blockName(16, 97, 20) == "minecraft:air"
    assert world.blocks[(0, 12, 94, 20)]["states"] == {"dirt_type": "coarse"}, "按方块状态放回"
    assert world.effects2["p1"] == set()
    result = T.mcdk_test_stove_burn_collect()
    assert result["ok"] is True and result["paced"] is True and result["not_restored"] == [], result
    assert result["lost"] == {"plain": {"player": 4.0, "pig": 4.0, "strider": 0.0}, "fire_resistance": {"player": 4.0, "pig": 4.0, "strider": 0.0}}
    each = {"stand": {"player": 40, "pig": 40}, "calls": {"player": 4, "pig": 4}, "boots": {"player": 4, "pig": 4},
            "damage": {"player": 4, "pig": 4}}
    assert result["counts"] == {"plain": each, "fire_resistance": each}, result["counts"]
    assert "step" not in T.Stove._burns.__dict__ and T.Stove._frostWalker is feet, "4 秒那一步把壳拿掉"


def testTooManyHurtCallsFailThePacingCheck():
    """每刻都调 Hurt（第七轮 A 局以前的样子）：掉的血一样，可真调的次数超过 CALLS_MAX，ok 是假。"""
    run = {"lost": {"plain": {"player": 4.0, "pig": 4.0, "strider": 0.0}, "fire_resistance": {"player": 4.0, "pig": 4.0, "strider": 0.0}},
           "counts": {}, "causes": [("campfire", 1.0)], "armor": [], "not_restored": [], "done": True}
    for key in ("plain", "fire_resistance"):
        run["counts"][key] = {"stand": {"player": 40, "pig": 40}, "calls": {"player": 40, "pig": 40}, "boots": {"player": 40, "pig": 40},
                              "damage": {"player": 40, "pig": 40}}
    T._run["burn"] = run
    result = T.mcdk_test_stove_burn_collect()
    assert result["ok"] is False and result["paced"] is False, result


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
