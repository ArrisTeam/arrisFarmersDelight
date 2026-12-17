# -*- coding: utf-8 -*-
# runner: py3
"""合成配方 JSON（bp/recipes）的静态检查：引擎读法的坑 + 本包的约定。

引擎怎么读（Strata 知识库 kb/engine/bp/08_recipes/RECIPE_ENGINE.md §7，反汇编核实 + 实测）：
- 无序配方（recipe_shapeless）的 result 写成数组时只认第一个（日志 unsupported multiple output types for result list in
  shapeless），多出来的退还物直接丢掉；只有有序配方（recipe_shaped）会把数组里其余的东西合成时一起给（原版蛋糕退 3 个桶）。
  所以无序配方的剩余物由服务端补还（Server/CraftReturns.py 在 CraftItemOutputChangeServerEvent 里读合成格，对上
  tools/gen_crafts.py 生成的 Shared/Data/CraftReturns.py），有序配方把容器写进 result 数组；两条路不能叠（会还两遍）。
  Shared/Data/Food.py 的 shapedRecipeContainerDict 是给下游包按成品名登记的旧接口，本包留在里面的条目必须和生成的表一致。
- 本包 min_engine_version 新于 1.19.22：有序配方的 key、熔炉配方的 input 写 count 整份作废；熔炉配方的 input / output 写
  count / data 也不生效（de99ed7 修过一次）。
- pattern 超过 3x3 整份作废；key 里没用到的键无害，pattern 里没定义的字符当空格，容易写错，这里查严。
- tags 里每个字符串都建一个标签桶，引擎不查认不认识（LOADING.md §3）：写错的、空串都是一个没有容器用的桶，配方白建一份，
  所以只许写这种配方引擎真用的标签（ENGINE_TAGS）。
本包的约定：文件名 arris_<名>.json 对应标识符 arris:<名>；配方里用到的 arris: 物品 / 方块必须在包里有定义；
原版物品写现在的名字，不写扁平化以前靠附加值分的老名字（minecraft:wooden_slab 这种）。
"""
from __future__ import print_function

import json
import os
import re
import subprocess
import sys

import fdtest
from recipekit import RECIPES, SPLIT_NAMES, itemNamesOf, loadRecipes, packIdentifiers, readText, resultsOf, vanillaItems

Food = fdtest.load("Shared.Data.Food")
Remainders = fdtest.load("Shared.Data.Remainders")
Tags = fdtest.load("Shared.Data.Tags")
CraftReturns = fdtest.load("Shared.Data.CraftReturns").CraftReturns

FURNACE_TAGS = ("furnace", "blast_furnace", "smoker", "campfire", "soul_campfire")
ARRIS_ID = re.compile(r'"(arris:[a-z0-9_]+)"')
# 每种配方引擎真用的标签（Strata 知识库 kb/engine/bp/08_recipes/types/shaped_shapeless.md §9、furnace.md、smithing.md）：
# 有序 / 无序配方是工作台和背包、切石机、制图台，再加方块的自定义工作台标签（_customTableTags）；熔炉类五种炉子；锻造台；
# deprecated 是原版用来停用同名旧配方的，没有容器用它
CRAFTING_TAGS = ("crafting_table", "stonecutter", "cartography_table", "deprecated")
ENGINE_TAGS = {"shaped": CRAFTING_TAGS, "shapeless": CRAFTING_TAGS, "furnace": FURNACE_TAGS + ("deprecated",),
               "transform": ("smithing_table",)}
TABLE_COMPONENTS = ("minecraft:crafting_table", "netease:block_crafting_table")


def testFileNamesAndIdentifiersMatch():
    seen = {}
    for name, (_kind, body) in loadRecipes().items():
        assert name.startswith("arris_"), name
        identifier = body["description"]["identifier"]
        assert identifier == "arris:" + name[len("arris_"):-len(".json")], "%s 的标识符是 %s" % (name, identifier)
        assert identifier not in seen, "%s 和 %s 标识符重复" % (name, seen.get(identifier))
        seen[identifier] = name


