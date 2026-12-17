# -*- coding: utf-8 -*-
"""TableReturns - 前置包工作台站点上合成的任意配方补还剩余物：九格里哪几格还什么、这一份对上的引擎配方要不要补（双端，纯规则）

沉浸式交互前置的原版工作台站点（和它背包场景的 2×2）是脚本合成，不发引擎的合成事件：农夫乐事、附属包挂在 CraftItemOutputChangeServerEvent
上的补还在那里都不起作用。它的接口 Vanilla/Server/TableHooks.addRemainder 每做一份问一次 fn(玩家, 成品, 九格)，只给这三样（不给配上的配方、
不给配方的种类）。它自己只还配方产物表第二项起的附带产物（它的 Rules/Crafting.craftOnce 放 match.extras()）：基岩把有序配方的剩余物写进
result 数组——原版的蛋糕（3 个桶）、蜂蜜块（4 个瓶）、蜂蜜瓶换糖（1 个瓶），农夫乐事和附属包有序配方写进去的容器——这些站点照引擎的规矩给了；
原料自己不带剩余物，引擎和前置包都不按原料还。无序配方的 result 数组引擎只认第一项（加载时丢掉其余的，Strata 引擎知识库
08_recipes/types/shaped_shapeless.md §4；农夫乐事 3.10 实机），所以无序配方在站点上什么容器都不还——要补的就是它。规则（Compat/Diegesis/TableHooksLink 调）：
- cellReturns：九格里每格用掉一件，查剩余物表（Shared/Data/Remainders.craftRemainderOf：农夫乐事的、原版的五样、下游经 ext.registerRemainder
  登记的），有的那格还一件（一份每格一件，和本包无序配方的规矩一样）；没登记的不还；
- plainShapeless：这一份对上的是不是无序配方、产物表只有一项。站点给的引擎配方（GetRecipesByInput(九格里第一件, "crafting_table", aux, -1)，
  前置包配配方也是这样问的）里，产物是这件成品、原料和九格里的东西一件对一件对得上的（不看摆放，标签格是引擎展开的名字列表）：
  全是无序、产物表只有一项才补；对得上的里有一条有序（有序配方的容器归它的 result 数组，站点已经给了：和原版工作台一样，不给有序配方开
  脚本还容器的路）、产物表不止一项、产物对上了却读不懂、一条都对不上（前置包自己判断的多重配方）都不补。宁可少还，不重复。
引擎配方的写法（3.10，前置包的 Rules/CraftRecipes 照它解析）：有序 {"pattern", "key": {符号: {"item": 名字或名字列表, "data"}}, "result": [...]}，
无序 {"ingredients": [{"item", "data", "count"}], "result": [{"item", "count", "data"}]}；原料不写 data、写 -1 或 32767 是不限数据值，名字列表也不限；
产物不写 data（或写 -1 / 32767）是 0。物品是 (名字, 数据值)。
"""
from ..Data import Remainders

ANY = 32767                         # 不限数据值
SHAPED, SHAPELESS = "shaped", "shapeless"

try:
    _UNICODE = unicode  # noqa: F821 - py2
except NameError:
    _UNICODE = str
_TEXTS = (str, _UNICODE)


def _text(value):
    """py2 的 unicode 换成 utf-8 的 str（引擎给的名字是 str）；别的原样。"""
    if isinstance(value, _UNICODE) and not isinstance(value, str):
        return value.encode("utf-8")
    return value


def _isInt(value):
    try:
        return not isinstance(value, bool) and int(value) == value
    except (TypeError, ValueError):
        return False


def _choices(entry):
    """一格原料 {"item": 名字或名字列表, "data"} -> frozenset((名字, 数据值或 ANY))；读不懂 None。"""
    if not isinstance(entry, dict):
        return None
    names, data = entry.get("item"), entry.get("data")
    listed = isinstance(names, (list, tuple))
    names = [_text(name) for name in (names if listed else [names]) if isinstance(name, _TEXTS) and name]
    if not names:
        return None
    aux = ANY if listed or not _isInt(data) or int(data) in (ANY, -1) else int(data)
    return frozenset((name, aux) for name in names)


