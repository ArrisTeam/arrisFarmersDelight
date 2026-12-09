# -*- coding: utf-8 -*-
"""McdkKnifeTest - 五把刀（组件式物品）的名字在客户端读出来是什么（客户端）：测试函数，仅供 MCDK-MCP 的 execute_code（is_client 为 true）/ 开发调试调用

不会自动运行，没有 RPC 端点。服务端那一半（物品信息、挖掘、魔咒、磨损、雕南瓜）在 Server/Debug/McdkKnifeTest.py；单机时 GetItemBasicInfo
只在自己那一端的线程里答得出（2026-11-26 实机），所以客户端的名字在这里用客户端自己的接口问。一次调完，不用等：
    from arrisFarmersDelightScripts.Client.Debug import McdkKnifeTest as T
    return T.mcdk_test_knife_names()
返回：
- names：每把刀 GetItemBasicInfo(刀, 0) 的 itemName（utf-8 字节串）；算进 ok：有名字、不以 "item." 开头。组件式物品不写 minecraft:display_name 时
  读出来是缺省的键 item.arris:diamond_knife（2026-12-09 实机，铁砧的名字栏、悬浮提示显示的也是它）；写了指回 item.<identifier>.name，中文客户端里
  该是"钻石刀"这些。en_US.lang 没有物品名：英文客户端读出来是键本身，旧格式的物品也一样，在中文客户端里量。
- legacy_control：旧格式的卷心菜读出来的名字，对照用，不算进 ok。
"""
from ..Engine import compFactory, levelId

KNIVES = ("arris:flint_knife", "arris:iron_knife", "arris:golden_knife", "arris:diamond_knife", "arris:netherite_knife")
LEGACY_CONTROL = "arris:cabbage"      # 同服务端那份（两端互不导入，各写一份）


def _name(item):
    return (compFactory.CreateItem(levelId).GetItemBasicInfo(item, 0) or {}).get("itemName")


def mcdk_test_knife_names():
    """测试函数：客户端读到的五把刀的名字；返回结构化结果。"""
    names = dict((knife, _name(knife)) for knife in KNIVES)
    ok = all(name and not name.startswith("item.") for name in names.values())
    return {"case": "knife_names_client", "ok": bool(ok), "names": names, "legacy_control": {LEGACY_CONTROL: _name(LEGACY_CONTROL)}}
