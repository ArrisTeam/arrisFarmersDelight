# -*- coding: utf-8 -*-
# runner: both
"""砧板上被切的东西是什么材质、破坏 / 被敲时什么声音、配方自带的切声（Shared/Rules/CutMaterials.py；对照表 C-227–C-230、B-172）。

JE 的 CuttingBoardBlockEntity.playProcessingSound（java:152-168）：配方写了 sound 就放它（1.0 / 1.0）-> 剪刀 -> 刀 0.8 -> 被切的是方块物品就放
那个方块自己的破坏声（1.0 / 0.8）-> 木头的破坏声。方块的声音类型在原版 1.20.1 的 Blocks.java（门、活板门、压力板、按钮跟 BlockSetType，告示牌、
栅栏门跟 WoodType，悬挂式告示牌跟 WoodType.hangingSignSoundType）和 FD 的 ModBlocks（篮子、橱柜）里；基岩版的同名原版方块在 blocks.json
里写的 sound 和它对得上，破坏 / 被敲的声音名是原版 sounds.json 的 block_sounds 里那一项的 break / hit。本机有原版资源包时拿这两个文件当答案核，
有 .refs（JE 的源码）时核"FD 配方里写了 sound 的是哪几条"。
"""
from __future__ import print_function

import glob
import io
import json
import os
import re

import fdtest

Materials = fdtest.load("Shared.Rules.CutMaterials")
Sounds = fdtest.load("Shared.Rules.BoardSounds")
Table = fdtest.load("Shared.Data.Cutting")
Station = fdtest.load("Shared.Rules.CuttingStation")
Cutting = fdtest.load("Shared.Rules.HandsOn.Cutting")

JE_RECIPES = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "generated", "resources", "data", "farmersdelight", "recipes")
VANILLA_SOUNDS = fdtest.vanilla("sounds.json")
VANILLA_BLOCKS = fdtest.vanilla("blocks.json")
# 物品名 -> 基岩版原版的方块名（不一样的只有告示牌：放下去是 *_standing_sign，橡木的叫 standing_sign、深色橡木的叫 darkoak_standing_sign）
SIGN_BLOCKS = {"minecraft:oak_sign": "standing_sign", "minecraft:dark_oak_sign": "darkoak_standing_sign"}


def _json(path):
    with io.open(path, encoding="utf-8-sig") as handle:
        return json.loads(re.sub(r"//[^\n]*", "", handle.read()))


def _vanillaBlock(itemName):
    """物品名 -> 基岩版原版放下去的方块名（blocks.json 的键）。"""
    if itemName in SIGN_BLOCKS:
        return SIGN_BLOCKS[itemName]
    short = itemName.split(":")[1]
    if short.endswith("_sign") and not short.endswith("_hanging_sign"):
        return short[:-len("_sign")] + "_standing_sign"
    return short


def _cutByTool():
    """CuttingBoardDict 里不是刀切、不是削皮、不是剪刀的那些：(物品名, 产物名单, 是不是方块物品)。"""
    found = []
    for (name, _aux), recipe in sorted(Table.CuttingBoardDict.items()):
        if Station.strokeOf(recipe) in (Cutting.TOOL_CUT, Cutting.TOOL_STRIP, Cutting.TOOL_SNIP):
            continue
        yields = [entry["itemName"] for entry in recipe["itemList"]]
        found.append((name, yields, not name.endswith(("_boat", "_raft", "_minecart"))))
    return found


def testEveryMaterialsBreakAndHitAreTheVanillaBlockSoundsOwn():
    """BREAK / HIT 照原版 sounds.json：block_sounds[材质].events 的 break / hit 的声音名。"""
    assert sorted(Materials.BREAK) == sorted(Materials.HIT) == sorted(Materials.MATERIALS)
    if VANILLA_SOUNDS is None:
        print("（本机没有原版资源包：只核了表的键）")
        return
    blockSounds = _json(VANILLA_SOUNDS)["block_sounds"]
    for material in Materials.MATERIALS:
        events = blockSounds[material]["events"]
        assert events["break"]["sound"] == Materials.BREAK[material], material
        assert events["hit"]["sound"] == Materials.HIT[material], material


def testEveryCuttableBlockItemSoundsLikeItsOwnBlockInTheVanillaPack():
    """被切的是方块物品：材质 = 它的方块在 blocks.json 里写的 sound（基岩版原版的拿原版的，本包的篮子、橱柜拿本包 rp/blocks.json 的——
    那边由 tests/test_block_sounds.py 对着 JE 的 ModBlocks 核过）。竹 / 樱花 / 下界木家具、悬挂式告示牌、紫水晶块、深板岩、下界砖块、
    两种篮子原来都按名字猜成了木头、石头或布（C-228–C-230）。"""
    own = _json(os.path.join(fdtest.ROOT, "rp", "blocks.json"))
    vanilla = _json(VANILLA_BLOCKS) if VANILLA_BLOCKS else None
    checked = 0
    for name, yields, block in _cutByTool():
        if not block:
            continue
        material = Materials.materialOf(name, yields, True)
        assert material in Materials.MATERIALS, name
        if name.startswith("arris:"):
            expected = (own.get(name) or {}).get("sound")
        elif vanilla is not None:
            expected = (vanilla.get(_vanillaBlock(name)) or {}).get("sound")
        else:
            continue
        if expected is None:                     # 原版 blocks.json 没写 sound 的（石英块以外的少数，比如砖块）：缺省，不比
            continue
        assert material == expected, (name, material, expected)
        checked += 1
    assert checked >= (90 if vanilla is not None else 13), checked


