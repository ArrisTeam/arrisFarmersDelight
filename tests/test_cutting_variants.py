# -*- coding: utf-8 -*-
# runner: both
"""同一样原料按工具分几条砧板配方（JE 的砧板按"原料 + 工具"认配方：CuttingBoardBlockEntity.getMatchingRecipe）。

末地乐事拿刀把末影珍珠切成珍珠粒，末影乐事拿圆石把它砸成末影碎片：两条原料一样、工具不同。
- 新接口登记第二条：工具和已有的哪一条都不重就收，放进 CuttingVariantDict（契约表 CuttingBoardDict 照旧只放第一条，下游按它读）；
  工具重了照旧 input_taken（两条都是刀切的、列着同一件工具、要求同一种物品类型、一条刀切另一条列着刀）；
- 切的时候按工具挑（CuttingStation.recipeForTool / BoardStation.Env.recipeFor）：候选里第一条工具对得上的；只问"切不切得了"的照旧是第一条；
- ext.recipes：findRecipe 不给工具照旧答第一条，给了 tool 答这把工具切的那条；findRecipes 答全部几条；getRecipeById / getRecipesOfType / toolFits
  认第二条起的 ID；同 ID 再登记就地换；删掉第一条由第二条顶上（契约表里总是现在的第一条）；
- JEI、食谱书每条都列（第二条起的书页键后面接 "@配方 ID"）。
经典右键和设备接口按工具挑的那一下在 test_classic_cutting_board.py / test_devices_board.py，表同步在 test_table_sync.py。
"""
from __future__ import print_function

import copy
import sys
import types

import fdtest

Facade = fdtest.load("Api.ExtensionApi.Facade")
Tables = fdtest.load("Api.ExtensionApi.RecipeTables")
Legacy = fdtest.load("Api.LegacyModAttr")
Cutting = fdtest.load("Shared.Data.Cutting")
Station = fdtest.load("Shared.Rules.CuttingStation")
CuttingRecipes = fdtest.load("Shared.Rules.CuttingRecipes")
Board = fdtest.load("Shared.Rules.BoardStation")
Books = fdtest.load("Shared.Rules.StationBooks")
Knives = fdtest.load("Shared.Rules.Knives")
SERVER, CLIENT = Facade.getExtensionApi("server").recipes, Facade.getExtensionApi("client").recipes
PEARL = ("minecraft:ender_pearl", 0)
KNIFE_ID, STONE_ID = "ends_delight:cutting/ender_pearl", "endersdelight:cutting/ender_pearl"
GRAIN, SHARD = "ends_delight:ender_pearl_grain", "endersdelight:ender_shard"
STONES = ["minecraft:cobblestone", "minecraft:mossy_cobblestone", "minecraft:cobbled_deepslate"]


class Sandbox(object):
    """进去时记下砧板的三张表和登记过的 ID，出来时原样放回（就地改，对象不换）。"""

    def __enter__(self):
        self.saved = [(table, copy.copy(table)) for table in (Cutting.CuttingBoardDict, Cutting.CuttingTagDict)]
        self.variants = dict((key, list(entries)) for key, entries in Cutting.CuttingVariantDict.items())
        self.ids = [(store, dict(store)) for store in (Tables._ids["cutting"], Tables._keys["cutting"])]
        return self

    def __exit__(self, *exc):
        for table, saved in self.saved + self.ids:
            table.clear()
            table.update(saved)
        Cutting.CuttingVariantDict.clear()
        Cutting.CuttingVariantDict.update(self.variants)
        Board.invalidate()
        return False


def _knifeCut(recipeId=KNIFE_ID, count=4):
    return SERVER.createBuilder(recipeId, "cutting").ingredient(PEARL[0]).tool("knife").output(GRAIN, count).register()


def _stoneCut(recipeId=STONE_ID, source=PEARL[0], stones=STONES, count=2):
    return SERVER.registerFromJson({"type": "farmersdelight:cutting", "ingredients": [{"item": source}],
                                    "tool": [{"item": name} for name in stones], "result": [{"item": SHARD, "count": count}]}, recipeId)


def _item(name, aux=0):
    return {"newItemName": name, "newAuxValue": aux, "count": 1}


