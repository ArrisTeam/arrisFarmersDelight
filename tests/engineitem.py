# -*- coding: utf-8 -*-
"""engineitem - 引擎把物品读出来是什么样：没设置的也带着全套键（测试用的公共小工具，不是测试本身）

引擎存的是物品堆，脚本读到的字典是它现造的：不会坏、没附魔、没改名的普通东西也有 durability 0、空的 enchantData / modEnchantData、空串的 customTips / extraId、
None 的 userData……（2026-12-20 第二十一轮实机，服务端的背包；要 userData 是 18 个键，不要时少 userData、isDiggerItem 两个）。假引擎以前读出来只有测试写的那几个键，
拿"有没有耐久"当"带没带数据"的代码离线全过、进游戏对谁都不灵：砧板食谱书里点菜，2026-12-16 到 12-20 一件料也放不上。
各个假引擎存测试写的那几个键就行；读给玩法代码的一律经 read 补全，玩法代码写进来的经 written 去掉没设置的（引擎也不记），测试比的还是那几个要紧的键。
会坏的东西没写耐久的是满的：满耐久是多少（full，GetItemBasicInfo 的 maxDurability，不会坏的是 0）由假引擎给，所以剩 0 耐久的刀和不会坏的面包分得开。
"""
from __future__ import print_function

import copy

UNSET = {"enchantData": [], "modEnchantData": [], "customTips": "", "extraId": "", "canPlaceOn": [], "canDestroy": [],
         "modId": "", "modItemId": "", "itemId": -1, "showInHand": True}
WITH_DATA = {"userData": None, "isDiggerItem": False}               # 要 userData（getUserData=True）时才有的两个
LEGACY = {"itemName": "newItemName", "auxValue": "newAuxValue"}     # 扁平化以前的名字和附加值：和新的一起给（原版有些东西两边不一样，这里一律写成一样的）


def read(item, userData=True, full=0):
    """假引擎存着的一件 -> 玩法代码读到的（每次一份新的）；空的是 None。full 是这样东西的满耐久。"""
    if not item:
        return None
    found = dict(copy.deepcopy(dict(UNSET, **WITH_DATA) if userData else UNSET), durability=full)
    found.update(copy.deepcopy(dict(item)))
    found.setdefault("newAuxValue", 0)
    for old, new in LEGACY.items():
        found.setdefault(old, found.get(new))
    if not userData:
        found.pop("userData", None)
    return found


def written(item, full=0):
    """玩法代码写给引擎的一件 -> 假引擎存的：和没设置一样的键（满耐久也是）不存。空的是 None。full 同 read。"""
    if not item or not (item.get("newItemName") or item.get("itemName")):
        return None
    unset = dict(UNSET, durability=full, **WITH_DATA)
    found = dict((key, value) for key, value in item.items() if key not in unset or not _same(value, unset[key]))
    for old, new in LEGACY.items():
        if new in found:
            found.pop(old, None)
    return copy.deepcopy(found)


def _same(value, default):
    """没设置的写法：None、空列表、空元组一个意思。"""
    if isinstance(default, list):
        return value is None or (isinstance(value, (list, tuple)) and not value)
    return value is None or (type(value) is type(default) and value == default)
