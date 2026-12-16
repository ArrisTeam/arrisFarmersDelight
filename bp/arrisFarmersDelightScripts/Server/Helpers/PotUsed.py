# -*- coding: utf-8 -*-
"""PotUsed - 厨锅记着煮了几份、按的哪条配方（JE 的 usedRecipeTracker），盛出时按它折成经验（服务端）

JE 的 CookingPotBlockEntity 按配方 id 记用过的配方和次数（usedRecipeTracker），给经验时按那条配方的 experience（awardUsedRecipes：
按 id 找不到的配方不给）。这边方块实体数据里两个键：
- potUsedRecipes = {配方 id: 份数}（2026-12-16 起）：煮的时候知道是配方表哪一行（Server/HandCooking 经 PotContainer.cookOnce 交来行号）就按
  那一行的 id 记（RecipeIds.cookingIds：主包自带的、ext 登记的是写着的 Id，兼容入口追加、没写 Id 的是派生的 legacy: id）。折经验时按 id 找那一行
  （活的、墓碑都认；ext 覆盖过的就是覆盖以后的那一行），用它自己的 Experience；找不到（配方没了、模组卸了、派生的 id 跟着表的先后变了）照 JE 给 0。
  同一个成品有几条配方、经验不一样时（玉米乐事的玉米面包填馅南瓜 0.5，主包原配方 2.0）按真正用的那条给。
- potUsed = {成品名: 份数}（旧存档；煮的时候不知道是哪一行的）：照旧按同成品第一条活配方的经验（CookingPot.servingExperienceOf）。
两个键都只在服务端读写，不跟着锅的物品走（拆锅时就地给经验，Server/CookingPot）。键一律存成 str（py2 的 unicode 编码成 utf-8 字节：引擎不存
unicode），值是整数；改了整份赋值回去才存档（方块实体数据是引擎对象，只有赋值才落盘）。
"""
from ...Api.ExtensionApi import RecipeIds
from ...Shared.Data.CookingPotRecipes import CookingPotRecipeList
from ...Shared.Rules import CookingPot as CookingPotRules
from ...Shared.Rules.TableWire import isInt

USED_KEY = "potUsed"
USED_RECIPES_KEY = "potUsedRecipes"
_TEXT = type(u"")    # py2 的 unicode；py3 里就是 str


def plain(text):
    """要写进方块实体数据或玩家 ExtraData 的名字转成 str：值和键是 py2 的 unicode 时引擎只打日志、不存（见 Engine.py 的说明）。"""
    return text.encode("utf-8") if _TEXT is not str and isinstance(text, _TEXT) else text


def recipeIdOf(index):
    """配方表第 index 行的配方 id（RecipeIds.cookingIds，str）；下标不对、不是配方的行是 None。"""
    if not isInt(index) or not 0 <= index < len(CookingPotRecipeList):
        return None
    found = RecipeIds.cookingIds(CookingPotRecipeList)[index]
    return plain(found) if found is not None else None


def _counts(blockEntityData, key):
    """那个键记着的 {名字: 份数}（新字典、键换成 str；没有是 {}）。"""
    return dict((plain(name), count) for name, count in (blockEntityData[key] or {}).items())


def add(blockEntityData, resultName, times, recipeIndex=None):
    """记下这道菜又煮了 times 份：知道是哪一行配方（recipeIndex）就按那一行的 id 记进 potUsedRecipes，不知道的按成品名记进 potUsed。"""
    recipeId = recipeIdOf(recipeIndex)
    key, name = (USED_RECIPES_KEY, recipeId) if recipeId is not None else (USED_KEY, plain(resultName))
    used = _counts(blockEntityData, key)
    used[name] = used.get(name, 0) + int(times)
    blockEntityData[key] = used


def _rowExperience(index):
    recipe = CookingPotRecipeList[index]
    return CookingPotRules.servingExperienceOfRow(recipe)


def servings(blockEntityData):
    """记着的份数：[(一份的经验, 份数), ...]。按配方记的找那一行（活的、墓碑都认）的经验，找不到给 0；按成品名记的照同成品第一条活配方。"""
    found = [(CookingPotRules.servingExperienceOf(name), times) for name, times in _counts(blockEntityData, USED_KEY).items()]
    byRecipe = _counts(blockEntityData, USED_RECIPES_KEY)
    if byRecipe:
        rows = dict((plain(recipeId), index) for index, recipeId in enumerate(RecipeIds.cookingIds(CookingPotRecipeList)) if recipeId is not None)
        found.extend((_rowExperience(rows[recipeId]) if recipeId in rows else 0.0, times) for recipeId, times in byRecipe.items())
    return found


def forget(blockEntityData):
    """记着的份数清零（经验给过了）：两个键都清。"""
    for key in (USED_KEY, USED_RECIPES_KEY):
        if blockEntityData[key]:
            blockEntityData[key] = None
