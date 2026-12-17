# -*- coding: utf-8 -*-
# runner: both
"""JEI 的催化剂（Compat/Jei/Catalysts、JeiClient 的 _extras，Client/TableSync 并表以后叫的 SyncTables.watch）。

JE 农夫乐事 JEIPlugin.java:72-77：厨锅 -> 烹饪，砧板 -> 砧板，炉灶、煎锅 -> 营火烹饪，有机肥 -> 分解；HoD 的砧板 -> 砧板摆盘。
新的 arrisJei（RECIPE_CATALYSTS）上登正式的催化剂：这边的"煎锅""炉灶"两类各登各的，两样还挂到内置的营火 campfire 上；栏里照 JE 只列玩家
拿得到的物品——煎锅只登 arris:skillet_item（不登方块 arris:skillet），炉灶只登 StoveList 里点着的（下游登记的也算，熄着的孪生方块不登），
跟着表整份换，表同步并进新炉灶、物品列表到了时再对一遍；各类的懒加载函数不再"按催化剂查用途给全部页"。
旧版 arrisJei 上什么正式的口都不调，"按用途给全部页"照旧，煎锅两个名字、熄着的炉灶都算（另一半在 test_jei_station_pages.py）。
"""
from __future__ import print_function

import sys
import types

import jeikit
import fdtest

jeikit.install()
_quPackage = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs")
_quPackage.__path__ = []
_quClient = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Client")
_quClient.AllowCall = lambda fn: fn
_quClient.Listen = lambda name: (lambda fn: fn)
sys.modules[_quPackage.__name__], sys.modules[_quClient.__name__] = _quPackage, _quClient

Catalysts = jeikit.load("Catalysts")
Client = jeikit.load("JeiClient")
Board = jeikit.load("BoardAssembly")
CookingPot = jeikit.load("CookingPot")
CuttingBoard = jeikit.load("CuttingBoard")
CookPages = jeikit.load("CookPages")
TableSync = fdtest.load("Client.TableSync")
SyncTables = fdtest.load("Shared.Rules.SyncTables")
Cooking = fdtest.load("Shared.Data.Cooking")
NAMES = ("CookingPot", "CuttingBoard", "Skillet", "Stove", "Decomposition")
STOVES = [("arris:stove", None)]               # 栏里只有点着的
SKILLETS = [("arris:skillet_item", None)]        # 栏里只有玩家拿的物品


def _registered(*flags):
    registry = jeikit.Jei(*flags)
    jeikit.current["registry"] = registry
    for name in NAMES:
        getattr(jeikit.load(name), "Register%sRecipes" % name)()
    return registry


class _Stove(object):
    """临时多一座下游炉灶（和它熄着的那个），出来时拿掉。"""

    def __enter__(self):
        Cooking.StoveList.append("test:other_stove")
        Cooking.StoveUnlitDict["test:other_stove"] = "test:other_stove_off"

    def __exit__(self, *exc):
        Cooking.StoveList.remove("test:other_stove")
        del Cooking.StoveUnlitDict["test:other_stove"]


def testOnANewArrisJeiEachStationIsAFormalCatalyst():
    registry = _registered("RECIPE_CATALYSTS")
    registry.registerRecipeType("campfire")
    registry.registerRecipeCatalyst("minecraft:campfire", "campfire")     # arrisJei 自己给营火登的原版催化剂
    assert Catalysts.register(registry) is True
    found = dict((name, registry.getRecipeCatalysts(name)) for name in registry.order)
    assert found["cooking_pot"] == [("arris:cooking_pot", None)] and found["cutting_board"] == [("arris:cutting_board", None)]
    assert found["skillet"] == SKILLETS and found["stove"] == STOVES
    assert found["decomposition"] == [("arris:organic_compost_stage0", None)]
    assert found["campfire"] == [("minecraft:campfire", None)] + SKILLETS + STOVES, "照 JE 挂到营火上，原版的营火留着"
    assert not [key for keys in found.values() for key in keys or () if key[0] in ("arris:skillet", "arris:stove_extinguish")], \
        "放下的煎锅方块、熄着的炉灶不进栏"
    for name, item in (("cooking_pot", "arris:cooking_pot"), ("cutting_board", "arris:cutting_board"), ("skillet", "arris:skillet_item"),
                       ("stove", "arris:stove")):
        assert registry.ask(name, "input", item) == [], "新口上懒加载函数不再按催化剂给全部页：%s" % name
    assert registry.ask("skillet", "input", "minecraft:beef") and registry.ask("cutting_board", "input", "arris:iron_knife"), "别的照查"
    assert Catalysts.register(registry) and registry.getRecipeCatalysts("stove") == STOVES, "再登一遍不重复"


