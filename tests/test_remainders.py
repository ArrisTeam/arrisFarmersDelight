# -*- coding: utf-8 -*-
# runner: both
"""原料用掉以后剩下的容器（Shared/Data/Remainders.py）对 JE（对照表 B-073）：工作台 / 砧板 / 厨锅都按 CRAFT（JE 物品自带的合成剩余物），
厨锅另按 POT_OVERRIDES（JE CookingPotBlockEntity.INGREDIENT_REMAINDER_OVERRIDES）。

有 .refs 时逐条和 JE 的源码对：ModItems 里 bowlFoodItem（剩碗）、drinkItem（剩玻璃瓶）、写了 craftRemainder(Items.X) 的物品，
加上原版 1.20.1 带合成剩余物的五样（Items.java：奶桶 / 水桶 / 岩浆桶剩桶，蜂蜜瓶、龙息剩玻璃瓶）；没有 .refs 时只看闪亮沙拉那一条（复核 R 查出来漏了）。
"""
from __future__ import print_function

import io
import os
import re

import fdtest

Remainders = fdtest.load("Shared.Data.Remainders")

JAVA = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "java", "vectorwing", "farmersdelight", "common")
MOD_ITEMS = os.path.join(JAVA, "registry", "ModItems.java")
COOKING_POT = os.path.join(JAVA, "block", "entity", "CookingPotBlockEntity.java")
BUCKET, BOWL, BOTTLE = "minecraft:bucket", "minecraft:bowl", "minecraft:glass_bottle"
# 原版 1.20.1 自带合成剩余物的物品（Items.java 里写了 craftRemainder 的）
VANILLA = {"minecraft:milk_bucket": BUCKET, "minecraft:water_bucket": BUCKET, "minecraft:lava_bucket": BUCKET,
           "minecraft:honey_bottle": BOTTLE, "minecraft:dragon_breath": BOTTLE}
# JE 名字和这边不一样的（JE 的 beef_stew 这边叫 cookbeef_stew）
RENAMED = {"beef_stew": "cookbeef_stew"}
REGISTER = re.compile(r'register\w*\(\s*"(\w+)"\s*,\s*\(\)\s*->\s*(.*?)\);\s*$', re.S | re.M)
ITEMS = {"BOWL": BOWL, "GLASS_BOTTLE": BOTTLE, "BUCKET": BUCKET}


def _read(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def javaRemainders():
    """ModItems 里每样带合成剩余物的物品：{arris:名字: 剩下什么}。"""
    found = {}
    for name, body in REGISTER.findall(_read(MOD_ITEMS)):
        explicit = re.search(r"craftRemainder\(Items\.(\w+)\)", body)
        if explicit:
            left = ITEMS[explicit.group(1)]
        elif "bowlFoodItem(" in body:
            left = BOWL
        elif "drinkItem()" in body:
            left = BOTTLE
        else:
            continue
        found["arris:" + RENAMED.get(name, name)] = left
    return found


def testTheGleamingSaladLeavesItsBowl():
    # B-073：JE 的闪亮沙拉是 bowlFoodItem（用掉剩碗），原来表里漏了
    assert Remainders.craftRemainderOf("arris:gleaming_salad") == BOWL
    assert Remainders.potRemainderOf("arris:gleaming_salad") == BOWL


def testTheCraftTableIsJavasCraftRemainders():
    if not os.path.isfile(MOD_ITEMS):
        print("跳过：没有 JE 的源码")
        return
    java = javaRemainders()
    assert len(java) >= 30, "ModItems 里认出来的太少，多半是这条用例的找法坏了：%r" % sorted(java)
    want = dict(VANILLA, **java)
    assert Remainders.CRAFT == want, "多 %r，缺 %r" % (sorted(set(Remainders.CRAFT.items()) - set(want.items())),
                                                    sorted(set(want.items()) - set(Remainders.CRAFT.items())))


def testThePotOverridesAreJavas():
    if not os.path.isfile(COOKING_POT):
        print("跳过：没有 JE 的源码")
        return
    source = _read(COOKING_POT)
    block = source[source.index("INGREDIENT_REMAINDER_OVERRIDES = Map.ofEntries("):]
    block = block[:block.index(");")]
    java = dict(("minecraft:" + item.lower(), ITEMS[left]) for item, left in re.findall(r"entry\(Items\.(\w+),\s*Items\.(\w+)\)", block))
    assert len(java) == 14 and Remainders.POT_OVERRIDES == java, sorted(set(java.items()) ^ set(Remainders.POT_OVERRIDES.items()))


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
