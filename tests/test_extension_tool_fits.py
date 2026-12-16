# -*- coding: utf-8 -*-
# runner: both
"""ext.recipes.toolFits(recipeId, item)（能力 cutting_tool_check，两端）：这件东西能不能当这条砧板配方的工具，和砧板自己判的同一条规则
（Shared/Rules/CuttingStation.fitsTool）——配方列出的工具、要求的物品类型（引擎的 itemType，Shared/Rules/ItemTags.typeOf 经两端的引擎口问）、
刀切的配方另认任何刀（knifeList，带 arris:knife / common:knife 标签的）。配方不是砧板配方、不存在、删了，给的不是一件物品，都是 False，不抛。
女仆走过去之前拿它挑身上哪件工具切得了（空砧板时 board.cut 的 simulate 先回 empty，试不了刀）。
"""
from __future__ import print_function

import fdtest

Facade = fdtest.load("Api.ExtensionApi.Facade")
Cutting = fdtest.load("Shared.Data.Cutting")
ItemTags = fdtest.load("Shared.Rules.ItemTags")
TagPort = fdtest.load("Shared.Rules.TagPort")
SERVER, CLIENT = Facade.getExtensionApi("server").recipes, Facade.getExtensionApi("client").recipes
CABBAGE, OAK = "farmersdelight:cutting/arris/cabbage", "farmersdelight:cutting/minecraft/oak_log"


class Port(object):
    """假的引擎口：jade_knife 只靠标签 common:knife 算刀，copper_hatchet 是别的模组的斧头（引擎的 itemType 是 axe）。"""

    def __init__(self):
        self.typeAsks = 0

    def ready(self):
        return True

    def itemsOf(self, tag):
        return ["mymod:jade_knife"] if tag == "common:knife" else []

    def tagsOf(self, name, aux=0):
        return ["common:knife"] if name == "mymod:jade_knife" else []

    def blocksOf(self, tag):
        return []

    def blockTagsOf(self, name):
        return []

    def itemType(self, name, aux=0):
        self.typeAsks += 1
        return {"mymod:copper_hatchet": "axe", "mymod:jade_knife": "sword", "minecraft:iron_sword": "sword"}.get(name)


class Ported(object):
    def __enter__(self):
        self.port = Port()
        ItemTags.setPort("server", self.port)
        return self.port

    def __exit__(self, *exc):
        ItemTags.setPort("server", None)
        return False


def testTheBoardsOwnRuleDecides():
    with Ported():
        for recipes in (SERVER, CLIENT):
            assert recipes.toolFits(CABBAGE, "arris:iron_knife") is True, "knifeList 里的刀"
            assert recipes.toolFits(CABBAGE, "mymod:jade_knife") is True, "只靠 common:knife 标签的刀"
            assert recipes.toolFits(CABBAGE, "minecraft:iron_sword") is False, "剑不是刀"
            assert recipes.toolFits(OAK, "minecraft:iron_axe") is True, "配方列出的工具"
            assert recipes.toolFits(OAK, "mymod:copper_hatchet") is True, "要求的物品类型（引擎说它是 axe）"
            assert recipes.toolFits(OAK, "arris:iron_knife") is False, "原木要斧头削，刀不行（JE 一样）"


def testARegisteredKnifeFitsEveryKnifeRecipe():
    knives = list(Cutting.knifeList)
    try:
        assert SERVER.toolFits(CABBAGE, "mymod:bone_knife") is False
        Facade.getExtensionApi("server").registerKnife("mymod:bone_knife")
        assert SERVER.toolFits(CABBAGE, "mymod:bone_knife") is True and CLIENT.toolFits(CABBAGE, "mymod:bone_knife") is True
    finally:
        Cutting.knifeList[:] = knives


def testTheItemCanBeADictAPairOrAName():
    for item in ({"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1, "durability": 3}, ("arris:iron_knife", 0), ["arris:iron_knife", 0],
                 "arris:iron_knife", u"arris:iron_knife"):
        assert SERVER.toolFits(CABBAGE, item) is True, item
        assert SERVER.toolFits(u"farmersdelight:cutting/arris/cabbage", item) is True


def testADictIsCheckedTheWayTheDevicesCheckTheirItem():
    """审计 2026-12-16 第 14 条：物品字典和 ext.devices 的 item 用同一套查法（DeviceCalls.validItem）：count 0、aux 不是整数（[] 也不当 0）、
    耐久 / 附魔写错的不算一件物品（board.cut 拿它会回 bad_args），答 False；原来对 count 0、newAuxValue=[] 的刀答 True。"""
    knife = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1}
    for bad in (dict(knife, count=0), dict(knife, newAuxValue=[]), dict(knife, newAuxValue="0"), dict(knife, durability="?"),
                dict(knife, enchantData=[(17, "3")]), dict(knife, count=True)):
        for recipes in (SERVER, CLIENT):
            assert recipes.toolFits(CABBAGE, bad) is False, bad
    for good in (dict(knife, newAuxValue=None), {"newItemName": "arris:iron_knife"}, dict(knife, durability=0)):
        assert SERVER.toolFits(CABBAGE, good) is True, good


def testAnythingElseIsFalseNotAnException():
    for recipeId in ("farmersdelight:cooking/tomato_sauce", "farmersdelight:campfire_cooking/minecraft/beef", "mymod:cutting/nothing", "",
                     None, 3, ["x"], {"a": 1}):
        assert SERVER.toolFits(recipeId, "arris:iron_knife") is False, recipeId
    for item in (None, "", 3, {}, {"count": 1}, ("arris:iron_knife",), ("arris:iron_knife", "0"), {"newItemName": 3}):
        assert SERVER.toolFits(CABBAGE, item) is False, item


def testARemovedCuttingRecipeIsFalse():
    server = Facade.getExtensionApi("server")
    saved = dict(Cutting.CuttingBoardDict)
    try:
        assert server.recipes.createBuilder("mymod:cutting/tofu", "cutting").ingredient("mymod:tofu").output("mymod:tofu_cube", 4) \
            .tool("knife").register()["ok"]
        assert SERVER.toolFits("mymod:cutting/tofu", "arris:iron_knife") is True
        assert server.recipes.removeRecipe("mymod:cutting/tofu")["ok"]
        assert SERVER.toolFits("mymod:cutting/tofu", "arris:iron_knife") is False
    finally:
        Cutting.CuttingBoardDict.clear()
        Cutting.CuttingBoardDict.update(saved)


def testTheItemTypeComesFromTheEnginePortAndIsRemembered():
    with Ported() as port:
        assert ItemTags.typeOf("mymod:copper_hatchet") == "axe" and ItemTags.typeOf("mymod:copper_hatchet", 0) == "axe"
        assert port.typeAsks == 1, "答出来的记着"
        assert ItemTags.typeOf("mymod:unknown") is None and ItemTags.typeOf("mymod:unknown") is None and port.typeAsks == 3, "答不了的不记"
    assert ItemTags.typeOf("mymod:copper_hatchet") is None, "卸下口：记着的清掉，没有口答不了"


def testTheEnginePortReadsTheItemTypeFromTheBasicInfo():
    class Items(object):
        def GetItemBasicInfo(self, name, aux=0):
            return {"itemType": "axe", "maxStackSize": 1} if name == "mymod:copper_hatchet" else None

    port = TagPort.EnginePort(lambda: Items())
    assert port.itemType("mymod:copper_hatchet", 0) == "axe" and port.itemType("mymod:nothing", 0) is None
    assert TagPort.EnginePort(lambda: object()).itemType("x:y", 0) is None, "组件上没有这个接口：答不了"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
