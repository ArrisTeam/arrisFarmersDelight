# -*- coding: utf-8 -*-
# runner: both
"""JE 的 PlaceableItem（FD 1.3.4 ModItems.java）：悬停提示多一行深灰斜体的"可放置"（tooltip.farmersdelight.placeable，
TextUtils.PLACEABLE = DARK_GRAY + ITALIC）。JE 里用它登记的是三种派和六种盛宴（对照表 C-013、B-200、C-268）。

这边：派是物品，提示写在物品 JSON 的 netease:customtips；盛宴的整份是方块物品（stage0 的方块，见 test_feast_stacks），
提示写在方块 JSON 的 netease:custom_tips（官方文档：与自定义物品中的 netease:customtips 作用相同，值是一段字）。
别的阶段和空盘不是玩家拿得到的物品，不写。字照 JE 的 zh_cn.json（第 276 行），§8 = 深灰、§o = 斜体。
表写在这里；旁边有 JE 的源码（.refs/FarmersDelight）时，再从 ModItems.java 里 new PlaceableItem(ModBlocks.<方块>…) 推一遍、和表对账，
字也和 zh_cn.json 对一遍。游戏里引擎读回来是什么（GetItemBasicInfo 的 customTips）：Server/Debug/McdkTipsTest。
"""
from __future__ import print_function

import io
import json
import os
import re

import blockkit
import fdtest
import jefood

PLACEABLE = u"§8§o可放置"
JE_ROOT = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main")
JE_ITEMS = os.path.join(JE_ROOT, "java", "vectorwing", "farmersdelight", "common", "registry", "ModItems.java")
JE_ZH = os.path.join(JE_ROOT, "resources", "assets", "farmersdelight", "lang", "zh_cn.json")
FEASTS = ("roast_chicken_block", "stuffed_pumpkin_block", "honey_glazed_ham_block", "shepherds_pie_block", "gleaming_salad_block",
          "rice_roll_medley_block")
# JE 用 PlaceableItem 登记的物品（注册名）-> 这边的 (种类, 名字)：派是物品 arris:<派>_item，盛宴是整份的方块 arris:<盛宴>_stage0
PLACEABLE_ITEMS = {"apple_pie": ("item", "apple_pie_item"), "sweet_berry_cheesecake": ("item", "sweet_berry_cheesecake_item"),
                   "chocolate_pie": ("item", "chocolate_pie_item")}
PLACEABLE_ITEMS.update((feast, ("block", "arris:%s_stage0" % feast)) for feast in FEASTS)
# 别的方块里写 custom_tips 的：厨锅（空锅的悬停写"空"，对照表 C-270；字由 tests/test_pot_item.testAnEmptyPotSaysEmptyLikeJava 管）
OTHER_BLOCK_TIPS = ("arris:cooking_pot",)


def _tipOf(kind, name):
    if kind == "item":
        return (jefood.beh(name).get("netease:customtips") or {}).get("value")
    return (blockkit.components(name).get("netease:custom_tips") or {}).get("value")


def testEveryPlaceableItemSaysSoLikeJava():
    wrong = ["%s（%s %s）：%r" % (je, kind, name, _tipOf(kind, name)) for je, (kind, name) in sorted(PLACEABLE_ITEMS.items())
             if _tipOf(kind, name) != PLACEABLE]
    assert not wrong, "应为 %r：\n%s" % (PLACEABLE, "\n".join(wrong))


def testTheBlockTipIsWrittenOnlyOnTheWholeFeast():
    """custom_tips 是方块物品的悬停提示：盛宴只有整份是玩家拿得到的物品，别的阶段、空盘都不写；别的方块只有 OTHER_BLOCK_TIPS 里的写（厨锅）；
    写的格式和派的一样（一个 value）。"""
    written = sorted(identifier for identifier, (components, _description) in blockkit.blockDefinitions().items()
                     if "netease:custom_tips" in components)
    assert written == sorted(OTHER_BLOCK_TIPS + tuple(name for kind, name in PLACEABLE_ITEMS.values() if kind == "block")), written
    for identifier in written:
        assert sorted(blockkit.components(identifier)["netease:custom_tips"]) == ["value"], identifier
        assert "netease:customtips" not in blockkit.components(identifier), "方块的组件名是 custom_tips（物品的才是 customtips）"


def _read(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def testTheTableAndTheWordsAreJavasOwn():
    if not os.path.isfile(JE_ITEMS):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    found = re.findall(r'register\w*\(\s*"(\w+)"\s*,\s*\(\)\s*->\s*new PlaceableItem\(', _read(JE_ITEMS))
    assert sorted(found) == sorted(PLACEABLE_ITEMS), found
    with io.open(JE_ZH, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    assert lines[275].strip() == u'"tooltip.farmersdelight.placeable": "可放置",', "zh_cn.json 第 276 行"
    assert json.loads(_read(JE_ZH))["tooltip.farmersdelight.placeable"] == PLACEABLE[4:]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