def _results(entries):
    """产物表 -> [(名字, 数据值, 个数)]（第一项是成品）；有一项读不懂 None。"""
    entries = [entries] if isinstance(entries, dict) else entries
    if not isinstance(entries, (list, tuple)) or not entries:
        return None
    out = []
    for entry in entries:
        name = entry.get("item") if isinstance(entry, dict) else None
        if not isinstance(name, _TEXTS) or not name:
            return None
        data, count = entry.get("data"), entry.get("count")
        out.append((_text(name), int(data) if _isInt(data) and int(data) not in (ANY, -1) else 0, int(count) if _isInt(count) else 1))
    return out


def _slots(recipe):
    """配方里要用掉的每一件原料的选项（一件一项）和种类：(种类, [选项])；读不懂 None。"""
    pattern = recipe.get("pattern")
    if pattern:
        key = recipe.get("key")
        if not isinstance(key, dict) or not isinstance(pattern, (list, tuple)):
            return None
        key = dict((_text(symbol), entry) for symbol, entry in key.items())
        slots = []
        for row in pattern:
            for symbol in (_text(row) if isinstance(row, _TEXTS) else ()):
                if symbol != " ":
                    slots.append(_choices(key.get(symbol)))
        return (SHAPED, slots) if slots and None not in slots else None
    slots = []
    for entry in recipe.get("ingredients") or ():
        count = entry.get("count") if isinstance(entry, dict) else None
        slots.extend([_choices(entry)] * (int(count) if _isInt(count) and int(count) > 0 else 1))
    return (SHAPELESS, slots) if slots and None not in slots else None


def _accepts(options, item):
    return (item[0], ANY) in options or item in options


def _assign(items, slots):
    """一件对一格（不看摆放）：回溯找一种对法；同样的选项只试一次。"""
    if not items:
        return not slots
    first, rest, tried = items[0], items[1:], set()
    for index, options in enumerate(slots):
        if options in tried or not _accepts(options, first):
            continue
        tried.add(options)
        if _assign(rest, slots[:index] + slots[index + 1:]):
            return True
    return False


def plainShapeless(recipes, product, items):
    """
    recipes：引擎查到的配方（GetRecipesByInput 的一份）；product：这一份的成品 (名字, 数据值)；items：九格里的东西 [(名字, 数据值)]，一格一件。
    产物是 product、原料和 items 一件对一件对得上的配方：至少一条、全是无序、产物表只有一项 -> True（站点没还这一份的容器，要补）；
    有一条有序、产物表不止一项、产物对上了却读不懂、一条都没有 -> False（见模块说明）。
    """
    product = (_text(product[0]), product[1])
    items = tuple((_text(name), aux) for name, aux in items)
    found = False
    for recipe in recipes or ():
        if not isinstance(recipe, dict) or "input" in recipe or "reagent" in recipe:
            continue                                # 熔炉、酿造：不是合成配方
        results = _results(recipe.get("result"))
        if results is None or results[0][:2] != product:
            continue
        shape = _slots(recipe)
        if shape is None:
            return False                            # 产物对上了却读不懂：可能就是这一条，不补
        if len(shape[1]) != len(items) or not _assign(items, tuple(shape[1])):
            continue
        if shape[0] != SHAPELESS or len(results) > 1:
            return False
        found = True
    return found


def cellReturns(names):
    """九格（每格的物品名或 None，配方次序）-> [(格, 剩余物名)]：每格用掉一件，查剩余物表；没有剩余物的格不列。"""
    out = []
    for index, name in enumerate(names or ()):
        left = Remainders.craftRemainderOf(name) if name else None
        if left:
            out.append((index, left))
    return out
