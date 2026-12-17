# -*- coding: utf-8 -*-
"""CookPages - JEI 的煎锅、炉灶两个分类共用的：营火配方怎么分页、配方页怎么画（客户端）

一页一组原料（Shared/Rules/StationBooks.cookGroups）：成品相同、原料都在原版 minecraft:egg 标签里的并成一页（基岩版的三种蛋，
原料那一格每秒换一种），别的一件一页。按成品查得到那一页，按组里任何一件原料查用途也查得到。
两个方向都是懒加载（arrisJei 的 setLazyLoaderBy*，不缓存）：查一件东西的那一刻照现在的营火配方表（CanCookedFoodDict，下游晚到的也在）算。
以前是界面就绪那一刻按 arrisJei 的物品表走一遍：进世界的头几秒那张表里可能只有原版物品，模组的东西就没有页。
催化剂（JE 的 JEIPlugin.registerRecipeCatalysts：炉灶、煎锅 -> 营火烹饪，这边分成"炉灶""煎锅"两类）：arrisJei 没有这个口，
按它查用途（JEI 里在它上面按 U）给这一类的全部页；哪些算由两类各自给（register 的 isCatalyst，新的 arrisJei 上是正式的催化剂，给 None）。
新的 arrisJei 要一类的全部配方时也是现给（SetAllRecipes 登的 found）。
秒数和站点食谱书页脚的同一句（HoD 的键），先经 shownSeconds 换成整数再填（直接填 6.0 英文会写成 6.0 s）。
"""
from .Registry import SetAllRecipes, SetHoverText
from ...Client import Texts
from ...Shared.Rules.StationBooks import cookGroups, shownSeconds

SECONDS = ("handson_delight.book.seconds", "%d 秒")
INPUT = "/bg/jeiInputItemRender"
OUTPUT = "/bg/jeiOutputItemRender"
RENDERER = "/item_cell/item/item_renderer"


def records():
    """[{"input": 第一件原料, "inputs": 这一页的全部原料, "output": 成品}]，每页一条。"""
    return [{"input": raws[0], "inputs": list(raws), "output": result} for raws, result in cookGroups()]


def byResult(found, itemName):
    """found 里成品是 itemName 的那几页（物品的 aux 不看，和原来一样）。"""
    return [record for record in found if record["output"] == itemName]


def byInput(found, itemName, isCatalyst=None):
    """found 里原料有 itemName 的那几页；itemName 是这一类的催化剂（isCatalyst 答真）时是全部的页。"""
    if isCatalyst is not None and isCatalyst(itemName):
        return list(found)
    return [record for record in found if itemName in record["inputs"]]


def register(registry, recipeTag, isCatalyst, keeps=None):
    """登记两个方向的懒加载函数（不缓存：每次查都照现在的表算）；isCatalyst(物品名) 答真的东西按用途查给全部的页；
    keeps(页的第一件原料) 答假的页这一类不列（查的那一刻现判：炉灶站点在时不收蛋）。"""
    def found():
        return [record for record in records() if keeps is None or keeps(record["input"])]

    registry.setLazyLoaderByResult(recipeTag, lambda itemData: byResult(found(), itemData[0]), False)
    registry.setLazyLoaderByInput(recipeTag, lambda itemData: byInput(found(), itemData[0], isCatalyst), False)
    SetAllRecipes(registry, recipeTag, found)


class CookRecipe(object):
    """一页：原料、成品、多少秒（seconds() 由子类给：煎锅 6 秒、炉灶 30 秒）。"""

    def __init__(self, screenNode, recipeControl, recipeData, recipeIndex, itemData):
        self.screenNode = screenNode
        self.recipeControl = recipeControl
        self.recipeData = recipeData
        self.recipeIndex = recipeIndex
        self.itemData = itemData
        self.indexTurns = 0  # 原料轮播索引

    def seconds(self):
        return 0

    def _show(self, path, name):
        self.recipeControl.GetChildByPath(path + RENDERER).asItemRenderer().SetUiItem(name, 0)
        SetHoverText(self.recipeControl, path, name)

    def OnCreate(self):
        """创建配方UI时调用"""
        self.recipeControl.GetChildByPath("/bg/timer").asLabel().SetText(Texts.fill(SECONDS[0], SECONDS[1], shownSeconds(self.seconds())))
        self._show(INPUT, self.recipeData["input"])
        self._show(OUTPUT, self.recipeData["output"])

    def OnInterval(self):
        """原料不止一种（三种蛋并成的那一页）时每秒换一种。"""
        inputs = self.recipeData.get("inputs") or ()
        if len(inputs) > 1:
            self.indexTurns = (self.indexTurns + 1) % len(inputs)
            self._show(INPUT, inputs[self.indexTurns])
