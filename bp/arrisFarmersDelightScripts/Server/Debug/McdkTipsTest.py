# -*- coding: utf-8 -*-
"""McdkTipsTest - 物品悬停提示的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点，不改世界，不用等。
mcdk_test_tips_placeable()：JE 用 PlaceableItem 登记的九样（三种派的物品、六种盛宴整份的方块物品）引擎读回来的 customTips
（GetItemBasicInfo 的字段，官方文档 3.1 起有：自定义物品的 netease:customtips、自定义方块的 netease:custom_tips）。
items 里每样一行：tips 是读回来的原样（repr），ok 是它等于 "§8§o可放置"（utf-8 字节串，或者 unicode 换成字节串后相等）。
算过：九样都 ok。六种盛宴是这一波新写的方块组件，离线只核了 JSON；派是原来就有的物品组件，当对照。
要在服务端线程调（单机时 GetItemBasicInfo 跨端问给 None）；客户端线程那一份在 Client/Debug/McdkJeiTest.mcdk_test_jei_texts 的 tips。
悬停框里画成什么样（深灰斜体的"可放置"在名字下面一行、别的行没被盖掉）要人看：背包里把鼠标停在烤鸡上。
    from arrisFarmersDelightScripts.Server.Debug import McdkTipsTest as T
    return T.mcdk_test_tips_placeable()
"""
from ..Helpers.Engine import compFactory, levelId

PLACEABLE = "§8§o可放置"
ITEMS = ("arris:apple_pie_item", "arris:sweet_berry_cheesecake_item", "arris:chocolate_pie_item",
         "arris:roast_chicken_block_stage0", "arris:stuffed_pumpkin_block_stage0", "arris:honey_glazed_ham_block_stage0",
         "arris:shepherds_pie_block_stage0", "arris:gleaming_salad_block_stage0", "arris:rice_roll_medley_block_stage0")


def _bytes(text):
    return text.encode("utf-8") if isinstance(text, type(u"")) else text


def mcdk_test_tips_placeable():
    """测试函数：九样可放置的物品读回来的 customTips；返回结构化结果。"""
    rows = {}
    for name in ITEMS:
        info = compFactory.CreateItem(levelId).GetItemBasicInfo(name, 0)
        tips = info.get("customTips") if info else None
        rows[name] = {"info": info is not None, "tips": repr(tips), "ok": _bytes(tips) == PLACEABLE}
    return {"case": "tips_placeable", "ok": all(row["ok"] for row in rows.values()), "items": rows}