def testASecondRecipeWithAnotherToolIsKeptBesideTheFirstAndTheContractTableKeepsTheFirst():
    with Sandbox():
        assert _knifeCut()["ok"]
        answer = _stoneCut()
        assert answer == {"ok": True, "error": None, "id": STONE_ID}, answer
        first = Cutting.CuttingBoardDict[PEARL]
        assert first["id"] == KNIFE_ID and first["tool"] is Cutting.knifeList, "契约表里照旧是第一条（下游按它读）"
        assert Legacy.ArrisFarmersDelightObtain("CuttingBoardDict")[PEARL] is first
        assert [entry["id"] for entry in Cutting.CuttingVariantDict[PEARL]] == [STONE_ID]
        assert Cutting.CuttingVariantDict[PEARL][0]["tool"] == STONES and Cutting.CuttingVariantDict[PEARL][0]["itemList"] == [{"itemName": SHARD, "count": 2}]
        view = SERVER.getRecipeById(STONE_ID)
        assert view == {"id": STONE_ID, "type": "farmersdelight:cutting", "ingredients": [{"item": PEARL[0]}],
                        "tool": [{"item": name} for name in STONES], "result": [{"item": SHARD, "count": 2}]}, view
        ids = [one["id"] for one in SERVER.getRecipesOfType("cutting")]
        assert len(ids) == len(set(ids)) and ids.index(STONE_ID) == ids.index(KNIFE_ID) + 1, "同一样原料第一条在前、紧接着第二条"
        assert CLIENT.getRecipeById(STONE_ID)["id"] == STONE_ID, "单机两端共用一份表：客户端按同一个 ID 查到"


def testOverlappingToolsAreStillInputTaken():
    with Sandbox():
        assert _knifeCut()["ok"] and _stoneCut()["ok"]
        for recipeId, tool in (("mymod:cutting/pearl_knife", "knife"), ("mymod:cutting/pearl_iron", [{"item": "arris:iron_knife"}])):
            answer = SERVER.registerFromJson({"type": "farmersdelight:cutting", "ingredients": [{"item": PEARL[0]}],
                                              "tool": tool if isinstance(tool, list) else {"type": "farmersdelight:tool_action", "action": "knife_dig"},
                                              "result": [{"item": "a:b"}]}, recipeId)
            assert answer["error"] == "input_taken" and answer["by"] == KNIFE_ID, (recipeId, answer)
        answer = _stoneCut("mymod:cutting/pearl_stone", stones=["minecraft:mossy_cobblestone"])
        assert answer["error"] == "input_taken" and answer["by"] == STONE_ID, "列着同一件工具"
        log = SERVER.registerFromJson({"type": "farmersdelight:cutting", "ingredients": [{"item": "minecraft:oak_log"}],
                                       "tool": [{"item": "minecraft:iron_axe"}], "result": [{"item": "a:b"}]}, "mymod:cutting/oak")
        assert log["error"] == "input_taken" and log["by"] == "farmersdelight:cutting/minecraft/oak_log", "斧头削皮的配方列着铁斧"
        shears = SERVER.createBuilder("mymod:cutting/oak_snip", "cutting").ingredient("minecraft:oak_log").tool("shears").output("a:b").register()
        assert shears["ok"], "原木拿剪刀：和斧头不重，第二条"
        assert len(Cutting.CuttingVariantDict[("minecraft:oak_log", 0)]) == 1 and len(Cutting.CuttingVariantDict[PEARL]) == 1


def testTheOverlapRule():
    knife, axe = {"tool": Cutting.knifeList}, {"tool": Cutting.axeList, "item_type": "axe"}
    stones, listedKnife = {"tool": ["minecraft:cobblestone"]}, {"tool": ["arris:iron_knife"]}
    otherKnife = {"tool": ["mymod:jade_knife"]}
    isKnife = lambda name: name in Cutting.knifeList or name == "mymod:jade_knife"
    assert CuttingRecipes.overlaps(knife, dict(knife), isKnife) and CuttingRecipes.overlaps(knife, listedKnife, isKnife)
    assert CuttingRecipes.overlaps(knife, otherKnife, isKnife) and CuttingRecipes.overlaps(otherKnife, knife, isKnife), "刀切的认任何刀"
    assert CuttingRecipes.overlaps(axe, {"tool": ["mymod:hatchet"], "item_type": "axe"}, isKnife), "要求同一种物品类型"
    assert not CuttingRecipes.overlaps(knife, stones, isKnife) and not CuttingRecipes.overlaps(stones, axe, isKnife)
    assert not CuttingRecipes.overlaps(knife, axe, isKnife), "JE 的原木要斧头削，刀不行：不重"


