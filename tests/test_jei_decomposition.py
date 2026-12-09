# -*- coding: utf-8 -*-
# runner: both
"""JEI 的"分解"分类：有机肥变沃土（Compat/Jei/Decomposition.py；界面定义 rp/ui/jei_farmers_delight.json 的 jeiDecompositionRecipe；对照表 C-314）。

对着 JE（JEIPlugin.java 第 40、48、77 行；category/DecompositionRecipeCategory.java）：分类名 jei.farmersdelight.decomposition（"分解"）、
图标沃土、一条配方有机肥 → 沃土（按沃土查来源、按有机肥查用途都是它：有机肥在 JE 里是这一类的催化剂）；页面 118 × 80，
有机肥在 (9, 26)、沃土在 (93, 26)、催化剂在 (64, 54)（格子底纹画在 (63, 53)），三个 11 × 11 的悬停区在 (40 / 53 / 67, 38)，
各一句（zh_cn.json / en_us.json 第 361–363 行）；催化剂是方块标签 farmersdelight:compost_activators 的成员换成物品、每秒轮一样。
假的 JEI 注册表和控件（tests/jeikit.py）。
"""
from __future__ import print_function

import io
import json
import os

import fdtest
import jeikit

jeikit.install()
Decomposition = jeikit.load("Decomposition")
Tags = fdtest.load("Shared.Data.Tags")
UI = os.path.join(fdtest.ROOT, "rp", "ui", "jei_farmers_delight.json")
JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src")
JE_TEXTURES = os.path.join(JE, "main", "resources", "assets", "farmersdelight", "textures", "gui", "jei")
JE_LANG = os.path.join(JE, "main", "resources", "assets", "farmersdelight", "lang")
TEXTURES = os.path.join(fdtest.ROOT, "rp", "textures", "ui", "jeiFarmersDelight")
# JE 页面上的位置（DecompositionRecipeCategory.setRecipe / draw / getTooltip）：物品格的左上角；这边的格子 18 × 18，物品画在里面 1 像素
JE_SLOTS = {"compost": (9, 26), "rich_soil": (93, 26), "accelerator": (64, 54)}
JE_TIPS = {"light": (40, 38), "fluid": (53, 38), "accelerators": (67, 38)}
# JE 的催化剂（方块标签展开，new ItemStack(方块)）换成这边的物品：有机肥、沃土耕地在这边是几个方块，画成玩家拿得到的那一个
JE_ACCELERATORS = ("minecraft:brown_mushroom", "minecraft:red_mushroom", "minecraft:podzol", "minecraft:mycelium", "arris:organic_compost_stage0",
                   "arris:rich_soil", "arris:rich_soil_farmland", "arris:brown_mushroom_colony", "arris:red_mushroom_colony")
WORDS = {
    "zh_CN": (u"分解", {"light": u"有日光时加快", "fluid": u"周围有水时加快", "accelerators": u"周围有以下催化物时加快"}),
    "en_US": (u"Decomposition", {"light": u"Sped up by sunlight", "fluid": u"Sped up by adjacent water",
                                 "accelerators": u"Sped up by adjacent activators (see below)"}),
}


def _u(text):
    return text.decode("utf-8") if isinstance(text, bytes) else text


def _register(language=None):
    jeikit.useLanguage(language)
    registry = jeikit.Registry()
    jeikit.current["registry"] = registry
    Decomposition.RegisterDecompositionRecipes()
    return registry


def testTheCategoryIsRegisteredWithItsOneRecipeByResultAndByTheCompost():
    registry = _register()
    (kind,) = registry.types
    assert kind[0] == "decomposition" and kind[1] == ("arris:rich_soil", 0) and _u(kind[2]) == u"分解", "图标照 JE 是沃土"
    assert kind[3] is Decomposition.DecompositionRecipe and kind[4] == "jei_farmers_delight.jeiDecompositionRecipe" and kind[5] == 78
    byResult = registry.byResult[("decomposition", ("arris:rich_soil", 0))]
    assert list(registry.byResult) == [("decomposition", ("arris:rich_soil", 0))]
    assert list(registry.byInput.items()) == [(("decomposition", ("arris:organic_compost_stage0", 0)), byResult)], \
        "按有机肥查用途是同一条（JE 里它是这一类的催化剂）"
    assert byResult == [{"recipe": {"input": ("arris:organic_compost_stage0", 0), "output": ("arris:rich_soil", 0)}}]
    jeikit.current["registry"] = None
    Decomposition.RegisterDecompositionRecipes()           # 没装 arrisJei：什么都不做，不出错


def testThePageShowsBothItemsTheThreeTipsAndTheAcceleratorsInTurn():
    for language, (title, tips) in sorted(WORDS.items()):
        registry = _register(language)
        assert _u(registry.types[0][2]) == title, language
        data = registry.byResult[("decomposition", ("arris:rich_soil", 0))][0]
        page = jeikit.Page()
        recipe = Decomposition.DecompositionRecipe(None, page, data, 0, ("arris:rich_soil", 0))
        recipe.OnCreate()
        assert page.item(Decomposition.INPUT) == ("arris:organic_compost_stage0", 0) and page.item(Decomposition.OUTPUT) == ("arris:rich_soil", 0)
        assert page.hover(Decomposition.INPUT).startswith(u"name:arris:organic_compost_stage0")
        for name, words in tips.items():
            assert page.hover(Decomposition.BG + "/%s_tip" % name) == words, (language, name)
        shown = [page.item(Decomposition.ACCELERATOR)]
        for _turn in range(len(JE_ACCELERATORS)):
            recipe.OnInterval()
            shown.append(page.item(Decomposition.ACCELERATOR))
        assert [name for name, _aux in shown] == list(JE_ACCELERATORS) + [JE_ACCELERATORS[0]], shown
    jeikit.useLanguage(None)


