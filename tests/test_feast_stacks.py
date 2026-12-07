# -*- coding: utf-8 -*-
# runner: both
"""六种盛宴的整份物品只能叠 1 个，对照 JE（FD 1.3.4 的 ModItems）。

JE：烤鸡、填馅南瓜、蜜汁火腿、牧羊人派、闪亮沙拉、寿司拼盘（rice_roll_medley）的物品都是
PlaceableItem(ModBlocks.<盛宴>, basicItem().stacksTo(1))。
这边一种盛宴是几个方块（stage0 = 整份 … 空盘 leftover），玩家拿到手的整份就是 stage0 的方块物品：只有它进创造栏，工作台配方、
厨锅的成品和它自己的战利品表给的都是它；别的阶段和空盘不进创造栏，拆了只掉碗（骨头、骨粉）或什么都不掉，
所以 minecraft:max_stack_size 只写在 stage0 上。
表写在这里；旁边有 JE 的源码（.refs/FarmersDelight）时，再从 ModBlocks.java（用 feastProperties() 的是盛宴）和 ModItems.java
（stacksTo(n)，没写是 64）重新推一遍，和表对账。
"""
from __future__ import print_function

import glob
import io
import json
import os
import re

import blockkit
import fdtest

JE_REGISTRY = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "java", "vectorwing", "farmersdelight", "common",
                           "registry")
# JE 盛宴的注册名 -> 物品的堆叠上限
JE_STACKS = {"roast_chicken_block": 1, "stuffed_pumpkin_block": 1, "honey_glazed_ham_block": 1, "shepherds_pie_block": 1,
             "gleaming_salad_block": 1, "rice_roll_medley_block": 1}


def _whole(name):
    """整份盛宴（玩家拿到的那个物品）：arris:<JE 注册名>_stage0。"""
    return "arris:%s_stage0" % name


def _feastOf(item):
    """方块 / 物品名属于哪种盛宴（各阶段、空盘都算）：JE 的注册名；不是盛宴给 None。"""
    for name in JE_STACKS:
        if item.startswith("arris:%s_" % name):
            return name
    return None


def _readJson(path):
    with io.open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def testEveryWholeFeastStacksToOneLikeJava():
    wrong = []
    for name, stack in sorted(JE_STACKS.items()):
        found = blockkit.components(_whole(name)).get("minecraft:max_stack_size")
        if found != {"value": stack}:
            wrong.append("%s：%r，应为 %r（JE %s 的 stacksTo(%d)）" % (_whole(name), found, {"value": stack}, name, stack))
    assert not wrong, "\n".join(wrong)


def testOnlyTheWholeFeastIsInTheCreativeMenu():
    definitions = blockkit.blockDefinitions()
    for name in JE_STACKS:
        blocks = sorted(identifier for identifier in definitions if _feastOf(identifier) == name)
        assert _whole(name) in blocks and len(blocks) > 1, (name, blocks)
        for identifier in blocks:
            description = definitions[identifier][1]
            whole = identifier == _whole(name)
            assert bool(description.get("register_to_creative_menu")) == whole, identifier
            assert description["category"] == ("arris_farmers_delight" if whole else "none"), identifier


def testRecipesAndLootGiveOnlyTheWholeFeast():
    """做出来的（工作台配方、厨锅）是 stage0；整份拆下来掉 stage0 自己，别的阶段和空盘拆了不掉哪种盛宴的方块。"""
    made = []
    for path in glob.glob(os.path.join(fdtest.BP, "recipes", "*.json")):
        for recipe in _readJson(path).values():
            if isinstance(recipe, dict) and "result" in recipe:
                results = recipe["result"] if isinstance(recipe["result"], list) else [recipe["result"]]
                made += [result["item"] for result in results if isinstance(result, dict) and "item" in result]
    made += [recipe["CookResult"][0] for recipe in fdtest.load("Shared.Data.CookingPotRecipes").CookingPotRecipeList]
    feasts = [item for item in made if _feastOf(item)]
    assert sorted(set(_feastOf(item) for item in feasts)) == sorted(JE_STACKS), feasts
    assert all(item == _whole(_feastOf(item)) for item in feasts), feasts
    for identifier, (components, _description) in sorted(blockkit.blockDefinitions().items()):
        name = _feastOf(identifier)
        if name is None:
            continue
        table = _readJson(os.path.join(fdtest.BP, components["minecraft:loot"]["table"]))
        dropped = [entry.get("name") for pool in table.get("pools", []) for entry in pool["entries"]]
        if identifier == _whole(name):
            assert dropped == [identifier], (identifier, dropped)
        else:
            assert not [item for item in dropped if item and _feastOf(item)], (identifier, dropped)


def _read(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def _javaStacks():
    """{JE 盛宴的注册名: 物品的堆叠上限}：盛宴是 ModBlocks.java 里用 feastProperties() 的方块，堆叠是 ModItems.java 里同名物品的 stacksTo。"""
    feasts = set()
    for chunk in _read(os.path.join(JE_REGISTRY, "ModBlocks.java")).split("BLOCKS.register(")[1:]:
        chunk = chunk.split("public static")[0]
        if "feastProperties()" in chunk:
            feasts.add(re.match(r'\s*"(\w+)"', chunk).group(1))
    stacks = {}
    for chunk in _read(os.path.join(JE_REGISTRY, "ModItems.java")).split("public static final RegistryObject<Item>")[1:]:
        name = re.search(r'register\w*\(\s*"(\w+)"', chunk)
        if name and name.group(1) in feasts:
            stack = re.search(r"stacksTo\((\d+)\)", chunk)
            stacks[name.group(1)] = int(stack.group(1)) if stack else 64
    assert set(stacks) == feasts, (sorted(feasts), sorted(stacks))
    return stacks


def testTheTableIsJavasOwn():
    if not os.path.isdir(JE_REGISTRY):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    assert _javaStacks() == JE_STACKS, _javaStacks()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
