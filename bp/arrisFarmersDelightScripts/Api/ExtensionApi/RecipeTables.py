# -*- coding: utf-8 -*-
"""RecipeTables - 新接口的配方存进那几张契约表：登记一条、同 ID 覆盖、删、按 ID 找、写成 JE 配方 JSON 的样子（双端，不碰引擎）

不另起一份存储（表同步、六个下游包、十几个读表的地方都建在这几张表上）：
- 厨锅（cooking）：CookingPotRecipeList 的一行，带 Id、Slots；Recipe 是按登记那一刻标签的成员展开的写法快照（最多 64 种，只给只认物品的
  旧读者看，配方以 Slots 为准）。同 ID 再登记就地换掉那一行（下标、行对象都不变）；删 = 打墓碑（Disabled）：下标是身份，不摘。
- 砧板（cutting）：原料是物品的进 CuttingBoardDict，是标签的进 CuttingTagDict（键是标签名），一样原料的第一条在这里；同一样原料
  工具不重的第二条起进 CuttingVariantDict（CuttingTables.py；JE 按"原料 + 工具"认配方），工具重了拒绝（input_taken：要改它就用它的 ID 覆盖）；
  删 = 真删（删了第一条由第二条起的顶上；表同步会把删除发给客户端）。登记用的 ID 写进条目（多一个可选键 "id"，旧读者不看它），
  随表同步到客户端，两端按 ID 查到的一样。
- 营火（campfire_cooking）：CanCookedFoodDict[原料] = 成品（值照旧是物品名，放不下 ID）；规矩同砧板。登记用的 ID 记在本模块，只有服务端知道：
  客户端查新接口登记的营火配方，给的是派生的 ID。
改完表让依赖它的缓存作废（CookingPot.rebuildIndex、BoardStation.invalidate）。登记 / 删除返回 {"ok", "error", "id"}。
"""
from . import CuttingTables, RecipeIds
from .CuttingTables import TOOLS  # noqa: F401 - RecipeViews、测试照旧从这里取
from ...Shared.Data.Cooking import CanCookedFoodDict
from ...Shared.Data.CookingPotRecipes import CookingPotRecipeList
from ...Shared.Data.Cutting import CuttingBoardDict, CuttingTagDict
from ...Shared.Rules import BoardStation, CookingPot, CuttingRecipes, ItemTags, PotSlots
from ...Shared.Rules.TableWire import toStr

try:
    _TEXT = (str, unicode)  # noqa: F821 - py2
except NameError:
    _TEXT = (str,)

SNAPSHOT_WAYS = 64
_ids ={"cutting": {}, "campfire_cooking": {}}       # 登记过的 ID -> 表里的键（砧板：(物品名, aux) 或标签名；营火：原料名）
_keys = {"cutting": {}, "campfire_cooking": {}}      # 反过来：表里的键 -> 登记它的 ID


def answer(ok, error, recipeId, **extra):
    found = {"ok": ok, "error": error, "id": recipeId}
    found.update(extra)
    return found


def _table(kind, key):
    if kind == "campfire_cooking":
        return CanCookedFoodDict
    return CuttingTagDict if not isinstance(key, tuple) else CuttingBoardDict


def _keysOf(kind):
    return list(CanCookedFoodDict) if kind == "campfire_cooking" else list(CuttingBoardDict) + list(CuttingTagDict)


def idOfKey(kind, key):
    """砧板 / 营火表里这个键的 ID（砧板是契约表里的第一条）。砧板：新接口登记的把 ID 写在条目里（"id"，随表同步到客户端，两端查到的一样），
    没写的派生；营火：表里的值是物品名、放不下 ID，登记过的记在本模块（只有服务端知道：客户端查到的是派生的 ID），没登记过的派生（RecipeIds）。"""
    if kind == "cutting":
        return CuttingTables.idOf(key, _table(kind, key).get(key))
    found = _keys[kind].get(key)
    if found is not None:
        return found
    return RecipeIds.campfireIdOf(key)


def _keyOf(kind, recipeId):
    key = _ids[kind].get(recipeId)
    if key is not None and key in _table(kind, key) and idOfKey(kind, key) == recipeId:
        return key
    for key in _keysOf(kind):
        if idOfKey(kind, key) == recipeId:
            return key
    return None


def _cookingIndex(recipeId):
    ids = RecipeIds.cookingIds(CookingPotRecipeList)
    return ids.index(recipeId) if recipeId in ids else None


