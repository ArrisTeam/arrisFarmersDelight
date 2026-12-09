# -*- coding: utf-8 -*-
"""Decomposition - JEI 的"分解"分类：有机肥变沃土（客户端）

对应 JE 的 integration/jei/category/DecompositionRecipeCategory.java（JEIPlugin 第 40、48、77 行；对照表 C-314）：一条配方，有机肥 → 沃土，
分类图标是沃土、有机肥当催化剂（这边按它查用途就是这一页）；页面照 JE 的 118 × 80：左边有机肥、右边沃土，中间的箭头和钟，
下面三个小图标各有一句悬停的说明（日光、水、催化物），再下面一格轮着画堆肥催化剂（JE 的方块标签 farmersdelight:compost_activators，
每秒换一样；JE 那一格只画不查（RENDER_ONLY），这边是普通的物品格）。催化剂照 JE 把方块换成它的物品：有机肥四个阶段、沃土耕地干湿两种这边是几个方块，画成玩家拿得到的那一个，
别的模组登记进标签的方块按方块名画。字照 JE 的 zh_cn.json / en_us.json（第 360–363 行）。
界面定义：rp/ui/jei_farmers_delight.json 的 jeiDecompositionRecipe；贴图是 JE 的 decomposition.png 剪出来的（灰底换成透明，底板用这边的配方页底图）。
这边的堆沤规则（Shared/Rules/CompostRules：露天、旁边有水、每个催化剂都加快）和 JE 一样，所以三句说明照用。
"""
from .Registry import GetJeiApiModule, SetHoverText
from ...Client import Texts
from ...Shared.Data import Tags
from ...Shared.Rules import ItemTags

TAG = "decomposition"
ICON = ("arris:rich_soil", 0)
CONTROL = "jei_farmers_delight.jeiDecompositionRecipe"
ROW_HEIGHT = 78                      # 一条配方在配方页里占多高（界面定义里的底板高 80）
COMPOST = ("arris:organic_compost_stage0", 0)
RICH_SOIL = ("arris:rich_soil", 0)
TITLE = ("jei.farmersdelight.decomposition", "分解")
TIPS = (("light", ("jei.farmersdelight.decomposition.light", "有日光时加快")),
        ("fluid", ("jei.farmersdelight.decomposition.fluid", "周围有水时加快")),
        ("accelerators", ("jei.farmersdelight.decomposition.accelerators", "周围有以下催化物时加快")))
BG = "/bg"
INPUT, OUTPUT, ACCELERATOR = BG + "/compost", BG + "/rich_soil", BG + "/accelerator"
RENDERER = "/item_cell/item/item_renderer"
# 标签里是 JE 同一个方块拆开的几个方块：画成玩家拿得到的那一个（JE 的 new ItemStack(方块)）
SHOWN_AS = {"arris:organic_compost_stage1": COMPOST[0], "arris:organic_compost_stage2": COMPOST[0],
            "arris:organic_compost_stage3": COMPOST[0], "arris:rich_soil_farmland_moist": "arris:rich_soil_farmland"}


def RegisterDecompositionRecipes():
    registry = GetJeiApiModule()
    if not registry:
        return
    registry.registerRecipeType(TAG, ICON, Texts.of(*TITLE), DecompositionRecipe, CONTROL, ROW_HEIGHT)
    record = {"recipe": {"input": COMPOST, "output": RICH_SOIL}}
    registry.setRecipeByResult(TAG, RICH_SOIL, [record])
    registry.setRecipeByInput(TAG, COMPOST, [record])


def accelerators():
    """轮着画的催化剂：[(物品名, aux)]。标签现在的成员（ItemTags.blocksOf：静态词表 ∪ 引擎里别的模组登记的），词表里的照词表的先后在前，
    别的按名字排在后面；JE 同一个方块拆开的几个方块只画一个。"""
    static = Tags.BLOCK_TAGS[Tags.COMPOST_ACTIVATORS]
    blocks = list(static) + sorted(set(ItemTags.blocksOf(Tags.COMPOST_ACTIVATORS)) - set(static))
    shown = []
    for name in blocks:
        name = SHOWN_AS.get(name, name)
        if name not in shown:
            shown.append(name)
    return [(name, 0) for name in shown]


class DecompositionRecipe(object):
    def __init__(self, screenNode, recipeControl, recipeData, recipeIndex, itemData):
        self.screenNode = screenNode
        self.recipeControl = recipeControl
        self.recipeData = recipeData
        self.recipeIndex = recipeIndex
        self.itemData = itemData
        self.indexTurns = 0  # 催化剂轮播索引
        self.shown = []

    def _item(self, path, item):
        render = self.recipeControl.GetChildByPath(path + RENDERER)
        if not render:
            return
        render.asItemRenderer().SetUiItem(item[0], item[1])
        SetHoverText(self.recipeControl, path, item[0], item[1])

    def OnCreate(self):
        """创建配方UI时调用：两格、三句说明、第一样催化剂（翻页复用控件时也全设一遍）"""
        recipe = self.recipeData["recipe"]
        self._item(INPUT, recipe["input"])
        self._item(OUTPUT, recipe["output"])
        for name, words in TIPS:
            hover = self.recipeControl.GetChildByPath(BG + "/%s_tip/button_ref/hover/hover_text" % name)
            if hover:
                hover.SetPropertyBag({"#hover_text": Texts.of(*words)})
        self.shown = accelerators()
        self.indexTurns = 0
        if self.shown:
            self._item(ACCELERATOR, self.shown[0])

    def OnInterval(self):
        """催化剂每秒换下一样"""
        if len(self.shown) > 1:
            self.indexTurns = (self.indexTurns + 1) % len(self.shown)
            self._item(ACCELERATOR, self.shown[self.indexTurns])
