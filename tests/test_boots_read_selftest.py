# -*- coding: utf-8 -*-
# runner: both
"""读脚上那件的游戏内探针（Server/Debug/McdkBootsReadTest）离线跑一遍：四种读法都调得到、读的是脚（盔甲栏 3、槽 3）、读到的原样交回、
冰霜行者两种写法（附魔表 / 物品字典）都认、猪生成了读完删掉、参数不对说清楚。哪种读法空脚时往引擎调试日志写离线量不了，要在游戏里数
Debug_Log 的行数（探针的说明里写着怎么量）。
"""
from __future__ import print_function

import re
import sys

import fakeengine
import fdtest

world = fakeengine.install()
engine = sys.modules[fakeengine.ENGINE_MODULE]
world.reads = []                 # [(读法, 读的是谁)]
world.boots = {}                 # 实体 id -> 脚上那件的物品字典（没有就是空脚）
spawned = []
BASE_ITEM = world._Item


def _item(target):
    methods = dict(BASE_ITEM(target))

    def note(kind, value):
        world.reads.append((kind, target))
        return value

    feet = lambda posType, slot: world.boots.get(target) if (posType, slot) == (3, 3) else None      # noqa: E731
    methods.update(
        GetEquItemEnchant=lambda slot: note("equ_enchant", (world.boots.get(target) or {}).get("enchantData") if slot == 3 else None),
        GetEntityItem=lambda posType, slot, getUserData=False: note("entity_item", feet(posType, slot)),
        GetPlayerItem=lambda posType, slot, getUserData=False: note("player_item", feet(posType, slot)),
        GetPlayerAllItems=lambda posType, getUserData=False: note("player_all", [None, None, None, feet(posType, 3)] if posType == 3 else []))
    return methods


def _spawn(typeStr, pos, rot, dim=0, *rest):
    spawned.append((typeStr, tuple(pos)))
    return "pig1"


world._Item = _item
engine.System.CreateEngineEntityByTypeStr = _spawn
T = fdtest.load("Server.Debug.McdkBootsReadTest")
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}:\d{3}$")


def _reset():
    world.players.clear()
    world.addPlayer("p1")
    world.reads[:] = []
    world.boots.clear()
    del spawned[:]
    del world.destroyed[:]


def testEveryKindReadsThePlayersFeetAndHandsBackWhatItRead():
    _reset()
    for kind in T.KINDS:
        result = T.mcdk_test_boots_read(kind, reads=3)
        assert result["ok"] and result["kind"] == kind and result["who"] == "player" and result["reads"] == 3, result
        assert result["first"] == "None" and result["frostWalker"] is False, result
        assert STAMP.match(result["started"]) and STAMP.match(result["finished"]), "时间写法同 Debug_Log 的时间戳"
    assert world.reads == [(kind, "p1") for kind in T.KINDS for _ in range(3)], world.reads


def testFrostWalkerIsRecognisedWhicheverWayTheFeetAreRead():
    _reset()
    world.boots["p1"] = {"newItemName": "minecraft:diamond_boots", "newAuxValue": 0, "count": 1, "enchantData": [(3, 1), (25, 2)]}
    for kind in T.KINDS:
        result = T.mcdk_test_boots_read(kind, reads=1)
        assert result["frostWalker"] is True and "25" in result["first"], (kind, result)
    world.boots["p1"]["enchantData"] = [(3, 1)]
    assert not any(T.mcdk_test_boots_read(kind, reads=1)["frostWalker"] for kind in T.KINDS)


def testThePigIsSpawnedNextToThePlayerReadAndRemoved():
    _reset()
    result = T.mcdk_test_boots_read("entity_item", "pig", reads=2)
    assert result["ok"] and result["who"] == "pig" and spawned == [(T.PIG, (2.5, 64.0, 0.5))], (result, spawned)
    assert world.reads == [("entity_item", "pig1")] * 2 and world.destroyed == ["pig1"]
    assert T.mcdk_test_boots_read("equ_enchant", "pig", reads=1)["ok"] and world.destroyed == ["pig1", "pig1"]


def testWrongArgumentsAreExplainedAndNothingIsRead():
    _reset()
    for kind, who in (("nope", "player"), ("player_item", "pig"), ("player_all", "pig"), ("entity_item", "cow")):
        result = T.mcdk_test_boots_read(kind, who)
        assert result["ok"] is False and result["error"], (kind, who, result)
    world.players.clear()
    assert T.mcdk_test_boots_read()["error"] == "no player"
    assert world.reads == [] and spawned == []


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
