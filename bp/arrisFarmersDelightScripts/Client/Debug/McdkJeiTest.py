# -*- coding: utf-8 -*-
"""McdkJeiTest - JEI 配方页、悬停提示的游戏内自检（客户端）：测试函数，仅供 MCDK-MCP 的 execute_code（is_client 为 true）/ 开发调试调用

不会自动运行，没有 RPC 端点，不改世界，不用等（进世界、界面就绪之后调）。mcdk_test_jei_texts() 回答离线定不了的几件事：
- lang：这一波新加的语言键 GetChinese 读回来的原样（repr）。jei.farmersdelight.chance 语言文件里写的是 "%s%%的概率" / "%s%% chance"：
  引擎要是在读语言文件时把 %% 折成了 %，这里读回 "%s%的概率"，Python 填不上，砧板页那一行就退回代码里的中文（英文游戏里也是中文）；
- chanceLine：砧板页上 10% 的产物最后那一行填出来是什么（中文游戏 "10%%的概率"、英文 "10%% chance"；%% 是给 label 的，画出来是一个 %）；
- tips：九样"可放置"的物品在客户端线程读回的 customTips（同 Server/Debug/McdkTipsTest，那边在服务端线程读；单机时跨端问给 None）；
- jei：装了 arrisJei 时砧板分类按野生洋葱（有 10% 的产物）查用途几条（应是 1）；没装时 installed 是 False。
ok：chanceLine 是上面两种之一、九样 customTips 都是 "§8§o可放置"、装了 JEI 时野生洋葱查得到 1 条。
页面画成什么样（砧板页有概率那格的格子纹、悬停时最后一行金色的"10%的概率"）要人看：JEI 里查野生洋葱的用途。
    from arrisFarmersDelightScripts.Client.Debug import McdkJeiTest as T
    return T.mcdk_test_jei_texts()
"""
from ..Engine import clientApi, compFactory, levelId

JEI = "arrisFarmersDelightScripts.Compat.Jei."      # Client 不许静态导入 Compat：运行时取（同 Server/Debug/McdkAdvTest）
PLACEABLE = "§8§o可放置"
ITEMS = ("arris:apple_pie_item", "arris:sweet_berry_cheesecake_item", "arris:chocolate_pie_item",
         "arris:roast_chicken_block_stage0", "arris:stuffed_pumpkin_block_stage0", "arris:honey_glazed_ham_block_stage0",
         "arris:shepherds_pie_block_stage0", "arris:gleaming_salad_block_stage0", "arris:rice_roll_medley_block_stage0")


def _bytes(text):
    return text.encode("utf-8") if isinstance(text, type(u"")) else text


def _jei():
    registry = clientApi.ImportModule(JEI + "Registry").GetJeiApiModule()
    if not registry:
        return {"installed": False}
    return {"installed": True, "onions": len(registry.getRecipeByInput("cutting_board", ("arris:wild_onions", 0)) or ())}


def mcdk_test_jei_texts():
    """测试函数：新语言键读回的原样、概率那一行、客户端读回的 customTips、JEI 里的配方；返回结构化结果。"""
    CuttingBoard = clientApi.ImportModule(JEI + "CuttingBoard")
    keys = (CuttingBoard.CHANCE[0],)
    game = compFactory.CreateGame(levelId)
    lang = dict((key, repr(game.GetChinese(key))) for key in keys)
    line = CuttingBoard.chanceLine(0.1)
    tips = {}
    for name in ITEMS:
        info = compFactory.CreateItem(levelId).GetItemBasicInfo(name, 0)
        tipsOf = info.get("customTips") if info else None
        tips[name] = {"tips": repr(tipsOf), "ok": _bytes(tipsOf) == PLACEABLE}
    jei = _jei()
    jeiOk = not jei["installed"] or jei["onions"] == 1
    lineOk = _bytes(line) in ("10%%的概率", "10%% chance")
    return {"case": "jei_texts", "ok": lineOk and all(row["ok"] for row in tips.values()) and jeiOk,
            "lang": lang, "chanceLine": repr(line), "chanceLineOk": lineOk, "tips": tips, "jei": jei}
