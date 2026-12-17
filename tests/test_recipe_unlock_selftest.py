# -*- coding: utf-8 -*-
# runner: both
"""工作台配方解锁的游戏内自检（Server/Debug/McdkRecipeUnlockTest）离线跑一遍：不是测引擎，是保证自检认的是本包自己的配方、
读数只来自读得准的接口、样本对得上。
- 表（Server/Debug/UnlockCases.RECIPES，tools/gen_crafts.py 生成）就是 bp/recipes 里本包的工作台配方和它们的 unlock：
  第十五轮旧版按 arris_ 开头的文件名取，把农夫暇事的 23 份也读了进来；
- 锁没锁不靠 /recipe 的返回值：假引擎的 SetCommand 胡乱答（第十三、十五轮那样不可靠），自检的 ok 和读数不跟着变；
  /recipe take 只在 lock 那一步发，那一步的 ok 是 None（没有读数，看配方书）；
- give、clear 的 ok 读背包：东西真进去了、真收回来了才算。
"""
from __future__ import print_function

import json
import os

import fakeengine
import fdtest
import recipekit

world = fakeengine.install()
T = fdtest.load("Server.Debug.McdkRecipeUnlockTest")
Cases = fdtest.load("Server.Debug.UnlockCases")
BASE_ITEM = world._Item
inventory = {}                   # 玩家 id -> {物品名: 件数}（假的背包：GetPlayerAllItems 读它，SpawnItemToPlayerInv、/clear 改它）
unknown = set()                  # 引擎的物品表里没有的名字（GetItemBasicInfo 给 None）
unregistered = set()             # 没登记上的配方（GetRecipeByRecipeId 给 None）
commands = []
answers = [True, False, False, True, True]     # SetCommand 胡乱答：照这个轮着给


def _expected():
    """bp/recipes 里本包的工作台配方：{标识符: unlock 写的物品（元组；没写是 None）}。"""
    found = {}
    for name in sorted(os.listdir(recipekit.RECIPES)):
        if not name.endswith(".json"):
            continue
        doc = json.loads(recipekit.readText(os.path.join(recipekit.RECIPES, name)))
        for kind in ("minecraft:recipe_shaped", "minecraft:recipe_shapeless"):
            if kind in doc:
                unlock = doc[kind].get("unlock")
                found[doc[kind]["description"]["identifier"]] = tuple(entry["item"] for entry in unlock) if unlock is not None else None
    return found


def _setCommand(text, playerId=None, showOutput=True):
    commands.append(text)
    words = text.split()
    if words[0] == "/clear" and inventory.get(playerId, {}).get(words[2]):
        inventory[playerId][words[2]] -= 1
    return answers[len(commands) % len(answers)]


def _item(target):
    methods = dict(BASE_ITEM(target))

    def spawn(itemDict, playerId):
        bag = inventory.setdefault(playerId, {})
        bag[itemDict["newItemName"]] = bag.get(itemDict["newItemName"], 0) + itemDict["count"]
        return True

    def allItems(posType, getUserData=False):
        return [{"newItemName": name, "count": count} for name, count in sorted(inventory.get(target, {}).items()) if count] + [None] * 3
    methods.update(SpawnItemToPlayerInv=spawn, GetPlayerAllItems=allItems,
                   GetItemBasicInfo=lambda name, aux=0: None if name in unknown else {"itemName": name, "maxStackSize": 64})
    return methods


world._Command = lambda target: {"SetCommand": _setCommand}
world._Item = _item
world._Recipe = lambda target: {"GetRecipeByRecipeId": lambda recipeId, tag: None if recipeId in unregistered else {"identifier": recipeId}}


def _reset(players=("p1",)):
    world.players.clear()
    inventory.clear()
    for playerId in players:
        world.addPlayer(playerId)
        inventory[playerId] = {"minecraft:apple": 2}
    unknown.clear()
    unregistered.clear()
    del commands[:]


def testTheTableIsThisPacksOwnCraftingRecipes():
    """表和 bp/recipes 一一对得上（生成器是不是最新的另由 test_recipe_rules 跑 gen_crafts --check 核）；一直显示的是那 5 份；
    别的包的（农夫暇事的茶壶、红茶炖鳕鱼……）不在里面。"""
    assert Cases.RECIPES == _expected(), sorted(set(Cases.RECIPES.items()) ^ set(_expected().items()))
    assert len(Cases.RECIPES) >= 120
    assert T.always() == ["arris:farmer_delight_guide_book", "arris:suspicious_stew_from_wild_onions", "arris:suspicious_stew_from_wild_potatoes",
                          "arris:suspicious_stew_from_wild_tomatoes", "arris:wheat_dough"], T.always()
    assert not set(Cases.RECIPES) & {"arris:kettle", "arris:black_cod", "arris:coffee_cake", "arris:rose_hip_pie_bo"}


