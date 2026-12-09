# -*- coding: utf-8 -*-
# runner: both
"""机械动力的联动配方（Compat/Create/CreateRecipes.py）对照 JE 农夫乐事的 data/farmersdelight/recipes/integration/create/（对照表 C-306–C-309）。

每条配方用假的机械动力 RecipeApi（createBuilder 给的东西记下每一句）登记一遍，和 JE 的 JSON 逐条比：配方 ID（arris:<种类>/<文件名>）、种类、
物品原料（JE 写 {"item"} 的这边写那件物品，写 {"tag"} 的这边写同一个标签在这边的名字——Shared/Data/Tags.JE_NAMES：forge:crops/tomato → common:tomato；
JE 一格一件，这边同样的几格并成一句 count=n——读机械动力的 planItemIngredientConsumption，数量按最大流分到各叠）、流体原料（JE 的流体标签换成机械动力的流体名：
forge:milk → create:milk、forge:chocolate → create:chocolate，量一样）、产物（数量、概率）、加工时间。
番茄酱原来写死 2 个 arris:tomato（别的模组并进 common:tomato 的番茄不认），JE 是 2 × #forge:crops/tomato（C-308）。
"""
from __future__ import print_function

import collections
import io
import json
import os
import sys
import types

import fdtest

PACKAGE = fdtest.SCRIPTS
JE_DIR = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "resources", "data", "farmersdelight", "recipes",
                      "integration", "create")
JE_FLUIDS = {"forge:milk": "create:milk", "forge:chocolate": "create:chocolate"}
JE_ITEMS = {"farmersdelight:chocolate_pie": "arris:chocolate_pie_item"}     # 派的物品这边是 *_item（方块名是派本身）
Tags = fdtest.load("Shared.Data.Tags")


class Recorder(object):
    """createBuilder 给的东西：记下每一句，register 时把整条交给 api。"""

    def __init__(self, api, recipeId, kind):
        self.api, self.recipe = api, {"id": recipeId, "kind": kind, "items": collections.Counter(), "fluids": [], "outputs": [],
                                      "time": None}

    def ingredient(self, item, count=1, data=None):
        self.recipe["items"][("item", item)] += count
        return self

    def ingredientTag(self, tag, count=1):
        self.recipe["items"][("tag", tag)] += count
        return self

    def fluidIngredient(self, fluid, amount=1000):
        self.recipe["fluids"].append((fluid, amount))
        return self

    def output(self, item, count=1, data=0, chance=None):
        self.recipe["outputs"].append((item, count, 1.0 if chance is None else chance))
        return self

    def outputWithChance(self, item, chance, count=1):
        self.recipe["outputs"].append((item, count, chance))
        return self

    def processingTime(self, ticks):
        self.recipe["time"] = ticks
        return self

    def register(self):
        self.api.registered.append(self.recipe)


class RecipeApi(object):
    def __init__(self):
        self.registered = []

    def createBuilder(self, recipeId, kind):
        return Recorder(self, recipeId, kind)


def _module(name, **names):
    module = types.ModuleType(PACKAGE + "." + name)
    module.__dict__.update(names)
    sys.modules[module.__name__] = module
    return module


API = RecipeApi()
_serverApi = type("ServerApi", (object,), {"ImportModule": staticmethod(lambda path: API)})
_module("QuModLibs.Server", serverApi=_serverApi, Listen=lambda event: (lambda func: func))
Recipes = fdtest.load("Compat.Create.CreateRecipes")


def _ours():
    """{配方 ID: 记下的那一条}（经 _registerAll 登记一次）。"""
    del API.registered[:]
    Recipes._REGISTERED = False
    Recipes._registerAll()
    found = dict((recipe["id"], recipe) for recipe in API.registered)
    assert len(found) == len(API.registered) == 12, sorted(found)
    return found


def _alias():
    return dict((jeName, tag) for tag, names in Tags.JE_NAMES.items() if tag in Tags.ITEM_TAGS for jeName in names)


def _item(name):
    return JE_ITEMS.get(name) or name.replace("farmersdelight:", "arris:")


def _javas():
    """{这边的配方 ID: JE 那一条换成这边的名字之后的样子}。"""
    alias, found = _alias(), {}
    for kind in sorted(os.listdir(JE_DIR)):
        for name in sorted(os.listdir(os.path.join(JE_DIR, kind))):
            with io.open(os.path.join(JE_DIR, kind, name), encoding="utf-8") as handle:
                doc = json.load(handle)
            assert doc["type"] == "create:" + kind, name
            items, fluids = collections.Counter(), []
            for entry in doc["ingredients"]:
                if "fluidTag" in entry:
                    fluids.append((JE_FLUIDS[entry["fluidTag"]], entry["amount"]))
                elif "tag" in entry:
                    items[("tag", alias[entry["tag"]])] += entry.get("count", 1)
                else:
                    items[("item", _item(entry["item"]))] += entry.get("count", 1)
            outputs = [(_item(entry["item"]), entry.get("count", 1), entry.get("chance", 1.0)) for entry in doc["results"]]
            recipeId = "arris:%s/%s" % (kind, name[:-len(".json")])
            found[recipeId] = {"id": recipeId, "kind": kind, "items": items, "fluids": fluids, "outputs": outputs,
                               "time": doc.get("processingTime")}
    return found


def testTomatoSauceTakesTheTomatoTagLikeJava():
    """C-308：JE 是 2 × #forge:crops/tomato + 碗；这边是 2 × common:tomato（标签）+ 碗。离线也查（不要 .refs）。"""
    sauce = _ours()["arris:mixing/tomato_sauce_from_mixing"]
    assert sauce["items"] == collections.Counter({("tag", Tags.TOMATO): 2, ("item", "minecraft:bowl"): 1}), sauce["items"]
    assert "forge:crops/tomato" in Tags.JE_NAMES[Tags.TOMATO]


def testEveryRecipeIsJavasOwn():
    if not os.path.isdir(JE_DIR):
        print("跳过：没有 JE 的源码（.refs/FarmersDelight）")
        return
    ours, javas = _ours(), _javas()
    assert sorted(ours) == sorted(javas), (sorted(ours), sorted(javas))
    for recipeId, java in sorted(javas.items()):
        assert ours[recipeId] == java, "%s：\n这边 %r\nJE   %r" % (recipeId, ours[recipeId], java)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