def testTheBoatsAndMinecartsTakeTheMaterialOfTheFirstBlockTheyComeApartInto():
    """不是方块物品（船、筏、矿车）：JE 的 material() 看产物里第一件方块物品（BoardBehavior:1489-1500）——运输船是箱子的木头，竹筏是竹板，
    漏斗矿车是漏斗（金属），TNT 矿车是 TNT（草）；船、筏、矿车本身跳过。"""
    expect = {"minecraft:oak_chest_boat": "wood", "minecraft:cherry_chest_boat": "wood", "minecraft:bamboo_chest_raft": "wood",
              "minecraft:cherry_boat": "cherry_wood", "minecraft:bamboo_raft": "bamboo_wood", "minecraft:chest_minecart": "wood",
              "minecraft:hopper_minecart": "metal", "minecraft:tnt_minecart": "grass", "minecraft:oak_boat": "wood"}
    found = dict((name, Materials.materialOf(name, yields, False)) for name, yields, block in _cutByTool() if not block)
    for name, material in expect.items():
        assert found.get(name) == material, (name, found.get(name), material)
    assert Materials.materialOf("x:thing", ["minecraft:gravel"], False) == "gravel" and Materials.materialOf("x:thing", [], False) == "wood"


def testOnlyTheMinecartsCarryARecipeSoundBesidesStripping():
    """FD 1.3.4 写了 sound 的配方 25 条：削皮 21 条 item.axe.strip（本包按 stroke 是 strip 认）、拆矿车 4 条 block.metal.break
    （动力矿车基岩版没有）。block.metal.break 在 JE 用的就是 dig/stone1-4（原版 1.20.1 sounds.json），基岩版 dig.stone 同，FD 给 1.0 / 1.0。"""
    assert Materials.RECIPE_SOUNDS == dict((name, ("dig.stone", 1.0, 1.0)) for name in
                                           ("minecraft:chest_minecart", "minecraft:hopper_minecart", "minecraft:tnt_minecart"))
    if not os.path.isdir(JE_RECIPES):
        print("（没有 .refs：FD 配方里的 sound 没核）")
        return
    sounds = {}
    for path in glob.glob(os.path.join(JE_RECIPES, "*", "*.json")):
        recipe = _json(path)
        if recipe.get("type") == "farmersdelight:cutting" and recipe.get("sound"):
            for ingredient in recipe["ingredients"]:
                for option in ingredient if isinstance(ingredient, list) else [ingredient]:
                    sounds[option.get("item") or "#" + option.get("tag", "")] = recipe["sound"]
    metal = sorted(name for name, sound in sounds.items() if sound == "minecraft:block.metal.break")
    assert metal == ["minecraft:chest_minecart", "minecraft:furnace_minecart", "minecraft:hopper_minecart", "minecraft:tnt_minecart"], metal
    assert sorted(set(sounds.values())) == ["minecraft:block.metal.break", "minecraft:item.axe.strip"], sounds
    assert len(sounds) == 25, len(sounds)
    for name, sound in sounds.items():
        recipe = Table.CuttingBoardDict.get((name, 0))
        if recipe is None:
            continue                              # 动力矿车：基岩版没有（C-220）
        if sound == "minecraft:item.axe.strip":
            assert Station.strokeOf(recipe) == Cutting.TOOL_STRIP, name
        else:
            assert Materials.recipeSound(name) == ("dig.stone", 1.0, 1.0), name


def testTheProcessingSoundPutsTheRecipesOwnFirst():
    """playProcessingSound：配方自带的声音排在剪刀、刀、方块的破坏声前面；矿车拆出来不是方块物品，原来落到木头的破坏声 1.0 / 0.8。"""
    for cart in Materials.RECIPE_SOUNDS:
        assert Sounds.processed("minecraft:iron_hoe", cart, [], Cutting.TOOL_PRY, False) == ("dig.stone", 1.0, 1.0), cart
    assert Sounds.processed("minecraft:iron_axe", "arris:basket", ["arris:canvas", "minecraft:bamboo"], Cutting.TOOL_CHOP, True) == \
        ("break.bamboo_wood", 1.0, 0.8), "竹篮是方块物品：它自己的声音（BAMBOO_WOOD），不看产物里的帆布"
    assert Sounds.processed("minecraft:iron_axe", "minecraft:bamboo_door", ["minecraft:bamboo_planks"], Cutting.TOOL_CHOP, False) == \
        ("break.bamboo_wood", 1.0, 0.8), "门在基岩版的物品类型不是 block，JE 里是方块物品（DoubleHighBlockItem）"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