def testFindRecipeAnswersTheFirstWithoutAToolAndTheToolsOneWithIt():
    with Sandbox():
        assert _knifeCut()["ok"] and _stoneCut()["ok"]
        for recipes in (SERVER, CLIENT):
            assert recipes.findRecipe("cutting", PEARL[0])["id"] == KNIFE_ID, "不给工具：第一条（原来的含义）"
            assert recipes.findRecipe("cutting", PEARL[0], 0, "minecraft:cobblestone")["id"] == STONE_ID
            assert recipes.findRecipe("cutting", PEARL[0], tool=_item("minecraft:cobbled_deepslate"))["id"] == STONE_ID
            assert recipes.findRecipe("cutting", PEARL[0], tool=("arris:iron_knife", 0))["id"] == KNIFE_ID
            assert recipes.findRecipe("cutting", PEARL[0], tool="minecraft:stick") is None, "这把工具一条都切不了"
            assert recipes.findRecipe("cutting", PEARL[0], tool=dict(_item("minecraft:cobblestone"), count=0)) is None, "不是一件物品"
            assert [view["id"] for view in recipes.findRecipes("cutting", PEARL[0])] == [KNIFE_ID, STONE_ID]
            assert recipes.findRecipes("cutting", "minecraft:stick") == [] and recipes.findRecipes("cooking", PEARL[0]) == []
            assert [view["id"] for view in recipes.findRecipes("campfire_cooking", "minecraft:beef")] == ["farmersdelight:campfire_cooking/minecraft/beef"]
            assert recipes.findRecipe("campfire_cooking", "minecraft:beef", tool="minecraft:stick")["result"] == "minecraft:cooked_beef", "营火不看工具"
            assert recipes.toolFits(STONE_ID, "minecraft:cobblestone") and not recipes.toolFits(STONE_ID, "arris:iron_knife")
            assert recipes.toolFits(KNIFE_ID, "arris:iron_knife") and not recipes.toolFits(KNIFE_ID, "minecraft:cobblestone")
        assert SERVER.findRecipe("cutting", "arris:cabbage")["id"] == "farmersdelight:cutting/arris/cabbage", "只有一条的照旧"


def testTheBoardsRulesPickTheRecipeByTheTool():
    with Sandbox():
        assert _knifeCut()["ok"] and _stoneCut()["ok"]
        isKnife = Knives.isKnife
        assert Station.recipeOf(PEARL) is Cutting.CuttingBoardDict[PEARL] and Station.recipeKeyOf(PEARL) == PEARL
        assert Station.recipeForTool(PEARL, "minecraft:cobblestone", "block", isKnife) is Cutting.CuttingVariantDict[PEARL][0]
        assert Station.recipeForTool(PEARL, "arris:iron_knife", "sword", isKnife) is Cutting.CuttingBoardDict[PEARL]
        assert Station.recipeForTool(PEARL, "minecraft:stick", "", isKnife) is None
        env = Board.Env(isKnife, lambda item: "block" if item.get("newItemName", "").endswith("stone") else "")
        pearl, stone = _item(PEARL[0]), _item("minecraft:cobblestone")
        assert env.cuttable(pearl) and env.cutsWith(pearl, stone) and env.recipeFor(pearl, stone) is Cutting.CuttingVariantDict[PEARL][0]
        assert env.isToolItem(stone) and env.isTool(stone, pearl), "圆石是这件东西的工具：托盘里亮、拿着点板是切"
        assert env.toolSlot(pearl, [None, _item("minecraft:stick"), stone], -1, None) == ("inv", 2), "背包里第一个切得了的"
        assert not env.cutsWith(_item("arris:cabbage"), stone), "别的原料不认圆石"


