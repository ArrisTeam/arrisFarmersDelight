# -*- coding: utf-8 -*-
"""CuttingBoard - JEI 的砧板分类（客户端）

按成品、按原料（和刀）查都是懒加载（arrisJei 的 setLazyLoaderBy*，不缓存）：查一件东西的那一刻照现在的砧板配方表和标签算。以前界面就绪时
按表一次性登记：那一刻标签的引擎口还没准备好的话，按标签的配方只看农夫乐事的静态词表——附属包自己的标签（玉米乐事的 common:corn、
common:tortilla）不在里面，整条不登；联机进来的客户端，表同步比界面就绪晚，附属包经 JSON 登记的配方也会整页缺。现在口准备好、表同步到了以后
再查就有。砧板本身是催化剂（JE 的 JEIPlugin.registerRecipeCatalysts：砧板 -> 砧板）：新的 arrisJei 上是正式的催化剂（Catalysts），
旧版没有这个口，按砧板查用途由这里给全部的页。新的 arrisJei 要一类的全部配方时 pages 现给（SetAllRecipes）。
有概率的产物照 JE 的 CuttingRecipeCategory（对照表 C-313）：那一格画格子纹的底（JE cutting_board.png 的 slotChance，剪成
rp/textures/ui/jeiFarmersDelight/slot_chance.png；产物格平时不画底），悬浮文字最后多一行金色的"%s%%的概率"（JE 的 jei.farmersdelight.chance）。
"""
from . import Catalysts
from .Registry import GetJeiApiModule, SetAllRecipes, SetHoverText
from ...Client import Texts
from ...Shared.Rules import CuttingRecipes
from ...Shared.Rules.StationBooks import tagInputs

TITLE = ("jei.farmersdelight.cutting", "砧板")      # 分类名：JE 的键（英文 Cutting Board），客户端按玩家的语言查，语言文件里没有时用中文
CHANCE = ("jei.farmersdelight.chance", "%s%%的概率")   # JE zh_cn.json / en_us.json 第 359 行（JE 写 %1$s，这边 Python 的 % 写 %s）
CHANCE_SLOT = "textures/ui/jeiFarmersDelight/slot_chance"
GOLD = "§6"                                         # JE 的 ChatFormatting.GOLD
INPUT = "/bg/stack_panel/cutting_board_panel/cutting_board_bg/jeiInputFoodRender"
KNIFE = "/bg/stack_panel/cutting_board_panel/jeiKnifeRenderer"
GRID = "/bg/stack_panel/output_panel/grid"
OUTPUT = GRID + "/jeiInputItemRender%d"
RENDERER = "/item_cell/item/item_renderer"


def RegisterCuttingBoardRecipes():
    registry = GetJeiApiModule()
    recipeTag = "cutting_board"
    if not registry:
        return
    registry.registerRecipeType(
        recipeTag,
        ("arris:cutting_board", 0),
        Texts.of(*TITLE),
        CuttingBoardRecipe,
        "jei_farmers_delight.jeiCuttingBoardRecipe",
        45
    )
    stations = () if Catalysts.formal(registry) else Catalysts.BOARD      # 旧版 arrisJei：砧板的用途给全部页，顶催化剂
    registry.setLazyLoaderByResult(recipeTag, pagesByResult, False)
    registry.setLazyLoaderByInput(recipeTag, lambda itemData: pagesByInput(itemData, stations), False)
    SetAllRecipes(registry, recipeTag, pages)


def pages():
    """每条配方一页 {"recipe": {"output": 配方, "input": 第一样原料, "inputs": 原料}}，照现在的表（records）。"""
    return [{"recipe": {"output": data, "input": inputs[0], "inputs": inputs}} for inputs, data in records()]


def _outputs(page):
    return [(item.get("itemName", ""), item.get("itemAux", 0)) for item in page["recipe"]["output"]["itemList"]]


def pagesByResult(itemData):
    """按成品查（懒加载）：产物里有这件东西的那几页。"""
    key = (itemData[0], itemData[1])
    return [page for page in pages() if key in _outputs(page)]


def pagesByInput(itemData, stations=Catalysts.BOARD):
    """按用途查（懒加载）：原料里有这件东西、或者它是能切这条的工具（aux 0）的那几页；stations 里的（旧版 arrisJei 上的砧板）是全部的页。"""
    if itemData[0] in stations:
        return pages()
    key = (itemData[0], itemData[1])
    tool = itemData[1] == 0 and itemData[0]
    return [page for page in pages() if key in page["recipe"]["inputs"] or (tool and tool in page["recipe"]["output"].get("tool", ()))]


