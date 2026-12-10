# -*- coding: utf-8 -*-
# runner: both
"""野生作物做迷之炖菜（对照表 A-092）：JE 的六种野生作物是小花（WildCropBlock extends FlowerBlock，ModBlocks.java:296-307），
原版的迷之炖菜配方（#minecraft:small_flowers + 红、棕蘑菇 + 碗）认它们：卷心菜力量 6 秒、洋葱抗火 6 秒、番茄中毒 10 秒、胡萝卜挖掘疲劳 6 秒、
土豆反胃 8 秒、甜菜水下呼吸 8 秒。基岩的迷之炖菜按附加值写死 13 种效果（SuspiciousStewItem::applyStewEffect，Strata 反编译），
原版配方按花给附加值：能对上效果的只有三种——洋葱 = 绒球葱的 7（抗火）、番茄 = 铃兰的 4（中毒）、土豆 = 闭合的眼眸花的 12（反胃）；
力量、挖掘疲劳、水下呼吸没有对应的附加值，那三种不做（docs/ARCHITECTURE.md「和 JE 的出入」）。时长是引擎按附加值给的，和 JE 的不一样。
"""
from __future__ import print_function

import io
import json
import os
import re

import fdtest

RECIPES = os.path.join(fdtest.BP, "recipes")
MOD_BLOCKS = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "java", "vectorwing", "farmersdelight", "common", "registry",
                          "ModBlocks.java")
STEW = "minecraft:suspicious_stew"
# 野生作物 -> (JE 的效果, 原版配方里给同一种效果的花)；花为 None 的基岩没有对应的附加值
WILD = {
    "wild_cabbages": ("DAMAGE_BOOST", None),
    "wild_onions": ("FIRE_RESISTANCE", "allium"),                  # JE 1.20.1 Blocks.ALLIUM：FIRE_RESISTANCE
    "wild_tomatoes": ("POISON", "lily_of_the_valley"),             # Blocks.LILY_OF_THE_VALLEY：POISON
    "wild_carrots": ("DIG_SLOWDOWN", None),
    "wild_potatoes": ("CONFUSION", "closed_eyeblossom"),           # 1.20.1 没有眼眸花；基岩 / JE 1.21 的闭合的眼眸花给反胃（没在游戏里量）
    "wild_beetroots": ("WATER_BREATHING", None),
}


def _json(path):
    with io.open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def _ours():
    """本包做迷之炖菜的配方：{野生作物: (原料名的集合, 成品的附加值)}。"""
    found = {}
    for name in sorted(os.listdir(RECIPES)):
        body = _json(os.path.join(RECIPES, name)).get("minecraft:recipe_shapeless")
        result = body and (body["result"][0] if isinstance(body["result"], list) else body["result"])
        if not body or result.get("item") != STEW:
            continue
        items = set(entry["item"] for entry in body["ingredients"])
        crops = [item for item in items if item.startswith("arris:")]
        assert len(crops) == 1 and name == "arris_suspicious_stew_from_%s.json" % crops[0][len("arris:"):], name
        assert body["tags"] == ["crafting_table"] and result.get("count", 1) == 1, name
        found[crops[0][len("arris:"):]] = (items, result["data"])
    return found


def testThreeWildCropsMakeTheStewOfTheFlowerWithTheSameEffect():
    ours = _ours()
    assert sorted(ours) == sorted(crop for crop, (_effect, flower) in WILD.items() if flower), "只做对得上附加值的那三种"
    for crop, (items, _data) in ours.items():
        assert items == {"minecraft:brown_mushroom", "minecraft:red_mushroom", "minecraft:bowl", "arris:" + crop}, crop
    rp = fdtest.vanilla()
    if rp is None:
        print("跳过和原版配方的比对：本机没有游戏目录")
        return
    vanilla = rp.replace("/resource_packs/", "/behavior_packs/") + "/recipes"
    for crop, (_items, data) in ours.items():
        flower = WILD[crop][1]
        body = _json(os.path.join(vanilla, "suspicious_stew_from_%s.json" % flower))["minecraft:recipe_shapeless"]
        assert [entry["item"] for entry in body["ingredients"]][:3] == ["minecraft:brown_mushroom", "minecraft:red_mushroom", "minecraft:bowl"]
        assert body["ingredients"][3]["item"] == "minecraft:" + flower and body["result"]["item"] == STEW
        assert data == body["result"]["data"], "%s 的迷之炖菜照原版%s的附加值 %s" % (crop, flower, body["result"]["data"])


def testTheEffectsAreJavas():
    if not os.path.isfile(MOD_BLOCKS):
        print("跳过：没有 JE 的源码")
        return
    with io.open(MOD_BLOCKS, encoding="utf-8") as handle:
        source = handle.read()
    java = dict(re.findall(r'register\("(wild_\w+)",\s*\(\) -> new WildCropBlock\(MobEffects\.(\w+),', source))
    assert java == dict((crop, effect) for crop, (effect, _flower) in WILD.items()), java


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