def testOverridingKeepsThePlaceAndRemovingTheFirstPromotesTheNext():
    with Sandbox():
        assert _knifeCut()["ok"] and _stoneCut()["ok"]
        assert _stoneCut(count=3)["ok"] and Cutting.CuttingVariantDict[PEARL][0]["itemList"] == [{"itemName": SHARD, "count": 3}], "同 ID 再登记：就地换"
        assert _knifeCut(count=5)["ok"] and Cutting.CuttingBoardDict[PEARL]["itemList"] == [{"itemName": GRAIN, "count": 5}], "第一条还是第一条"
        assert SERVER.removeRecipe(KNIFE_ID)["ok"]
        assert Cutting.CuttingBoardDict[PEARL]["id"] == STONE_ID and PEARL not in Cutting.CuttingVariantDict, "第二条顶上去，空了的键删掉"
        assert SERVER.getRecipeById(STONE_ID)["id"] == STONE_ID and SERVER.getRecipeById(KNIFE_ID) is None
        assert SERVER.findRecipe("cutting", PEARL[0])["id"] == STONE_ID and Station.recipeOf(PEARL)["id"] == STONE_ID
        assert _knifeCut()["ok"] and [entry["id"] for entry in Cutting.CuttingVariantDict[PEARL]] == [KNIFE_ID], "再登记回来排在后面"
        assert SERVER.removeRecipe(KNIFE_ID)["ok"] and PEARL not in Cutting.CuttingVariantDict and Cutting.CuttingBoardDict[PEARL]["id"] == STONE_ID
        assert SERVER.removeRecipe(KNIFE_ID)["error"] == "not_found"


def testARecipeThatChangesItsInputLeavesTheOldPlace():
    with Sandbox():
        assert _knifeCut()["ok"] and _stoneCut()["ok"]
        assert _stoneCut(source="minecraft:chorus_fruit")["ok"]
        assert PEARL not in Cutting.CuttingVariantDict and Cutting.CuttingBoardDict[("minecraft:chorus_fruit", 0)]["id"] == STONE_ID
        assert SERVER.findRecipes("cutting", PEARL[0])[0]["id"] == KNIFE_ID and len(SERVER.findRecipes("cutting", PEARL[0])) == 1
        assert _stoneCut()["ok"] and ("minecraft:chorus_fruit", 0) not in Cutting.CuttingBoardDict, "挪回来：原来那里删掉"
        assert SERVER.removeRecipe(KNIFE_ID)["ok"] and SERVER.removeRecipe(STONE_ID)["ok"] and PEARL not in Cutting.CuttingBoardDict


def _jei():
    engine = types.ModuleType(fdtest.SCRIPTS + ".Client.Engine")
    game = type("Game", (object,), {"GetChinese": staticmethod(lambda key: key)})
    engine.compFactory = type("Factory", (object,), {"CreateGame": staticmethod(lambda target: game())})()
    engine.levelId = "level"
    engine.clientApi = type("ClientApi", (object,), {"ImportModule": staticmethod(lambda path: None)})
    sys.modules.setdefault(engine.__name__, engine)
    return fdtest.load("Compat.Jei.CuttingBoard")


def testJeiAndTheBookListEveryRecipe():
    with Sandbox():
        assert _knifeCut()["ok"] and _stoneCut()["ok"]
        records = [recipe for inputs, recipe in _jei().records() if inputs == [PEARL]]
        assert records == [Cutting.CuttingBoardDict[PEARL], Cutting.CuttingVariantDict[PEARL][0]], "JEI：一条一条记录，按原料查用途两条都在"
        pages = dict((page["key"], page) for page in Books.boardPages())
        first, second = pages["c:minecraft:ender_pearl:0"], pages["c:minecraft:ender_pearl:0@" + STONE_ID]
        assert first["kind"] == "knife" and second["kind"] == "tools" and second["ways"] == [[[PEARL], [(name, 0) for name in STONES]]]
        assert second["item"]["newItemName"] == SHARD and Books.boardCurrent([], _item(PEARL[0])) == "c:minecraft:ender_pearl:0"
        assert "minecraft:cobblestone" in Board._tools()[0], "工具表认第二条起的工具"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