def testShapelessRecipesCannotReturnExtras():
    # 无序配方 result 数组里多出来的东西引擎不给：剩余物由服务端按 CraftReturns 表补还
    for name, (kind, body) in loadRecipes().items():
        if kind == "shapeless":
            assert len(resultsOf(body)) == 1, "%s 是无序配方，result 里第二项起会被引擎丢掉" % name


def testInputsCarryNoCountOrData():
    for name, (kind, body) in loadRecipes().items():
        if kind == "shaped":
            for char, entry in body["key"].items():
                assert "count" not in entry, "%s 的 key %s 写了 count，新引擎整份作废" % (name, char)
        if kind == "furnace":
            for side in ("input", "output"):
                assert set(body[side]) == {"item"}, "%s 的熔炉 %s 只许写 item" % (name, side)


def testShapedPatternsAndKeysAgree():
    for name, (kind, body) in loadRecipes().items():
        if kind != "shaped":
            continue
        pattern, key = body["pattern"], body["key"]
        assert 1 <= len(pattern) <= 3 and all(isinstance(row, str) and 1 <= len(row) <= 3 for row in pattern), name
        used = set("".join(pattern)) - {" "}
        assert used == set(key), "%s 的 pattern 用了 %s，key 定义了 %s" % (name, sorted(used), sorted(key))


def _customTableTags():
    """本包方块的自定义工作台标签（minecraft:crafting_table / netease:block_crafting_table 组件的 crafting_tags）：有序、无序配方也可以写。"""
    found = set()

    def walk(value):
        if isinstance(value, dict):
            for key, inner in value.items():
                if key in TABLE_COMPONENTS and isinstance(inner, dict):
                    found.update(inner.get("crafting_tags") or ())
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)
    for root, _dirs, files in os.walk(os.path.join(fdtest.BP, "netease_blocks")):
        for name in files:
            if name.endswith(".json"):
                walk(json.loads(readText(os.path.join(root, name))))
    return found


def testTagsAreOnesTheEngineUses():
    """tags 是不重复、不为空的字符串数组，每个都是这种配方引擎真用的标签：arris_rice.json 原来多写了一个空串（2026-12-17 改掉，全部配方里只有它）。"""
    custom = _customTableTags()
    for name, (kind, body) in loadRecipes().items():
        tags = body.get("tags")
        assert isinstance(tags, list) and tags, "%s：tags 要写成非空数组（空的引擎一份都不建）" % name
        assert len(tags) == len(set(tags)), "%s 的 tags 有重复：%s" % (name, tags)
        allowed = set(ENGINE_TAGS[kind]) | (custom if kind in ("shaped", "shapeless") else set())
        unknown = [tag for tag in tags if tag not in allowed]
        assert not unknown, "%s 是 %s 配方，tags 里的 %r 引擎不用" % (name, kind, unknown)


def testFurnaceTagsAreFurnaces():
    for name, (kind, body) in loadRecipes().items():
        if kind == "furnace":
            assert body["tags"] and set(body["tags"]) <= set(FURNACE_TAGS), "%s: %s" % (name, body["tags"])
            # JE 的 campfire_cooking 营火和灵魂营火都能用，原版 Bedrock 的食物配方也是 campfire + soul_campfire 一起写
            assert ("campfire" in body["tags"]) == ("soul_campfire" in body["tags"]), "%s: %s" % (name, body["tags"])


def testPackItemsExist():
    known = packIdentifiers()
    for name in sorted(os.listdir(RECIPES)):
        for item in set(ARRIS_ID.findall(readText(os.path.join(RECIPES, name)))):
            own = "arris:" + name[len("arris_"):-len(".json")]
            assert item in known or item == own, "%s 用到的 %s 包里没有定义" % (name, item)


