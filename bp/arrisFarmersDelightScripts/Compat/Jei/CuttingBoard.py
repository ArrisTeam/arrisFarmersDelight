# -*- coding: utf-8 -*-
"""CuttingBoard - JEI 的砧板分类（客户端）

有概率的产物照 JE 的 CuttingRecipeCategory（对照表 C-313）：那一格画格子纹的底（JE cutting_board.png 的 slotChance，剪成
rp/textures/ui/jeiFarmersDelight/slot_chance.png；产物格平时不画底），悬浮文字最后多一行金色的"%s%%的概率"（JE 的 jei.farmersdelight.chance）。
"""
from .Registry import GetJeiApiModule, SetHoverText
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

    cuttingBoardRecipesByResultDict = {}
    cuttingBoardRecipesByInputDict = {}
    for inputs, data in records():
        record = {"recipe": {"output": data, "input": inputs[0], "inputs": inputs}}
        for inputItem in inputs:
            cuttingBoardRecipesByInputDict.setdefault(inputItem, []).append(record)
        for tool in data.get("tool", []):
            cuttingBoardRecipesByInputDict.setdefault((tool, 0), []).append(record)
        for outputItemData in data["itemList"]:
            outputItem = (outputItemData.get("itemName", ""), outputItemData.get("itemAux", 0))
            cuttingBoardRecipesByResultDict.setdefault(outputItem, []).append(record)
    for outputItem, recipeList in cuttingBoardRecipesByResultDict.items():
        registry.setRecipeByResult(recipeTag, outputItem, recipeList)
    for inputItem, recipeList in cuttingBoardRecipesByInputDict.items():
        registry.setRecipeByInput(recipeTag, inputItem, recipeList)

def records():
    """每条砧板配方一条记录 [(原料 [(物品名, aux)], 配方)]：精确的那些原料就是键；按标签的（CuttingTagDict）原料是标签现在的成员
    （单人游戏里登记时引擎口已经准备好；远端客户端没量过，没准备好时按静态词表，只是少列别的模组的成员），配方页上轮换着画，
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