def testOnAnOldArrisJeiNothingFormalIsCalledAndTheUsesStandIn():
    registry = _registered()
    assert Catalysts.register(registry) is False and Catalysts.refreshStoves(registry) is False
    assert registry.ask("cooking_pot", "input", "arris:cooking_pot") == CookingPot.livePages()
    assert registry.ask("cutting_board", "input", "arris:cutting_board") == CuttingBoard.pages()
    assert registry.ask("stove", "input", "arris:stove_extinguish") == CookPages.records(), "旧版：熄着的炉灶也给全部页"
    assert registry.ask("skillet", "input", "arris:skillet") == CookPages.records() == registry.ask("skillet", "input", "arris:skillet_item"), \
        "旧版：煎锅两个名字都给全部页"


def testTheStovesFollowTheTableAndOnlyOursComeOffTheCampfire():
    registry = _registered("RECIPE_CATALYSTS")
    registry.registerRecipeType("campfire")
    Catalysts.register(registry)
    with _Stove():
        assert Catalysts.refreshStoves(registry)
        assert registry.getRecipeCatalysts("stove") == STOVES + [("test:other_stove", None)], "下游的炉灶进栏，它熄着的那个不进"
        assert ("test:other_stove", None) in registry.getRecipeCatalysts("campfire")
        assert ("test:other_stove_off", None) not in registry.getRecipeCatalysts("campfire")
    Catalysts.refreshStoves(registry)
    assert registry.getRecipeCatalysts("stove") == STOVES
    assert registry.getRecipeCatalysts("campfire") == SKILLETS + STOVES, "表里没了的炉灶从营火上撤掉，煎锅不动"


def testTheBoardIsAlsoTheCatalystOfTheAssembly():
    for flags, hung in ((("RECIPE_CATALYSTS",), [("arris:cutting_board", None)]), ((), None)):
        registry = jeikit.Jei(*flags)
        jeikit.current["registry"] = registry
        Board._done["registered"] = False
        Board.RegisterBoardAssemblyRecipes(False)
        board = registry.ask("board_assembly", "input", "arris:cutting_board")
        if hung:
            assert registry.getRecipeCatalysts("board_assembly") == hung and board == []
        else:
            assert board == Board.pages() and len(board) > 10, "旧版：按砧板查用途给全部页"
    Board._done["registered"] = False


def testTheEntryHangsThemAndLooksAgainWhenTheItemsOrTheStovesArrive():
    del SyncTables.WATCHERS[:]
    registry = _registered("RECIPE_CATALYSTS", "ITEM_LIST_READY")
    Client._extras()
    assert registry.getRecipeCatalysts("stove") == STOVES and SyncTables.WATCHERS == [Client._tablesChanged]
    assert len(registry.ready) == 1
    with _Stove():
        registry.ready[0]()
        assert ("test:other_stove", None) in registry.getRecipeCatalysts("stove"), "物品列表到了：再对一遍"
    Client._tablesChanged("CanCookedFoodDict")
    assert ("test:other_stove", None) in registry.getRecipeCatalysts("stove"), "别的表变了不动炉灶"
    Client._tablesChanged("StoveList")
    assert registry.getRecipeCatalysts("stove") == STOVES
    old = _registered()
    Client._extras()
    assert old.catalysts == {} and old.ready == [], "旧版 arrisJei：什么都不登"
    jeikit.current["registry"] = None
    Client._extras()
    Client._itemsReady()
    Client._tablesChanged("StoveList")
    del SyncTables.WATCHERS[:]


def testTheClientTellsTheWatchersWhatTheTableSyncChanged():
    """Client/TableSync 并进去有变化才叫；一个出错只打印，不耽误别的、也不耽误表同步。"""
    del SyncTables.WATCHERS[:]
    heard = []

    def broken(name):
        raise ValueError("坏了")

    SyncTables.watch(broken)
    SyncTables.watch(heard.append)
    SyncTables.watch(heard.append)
    assert SyncTables.WATCHERS == [broken, heard.append], "同一个只登一次"
    message = {"proto": SyncTables.PROTOCOL, "table": "StoveList", "kind": SyncTables.ITEMS, "ops": [SyncTables.CODEC.encode("test:synced_stove")]}
    try:
        TableSync.OnTableSync(message)
        assert heard == ["StoveList"] and "test:synced_stove" in Cooking.StoveList
        TableSync.OnTableSync(message)
        assert heard == ["StoveList"], "再来一遍没变化：不叫"
        TableSync.OnTableSync({"proto": SyncTables.PROTOCOL, "table": "nothing", "kind": SyncTables.ITEMS, "ops": []})
        assert heard == ["StoveList"]
    finally:
        Cooking.StoveList.remove("test:synced_stove")
        del SyncTables.WATCHERS[:]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
