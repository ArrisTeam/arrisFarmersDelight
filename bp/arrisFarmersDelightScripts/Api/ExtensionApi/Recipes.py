# -*- coding: utf-8 -*-
"""Recipes - 门面上的配方接口 ext.recipes：厨锅（cooking）、砧板（cutting）、营火烹饪（campfire_cooking）的登记、查询、删除（双端，不碰引擎）

    createBuilder(配方 ID, 类型)          一句一句写（RecipeBuilder），.register() 登记
    registerFromJson(JSON 文本或字典, 配方 ID=None)   JE 写法的配方 JSON（Shared/Rules/RecipeJson.py）；ID 不给就用 JSON 里的 "id"
    getRecipeById(ID) / getRecipesOfType(类型)        查：写成 JE 配方 JSON 的样子（带 "id"），删掉的查不到
    findRecipe(类型, 物品名, aux=0, tool=None)  砧板 / 营火：这件东西放上去按哪条配方做（和砧板、煎锅自己认的一样）；给了 tool（砧板）：
                                           拿它切按哪条（同一样原料几条配方各用各的工具）；同上的样子，没有是 None
    findRecipes(类型, 物品名, aux=0)       砧板 / 营火：这件东西能按哪几条做（砧板按认的先后，第一条就是 findRecipe 不给工具时那条）；没有是 []
    toolFits(配方 ID, 物品)                砧板：这件东西能不能当这条砧板配方的工具（和砧板自己判的一样）；不是砧板配方、没有这条是 False
    removeRecipe(ID)                       删：厨锅打墓碑，砧板 / 营火真删（表同步把删除发给客户端）
    matchCooking(物品列表)                 只读：这几件东西在厨锅里做成什么（给别的模组的锅做回退）；没有是 None
    onRecipesChanged(处理函数)             syncToClients 之后、行为包里的配方 JSON 读完之后调 handler(event)：event.types、event.recipeIds
    syncToClients(类型=None, ID=None)      进服之后改了配方：现在就发给在线的玩家（不调也会在 5 秒内补发，见 Server/TableSync.py）
登记、删除、syncToClients、onRecipesChanged 只在服务端（客户端一律返回 {"ok": False, "error": "server_only"}，不抛：两端可以共用登记的代码）；
查询、matchCooking、toolFits 两端都能用（客户端读的是表同步过来的那一份）。服务端要做的引擎的事（现在就同步）由服务端入口在广播 ready 之前交进来（provide）。
"""
import json
import traceback

from . import CuttingTables, DeviceCalls, RecipeIds, RecipeTables, RecipeViews
from .RecipeBuilder import RecipeBuilder
from ...Shared.Data.Cooking import CanCookedFoodDict
from ...Shared.Data.CookingPotRecipes import CookingPotRecipeList
from ...Shared.Rules import CookingPot, CuttingRecipes, CuttingStation, ItemTags, Knives, RecipeJson
from ...Shared.Rules.TableWire import isInt

_services = {}                 # 服务端入口交进来的：{"syncNow": 现在就把表同步发给在线玩家的函数}
_handlers = []                 # onRecipesChanged 登记的处理函数（按登记的先后，不重复）
_reported = set()              # 出过错、已经打过调用栈的处理函数（同一个只打一次）


def provide(**services):
    """服务端入口（Server/ExtensionReady.py）交进来引擎那边的事：syncNow=函数。"""
    _services.update(services)


class RecipesChanged(object):
    """onRecipesChanged 的处理函数收到的：types 是改动涉及的配方类型（"cooking" / "cutting" / "campfire_cooking"，不分类型时 None），
    recipeIds 是调用方给的配方 ID（没给时 None）。以后只加属性，不改已有的。"""

    def __init__(self, types, recipeIds):
        self.types = types
        self.recipeIds = recipeIds


def notify(types=None, recipeIds=None):
    """按登记的先后调 onRecipesChanged 的处理函数；一个抛了异常只打一次调用栈，不耽误别的。"""
    event = RecipesChanged(types, recipeIds)
    for handler in list(_handlers):
        try:
            handler(event)
        except Exception:  # noqa: BLE001 - 别的模组的处理函数出错不能连累农夫乐事和别的处理函数
            if id(handler) not in _reported:
                _reported.add(id(handler))
                print("[arrisFarmersDelight] 新联动接口：onRecipesChanged 的处理函数出错（别的模组的），之后再出错不再打印")
                traceback.print_exc()


def _list(value):
    if value is None:
        return None
    return [value] if not isinstance(value, (list, tuple)) else list(value)


