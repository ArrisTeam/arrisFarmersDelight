# -*- coding: utf-8 -*-
"""Hidden - 只用来显示的物品从 JEI 里强制藏起来（客户端）

两种蘑菇菌落在砧板上、手上画的平面物品（Shared/Data/FlatBlockItems.ShownAs）和蛋煎到一半的三档小图标（Shared/Rules/EggLook）不进创造栏、没有配方，
玩家拿不到。arrisJei 读的是引擎加载的全部物品，分类为空的放进玩家打得开的"显示隐藏物品"，这几件连那里也不该有，所以登成强制隐藏
（addForceHiddenItems，按物品名、不分特殊值）。更老的 arrisJei 没有这个口，不登。
下游经 ext.registerFlatDisplay 登记的显示用物品不在这里藏：它可能拿一件玩家拿得到的物品来显示，藏不藏由下游自己定（docs/EXTENSION-API.md §6.9）。
"""
from ...Shared.Rules import EggLook

ITEMS = ("arris:brown_mushroom_colony_look", "arris:red_mushroom_colony_look") + EggLook.ITEMS


def register(registry):
    """登进强制隐藏名单，返回登了几件；arrisJei 没有这个口返回 0。"""
    if not callable(getattr(registry, "addForceHiddenItems", None)):
        return 0
    registry.addForceHiddenItems(list(ITEMS))
    return len(ITEMS)