def find(recipeId):
    """这个 ID 现在的配方：("cooking", 下标) / ("cutting", 键)（契约表里的第一条）/ ("cutting", 键, 配方 ID)（同一样原料第二条起的）/
    ("campfire_cooking", 原料名)；没有（含已删的）是 None。"""
    index = _cookingIndex(recipeId)
    if index is not None:
        return ("cooking", index) if CookingPot.isLive(CookingPotRecipeList[index]) else None
    for kind in ("cutting", "campfire_cooking"):
        key = _keyOf(kind, recipeId)
        if key is not None:
            return kind, key
    key = CuttingTables.variantKeyOf(recipeId)
    return ("cutting", key, recipeId) if key is not None else None


def entryOf(found):
    """find / entriesOf 给的砧板、营火配方的位置 -> 表里的那一条（砧板是条目字典，营火是成品名）。"""
    if len(found) == 3:
        return CuttingTables.variantEntry(found[1], found[2])
    kind, key = found
    return _table(kind, key)[key]


def entriesOf(kind):
    """这一类现在的全部配方 [(ID, 位置)]，按表的先后（砧板先物品后标签，各按键排，同一样原料第一条在前）：一次算完，不用一个个按 ID 找。"""
    if kind == "cooking":
        ids = RecipeIds.cookingIds(CookingPotRecipeList)
        return [(ids[index], ("cooking", index)) for index, row in enumerate(CookingPotRecipeList) if CookingPot.isLive(row)]
    if kind == "cutting":
        return [(CuttingTables.idOf(key, entry), CuttingTables.located(key, entry)) for key, entry in CuttingRecipes.allEntries()]
    return [(idOfKey(kind, key), (kind, key)) for key in sorted(CanCookedFoodDict)]


def idsOf(kind):
    """这一类现在的全部配方 ID（entriesOf 的先后）。"""
    return [recipeId for recipeId, _found in entriesOf(kind)]


def _remember(kind, recipeId, key):
    old = _ids[kind].pop(recipeId, None)
    if old is not None:
        _keys[kind].pop(old, None)
    other = _keys[kind].pop(key, None)
    if other is not None:
        _ids[kind].pop(other, None)
    _ids[kind][recipeId], _keys[kind][key] = key, recipeId


def _forget(found):
    """删 find 给的那一条：营火、砧板契约表里的第一条从表里删（砧板的由第二条起的顶上，CuttingTables.promote），砧板第二条起的从列表里拿走。"""
    kind, key = found[0], found[1]
    if len(found) == 3:
        CuttingTables.dropVariant(key, found[2])
    else:
        del _table(kind, key)[key]
        recipeId = _keys[kind].pop(key, None)
        if recipeId is not None:
            _ids[kind].pop(recipeId, None)
        if kind == "cutting":
            CuttingTables.promote(key)
    BoardStation.invalidate()


def register(spec, recipeId):
    """规整的配方（Shared/Rules/RecipeJson.parse 的结果）以 recipeId 登记：新的追加，同 ID 的覆盖。"""
    kind = spec["type"]
    located = _cookingIndex(recipeId)
    current = ("cooking", located) if located is not None else find(recipeId)
    problem = RecipeIds.problemOf(recipeId, current is not None)
    if problem is not None:
        return answer(False, problem, recipeId)
    if current is not None and current[0] != kind:
        return answer(False, "type_mismatch", recipeId, current=current[0])
    bound = RecipeIds.builtInKeyOf(recipeId)
    if bound is not None and bound[0] != kind:
        return answer(False, "type_mismatch", recipeId, current=bound[0])   # 自带的砧板 / 营火 ID 删掉以后也只能登记回原来那一类
    if kind == "cooking":
        return _cooking(spec, recipeId, located)
    key = (spec["input"][1:] if not isinstance(spec["input"], tuple) else spec["input"]) if kind == "cutting" else spec["input"]
    if bound is not None and bound != (kind, key):
        return answer(False, "input_mismatch", recipeId)       # 自带的砧板 / 营火 ID 和原料绑死
    if kind == "cutting":
        return _cutting(CuttingTables.entryFor(spec, recipeId), recipeId, key, current)
    if key in _table(kind, key) and idOfKey(kind, key) != recipeId:
        return answer(False, "input_taken", recipeId, by=idOfKey(kind, key))
    if current is not None and current[1] != key:
        _forget(current)
    _table(kind, key)[key] = spec["result"]
    _remember(kind, recipeId, key)
    BoardStation.invalidate()
    return answer(True, None, recipeId)


