# -*- coding: utf-8 -*-
# runner: both
"""农夫乐事的堆肥表交给 arrisJei 的「堆肥」页（Compat/Jei/Composting，JeiClient 的 _extras / _itemsReady / _tablesChanged）：
新的 arrisJei（COMPOSTING_RECIPES）上把客户端的 ComposterItemDict 逐条 addCompostable（下游 registerCompostable / 兼容入口追加的经表同步到），
表同步并进新内容、物品列表到了时再对一遍：新的登、改了的换、表里没了的撤回；旧版 arrisJei 上不调。表本身随表同步到客户端（test_table_sync.py）。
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

Composting = jeikit.load("Composting")
Client = jeikit.load("JeiClient")
Farming = fdtest.load("Shared.Data.Farming")
SyncTables = fdtest.load("Shared.Rules.SyncTables")
LEAF = ("test:leaf", 0)


def _registry(*flags):
    registry = jeikit.Jei(*flags)
    jeikit.current["registry"] = registry
    return registry


def testTheComposterTableIsWhatTheJeiCompostingPageShows():
    registry = _registry("COMPOSTING_RECIPES")
    assert Composting.register(registry) is True
    assert registry.compost == dict(Farming.ComposterItemDict) and len(registry.compost) > 30
    assert registry.compost[("arris:wild_rice", 0)] == 65 and registry.compost[("arris:rice_bale", 0)] == 85, "方块物品也在（写不了 netease:compostable）"


def testNewChangedAndRemovedEntriesFollowTheTable():
    registry = _registry("COMPOSTING_RECIPES")
    Composting.register(registry)
    Farming.ComposterItemDict[LEAF] = 30
    try:
        Composting.register(registry)
        assert registry.compost[LEAF] == 30
        Farming.ComposterItemDict[LEAF] = 50
        Composting.register(registry)
        assert registry.compost[LEAF] == 50, "改了的换成新的概率"
    finally:
        del Farming.ComposterItemDict[LEAF]
    Composting.register(registry)
    assert LEAF not in registry.compost and registry.compost == dict(Farming.ComposterItemDict), "表里没了的撤回"


def testAnOldArrisJeiIsNotAsked():
    registry = _registry()
    assert Composting.register(registry) is False and registry.compost == {}


def testTheEntryRegistersItAndLooksAgainWhenTheTableOrTheItemsArrive():
    del SyncTables.WATCHERS[:]
    registry = _registry("COMPOSTING_RECIPES", "ITEM_LIST_READY")
    Client._extras()
    assert registry.compost == dict(Farming.ComposterItemDict) and len(registry.ready) == 1
    Farming.ComposterItemDict[LEAF] = 30
    try:
        Client._tablesChanged("StoveList")
        assert LEAF not in registry.compost, "别的表变了不动堆肥页"
        Client._tablesChanged("ComposterItemDict")
        assert registry.compost[LEAF] == 30, "表同步并进了下游的堆肥物品"
    finally:
        del Farming.ComposterItemDict[LEAF]
    registry.ready[0]()
    assert LEAF not in registry.compost, "物品列表到了：再对一遍"
    del SyncTables.WATCHERS[:]


def testTheComposterTableIsSyncedNow():
    kind, container = SyncTables.BY_NAME["ComposterItemDict"]
    assert kind == SyncTables.MAP and container is Farming.ComposterItemDict and "ComposterItemDict" not in SyncTables.NOT_SYNCED


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
