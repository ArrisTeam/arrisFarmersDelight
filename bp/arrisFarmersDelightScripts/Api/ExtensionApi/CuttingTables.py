# -*- coding: utf-8 -*-
"""CuttingTables - 新接口的砧板配方：同一样原料的第一条进契约表、第二条起进 CuttingVariantDict，工具重了不收，删了第一条由第二条顶上（双端，不碰引擎）

JE 的砧板按"原料 + 工具"认配方，同一样原料可以有几条、各用各的工具（Shared/Rules/CuttingRecipes.py）。联动契约的 CuttingBoardDict /
CuttingTagDict 一样原料只放一条（六个下游按它读，结构不能变），所以：
- 原料还没有配方：进契约表（和原来一样）；
- 原料已经有配方：工具和其中哪一条重了（CuttingRecipes.overlaps：列出的工具有同一件、要求同一种物品类型、都是刀切的……）就不收
  （input_taken，by 是重了的那条的 ID，和原来"一样原料只有一条"时一样）；不重就接在 CuttingVariantDict[原料] 的末尾；
- 同一个 ID 再登记、原料没变：就地换掉（第一条还是第一条，第二条起的位置不变）；原料变了：从原来那里拿走，再照上面放；
- 删掉契约表里的第一条：第二条起的第一条顶上去（契约表里总是这样原料现在的第一条，旧读者照旧读得到它）；删掉第二条起的：从列表里拿走。
配方的位置（RecipeTables.find 给的）：契约表里的是 ("cutting", 键)，第二条起的是 ("cutting", 键, 配方 ID)。
"""
from . import RecipeIds
from ...Shared.Data.Cutting import CuttingVariantDict, axeList, hoeList, knifeList, pickaxeList, shearsList, shovelList
from ...Shared.Rules import CuttingRecipes, Knives

try:
    _TEXT = (str, unicode)  # noqa: F821 - py2
except NameError:
    _TEXT = (str,)

# 工具的种类 -> (条目的 tool 用的那个列表本身, 要求的物品类型, JE 的 tool_action)：写成种类的工具，条目里引用的就是这几个列表（下游往 knifeList 加的刀一起生效）
TOOLS = {"knife": (knifeList, None, "knife_dig"), "axe": (axeList, "axe", "axe_dig"), "pickaxe": (pickaxeList, "pickaxe", "pickaxe_dig"),
         "shovel": (shovelList, "shovel", "shovel_dig"), "hoe": (hoeList, "hoe", "hoe_dig"), "shears": (shearsList, "shears", "shears_dig")}


def entryFor(spec, recipeId):
    """规整的砧板配方（RecipeJson.parse 的结果）-> 表里的条目：{"itemList", "tool", "id"(, "item_type")}，和契约表原有的写法一样。"""
    tool, itemType = spec["tool"], None
    if not isinstance(tool, list):
        tool, itemType = TOOLS[tool][0], TOOLS[tool][1]
    entry = {"itemList": [dict(result) for result in spec["results"]], "tool": tool, "id": recipeId}
    if itemType:
        entry["item_type"] = itemType
    return entry


def idOf(key, entry):
    """一条砧板配方的 ID：条目里写着的 "id"（新接口登记的，随表同步，两端一样）；契约表里旧接口加的、没写的从原料键派生（RecipeIds.cuttingIdOf）。"""
    written = entry.get("id") if isinstance(entry, dict) else None
    return written if isinstance(written, _TEXT) and written else RecipeIds.cuttingIdOf(key)


def variantKeyOf(recipeId):
    """第二条起的配方里 ID 是 recipeId 的那条的原料键；没有是 None。"""
    for key, entries in CuttingVariantDict.items():
        if any(entry.get("id") == recipeId for entry in entries):
            return key
    return None


def variantEntry(key, recipeId):
    """("cutting", 键, 配方 ID) 指的那一条；没有是 None。"""
    return next((entry for entry in CuttingVariantDict.get(key) or () if entry.get("id") == recipeId), None)


def located(key, entry):
    """CuttingRecipes.allEntries 给的一条 -> 它的位置（契约表里的、第二条起的）。"""
    if CuttingRecipes.tableOf(key).get(key) is entry:
        return ("cutting", key)
    return ("cutting", key, idOf(key, entry))


def clash(key, entry, recipeId):
    """这样原料别的配方（不算 recipeId 自己）里，工具和 entry 重了的第一条的 ID；不重是 None。"""
    for found, other in CuttingRecipes.entriesAt(key):
        if idOf(found, other) != recipeId and CuttingRecipes.overlaps(entry, other, Knives.isKnife):
            return idOf(found, other)
    return None


def replace(current, entry):
    """同一个 ID、同一样原料再登记：就地换掉（第一条、第二条起的位置都不变）。"""
    if len(current) == 2:
        CuttingRecipes.tableOf(current[1])[current[1]] = entry
        return
    entries = CuttingVariantDict[current[1]]
    entries[[index for index, old in enumerate(entries) if old.get("id") == current[2]][0]] = entry


def place(key, entry):
    """新的一条放进去：这样原料还没有第一条就当第一条（契约表），有了就接在第二条起的末尾。工具重不重由调用的一方先查（clash）。"""
    table = CuttingRecipes.tableOf(key)
    if key not in table:
        table[key] = entry
    else:
        CuttingVariantDict.setdefault(key, []).append(entry)


def dropVariant(key, recipeId):
    """删第二条起的那一条（列表空了键也删掉：表同步把删除发给客户端）。"""
    entries = [entry for entry in CuttingVariantDict.get(key) or () if entry.get("id") != recipeId]
    if entries:
        CuttingVariantDict[key] = entries
    else:
        CuttingVariantDict.pop(key, None)


def promote(key):
    """契约表里的第一条刚删掉：第二条起的第一条顶上去（带着它自己的 ID）。"""
    entries = CuttingVariantDict.get(key)
    if not entries:
        return
    CuttingRecipes.tableOf(key)[key] = entries[0]
    dropVariant(key, entries[0].get("id"))