def testItemsAreReadFromTheEngineNeverFromCommands():
    _reset()
    result = T.mcdk_test_unlock_items()
    assert result["ok"] and result["recipes"] == len(Cases.RECIPES) and result["always"] == T.always(), result
    assert result["lockState"] == "只能看配方书" and not commands, "登记和物品表都不靠命令"
    assert result["unlockItems"] == len(set(name for unlock in Cases.RECIPES.values() for name in unlock or ()))


def testAnUnknownItemOrAnUnregisteredRecipeIsAProblem():
    _reset()
    unknown.add("minecraft:trapdoor")
    unregistered.add("arris:basket")
    result = T.mcdk_test_unlock_items()
    assert not result["ok"] and result["unregistered"] == ["arris:basket"], result
    assert result["unknownUnlockItems"] == {"arris:oak_cabinet": ["minecraft:trapdoor"]}, result["unknownUnlockItems"]


def testTheSceneReadsTheBagNotTheCommands():
    """lock 只发 /recipe take、没有读数；give 的 ok 是背包里各多了一件；clear 的 ok 是收回到塞之前；命令怎么答都不影响结果。"""
    for shift in range(len(answers)):
        _reset()
        commands.extend(["/noop"] * shift)              # 换一换命令轮到的答案
        lock = T.mcdk_test_unlock_scene_lock()
        assert lock["ok"] is None and lock["lockState"] == "只能看配方书" and "state" not in lock and "states" not in lock, lock
        assert commands[shift:] == ["/recipe take @s %s" % recipeId for recipeId, _item in T.SAMPLES]
        give = T.mcdk_test_unlock_scene_give()
        assert give["ok"] and set(give["arrived"].values()) == {1} and give["lockState"] == "只能看配方书", give
        assert inventory["p1"]["minecraft:apple"] == 3
        clear = T.mcdk_test_unlock_scene_clear()
        assert clear["ok"] and set(clear["extraLeft"].values()) == {0}, clear
        assert inventory["p1"]["minecraft:apple"] == 2 and not any(inventory["p1"].get(item) for _r, item in T.SAMPLES if item != "minecraft:apple")
        assert not T.mcdk_test_unlock_scene_clear()["ok"], "收完了，再 clear 要先 give"


def testAGiveThatDidNotArriveOrAClearThatDidNotTakeIsNotOk():
    _reset()
    real = world._Item

    def lost(target):
        methods = real(target)
        methods["SpawnItemToPlayerInv"] = lambda itemDict, playerId: True     # 说给了，背包里没有
        return methods
    world._Item = lost
    try:
        give = T.mcdk_test_unlock_scene_give()
    finally:
        world._Item = real
    assert not give["ok"] and set(give["arrived"].values()) == {0}, give
    clear = T.mcdk_test_unlock_scene_clear()
    assert clear["ok"] and clear["extraLeft"] == {} and not [text for text in commands if text.startswith("/clear")], "什么都没进去，就什么都不收"
    _reset()
    T.mcdk_test_unlock_scene_give()
    inventory["p1"]["arris:canvas"] += 1                                     # 收的时候背包里多了一件：只收回一件
    clear = T.mcdk_test_unlock_scene_clear()
    assert not clear["ok"] and clear["extraLeft"]["arris:canvas"] == 1, clear


def testEverySampleIsUnlockedByItsOwnThing():
    """样本的东西真写在那份配方的 unlock 里（只靠别的配方的成品、别的样本的东西解锁的不算）。"""
    for recipeId, item in T.SAMPLES:
        assert item in (Cases.RECIPES[recipeId] or ()), (recipeId, item, Cases.RECIPES.get(recipeId))
    assert len(set(item for _recipeId, item in T.SAMPLES)) == len(T.SAMPLES)


def testNoPlayer():
    _reset(players=())
    assert T.mcdk_test_unlock_scene_lock()["error"] == "没有玩家"
    assert T.mcdk_test_unlock_scene_give()["error"] == "没有玩家"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
