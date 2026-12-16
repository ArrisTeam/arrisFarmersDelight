# -*- coding: utf-8 -*-
# runner: both
"""ext.isKnife(物品)（能力 knife_query，两端）：这件东西算不算刀，和农夫乐事自己问的同一条规则（Shared/Rules/Knives.isKnife：knifeList、
arris:knife / common:knife 标签）。蟹农乐事这类下游不再自己读兼容入口的 knifeList、自己拼标签。
物品字典照 ext.devices 的 item 查（DeviceCalls.validItem），不是一件物品是 False、不抛；toolFits 对刀切配方认的刀和它一致。
"""
from __future__ import print_function

import fdtest

Facade = fdtest.load("Api.ExtensionApi.Facade")
Events = fdtest.load("Api.ExtensionApi.Events")
Cutting = fdtest.load("Shared.Data.Cutting")
ItemTags = fdtest.load("Shared.Rules.ItemTags")
Knives = fdtest.load("Shared.Rules.Knives")
SERVER, CLIENT = Facade.getExtensionApi("server"), Facade.getExtensionApi("client")
CABBAGE = "farmersdelight:cutting/arris/cabbage"


class Port(object):
    """假的引擎口：mymod:jade_knife 只靠 common:knife 标签算刀，oldmod:bone_knife 只靠旧的 arris:knife 标签。"""

    def ready(self):
        return True

    def itemsOf(self, tag):
        return {"common:knife": ["mymod:jade_knife"], "arris:knife": ["oldmod:bone_knife"]}.get(tag, [])

    def tagsOf(self, name, aux=0):
        return {"mymod:jade_knife": ["common:knife"], "oldmod:bone_knife": ["arris:knife"]}.get(name, [])

    def blocksOf(self, tag):
        return []

    def blockTagsOf(self, name):
        return []

    def itemType(self, name, aux=0):
        return "sword"


def testTheCapabilityIsOnBothSides():
    assert "knife_query" in Events.SERVER_CAPABILITIES and "knife_query" in Events.CLIENT_CAPABILITIES
    assert SERVER.hasCapability("knife_query") and CLIENT.hasCapability("knife_query")


def testItIsFarmersDelightsOwnRule():
    ItemTags.setPort("server", Port())
    try:
        for ext in (SERVER, CLIENT):
            for name in list(Cutting.knifeList) + ["mymod:jade_knife", "oldmod:bone_knife"]:
                assert ext.isKnife(name) is True and Knives.isKnife(name), name
            for name in ("minecraft:iron_sword", "minecraft:iron_axe", "minecraft:stick", "mymod:other"):
                assert ext.isKnife(name) is False and not Knives.isKnife(name), name
            assert ext.recipes.toolFits(CABBAGE, "mymod:jade_knife") is ext.isKnife("mymod:jade_knife"), "toolFits 对刀切配方认的刀就是它"
    finally:
        ItemTags.setPort("server", None)


def testARegisteredKnifeCountsAtOnce():
    knives = list(Cutting.knifeList)
    try:
        assert SERVER.isKnife("mymod:shell_knife") is False
        assert SERVER.registerKnife("mymod:shell_knife")["ok"]
        assert SERVER.isKnife("mymod:shell_knife") is True and CLIENT.isKnife("mymod:shell_knife") is True
    finally:
        Cutting.knifeList[:] = knives


def testTheItemCanBeADictAPairOrANameAndAnythingElseIsFalse():
    knife = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1, "durability": 3}
    for item in (knife, ("arris:iron_knife", 0), ["arris:iron_knife", 0], "arris:iron_knife", u"arris:iron_knife", {"newItemName": "arris:iron_knife"}):
        assert SERVER.isKnife(item) is True, item
    for bad in (None, "", 3, [], {}, dict(knife, count=0), dict(knife, newAuxValue="0"), dict(knife, durability="?"), ("arris:iron_knife",),
                ("arris:iron_knife", "0"), {"a": 1}):
        assert SERVER.isKnife(bad) is False and CLIENT.isKnife(bad) is False, bad


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