def testVanillaItemsUseTodaysNames():
    """原版物品写现在的名字：扁平化以前的老名字（SPLIT_NAMES，一个名字靠附加值分几样）3.10 的原版里已经没有了，只剩引擎的别名表认。
    六种木头的橱柜原来写 minecraft:wooden_slab + 附加值（2026-12-17：金合欢木那份解锁了，配方书里搜「橱柜」也搜不到），照 JE 改成 minecraft:acacia_slab 这样的名字。
    装着游戏时再对一遍本机最新的创造目录：原料和解锁条件里的原版物品都在里面（成品不比：迷之炖菜不在创造目录里）。"""
    names, stale, missing = vanillaItems(), [], []
    for name, (kind, body) in loadRecipes().items():
        inputs, results = itemNamesOf(kind, body)
        stale += [(name, item) for item in inputs + results if item in SPLIT_NAMES]
        missing += [(name, item) for item in inputs if names is not None and item.startswith("minecraft:") and item not in names]
    assert not stale, "原版已经拆开的老名字：%s" % stale
    if names is None:
        print("跳过和创造目录的比对：本机没有游戏目录")
        return
    assert len(names) > 1000 and "minecraft:acacia_slab" in names and not SPLIT_NAMES & names, sorted(SPLIT_NAMES & names)
    assert not missing, "本机最新游戏的创造目录里没有：%s" % missing


def testTheReturnsTableIsUpToDateWithTheRecipes():
    tool = os.path.join(fdtest.ROOT, "tools", "gen_crafts.py")
    code = subprocess.call([sys.executable, tool, "--check"])
    assert code == 0, "合成配方改了：py -3 tools/gen_crafts.py 重新生成 Shared/Data/CraftReturns.py 和 Server/Debug/CraftCases.py"


def _members(option):
    """表里一格的选项 -> 词表里的静态成员（物品名就是它自己）。"""
    if not option.startswith("#"):
        return (option,)
    return tuple(Tags.ITEM_TAGS.get(option[1:]) or Tags.VANILLA_TAGS[option[1:]])


def _cells(body):
    """无序配方 JSON 一格一个选项（物品名或 "#标签"），count 展开成几格。"""
    cells = []
    for entry in body["ingredients"]:
        cells += [("#" + entry["tag"]) if "tag" in entry else entry["item"]] * entry.get("count", 1)
    return cells


def testTheReturnsTableOnlyHoldsShapelessRecipes():
    recipes = loadRecipes()
    for result, entries in CraftReturns.items():
        for entry in entries:
            kind, body = recipes[entry["source"]]
            assert kind == "shapeless" and resultsOf(body) == [(result, entry["count"])], entry["source"]
            assert sorted(entry["slots"]) == sorted(_cells(body)), entry["source"]
            leaves = [member for option in entry["slots"] for member in _members(option) if Remainders.craftRemainderOf(member)]
            assert leaves or entry["keeps"], "%s 做完不会还东西，不该进表" % entry["source"]
            assert set(entry["keeps"]) <= set(entry["slots"]), entry["source"]


def testLegacyContainerDictAgreesWithTheReturnsTable():
    # 留在旧字典里的本包成品：它的每条配方都是无序的、都只还这一种容器一个，一份的个数 = perCraft
    makers = {}
    for name, (kind, body) in loadRecipes().items():
        if kind != "furnace":
            makers.setdefault(resultsOf(body)[0][0], []).append((name, kind, resultsOf(body)))
    assert Food.shapedRecipeContainerDict, "表不能空：linkage 的 Interface / Obtain 对空容器返回 False"
    for item, container in Food.shapedRecipeContainerDict.items():
        assert makers.get(item), "%s 在 shapedRecipeContainerDict 里，却没有配方做它" % item
        for name, kind, results in makers[item]:
            assert kind == "shapeless" and len(results) == 1, "%s 不是只出一样东西的无序配方" % name
            assert results[0][1] == container.get("perCraft", 1), "%s 一次出 %d 个，perCraft 是 %s" % (
                name, results[0][1], container.get("perCraft", 1))
        entries = CraftReturns.get(item) or []
        assert sorted(entry["source"] for entry in entries) == sorted(name for name, _kind, _results in makers[item]), item
        for entry in entries:
            leaving = [option for option in entry["slots"] if any(Remainders.craftRemainderOf(m) for m in _members(option))]
            back = set(Remainders.craftRemainderOf(m) for option in leaving for m in _members(option)) - {None}
            assert len(leaving) == 1 and back == {container["itemName"]}, "%s 按 JE 还 %s，旧字典写的是 %s" % (
                entry["source"], back, container["itemName"])


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