def _cutting(entry, recipeId, key, current):
    """砧板（CuttingTables）：同一样原料别的配方里有工具重了的不收（input_taken，by 是那条的 ID）；同 ID、同原料就地换；
    原料变了先从原来那里拿走；新的当这样原料的第一条（契约表），已经有了就接在第二条起的末尾。"""
    taken = CuttingTables.clash(key, entry, recipeId)
    if taken is not None:
        return answer(False, "input_taken", recipeId, by=taken)
    if current is not None and current[1] == key:
        CuttingTables.replace(current, entry)
    else:
        if current is not None:
            _forget(current)
        CuttingTables.place(key, entry)
    if _table("cutting", key).get(key) is entry:
        _remember("cutting", recipeId, key)
    BoardStation.invalidate()
    return answer(True, None, recipeId)


def _option(option):
    return option if not isinstance(option, tuple) else (option[0] if option[1] == 0 else option)


def _cooking(spec, recipeId, index):
    slots = [[_option(option) for option in slot] for slot in spec["slots"]]
    old = CookingPotRecipeList[index] if index is not None and isinstance(CookingPotRecipeList[index], dict) else None
    row = {"Id": recipeId, "Slots": slots, "Recipe": _ways(slots, old, spec["result"]),
           "CookResult": tuple(spec["result"]), "CookCount": spec["count"], "PushItem": [], "text": _text(spec, old),
           "CookTime": spec["cookingTime"] / 20.0, "Experience": float(spec["experience"])}
    if spec.get("container"):
        row["Vessel"] = tuple(spec["container"])
    if index is None:
        CookingPotRecipeList.append(row)
    elif isinstance(CookingPotRecipeList[index], dict):
        CookingPotRecipeList[index].clear()
        CookingPotRecipeList[index].update(row)
    else:
        CookingPotRecipeList[index] = row
    CookingPot.rebuildIndex()
    return answer(True, None, recipeId)


def _text(spec, old):
    """经典界面食谱格里的名字：给了用给的；覆盖时没给、成品也没变、旧名字又不是旧成品的物品 ID（"没写"的记号）时沿用旧行的
    （农夫乐事的中文名不丢）；别的情况用成品的物品 ID——就是"没写"，界面显示成品的显示名（CookingPotBook.titleOf）。
    界面的标题、搜索都读这个键，没有它旧的原生界面会出错，所以不空着。"""
    given = spec.get("text")
    if given:
        return given
    kept = old.get("text") if old is not None else None
    before = old.get("CookResult") if old is not None else None
    same = isinstance(before, (tuple, list)) and len(before) == 2 and tuple(before) == tuple(spec["result"])
    return kept if same and isinstance(kept, _TEXT) and kept and toStr(kept) != toStr(before[0]) else spec["result"][0]   # py2 换成同一种再比


def _ways(slots, old, result):
    """新行的 Recipe：按登记那一刻标签的成员展开的快照；覆盖时成品的物品名没变，再接上旧行里别的模组用旧接口（AddCookingPotRecipe）
    加的写法（旧行的 extraWays：格子不收的那几种），覆盖时不丢，和谁先加载无关。成品换了就不接：AddCookingPotRecipe 是按成品名加的
    （只比物品名），那几种写法属于原来那道菜，接过来就成了做新成品的写法。"""
    ways = [[tuple(entry) for entry in way] for way in PotSlots.expand(slots, ItemTags.itemsOf, SNAPSHOT_WAYS)]
    before = old.get("CookResult") if old is not None else None
    same = isinstance(before, (tuple, list)) and len(before) == 2 and before[0] == result[0]
    for way in (CookingPot.extraWays(old) if same else ()):
        way = [tuple(entry) for entry in way]
        if way not in ways:
            ways.append(way)
    return ways


def remove(recipeId):
    """删一条：厨锅打墓碑，砧板 / 营火真删。没有这个 ID（或已经删了）是 not_found。"""
    found = find(recipeId)
    if found is None:
        return answer(False, "not_found", recipeId)
    if found[0] == "cooking":
        CookingPotRecipeList[found[1]]["Disabled"] = True
        CookingPot.rebuildIndex()
    else:
        _forget(found)
    return answer(True, None, recipeId)
