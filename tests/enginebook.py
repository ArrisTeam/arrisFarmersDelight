# -*- coding: utf-8 -*-
"""enginebook - 前置包工作台站点补还容器的离线测试共用：引擎查到的工作台配方的写法、假的 GetRecipesByInput（不是测试本身，跑器只收 test_*.py）

引擎查到的工作台配方（3.10；前置包的 Rules/CraftRecipes、农夫乐事的 Shared/Rules/TableReturns 都照它解析；标签格是成员名字的列表，不限数据值）：
- 有序 {"pattern", "key": {符号: {"item", "data"}}, "result": [{"item", "count", "data"}, ...]}：result 数组整个留着，第二项起是合成时另给的东西
  （原版蛋糕的 3 个桶、蜂蜜块的 4 个瓶）；
- 无序 {"ingredients": [{"item", "data"}], "result": [{"item", "count", "data"}]}：引擎加载无序配方时只留 result 数组的第一项（Strata 引擎知识库
  08_recipes/types/shaped_shapeless.md §4），所以 shapeless() 缺省只给一项；extras 给的是"万一引擎报了全的"那种。
原料没写数据值的报成 32767（不限）。Book(配方…)：每条配方按它的每种原料（列表里的每个名字）都查得到，和引擎一样（不看 aux）；
call(名字, aux) 是农夫乐事 Compat/Diegesis/TableHooksLink.recipesByInput 的写法，query(名字, aux, 标签) 是前置包 Rules/CraftBooks.EngineBook 的写法；
asked 记下问过什么；answer 不是 None 时每次都答它（测引擎答不了：给 [None]）。
"""
import copy

ANY = 32767
TAG = "crafting_table"


def ingredient(option):
    """原料的一格：名字（不限数据值）、(名字, 数据值)、名字列表（标签）。"""
    if isinstance(option, list):
        return {"item": list(option)}
    if isinstance(option, tuple):
        return {"item": option[0], "data": option[1]}
    return {"item": option, "data": ANY}


def output(name, count=1, data=0):
    return {"item": name, "count": count, "data": data}


def shapeless(result, ingredients, count=1, extras=(), data=0):
    """无序配方：ingredients 一格一个（ingredient 的写法）；extras [(名字, 个数)]。"""
    return {"ingredients": [ingredient(option) for option in ingredients],
            "result": [output(result, count, data)] + [output(name, many) for name, many in extras]}


def shaped(result, pattern, key, count=1, extras=()):
    """有序配方：pattern 几行字符串，key {符号: ingredient 的写法}；extras [(名字, 个数)]：写进 result 数组的附带产物。"""
    return {"pattern": list(pattern), "key": dict((symbol, ingredient(option)) for symbol, option in key.items()),
            "result": [output(result, count)] + [output(name, many) for name, many in extras]}


def _names(recipe):
    entries = list(recipe.get("key", {}).values()) + list(recipe.get("ingredients", ()))
    names = set()
    for entry in entries:
        found = entry.get("item")
        names.update(found if isinstance(found, list) else [found])
    return names


class Book(object):
    def __init__(self, *recipes):
        self.recipes = list(recipes)
        self.asked = []
        self.answer = None

    def call(self, name, aux=0):
        self.asked.append((name, aux))
        if self.answer is not None:
            return self.answer[0]
        return [copy.deepcopy(recipe) for recipe in self.recipes if name in _names(recipe)]

    def query(self, name, aux, tag):
        return self.call(name, aux) if tag == TAG else []
