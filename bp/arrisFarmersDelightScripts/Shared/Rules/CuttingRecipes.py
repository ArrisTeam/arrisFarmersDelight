# -*- coding: utf-8 -*-
"""CuttingRecipes - 砧板配方：一件东西按哪几条切、拿这件工具按哪条切、两条的工具重不重、全部配方列一遍（双端，纯规则）

JE 的砧板按"原料 + 工具"认配方（CuttingBoardBlockEntity.getMatchingRecipe：原料对得上的全部配方里取第一条工具也对得上的；
原料一条都对不上提示 invalid_item，工具一条都对不上提示 invalid_tool），同一样原料可以有几条、各用各的工具
（末地乐事拿刀把末影珍珠切成珍珠粒，末影乐事拿圆石把它砸成末影碎片）。这边的表（Shared/Data/Cutting.py）：
- CuttingBoardDict / CuttingTagDict（联动契约，下游按它读）：一样原料（物品 / 标签）一条，是这样原料的第一条；
- CuttingVariantDict（不在契约里，随表同步）：{原料的键: [条目, ...]}，同一样原料第二条起的，按登记的先后。
一件东西的候选（recipesOf）：精确的（表里那条、其余几条），再是收它的标签（按标签名排，每个标签也是表里那条在前）。
拿工具切时取候选里第一条工具对得上的（forTool，fitsTool 判）；几条都认手里这件时取靠前的（JE 按成品的描述 ID 排、记着上一次用的那条；
新接口不让同一样原料登记工具重了的两条，见 overlaps）。只问"切不切得了 / 第一条是哪条"的照旧取第一条（first）：只有一条配方时和原来一样。
"""
from ..Data.Cutting import CuttingBoardDict, CuttingTagDict, CuttingVariantDict, knifeList
from . import ItemTags


def isKnifeRecipe(recipe):
    """刀切的配方：没要求物品类型，工具表就是刀表（或列着 FD 的刀）。"""
    if recipe.get("item_type"):
        return False
    tools = recipe.get("tool") or ()
    return tools is knifeList or any(name in knifeList for name in tools)


def fitsTool(itemName, itemType, recipe, isKnife):
    """这件东西能不能切这道配方（JE：配方写的工具才行）：列出的工具、要求的物品类型；刀切的配方另认任何刀。"""
    if not itemName:
        return False
    if itemName in (recipe.get("tool") or ()):
        return True
    if recipe.get("item_type") and itemType == recipe["item_type"]:
        return True
    return isKnifeRecipe(recipe) and bool(isKnife(itemName))


def overlaps(one, other, isKnife):
    """两条砧板配方的工具重不重（有一件东西两条都认）：列出的工具有同一件；要求同一种物品类型；一条是刀切的、另一条也是或者列着一把刀
    （isKnife：knifeList、刀的标签）。列出的工具是什么物品类型离线问不出，那一种不算重。同一样原料工具重了的两条，新接口只收第一条（input_taken）。"""
    tools, others = set(one.get("tool") or ()), set(other.get("tool") or ())
    if tools & others or (one.get("item_type") and one.get("item_type") == other.get("item_type")):
        return True
    if isKnifeRecipe(one) and (isKnifeRecipe(other) or any(isKnife(name) for name in others)):
        return True
    return isKnifeRecipe(other) and any(isKnife(name) for name in tools)


def tableOf(key):
    """原料的键（(物品名, aux) 或标签名）的第一条放在哪张契约表。"""
    return CuttingBoardDict if isinstance(key, tuple) else CuttingTagDict


def variantsOf(key):
    """这样原料第二条起的条目（表里的那个列表；没有是空元组）。"""
    return CuttingVariantDict.get(key) or ()


def entriesAt(key):
    """这样原料的全部砧板配方 [(键, 条目)]：契约表里那条在前，再是第二条起的（登记的先后）。"""
    primary = tableOf(key).get(key)
    return ([(key, primary)] if primary else []) + [(key, entry) for entry in variantsOf(key)]


def _keys(tags):
    """全部原料的键，按名字排：精确的（tags 为假）或按标签的。第一条被旧接口直接删掉、只剩第二条起的原料也在里面。"""
    extra = [key for key in CuttingVariantDict if isinstance(key, tuple) != tags]
    return sorted(set(CuttingTagDict if tags else CuttingBoardDict) | set(extra))


def allEntries():
    """全部砧板配方 [(键, 条目)]：精确的按原料排、再是按标签的按标签名排，同一样原料契约表里那条在前（JEI、食谱书、工具表、getRecipesOfType）。"""
    return [found for key in _keys(False) + _keys(True) for found in entriesAt(key)]


def _itemKey(key):
    return (key[0], key[1]) if key and key[0] else None


def recipesOf(key):
    """板上这件东西（(物品名, aux)）能按哪几条切，按认的先后 [(配方的键, 条目)]：精确的那几条，再是收它的标签的（按标签名排）。切不了是 []。"""
    key = _itemKey(key)
    if key is None:
        return []
    found = entriesAt(key)
    for tag in _keys(True):
        if ItemTags.has(key[0], tag):
            found += entriesAt(tag)
    return found


def first(key):
    """候选的第一条 (配方的键, 条目)：精确的有就不去问标签；切不了是 None。只问"切不切得了 / 按哪条算"的（放上板、托盘、食谱书翻到哪页）都用它。"""
    key = _itemKey(key)
    if key is None:
        return None
    exact = entriesAt(key)
    if exact:
        return exact[0]
    for tag in _keys(True):
        if ItemTags.has(key[0], tag):
            entries = entriesAt(tag)
            if entries:
                return entries[0]
    return None


def forTool(key, toolName, itemType, isKnife):
    """拿 toolName（物品类型 itemType）切板上这件东西按哪条：候选里第一条工具对得上的 (配方的键, 条目)；一条都对不上（或切不了）是 None。"""
    for found in recipesOf(key):
        if fitsTool(toolName, itemType, found[1], isKnife):
            return found
    return None
