# -*- coding: utf-8 -*-
# runner: both
"""JEI 的物品说明页（Compat/Jei/IngredientInfo；对照表 C-316，JE JEIPlugin.java:52-68）：新的 arrisJei（INGREDIENT_INFO）上照 JE 登 16 次——
面团、草秆、火腿、烟熏火腿、五把刀各一页（火腿两件同一句、五把刀同一句），七种野生作物各和它的作物共用一页；字是 JE 的 11 个键，
两份语言文件照 JE zh_cn.json / en_us.json 的原文（.refs 里有 JE 的源码时逐字对，JE 的换行写成反斜杠加 n）；物品都是包里真有的；旧版 arrisJei 上什么都不登。
"""
from __future__ import print_function

import io
import json
import os

import jeikit
import fdtest

jeikit.install()
Info = jeikit.load("IngredientInfo")
JE_LANG = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "lang")
KEYS = ("dough", "straw", "knife", "ham", "wild_cabbages", "wild_beetroots", "wild_carrots", "wild_onions", "wild_potatoes", "wild_tomatoes",
        "wild_rice")
FOLDERS = ("items", "netease_items_beh", "netease_blocks")


def _defined():
    """包里定义的物品 / 方块名。"""
    names = set()
    for folder in FOLDERS:
        for name in os.listdir(os.path.join(fdtest.BP, folder)):
            if name.endswith(".json"):
                with io.open(os.path.join(fdtest.BP, folder, name), encoding="utf-8") as handle:
                    body = json.load(handle)
                for value in body.values():
                    identifier = isinstance(value, dict) and (value.get("description") or {}).get("identifier")
                    if identifier:
                        names.add(identifier)
    return names


def testSixteenPagesLikeJavas():
    registry = jeikit.Jei("INGREDIENT_INFO")
    assert Info.register(registry) is True
    pages = [(items, texts) for items, texts in registry.info]
    assert len(pages) == 16, len(pages)
    keys = [texts for _items, texts in pages]
    assert all(len(texts) == 1 and texts[0].startswith(Info.KEY) for texts in keys)
    assert sorted(set(texts[0][len(Info.KEY):] for texts in keys)) == sorted(KEYS), "11 个键"
    single = dict((items[0], texts[0]) for items, texts in pages if len(items) == 1)
    assert [single[name] for name in Info.KNIVES] == [Info.KEY + "knife"] * 5, "五把刀各一页、同一句"
    assert single["arris:ham"] == single["arris:smoked_ham"] == Info.KEY + "ham"
    groups = dict((texts[0], items) for items, texts in pages if len(items) > 1)
    assert groups[Info.KEY + "wild_cabbages"] == ("arris:wild_cabbages", "arris:cabbage", "arris:cabbage_leaf")
    assert groups[Info.KEY + "wild_rice"] == ("arris:wild_rice", "arris:rice", "arris:rice_panicle")
    assert len(groups) == 7
    Info.register(registry)
    assert len(registry.info) == 16, "再登一遍：一模一样的只记一次"
    names = _defined()
    missing = [name for items, _texts in pages for name in items if name.startswith("arris:") and name not in names]
    assert not missing, missing


def testAnOldArrisJeiGetsNothing():
    registry = jeikit.Jei()
    assert Info.register(registry) is False and registry.info == []


def testBothLanguageFilesHaveJavasWords():
    zh, en = jeikit.langFile("zh_CN.lang"), jeikit.langFile("en_US.lang")
    for key in KEYS:
        assert zh.get(Info.KEY + key) and en.get(Info.KEY + key), key
        assert u"\uff1a" not in zh[Info.KEY + key], "给玩家看的字不用全角冒号"
    if not os.path.isdir(JE_LANG):
        print("跳过逐字对：没有 .refs/FarmersDelight")
        return
    for name, mine in (("zh_cn.json", zh), ("en_us.json", en)):
        with io.open(os.path.join(JE_LANG, name), encoding="utf-8") as handle:
            je = json.load(handle)
        for key in KEYS:
            assert mine[Info.KEY + key].replace(u"\\n", u"\n") == je[Info.KEY + key], (name, key)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