def records():
    """每条砧板配方一条记录 [(原料 [(物品名, aux)], 配方)]：精确的那些原料就是键；按标签的（CuttingTagDict）原料是标签现在的成员
    （引擎口没准备好时按静态词表，只认农夫乐事词表里的标签；准备好以后再查就有别的模组的成员和标签），配方页上轮换着画，
    按其中任何一样查用途都查得到。一个成员都没有的标签配方不登。同一样原料按工具分的几条（CuttingVariantDict）各是一条记录：
    按原料查用途几条都列出来，每条画它自己的工具（CuttingRecipes.allEntries）。"""
    found = [([key] if isinstance(key, tuple) else tagInputs(key), data) for key, data in CuttingRecipes.allEntries()]  # 标签的：有自己精确配方的成员不列
    return [(inputs, data) for inputs, data in found if inputs]


def chancePercent(chance):
    """JE CuttingRecipeCategory 第 96 行：不到 1% 写 "<1"，其余是 (int) (chance * 100)。JE 的 chance 是 float（0.29f × 100 正好算成 29），
    这边是 double（0.29 × 100 = 28.999…），加一点余量再取整才和 JE 一样（机械动力的 JEI 页 chanceText 同一个写法）。"""
    return "<1" if chance < 0.01 else str(int(chance * 100 + 1e-6))


def chanceLine(chance):
    """有概率的产物悬浮文字最后那一行（不带颜色）；必给的（没写 chance，或者 >= 1）给 None。网易的 label 把单个 % 当占位吞掉，写成 %%。"""
    if chance is None or chance >= 1.0:
        return None
    return Texts.fill(CHANCE[0], CHANCE[1], chancePercent(chance)).replace("%", "%%")


class CuttingBoardRecipe:
    def __init__(self, screenNode, recipeControl, recipeData, recipeIndex, itemData):
        self.screenNode = screenNode
        self.recipeControl = recipeControl
        self.recipeData = recipeData
        self.recipeIndex = recipeIndex
        self.itemData = itemData
        self.indexTurns = 0  # 物品轮播索引

    def _draw(self):
        """画一整条（建的时候、网格排好时都画；控件会被别的配方复用，每一格的底、悬浮文字都重新设）。"""
        grid = self.recipeControl.GetChildByPath(GRID)
        if not grid:
            return
        data = self.recipeData["recipe"]["output"]
        inputItem = self.recipeData["recipe"]["input"]
        grid.asGrid().SetGridDimension((len(data["itemList"]), 1))
        inputRender = self.recipeControl.GetChildByPath(INPUT + RENDERER)
        inputRender.asItemRenderer().SetUiItem(inputItem[0], inputItem[1])
        SetHoverText(self.recipeControl, INPUT, inputItem[0], inputItem[1])
        tool = data["tool"]
        toolRender = self.recipeControl.GetChildByPath(KNIFE + RENDERER)
        toolRender.asItemRenderer().SetUiItem(tool[0], 0)
        SetHoverText(self.recipeControl, KNIFE, tool[0], 0)
        for index in range(len(data["itemList"])):
            outputItemData = data["itemList"][index]
            count = outputItemData.get("count", 1)
            outputItemName = outputItemData["itemName"]
            path = OUTPUT % (index + 1)
            outputItemRender = self.recipeControl.GetChildByPath(path + RENDERER)
            if not outputItemRender:
                continue
            outputItemRender.asItemRenderer().SetUiItem(outputItemName, 0)
            line = chanceLine(outputItemData.get("chance"))
            SetHoverText(self.recipeControl, path, outputItemName, 0, None, line, GOLD)
            background = self.recipeControl.GetChildByPath(path + "/item_cell/bg/cell_classic")
            if background:
                background.SetVisible(line is not None)
                if line is not None:
                    background.asImage().SetSprite(CHANCE_SLOT)
            label = self.recipeControl.GetChildByPath(path + "/item_cell/item/stack_count_label")
            label.asLabel().SetText(str(count))

    def OnCreate(self):
        """创建配方UI时调用"""
        self._draw()

    def OnGridChanged(self, path):
        self._draw()

    def OnInterval(self):
        self.indexTurns += 1
        inputs = self.recipeData["recipe"].get("inputs") or ()
        if len(inputs) > 1:                      # 按标签的配方：原料在标签的成员里轮换
            self.inputTurns = (getattr(self, "inputTurns", 0) + 1) % len(inputs)
            inputItem = inputs[self.inputTurns]
            self.recipeControl.GetChildByPath(INPUT + RENDERER).asItemRenderer().SetUiItem(inputItem[0], inputItem[1])
            SetHoverText(self.recipeControl, INPUT, inputItem[0], inputItem[1])
        data = self.recipeData["recipe"]["output"]
        tool = data["tool"]
        if self.indexTurns >= len(tool):
            self.indexTurns = 0
        toolRender = self.recipeControl.GetChildByPath(KNIFE + RENDERER)
        toolRender.asItemRenderer().SetUiItem(tool[self.indexTurns], 0)
        SetHoverText(self.recipeControl, KNIFE, tool[self.indexTurns], 0)
