# -*- coding: utf-8 -*-
"""TableHooksLink - 前置包的原版工作台站点上登记农夫乐事的两条规则：砧板菜不让在那里做、做完还容器（服务端）

沉浸式交互前置的原版工作台（它的内容包 Vanilla/）是脚本合成，引擎的 CraftItemOutputChangeServerEvent 不再触发：农夫乐事挂在这个事件上的
DishCrafts（拦砧板菜）、Server/CraftReturns（补还无序配方的容器）在那张工作台上不起作用，附属包照它写的补还也一样。这里把两条规则登到它的接口上
（serverApi.ImportModule(HOOKS)：addVeto / addRemainder，接口说明在前置包的 Vanilla/Server/TableHooks.py；背包场景的 2×2 也问这两个，
那里的九格是四格）：
- dishVeto（board 那一步登：砧板站点登上了、配置的 remove_crafting_recipes 开着，和 DishCrafts 同一个条件）：九格里的原料正好是砧板菜的
  某条配方（Shared/Rules/DishStation.isDishCraft）就拒，给玩家看的话是 Tips.DISH_ON_BOARD（语言键 + 中文，前置包那边按玩家的语言查）；
- returns（table 那一步登）：每做一份问一次，按下面的先后，只走一条（不重复）：
  1. 成品对上本包的无序配方（Shared/Data/CraftReturns，Crafting.entryFor / returnsOf，一份每格还一件，面团的水桶原样留下）就把容器放回原来那一格
     （前置包那边：放不回进背包，再放不下掉在脚下）——和 Server/CraftReturns 同一份规则；
  2. 下游包在 Food.shapedRecipeContainerDict 登记的成品（生成的表里没有的）照旧契约每份还一个（进背包）；
  3. 别的配方（附属包的、原版的、本包表里没有的写法）：九格里每件用掉的原料查剩余物表（Shared/Data/Remainders：下游经 ext.registerRemainder
     登记的也在），一份每格还一件、放回原格——只在这一份对上的是无序配方时（Shared/Rules/TableReturns：有序配方的容器写在 result 数组里，
     站点自己给）。要不要补问引擎（recipesByInput），按成品和九格里的东西记着（_kinds，最多 KINDS_MOST 种）；九格里没有带剩余物的东西就不问。
九格是前置包给的配方朝向的物品字典（或 None），这几条规则只看有哪些原料，朝向不要紧。
前置包里没有这个模块（旧版本，比如还没有 Vanilla/ 的：引擎这时抛 ImportError: No module named …，不给 None，经 Compat/OtherMods
安静地当没有）：两样都不登，那张工作台本来也不存在；这个模块导入出错（经 Compat/OtherMods，打一次日志）也当它不在——
board 那一步登否决时不再把异常抛出去，后面收砧板开关、旁观的切菜声照开。
"""
from . import BoardSwitch
from .. import OtherMods
from ...QuModLibs.Server import serverApi
from ...Server.Helpers.Engine import compFactory, levelId
from ...Shared.Data import Tips
from ...Shared.Data.CraftReturns import CraftReturns
from ...Shared.Data.Food import shapedRecipeContainerDict
from ...Shared.Rules import Crafting, DishStation, TableReturns

HOOKS = "arrisDiegesisScripts.Vanilla.Server.TableHooks"
API_VERSION = 1                     # 这里用到的接口（addVeto / addRemainder、话可以带语言键）从它的第 1 版起就有
RECIPE_TAG = "crafting_table"       # 前置包的工作台、背包 2×2 配配方问的都是这个标签下的引擎配方
KINDS_MOST = 64
_kinds = {}                         # (成品名, 成品 aux, 九格里的东西排好序) -> 要不要补（TableReturns.plainShapeless）；引擎答不了的不记


def hooks():
    """前置包的工作台接口模块；前置包里没有它（旧版本：引擎抛 ImportError，OtherMods 不出声）、它导入出错（OtherMods 打一次日志）或接口版本不够是 None。"""
    found = OtherMods.find(serverApi.ImportModule, HOOKS)
    return found if found is not None and getattr(found, "API_VERSION", 0) >= API_VERSION else None


