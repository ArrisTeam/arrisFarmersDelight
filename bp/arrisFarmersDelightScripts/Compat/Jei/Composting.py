# -*- coding: utf-8 -*-
"""Composting - 农夫乐事的堆肥表交给 arrisJei 的「堆肥」页签（客户端）

JE 的 JEI 有堆肥一类，农夫乐事的东西在里面是因为 JE 把它们登进了原版的 ComposterBlock.COMPOSTABLES（CommonSetup.registerCompostables）。
这边的堆肥是脚本做的（Server/Storage：右键原版堆肥桶，概率照 Shared/Data/Farming.ComposterItemDict）；写了 netease:compostable 的物品 arrisJei
自己读得到，方块物品（野生作物、稻米捆……）和下游 registerCompostable / 兼容入口追加的要登。新的 arrisJei（能力标志 COMPOSTING_RECIPES）上
把客户端的这张表逐条 addCompostable（概率是百分数，和表里一样）；表随表同步到客户端，JeiClient 在表同步并进新内容、物品列表到了时再对一遍：
新的、改了的重登，表里没了的撤回（撤回的是我们登的那一份，物品文件里写的 arrisJei 照旧认）。旧版没有堆肥页，什么都不做。
"""
from ...Shared.Data.Farming import ComposterItemDict

_sent = {"keys": []}         # 登过的物品：表里没了的撤回


def register(registry):
    """把现在的堆肥表登进去（同一件再登换成新的概率）；旧版 arrisJei 上什么都不做，返回 False。"""
    if not getattr(registry, "COMPOSTING_RECIPES", False):
        return False
    now = dict(ComposterItemDict)
    for key in _sent["keys"]:
        if key not in now:
            registry.removeCompostable(key)
    for key, chance in now.items():
        registry.addCompostable(key, chance)
    _sent["keys"] = list(now)
    return True