def testTheAcceleratorsAreTheTagsMembersAsItems():
    assert [name for name, _aux in Decomposition.accelerators()] == list(JE_ACCELERATORS)
    assert set(Decomposition.SHOWN_AS) <= set(Tags.BLOCK_TAGS[Tags.COMPOST_ACTIVATORS])
    if not os.path.isdir(JE):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    data = os.path.join(JE, "generated", "resources", "data", "farmersdelight", "tags", "blocks")
    values = []
    for value in json.load(io.open(os.path.join(data, "compost_activators.json")))["values"]:
        if value.startswith("#"):
            values += json.load(io.open(os.path.join(data, value.split(":")[1] + ".json")))["values"]
        else:
            values.append(value)
    renamed = {"farmersdelight:organic_compost": "arris:organic_compost_stage0"}
    assert [renamed.get(value, value.replace("farmersdelight:", "arris:")) for value in values] == list(JE_ACCELERATORS), values


def _controls():
    with io.open(UI, encoding="utf-8") as handle:
        definition = json.load(handle)
    page = definition["jeiDecompositionRecipe"]
    bg = page["controls"][0]["bg"]
    return definition, bg, dict((key.split("@")[0], (key, body)) for entry in bg["controls"] for key, body in entry.items())


def testTheScreenDefinitionPutsEverythingWhereJavaDoes():
    definition, bg, names = _controls()
    assert bg["size"] == [118, 80] and bg["texture"] == "textures/ui/jeiFarmersDelight/single_recipe_background"
    assert sorted(names) == sorted(["art", "accelerator_slot"] + list(JE_SLOTS) + ["%s_tip" % name for name in JE_TIPS])
    assert names["art"][1]["offset"] == [0, 0] and names["art"][1]["size"] == [118, 58]
    assert names["accelerator_slot"][1]["offset"] == [63, 53] and names["accelerator_slot"][1]["size"] == [22, 22]
    for name, (x, y) in JE_SLOTS.items():
        key, body = names[name]
        assert key.endswith("@jei_farmers_delight.jeiInputItemRender") and body["size"] == [18, 18] and body["offset"] == [x - 1, y - 1], name
    for name, (x, y) in JE_TIPS.items():
        key, body = names["%s_tip" % name]
        assert key.endswith("@jei_farmers_delight.jeiHoverTip") and body["offset"] == [x, y], name
    tip = definition["jeiHoverTip"]
    assert tip["size"] == [11, 11]
    button = tip["controls"][0]["button_ref@common.button"]
    hover = [entry for entry in button["controls"] if "hover" in entry][0]["hover"]
    assert "hover_text@common.hover_text" in hover["controls"][0], "悬停区的字放在 button_ref/hover/hover_text（类里按这个路径写）"
    for entry in bg["controls"]:
        for key, body in entry.items():
            assert body.get("anchor_from") == body.get("anchor_to") == "top_left", key
            if body.get("texture", "").startswith("textures/ui/jeiFarmersDelight/"):
                assert os.path.isfile(os.path.join(fdtest.ROOT, "rp", body["texture"] + ".png")), body["texture"]


def testThePicturesAreCutFromJava():
    try:
        from PIL import Image
    except ImportError:
        print("跳过：这个解释器没有 Pillow")
        return
    cuts = {"decomposition.png": (0, 0, 118, 58), "decomposition_slot.png": (119, 0, 141, 22)}
    for name, box in cuts.items():
        ours = Image.open(os.path.join(TEXTURES, name)).convert("RGBA")
        assert ours.size == (box[2] - box[0], box[3] - box[1]), name
        if not os.path.isdir(JE_TEXTURES):
            continue
        je = Image.open(os.path.join(JE_TEXTURES, "decomposition.png")).convert("RGBA").crop(box)
        gray = (198, 198, 198, 255)
        for y in range(ours.size[1]):
            for x in range(ours.size[0]):
                want = je.getpixel((x, y))
                assert ours.getpixel((x, y)) == ((0, 0, 0, 0) if want == gray else want), (name, x, y)


def testTheWordsAreJavas():
    """三句说明和分类名逐字照 JE 的语言文件（JE 写的是 Java 的 %1$s 之类时这边换成 %s，这几句没有）。"""
    if not os.path.isdir(JE_LANG):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    for language, file in (("zh_CN", "zh_cn.json"), ("en_US", "en_us.json")):
        je = json.load(io.open(os.path.join(JE_LANG, file), encoding="utf-8"))
        ours = jeikit.langFile(language + ".lang")
        keys = [Decomposition.TITLE[0]] + [words[0] for _name, words in Decomposition.TIPS]
        assert [ours[key] for key in keys] == [je[key] for key in keys], language


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
