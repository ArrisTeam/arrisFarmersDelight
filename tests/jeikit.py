# -*- coding: utf-8 -*-
"""jeikit - JEI 配方页测试的假引擎（不是测试本身，跑器只收 test_*.py）

Compat/Jei 的模块只经 Client/Engine 碰引擎：这里换上假的 Client/Engine——GetChinese 按 lang 里的那一份语言文件答（unicode，和引擎一样；
没有的键原样还回去）、物品的整份悬浮文字写成 "name:物品名"、ImportModule 给出假的 arrisJei（注册表是 current["registry"]）。
假的注册表记下登记的分类、按成品 / 按原料登记的配方；假的配方页控件记下画了什么：物品、显隐、贴图、字、悬浮文字。
先 install()，再 load("模块名") 取 Compat/Jei 下的模块。
"""
from __future__ import print_function

import io
import os
import sys
import types

import fdtest

TEXTS = os.path.join(fdtest.ROOT, "rp", "texts")
JEI = "arrisJeiScripts.api.jei"
lang = {}
current = {"registry": None}


def _u(text):
    return text.decode("utf-8") if isinstance(text, bytes) else text


def langFile(name):
    """语言文件：{键: 那一句}（## 开头的是注释）。"""
    found = {}
    with io.open(os.path.join(TEXTS, name), encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#"):
                key, _, text = line.partition("=")
                found[key] = text
    return found


def useLanguage(name):
    """之后 GetChinese 按 name（"zh_CN" / "en_US"）的语言文件答；None：一句都查不到。"""
    lang.clear()
    if name:
        lang.update(langFile(name + ".lang"))


class Registry(object):
    """arrisJei 的注册表：记下登记的分类（registerRecipeType 的参数）和配方。"""

    def __init__(self):
        self.types, self.byResult, self.byInput = [], {}, {}

    def registerRecipeType(self, *args):
        self.types.append(args)
        return True

    def setRecipeByResult(self, tag, item, found):
        self.byResult[(tag, tuple(item[:2]))] = found

    def setRecipeByInput(self, tag, item, found):
        self.byInput[(tag, tuple(item[:2]))] = found

    @staticmethod
    def getAllRegisteredItems():
        return []


BUILT_IN = {"RECIPE_CATALYSTS": "campfire", "INGREDIENT_INFO": "information", "COMPOSTING_RECIPES": "composting"}     # 新版 arrisJei 内置的几类


class Jei(object):
    """照 arrisJei core/registry.py 查法的假注册表：分类按登记的先后、两个方向的静态表、懒加载函数（不缓存的答了就不看静态的）。
    Jei() 是旧版；Jei("RECIPE_CATALYSTS", ...) 带上新口的能力标志，没给标志就调那个口的算错（旧版上没有它）。
    催化剂照 arrisJei：只给名字的是 (名字, None)，类型没注册也先记着；物品列表到齐的回调记在 ready 里，测试自己叫。"""

    def __init__(self, *flags):
        self.order, self.static, self.loaders, self.catalysts, self.ready, self.providers, self.info = [], {}, {}, {}, [], {}, []
        self.compost, self.opened = {}, []
        self.hiddenNames = set()                        # 强制隐藏的物品名（addForceHiddenItems，1.0.15 就有，不看能力标志）
        for flag in flags:
            setattr(self, flag, True)
            if flag in BUILT_IN:
                self.order.append(BUILT_IN[flag])

    def _need(self, flag):
        assert getattr(self, flag, False), "旧版 arrisJei 没有 %s 的口" % flag

    def registerRecipeType(self, name, *args):
        if name not in self.order:
            self.order.append(name)
        return True

    def getRecipeType(self, name):
        return name if name in self.order else None

    def setRecipeByResult(self, name, item, found):
        self.static[(name, "result", tuple(item[:2]))] = list(found)

    def setRecipeByInput(self, name, item, found):
        self.static[(name, "input", tuple(item[:2]))] = list(found)

    def setLazyLoaderByResult(self, name, loader, cache=True):
        self.loaders[(name, "result")] = (loader, cache)

    def setLazyLoaderByInput(self, name, loader, cache=True):
        self.loaders[(name, "input")] = (loader, cache)

    def _query(self, name, direction, item):
        if name not in self.order:
            return None
        if name == "information":
            return [{"items": list(items), "lines": list(texts)} for items, texts in self.info if item[0] in items]
        if name == "composting":
            key = tuple(item[:2])
            return [{"item": key, "chance": self.compost[key]}] if direction == "input" and key in self.compost else []
        static = self.static.get((name, direction, tuple(item[:2])), [])
        loader, cache = self.loaders.get((name, direction), (None, None))
        extra = list(loader((item[0], item[1], False, {})) or ()) if loader else []
        return extra if extra and not cache else static + extra

    def getRecipeByResult(self, name, item):
        return self._query(name, "result", item)

    def getRecipeByInput(self, name, item):
        return self._query(name, "input", item)

    def getAllRecipeByInput(self, item):
        found = ((name, self._query(name, "input", item)) for name in self.order)
        return dict((name, recipes) for name, recipes in found if recipes)

    def ask(self, name, direction, itemName, aux=0):
        """照 arrisJei 的查法问一件东西（懒加载函数收到的是 (名字, aux, 附没附魔, userData)）。"""
        return self._query(name, direction, (itemName, aux))

    @staticmethod
    def _key(item):
        return (item, None) if not isinstance(item, (tuple, list)) else tuple(item[:2])

    def registerRecipeCatalyst(self, item, names):
        self._need("RECIPE_CATALYSTS")
        for name in [names] if not isinstance(names, (tuple, list)) else names:
            found = self.catalysts.setdefault(name, [])
            if self._key(item) not in found:
                found.append(self._key(item))
        return True

    def unregisterRecipeCatalyst(self, item, names=None):
        self._need("RECIPE_CATALYSTS")
        removed = False
        for name in list(self.catalysts) if names is None else ([names] if not isinstance(names, (tuple, list)) else names):
            if self._key(item) in self.catalysts.get(name, []):
                self.catalysts[name].remove(self._key(item))
                removed = True
        return removed

    def setRecipeCatalysts(self, name, items):
        self._need("RECIPE_CATALYSTS")
        self.catalysts[name] = []
        for item in items or ():
            self.registerRecipeCatalyst(item, name)
        return True

    def getRecipeCatalysts(self, name):
        self._need("RECIPE_CATALYSTS")
        return list(self.catalysts.get(name, [])) if name in self.order else None

    def setAllRecipesProvider(self, name, provider):
        self._need("ALL_RECIPES")
        if name not in self.order or (provider is not None and not callable(provider)):
            return False
        self.providers[name] = provider
        return True

    def getAllRecipes(self, name):
        """静态登的并上 provider() 给的，同一条只出现一次（照 arrisJei 的 distinct：相等就算同一条）。"""
        self._need("ALL_RECIPES")
        if name not in self.order:
            return None
        static = [recipe for key, recipes in self.static.items() if key[0] == name for recipe in recipes]
        provided = list(self.providers[name]() if self.providers.get(name) else ())
        found = []
        for recipe in static + provided:
            if recipe not in found:
                found.append(recipe)
        return found

    def addIngredientInfo(self, items, *texts):
        """几件共用一页：记成 [(物品, ...), (文字, ...)]。"""
        self._need("INGREDIENT_INFO")
        entry = (tuple(items) if isinstance(items, (tuple, list)) else (items,), texts)
        if entry not in self.info:
            self.info.append(entry)
        return True

    def addIngredientInfoEach(self, items, *texts):
        """一件一页。"""
        self._need("INGREDIENT_INFO")
        for item in items if isinstance(items, (tuple, list)) else (items,):
            self.addIngredientInfo([item], *texts)
        return True

    @staticmethod
    def _item(item):
        return tuple(item[:2]) if isinstance(item, (tuple, list)) else item

    def addCompostable(self, item, chance):
        self._need("COMPOSTING_RECIPES")
        self.compost[self._item(item)] = chance
        return True

    def removeCompostable(self, item):
        self._need("COMPOSTING_RECIPES")
        return self.compost.pop(self._item(item), None) is not None

    def addForceHiddenItems(self, items):
        self.hiddenNames.update(items)

    def isForceHidden(self, item):
        return item[0] in self.hiddenNames

    def isItemListReady(self):
        self._need("ITEM_LIST_READY")
        return True

    def openJeiItemRecipeUI(self, item, mode="RecipesByResult", autoClose=False, recipeType=None):
        """照 arrisJei：这个方向上一条都没有就不打开；按用途打开时（新版）物品是哪一类的催化剂，这一类的全部配方也算它的用途。"""
        self.opened.append((item[0], mode, recipeType))
        direction = "input" if mode == "RecipesByInput" else "result"
        found = [name for name in self.order if self._query(name, direction, item)]
        if direction == "input" and getattr(self, "RECIPE_CATALYSTS", False):
            found += [name for name, keys in self.catalysts.items() if (item[0], None) in keys
                      and (not getattr(self, "ALL_RECIPES", False) or self.getAllRecipes(name))]
        return bool(found)

    def whenItemListReady(self, callback):
        self._need("ITEM_LIST_READY")
        self.ready.append(callback)
        return True


class Control(object):
    """配方页上的一个控件。"""

    def __init__(self, path):
        self.path, self.item, self.visible, self.sprite, self.text, self.bag = path, None, None, None, None, None

    def asItemRenderer(self):
        return self

    def asLabel(self):
        return self

    def asImage(self):
        return self

    def asGrid(self):
        return self

    def SetGridDimension(self, size):
        self.dimension = tuple(size)

    def SetUiItem(self, name, aux, *more):
        self.item = (name, aux)
        return True

    def SetVisible(self, flag):
        self.visible = bool(flag)

    def SetSprite(self, path):
        self.sprite = path

    def SetText(self, text):
        self.text = text

    def SetPropertyBag(self, bag):
        self.bag = dict(bag)


class Page(object):
    """一条配方的控件：按路径取，同一个路径是同一个控件（翻页复用控件时也是这样）。"""

    def __init__(self):
        self.controls = {}

    def GetChildByPath(self, path):
        return self.controls.setdefault(path, Control(path))

    def hover(self, path):
        """path 那一格的悬浮文字（unicode）。"""
        return _u(self.controls[path + "/button_ref/hover/hover_text"].bag["#hover_text"])

    def item(self, path):
        return self.controls[path + "/item_cell/item/item_renderer"].item


def install():
    class _Game(object):
        @staticmethod
        def GetChinese(key):
            return lang.get(_u(key), key)

    class _Item(object):
        @staticmethod
        def GetItemFormattedHoverText(name, aux, showCategory=False, userData=None):
            return "name:" + name

    class _Factory(object):
        @staticmethod
        def CreateGame(target):
            return _Game()

        @staticmethod
        def CreateItem(target):
            return _Item()

    jei = types.ModuleType(JEI)
    jei.JeiRecipeRegistry = type("JeiRecipeRegistry", (object,), {"getInstance": staticmethod(lambda: current["registry"])})
    engine = types.ModuleType(fdtest.SCRIPTS + ".Client.Engine")
    engine.compFactory, engine.levelId = _Factory(), "level"
    engine.clientApi = type("ClientApi", (object,), {"ImportModule": staticmethod(lambda path: jei if path == JEI else None)})
    sys.modules[engine.__name__] = engine


def load(name):
    """Compat/Jei 下的模块（先 install()）。"""
    return fdtest.load("Compat.Jei." + name)
