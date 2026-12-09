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
