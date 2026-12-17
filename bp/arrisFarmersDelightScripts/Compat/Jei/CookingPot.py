# -*- coding: utf-8 -*-
"""CookingPot - JEI 的"烹饪"分类：厨锅配方按成品、按用到的料查，配方页上的配料一帧一帧轮换（客户端）

界面就绪时（JeiClient）登记分类和两个懒加载函数（arrisJei 的 setLazyLoaderBy*，不缓存）：查一件东西的那一刻照现在的配方表算——
- 按成品：每条配方（墓碑跳过，Shared/Rules/CookingPot.isLive）在它的成品下；
- 按用途：配方用到的每一样（CookingPot.usesOf：格子的全部选项、标签格现在的成员、旧写法里的物品、盛菜的容器）都查得到这条配方；
  标签的引擎口准备好以后，别的模组进了标签的料也查得到；没准备好时按农夫乐事的静态词表，只是少列别的模组的成员；
- 配方页：配料按 CookingPot.framesOf 一帧一帧轮换（有格子的每格轮换自己的选项，和 JE 的 JEI 一样；格子不收的旧写法各占一帧）；
- 催化剂（JE 的 JEIPlugin.registerRecipeCatalysts：厨锅 -> 烹饪）：新的 arrisJei 上是正式的催化剂（Catalysts）；旧版没有这个口，
  按厨锅查用途（JEI 里在厨锅上按 U）由这里给全部配方页；
- 全部配方（新的 arrisJei 取一类的全部、对催化剂按 U 时用）：livePages 现给。
以前是界面就绪那一刻按 arrisJei 的物品表（getAllRegisteredItems）走一遍、一件件登记：它说进世界的头几秒那张表里可能只有原版物品，
那时模组的菜就没有页；登记之后表又变了（下游晚到的配方、被移除的配方），JEI 里也还是登记那一刻的样子。现在两样都没有了。
"""
from . import Catalysts
from .Registry import GetJeiApiModule, SetAllRecipes, SetHoverText
from ...Client import Texts
from ...Shared.Data.CookingPotRecipes import CookingPotRecipeList
from ...Shared.Rules import CookingPot as PotRules

TITLE = ("jei.farmersdelight.cooking", "烹饪")      # 分类名：JE 的键（英文 Cooking），客户端按玩家的语言查，语言文件里没有时用中文
RECIPE_TAG = "cooking_pot"
INPUTS = 6
INPUT_PATH = "/bg/stack_panel/input_panel/jeiInputItemRender%d"


def livePages():
    """现在的全部配方页：配方表里活着（墓碑跳过）、画得出来的行，照表的先后。"""
    return [recipe for recipe in CookingPotRecipeList if PotRules.isLive(recipe) and PotRules.framesOf(recipe)]


def indexes():
    """({成品 (物品名, aux): [配方]}, {用到的 (物品名, aux): [配方]})：每张表里配方按配方表的先后、不重复。"""
    byResult, byInput = {}, {}
    for recipe in livePages():
        byResult.setdefault((recipe["CookResult"][0], recipe["CookResult"][1]), []).append(recipe)
        for kind in PotRules.usesOf(recipe):
            byInput.setdefault(kind, []).append(recipe)
    return byResult, byInput


def RegisterCookingPotRecipes():
    registry = GetJeiApiModule()
    if not registry:
        return
    registry.registerRecipeType(
        RECIPE_TAG,
        ("arris:cooking_pot", 0),
        Texts.of(*TITLE),
        CookingPotRecipe,
        "jei_farmers_delight.jeiCookingPotRecipe",
        65
    )
    stations = () if Catalysts.formal(registry) else Catalysts.POT      # 旧版 arrisJei：厨锅的用途给全部页，顶催化剂
    registry.setLazyLoaderByResult(RECIPE_TAG, pagesByResult, False)
    registry.setLazyLoaderByInput(RECIPE_TAG, lambda itemData: pagesByInput(itemData, stations), False)
    SetAllRecipes(registry, RECIPE_TAG, livePages)


def pagesByResult(itemData):
    """按成品查（懒加载）：这件东西是哪几条配方的成品，照现在的配方表。"""
    return indexes()[0].get((itemData[0], itemData[1]), [])


def pagesByInput(itemData, stations=Catalysts.POT):
    """按用途查（懒加载）：哪几条配方用得上这件东西，照现在的配方表；stations 里的（旧版 arrisJei 上的厨锅）是全部配方。"""
    if itemData[0] in stations:
        return livePages()
    return indexes()[1].get((itemData[0], itemData[1]), [])


class CookingPotRecipe:
    def __init__(self, screenNode, recipeControl, recipeData, recipeIndex, itemData):
        self.screenNode = screenNode
        self.recipeControl = recipeControl
        self.recipeData = recipeData
        self.recipeIndex = recipeIndex
        self.itemData = itemData
        self.indexTurns = 0                          # 轮换到第几帧
        self.frames = PotRules.framesOf(recipeData)

    def _showInputs(self, frame):
        for index in range(INPUTS):
            path = INPUT_PATH % (index + 1)
            render = self.recipeControl.GetChildByPath(path + "/item_cell/item/item_renderer")
            if index >= len(frame):
                render.SetVisible(False)
                continue
            name, aux = frame[index]
            render.SetVisible(True)
            render.asItemRenderer().SetUiItem(name, aux)
            SetHoverText(self.recipeControl, path, name, aux)

    def OnCreate(self):
        """创建配方UI时调用"""
        if not self.frames:
            return
        self._showInputs(self.frames[0])
        vessel = self.recipeData.get("Vessel")
        inputRender = self.recipeControl.GetChildByPath("/bg/stack_panel/output_panel/jeiVesselItemRender/item_cell/item/item_renderer")
        if vessel:
            SetHoverText(self.recipeControl, "/bg/stack_panel/output_panel/jeiVesselItemRender", vessel[0], vessel[1])
            inputRender.asItemRenderer().SetUiItem(vessel[0], vessel[1])
        else:
            inputRender.SetVisible(False)
        cookResult = self.recipeData["CookResult"]
        inputRender = self.recipeControl.GetChildByPath("/bg/stack_panel/output_panel/jeiOutputItemRender/item_cell/item/item_renderer")
        SetHoverText(self.recipeControl, "/bg/stack_panel/output_panel/jeiOutputItemRender", cookResult[0], cookResult[1])
        inputRender.asItemRenderer().SetUiItem(cookResult[0], cookResult[1])

    def OnInterval(self):
        if not self.frames:
            return
        self.indexTurns = (self.indexTurns + 1) % len(self.frames)
        self._showInputs(self.frames[self.indexTurns])
