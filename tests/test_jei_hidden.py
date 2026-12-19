# -*- coding: utf-8 -*-
# runner: both
"""只用来显示的物品从 JEI 里强制藏起来（Compat/Jei/Hidden）：
- 正好是行为包里不进创造栏的物品——两种蘑菇菌落在砧板上、手上画的平面物品，蛋煎到一半的三档小图标；以后再加一件也要进名单；
- 按物品名登（不分特殊值），再登一遍没关系；旧版 arrisJei 没有 addForceHiddenItems 就不登、不出错；
- 下游经 ext.registerFlatDisplay 登记的显示用物品不归这里：它可能拿一件玩家拿得到的物品来显示，藏不藏由下游自己定。
界面就绪时和说明页、堆肥页一起登（JeiClient._extras），在 test_jei_pages_selftest 里连着自检跑。
"""
from __future__ import print_function

import io
import json
import os

import jeikit
import fdtest

jeikit.install()
Hidden = jeikit.load("Hidden")


def _outsideTheMenu():
    """行为包里写着不进创造栏的物品。"""
    found = set()
    for folder in ("netease_items_beh", "items"):
        for name in sorted(os.listdir(os.path.join(fdtest.BP, folder))):
            if name.endswith(".json"):
                with io.open(os.path.join(fdtest.BP, folder, name), encoding="utf-8") as handle:
                    description = json.load(handle)["minecraft:item"]["description"]
                if description.get("register_to_create_menu") is False:
                    found.add(description["identifier"])
    return found


def testHiddenAreExactlyTheItemsOutsideTheCreativeMenu():
    assert set(Hidden.ITEMS) == _outsideTheMenu() and len(Hidden.ITEMS) == 5, sorted(set(Hidden.ITEMS) ^ _outsideTheMenu())
    Flat, Egg = fdtest.load("Shared.Data.FlatBlockItems"), fdtest.load("Shared.Rules.EggLook")
    assert set(Hidden.ITEMS) == set(Flat.ShownAs.values()) | set(Egg.ITEMS)


def testTheyAreHiddenByNameAndTwiceIsTheSame():
    registry = jeikit.Jei()
    assert Hidden.register(registry) == 5 and registry.hiddenNames == set(Hidden.ITEMS)
    assert Hidden.register(registry) == 5 and registry.hiddenNames == set(Hidden.ITEMS)
    assert all(registry.isForceHidden((name, aux)) for name in Hidden.ITEMS for aux in (0, 3)) and not registry.isForceHidden(("arris:fried_egg", 0))


def testAnOldArrisJeiWithoutTheMethodIsLeftAlone():
    assert Hidden.register(object()) == 0


def testWhatADownstreamModRegistersIsNotHidden():
    Flat, ext = fdtest.load("Shared.Data.FlatBlockItems"), fdtest.load("Api.ExtensionApi.Facade").getExtensionApi("client")
    kept = dict(Flat.ShownAs)
    try:
        assert ext.registerFlatDisplay("x:apple_block", "minecraft:apple")["ok"]
        registry = jeikit.Jei()
        assert Hidden.register(registry) == 5 and not registry.isForceHidden(("minecraft:apple", 0))
    finally:
        Flat.ShownAs.clear()
        Flat.ShownAs.update(kept)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