def _asItem(item):
    """物品字典 / (物品名, aux) / 物品名 -> 物品字典；空的是 None。"""
    if isinstance(item, dict):
        return item if item.get("newItemName") else None
    if isinstance(item, (tuple, list)) and len(item) == 2:
        return {"newItemName": item[0], "newAuxValue": item[1], "count": 1}
    return {"newItemName": item, "newAuxValue": 0, "count": 1} if item else None


def asTool(item):
    """toolFits / findRecipe 的工具、ext.isKnife 的那件东西 -> (物品名 str, aux int)；不是一件物品是 None。物品字典和 ext.devices 的 item 用同一个标准查
    （DeviceCalls.validItem：count 是 0、aux 不是整数、耐久 / 附魔写错的都不算，board.cut 拿它会回 bad_args）；(物品名, aux)、物品名照旧。"""
    if isinstance(item, dict):
        return (DeviceCalls.text(item["newItemName"]), int(item.get("newAuxValue") or 0)) if DeviceCalls.validItem(item) else None
    name, aux = item if isinstance(item, (tuple, list)) and len(item) == 2 else (item, 0)
    name = RecipeJson.text(name)
    return (name, int(aux)) if isinstance(name, str) and name and isInt(aux) else None


class Recipes(object):
    """一端的 ext.recipes。"""

    def __init__(self, side):
        self._side = side

    def _refused(self, recipeId=None):
        return RecipeTables.answer(False, "server_only", recipeId) if self._side != "server" else None

    def createBuilder(self, recipeId, recipeType):
        return RecipeBuilder(recipeId, recipeType, self._register)

    def registerFromJson(self, source, recipeId=None):
        """登记一份 JE 写法的配方 JSON（文本或已经读出来的字典）；配方 ID 不给就用 JSON 里的 "id"。"""
        refused = self._refused(recipeId)
        if refused is not None:
            return refused                   # 客户端：先答 server_only，坏文本也一样（不先去读它）
        data = source
        if not isinstance(source, dict):
            try:
                data = json.loads(source)
            except (TypeError, ValueError) as error:
                return RecipeTables.answer(False, "invalid_json", recipeId, message=str(error))
        return self._register(data, recipeId if recipeId is not None else (data.get("id") if isinstance(data, dict) else None))

    def _register(self, data, recipeId, problem=None):
        """登记一份 JE 写法的字典；problem 是 Builder 记下的写法上的错（有就答 invalid_recipe，不去读 data）。"""
        refused = self._refused(recipeId)
        if refused is not None:
            return refused
        recipeId = RecipeJson.text(recipeId)
        if RecipeIds.split(recipeId) is None:
            return RecipeTables.answer(False, "invalid_id", recipeId)
        if problem is not None:
            return RecipeTables.answer(False, "invalid_recipe", recipeId, message=problem)
        spec, problem = RecipeJson.parse(data)
        if problem is not None:
            return RecipeTables.answer(False, "invalid_recipe", recipeId, message=problem)
        return RecipeTables.register(spec, recipeId)

    def getRecipeById(self, recipeId):
        """这个 ID 的配方（JE 配方 JSON 的样子，带 "id"）；没有或已经删了是 None。"""
        return RecipeViews.view(recipeId)

    def getRecipesOfType(self, recipeType):
        """这一类的全部配方（同上的样子）；类型不认识是 []。"""
        kind = RecipeIds.typeOf(recipeType)
        return [RecipeViews.viewAt(found, recipeId) for recipeId, found in RecipeTables.entriesOf(kind)] if kind else []

    def findRecipe(self, recipeType, itemName, aux=0, tool=None):
        """砧板 / 营火：这件东西（物品名, aux）放上去按哪条配方做，和砧板、煎锅自己认的一样（砧板精确的那条先，再按标签：
        CuttingRecipes.recipesOf；营火只认农夫乐事的表，引擎自己的营火配方不在这里）。JE 配方 JSON 的样子（带 "id"），没有是 None。
        tool（砧板；物品字典、(物品名, aux) 或物品名）：拿它切按哪条——同一样原料几条配方各用各的工具，取第一条工具对得上的，和砧板自己挑的一样；
        不给是第一条（原来的含义）；给的不是一件物品、它一条都切不了是 None。营火不看 tool。
        厨锅是几件一起放的：用 matchCooking。类型不认识、物品名不是文字也是 None。"""
        found = self._candidates(recipeType, itemName, aux)
        kind = RecipeIds.typeOf(recipeType)
        if tool is not None and kind == "cutting":
            held = asTool(tool)
            found = [one for one in found if held is not None and CuttingRecipes.fitsTool(held[0], ItemTags.typeOf(*held), one[1], Knives.isKnife)]
        return RecipeViews.viewAt(*found[0][2:]) if found else None

    def findRecipes(self, recipeType, itemName, aux=0):
        """砧板 / 营火：这件东西（物品名, aux）能按哪几条配方做（同上的样子），按认的先后：砧板精确的几条、再是按标签的（同一样原料第一条在前），
        第一条就是 findRecipe 不给工具时给的那条；营火最多一条。做不了、类型不认识、物品名不是文字是 []。"""
        return [RecipeViews.viewAt(*one[2:]) for one in self._candidates(recipeType, itemName, aux)]

    @staticmethod
    def _candidates(recipeType, itemName, aux):
        """[(原料键, 条目, 位置, ID)]：砧板按 CuttingRecipes.recipesOf 的先后，营火是表里那条。"""
        kind, name = RecipeIds.typeOf(recipeType), RecipeJson.text(itemName)
        if not isinstance(name, str) or not name or not isInt(aux):
            return []
        if kind == "cutting":
            return [(key, entry, CuttingTables.located(key, entry), CuttingTables.idOf(key, entry))
                    for key, entry in CuttingRecipes.recipesOf((name, aux))]
        if kind == "campfire_cooking" and name in CanCookedFoodDict:
            return [(name, CanCookedFoodDict[name], (kind, name), RecipeTables.idOfKey(kind, name))]
        return []

    def toolFits(self, recipeId, item):
        """砧板：item（物品字典、(物品名, aux) 或物品名）能不能当 recipeId 这条砧板配方的工具，和砧板自己判的同一条规则（CuttingStation.fitsTool：
        配方列出的工具、要求的物品类型（引擎的 itemType，经 ItemTags.typeOf 问）、刀切的配方另认任何刀（Knives.isKnife：knifeList、arris:knife /
        common:knife 标签））。配方不是砧板配方、没有这条（删了也算）、item 不是一件物品（物品字典照 ext.devices 的 item 查：count 0、aux 不是整数
        都不算），都是 False，不抛。"""
        recipeId, tool = RecipeJson.text(recipeId), asTool(item)
        found = RecipeTables.find(recipeId) if isinstance(recipeId, str) and recipeId else None
        if found is None or found[0] != "cutting" or tool is None:
            return False
        name, aux = tool
        return bool(CuttingStation.fitsTool(name, ItemTags.typeOf(name, aux), RecipeTables.entryOf(found), Knives.isKnife))

    def removeRecipe(self, recipeId):
        return self._refused(recipeId) or RecipeTables.remove(recipeId)

    def matchCooking(self, items):
        """只读：这几件东西（物品字典、(物品名, aux) 或物品名，一件算一格）在厨锅里做成什么：
        {"id", "result": 成品物品字典（count 是一份出几个）, "container": 盛它的容器 (物品名, aux) 或 None, "pushItems": 余料}；做不成是 None。"""
        dicts = [_asItem(item) for item in items or ()]
        index = CookingPot.matchIndex(dicts)
        if index is None:
            return None
        meal, pushed = CookingPot.matchRecipe(dicts)
        index = int(index)                   # 上面已经排除了 None（机审的 pylint 推不出来）
        vessel = CookingPot.vesselOf(meal["newItemName"])     # 锅实际会用的：这个成品的第一条活配方的容器（锅只记得成品）
        return {"id": RecipeIds.cookingIds(CookingPotRecipeList)[index], "result": meal,
                "container": tuple(vessel) if vessel else None, "pushItems": pushed}

    def onRecipesChanged(self, handler):
        refused = self._refused()
        if refused is not None:
            return refused
        if not callable(handler):
            return RecipeTables.answer(False, "invalid_handler", None)
        if handler not in _handlers:
            _handlers.append(handler)
        return RecipeTables.answer(True, None, None)

    def syncToClients(self, recipeTypes=None, recipeIds=None):
        """进服之后改了配方：现在就把表的改动发给在线的玩家，再通知 onRecipesChanged 的处理函数。"""
        refused = self._refused()
        if refused is not None:
            return refused
        types = _list(recipeTypes)
        if types is not None and any(RecipeIds.typeOf(value) is None for value in types):
            return RecipeTables.answer(False, "invalid_recipe_types", None)
        syncNow = _services.get("syncNow")
        if syncNow is not None:
            syncNow()
        notify([RecipeIds.typeOf(value) for value in types] if types is not None else None, _list(recipeIds))
        return RecipeTables.answer(True, None, None)
