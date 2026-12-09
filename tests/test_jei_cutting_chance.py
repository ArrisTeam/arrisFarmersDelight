# -*- coding: utf-8 -*-
# runner: both
"""JEI 砧板页上有概率的产物（Compat/Jei/CuttingBoard.py；对照表 C-313）。

JE CuttingRecipeCategory（第 43–44、79–100、116–120 行）：概率不是 1 的产物格画另一种底纹（cutting_board.png 的 slotChance，18 × 18 的格子纹），
悬浮提示最后多一行金色的"%s%% 的概率"（jei.farmersdelight.chance，zh_cn.json / en_us.json 第 359 行；不到 1% 写 "<1"，其余 (int)(chance × 100)）。
这边：产物格是 jeiInputItemRender，平时不画底（$bgVisible 缺省 false）；有概率的那格把底（item_cell/bg/cell_classic）显出来、换成剪下来的
slotChance（rp/textures/ui/jeiFarmersDelight/slot_chance.png），悬浮文字后面加一行 §6 的那句——网易的 label 把单个 % 当占位吞掉，写 %%。
格子会被别的配方复用：没概率的那格每次都把底收起来。字按玩家的语言查（Client/Texts.fill），语言文件里没有时用代码里的中文。
"""
from __future__ import print_function

import io
import json
import os

import fdtest
import jeikit

jeikit.install()
Board = jeikit.load("CuttingBoard")
Cutting = fdtest.load("Shared.Data.Cutting")
JE_JEI = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "textures", "gui", "jei")
SLOT = os.path.join(fdtest.ROOT, "rp", "textures", "ui", "jeiFarmersDelight", "slot_chance.png")


def _page(item):
    data = Cutting.CuttingBoardDict[item]
    page = jeikit.Page()
    recipe = Board.CuttingBoardRecipe(None, page, {"recipe": {"output": data, "input": item, "inputs": [item]}}, 0, item)
    return recipe, page, data


def _cell(index):
    return Board.OUTPUT % (index + 1)


def testTheChanceIsWrittenLikeJava():
    assert Board.chancePercent(0.5) == "50" and Board.chancePercent(0.75) == "75" and Board.chancePercent(0.1) == "10"
    assert Board.chancePercent(0.29) == "29", "JE 的 float 0.29 × 100 是 29：double 的 28.999… 要先加一点余量"
    assert Board.chancePercent(0.005) == "<1" and Board.chancePercent(0.999) == "99"
    assert Board.chanceLine(None) is None and Board.chanceLine(1.0) is None, "没有概率（必给）的产物不加这一行"


def testAChanceOutputGetsTheChanceSlotAndAGoldLineInThePlayersLanguage():
    shown = {"zh_CN": u"10%%的概率", "en_US": u"10%% chance", None: u"10%%的概率"}
    for language, line in sorted(shown.items(), key=lambda pair: str(pair[0])):
        jeikit.useLanguage(language)
        recipe, page, data = _page(("arris:wild_onions", 0))
        recipe.OnCreate()
        chances = [entry.get("chance") for entry in data["itemList"]]
        assert chances == [None, None, 0.1], chances
        for index, chance in enumerate(chances):
            bg = page.controls[_cell(index) + "/item_cell/bg/cell_classic"]
            hover = page.hover(_cell(index))
            if chance is None:
                assert bg.visible is False and u"§6" not in hover, (language, index)
            else:
                assert bg.visible is True and bg.sprite == Board.CHANCE_SLOT, (language, index)
                assert hover.endswith(u"\n§6" + line), (language, hover)
        assert page.item(_cell(2)) == ("minecraft:lime_dye", 0)
    jeikit.useLanguage(None)


def testAReusedCellDropsTheChanceSlot():
    """翻页 / 换物品时配方控件会复用：先画有概率的，再在同一组控件上画没概率的，底要收起来、那一行要没有。"""
    recipe, page, _data = _page(("arris:wild_rice", 0))
    recipe.OnCreate()
    assert page.controls[_cell(1) + "/item_cell/bg/cell_classic"].visible is True
    plain = Board.CuttingBoardRecipe(None, page, {"recipe": {"output": {"itemList": [{"itemName": "arris:cabbage_leaf", "count": 2},
                                                                                     {"itemName": "arris:cabbage_leaf", "count": 1}],
                                                                        "tool": ["arris:iron_knife"]},
                                                             "input": ("arris:cabbage", 0)}}, 0, ("arris:cabbage", 0))
    plain.OnCreate()
    assert page.controls[_cell(1) + "/item_cell/bg/cell_classic"].visible is False and u"§6" not in page.hover(_cell(1))


def testTheGridCallbackDrawsTheSameAsOnCreate():
    first, page, _data = _page(("minecraft:gravel", 0))
    first.OnCreate()
    created = dict((path, (c.item, c.visible, c.sprite, c.bag, c.text)) for path, c in page.controls.items())
    again, page2, _data = _page(("minecraft:gravel", 0))
    again.OnGridChanged("/bg/stack_panel/output_panel/grid")
    assert dict((path, (c.item, c.visible, c.sprite, c.bag, c.text)) for path, c in page2.controls.items()) == created


def testTheWordsAreJavas():
    """jei.farmersdelight.chance 两个语言文件里照 JE（zh_cn.json / en_us.json 第 359 行），只是 Java 的 %1$s 这边写 Python 的 %s；代码里的中文和中文的语言文件一样。"""
    ours = dict((language, jeikit.langFile(language + ".lang")[Board.CHANCE[0]]) for language in ("zh_CN", "en_US"))
    assert ours == {"zh_CN": u"%s%%的概率", "en_US": u"%s%% chance"} and jeikit._u(Board.CHANCE[1]) == ours["zh_CN"], ours
    lang = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "assets", "farmersdelight", "lang")
    if not os.path.isdir(lang):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    for language, file in (("zh_CN", "zh_cn.json"), ("en_US", "en_us.json")):
        with io.open(os.path.join(lang, file), encoding="utf-8") as handle:
            text = handle.read()
        assert json.loads(text)[Board.CHANCE[0]].replace(u"%1$s", u"%s") == ours[language], language
        assert u'"jei.farmersdelight.chance"' in text.splitlines()[358], "第 359 行"


def testTheChanceSlotIsJavasPicture():
    assert os.path.isfile(SLOT)
    try:
        from PIL import Image
    except ImportError:
        print("跳过：这个解释器没有 Pillow")
        return
    ours = Image.open(SLOT).convert("RGBA")
    assert ours.size == (18, 18)
    if not os.path.isdir(JE_JEI):
        print("跳过：没有 JE 的资源（.refs/FarmersDelight）")
        return
    je = Image.open(os.path.join(JE_JEI, "cutting_board.png")).convert("RGBA").crop((18, 58, 36, 76))
    gray = (198, 198, 198, 255)
    for y in range(18):
        for x in range(18):
            want = je.getpixel((x, y))
            assert ours.getpixel((x, y)) == ((0, 0, 0, 0) if want == gray else want), (x, y)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
