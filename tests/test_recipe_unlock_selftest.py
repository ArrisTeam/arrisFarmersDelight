# -*- coding: utf-8 -*-
# runner: both
"""工作台配方解锁的游戏内自检（Server/Debug/McdkRecipeUnlockTest）离线跑一遍：不是测引擎，是保证自检读的是真的配方、样本对得上。
假引擎照命令的规矩答 /recipe take、give（解锁了的才 take 得掉、锁着的才 give 得上、解锁不了的两样都不成），往背包塞东西时照配方 JSON 的
unlock 当场解锁（引擎是下一刻做），一直解锁的（没写 unlock 的）玩家一来就是解锁的；Helpers/PackJson 读到的是 bp/recipes 里真的文件。
"""
from __future__ import print_function

import json
import os

import fakeengine
import fdtest
import recipekit

world = fakeengine.install()
PackJson = fdtest.load("Server.Helpers.PackJson")
T = fdtest.load("Server.Debug.McdkRecipeUnlockTest")
FILES = dict(("recipes/" + name, recipekit.readText(os.path.join(recipekit.RECIPES, name)))
             for name in sorted(os.listdir(recipekit.RECIPES)) if name.endswith(".json"))
UNLOCKS = {}                     # 工作台配方的标识符 -> unlock 写的什么（没写是 None）
for _text in FILES.values():
    _doc = json.loads(_text)
    for _kind in T.CRAFTING:
        if _kind in _doc:
            UNLOCKS[_doc[_kind]["description"]["identifier"]] = _doc[_kind].get("unlock")
unlocked = set()                 # 玩家解锁了的
broken = set()                   # 解锁要求作废的（unlock 里有一项引擎认不出）
commands = []
BASE_ITEM = world._Item


def _setCommand(text, playerId=None, showOutput=True):
    commands.append(text)
    words = text.split()
    if words[:3] in (["/recipe", "take", "@s"], ["/recipe", "give", "@s"]):
        recipeId = words[3]
        if recipeId not in UNLOCKS or recipeId in broken:
            return False
        if words[1] == "take":
            had = recipeId in unlocked
            unlocked.discard(recipeId)
            return had
        had = recipeId in unlocked
        unlocked.add(recipeId)
        return not had
    assert words[0] == "/clear", text
    return True


def _item(target):
    methods = dict(BASE_ITEM(target))
    spawn = methods["SpawnItemToPlayerInv"]

    def given(itemDict, playerId):
        name = itemDict["newItemName"]
        unlocked.update(recipeId for recipeId, unlock in UNLOCKS.items()
                        if isinstance(unlock, list) and any(entry.get("item") == name for entry in unlock))
        return spawn(itemDict, playerId)
    methods["SpawnItemToPlayerInv"] = given
    return methods


world._Command = lambda target: {"SetCommand": _setCommand}
world._Item = _item
PackJson.listing = lambda baseDir: sorted(FILES) if baseDir == "recipes" else None
PackJson.read = FILES.get


def _reset(players=("p1",)):
    world.players.clear()
    for playerId in players:
        world.addPlayer(playerId)
    unlocked.clear()
    unlocked.update(recipeId for recipeId, unlock in UNLOCKS.items() if unlock is None)
    broken.clear()
    del commands[:]


def testTheStatesOfEveryCraftingRecipeAreReadAndLeftAsTheyWere():
    _reset()
    unlocked.add("arris:canvas")
    before = set(unlocked)
    result = T.mcdk_test_unlock_states()
    assert result["ok"] and result["player"] == "p1" and result["checked"] == len(UNLOCKS) >= 120, result
    always = sorted(recipeId for recipeId, unlock in UNLOCKS.items() if unlock is None)
    assert sorted(result["always"]) == always and set(result["always"].values()) == {"unlocked"}, result["always"]
    assert result["counts"] == {"unlocked": len(always) + 1, "locked": len(UNLOCKS) - len(always) - 1}, result["counts"]
    assert unlocked == before, "读完状态不变"


def testABrokenUnlockAndALockedAlwaysRecipeAreProblems():
    _reset()
    broken.add("arris:basket")
    unlocked.discard("arris:wheat_dough")
    result = T.mcdk_test_unlock_states()
    problems = sorted((problem["recipe"], problem["state"]) for problem in result["problems"])
    assert not result["ok"] and problems == [("arris:basket", "unavailable"), ("arris:wheat_dough", "locked")], result["problems"]


def testEachSampleIsUnlockedByTheThingGiven():
    _reset()
    unlocked.update(recipeId for recipeId, _item in T.SAMPLES)
    start = T.mcdk_test_unlock_trigger_start()
    assert start["ok"] and set(start["taken"].values()) == {"locked"} and all(start["given"].values()), start
    assert sorted(item["newItemName"] for item in world.players["p1"]["given"]) == sorted(item for _recipeId, item in T.SAMPLES)
    check = T.mcdk_test_unlock_trigger_check()
    assert check["ok"] and set(check["states"].values()) == {"unlocked"}, check
    assert sorted(check["cleared"]) == sorted(item for _recipeId, item in T.SAMPLES) and all(check["cleared"].values()), check
    assert "/clear @s arris:straw_bale -1 1" in commands, commands
    assert not T.mcdk_test_unlock_trigger_check()["ok"], "收完了，再 check 要先 start"


def testEverySampleIsUnlockedByItsOwnThing():
    """样本的东西真写在那份配方的 unlock 里（只靠别的配方的成品、别的样本的东西解锁的不算）。"""
    for recipeId, item in T.SAMPLES:
        assert {"item": item} in (UNLOCKS[recipeId] or ()), (recipeId, item, UNLOCKS.get(recipeId))
    assert len(set(item for _recipeId, item in T.SAMPLES)) == len(T.SAMPLES)


def testNoPlayerOrNoPackFiles():
    _reset(players=())
    assert T.mcdk_test_unlock_states()["error"] == "没有玩家"
    assert T.mcdk_test_unlock_trigger_start()["error"] == "没有玩家"
    _reset()
    listing = PackJson.listing
    PackJson.listing = lambda baseDir: None
    try:
        result = T.mcdk_test_unlock_states()
    finally:
        PackJson.listing = listing
    assert not result["ok"] and "PackJson" in result["error"], result


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
