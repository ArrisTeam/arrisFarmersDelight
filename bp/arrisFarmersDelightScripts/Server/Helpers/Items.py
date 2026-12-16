# -*- coding: utf-8 -*-
"""Items - 物品类型、刀具判断、叠不叠得起来（服务端）"""
from .Engine import compFactory, levelId
from ...Shared.Data.Food import platePackagedFoodDict
from ...Shared.Rules import Knives
from ...Shared.Rules.HandsOn import ItemData


def GetItemType(itemDict):
    """物品类型（"food" / "block" / "sword" ...）；盘装食物方块对应的物品按食物算；空物品、引擎不认识的物品
    （拆掉的附属包留在背包里的）返回 None——砧板空手借刀要对整个背包逐件问，不能因为一件不认识的就抛。"""
    if not itemDict:
        return None
    itemName = itemDict["newItemName"]
    if itemName in platePackagedFoodDict:
        return "food"
    return (compFactory.CreateItem(levelId).GetItemBasicInfo(itemName) or {}).get("itemType")


def GetMaxStack(itemDict):
    """这种物品一叠最多几个（引擎的 maxStackSize，问不到按 64）。"""
    info = compFactory.CreateItem(levelId).GetItemBasicInfo(itemDict["newItemName"], itemDict.get("newAuxValue") or 0) or {}
    return max(1, info.get("maxStackSize") or 64)


def CanStack(a, b):
    """两件东西能叠在一起吗（JE 的 isSameItemSameTags）：名字、aux 一样，附魔、改名、userData 这些数据也一样（Shared/Rules/HandsOn/ItemData.same）。"""
    return a["newItemName"] == b["newItemName"] and (a.get("newAuxValue") or 0) == (b.get("newAuxValue") or 0) and ItemData.same(a, b)


def Left(itemDict, used):
    """手里这叠用掉 used 个以后剩下的（新字典）；用完了是 None（清空手）。"""
    left = dict(itemDict)
    left["count"] -= used
    return left if left["count"] > 0 else None


def IsKnife(itemName):
    """是不是刀：knifeList 里的（下游可追加），或带 arris:knife / common:knife 物品标签的（Shared/Rules/Knives，客户端、炉灶站点同一条规则）。"""
    return Knives.isKnife(itemName)


def Piles(items):
    """一串物品叠成几叠：能叠在一起的（CanStack）叠在一起，每叠不超过它的堆叠上限；按第一次出现的先后，数据原样（ItemData.copyOf）。
    设备接口把取出来、切出来的东西交给调用方时用（Server/Device*.py）。"""
    piles = []
    for item in items:
        left = int(item.get("count") or 0)
        for pile in piles:
            if left > 0 and CanStack(pile, item):
                moved = min(left, GetMaxStack(pile) - pile["count"])
                pile["count"] += max(0, moved)
                left -= max(0, moved)
        while left > 0:
            moved = min(left, GetMaxStack(item))
            piles.append(ItemData.copyOf(item, moved))
            left -= moved
    return piles