def _name(item):
    return (item or {}).get("newItemName") or (item or {}).get("itemName")


def _aux(item):
    value = (item or {}).get("newAuxValue")
    value = (item or {}).get("auxValue") if value is None else value
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _stack(name, count, aux=0):
    return {"newItemName": name, "newAuxValue": aux, "count": count}


def gridOf(cells):
    """九格（物品字典或 None）-> {格: (物品名, 个数)}：和 Server/CraftReturns.readGrid 读出来的是同一种写法，Shared/Rules/Crafting 直接用。"""
    return dict((index, (_name(cell), int(cell.get("count") or 1))) for index, cell in enumerate(cells or ()) if cell and _name(cell))


def dishVeto(playerId, product, cells):
    """改在砧板上摆的菜：这张工作台不做，告诉玩家去砧板。这个玩家在设置里关了砧板（报上来的，BoardSwitch）就照做：他开不了砧板站点。"""
    if not BoardSwitch.boardOn(playerId):
        return None
    if not DishStation.isDishCraft(_name(product), Crafting.namesOf(gridOf(cells))):
        return None
    return Tips.DISH_ON_BOARD


def returns(playerId, product, cells):
    """这一份另外还回来的容器：[(格或 None, 物品)]（三条的先后见模块说明）。"""
    result = _name(product)
    entries = CraftReturns.get(result)
    if entries:
        grid = gridOf(cells)
        entry = Crafting.entryFor(entries, grid)
        if entry is not None:
            return [(index, _stack(left, count)) for index, left, count in Crafting.returnsOf(entry, grid, 1)]
    else:
        container = shapedRecipeContainerDict.get(result)
        if container:
            return [(None, _stack(container["itemName"], 1, container.get("auxValue", 0)))]
    return anyRecipe(product, cells)


def anyRecipe(product, cells):
    """不是本包无序配方、也不在旧契约表里的一份：每格用掉的原料有剩余物就还一件、放回原格，只在对上的是无序配方时（TableReturns）。"""
    plan = TableReturns.cellReturns([_name(cell) if cell else None for cell in cells or ()])
    if not plan or not needsReturns(product, cells):
        return []
    return [(index, _stack(left, 1)) for index, left in plan]


def needsReturns(product, cells):
    """这一份对上的是不是无序配方、产物表只有一项（TableReturns.plainShapeless）：问引擎，按成品和九格里的东西记着。引擎答不了当不是（不记）。"""
    items = [(_name(cell), _aux(cell)) for cell in cells or () if cell and _name(cell)]
    if not items:
        return False
    key = (_name(product), _aux(product), tuple(sorted(items)))
    if key not in _kinds:
        recipes = recipesByInput(items[0][0], items[0][1])
        if recipes is None:
            return False
        if len(_kinds) >= KINDS_MOST:
            _kinds.clear()
        _kinds[key] = TableReturns.plainShapeless(recipes, key[:2], items)
    return _kinds[key]


def recipesByInput(name, aux):
    """引擎里这件东西当原料的工作台配方（GetRecipesByInput(名字, RECIPE_TAG, aux, -1)，前置包配配方也这样问：九格里第一件）；答不了 None。"""
    try:
        found = compFactory.CreateRecipe(levelId).GetRecipesByInput(str(name), RECIPE_TAG, int(aux), -1)
    except Exception:  # noqa: BLE001 - 引擎口出什么错都当答不了：不补，不带倒站点的这一次合成
        return None
    return found if isinstance(found, list) else None


def forget():
    """丢掉记着的"要不要补"（测试用）。"""
    _kinds.clear()


def addDishVeto():
    """board 那一步调（砧板站点登上了、remove_crafting_recipes 开着）：登上否决。返回登上了没有。"""
    found = hooks()
    if found is not None:
        found.addVeto(dishVeto)
    return found is not None


def addReturns():
    """table 那一步调：登上还容器。返回登上了没有。"""
    found = hooks()
    if found is not None:
        found.addRemainder(returns)
    return found is not None
