# -*- coding: utf-8 -*-
"""McdkStewTest - 野生作物做迷之炖菜（对照表 A-092）的配方登记上了没有（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。配方在 bp/recipes/arris_suspicious_stew_from_wild_*.json（三条：野生洋葱 7 抗火、野生番茄 4 中毒、野生土豆 12 反胃，
数是原版迷之炖菜的附加值，原版配方 suspicious_stew_from_allium / lily_of_the_valley / closed_eyeblossom 用的同一个）。一步：
    from arrisFarmersDelightScripts.Server.Debug import McdkStewTest as T
    return T.mcdk_test_wild_stews()
返回 recipes {野生作物: GetRecipesByInput(野生作物, "crafting_table", 0, -1) 的原始返回（repr）}；
ok：三种野生作物各查得到一条成品是 minecraft:suspicious_stew 的配方。附加值读回来是什么写法没量过（营火配方读回只有名字），
不算进 ok，人看原始返回里有没有 7 / 4 / 12。
吃下去给什么效果、几秒是引擎按附加值写死的（SuspiciousStewItem::applyStewEffect，13 种），要人做一碗吃了看。
"""
from ..Helpers.Engine import compFactory, levelId

STEWS = (("arris:wild_onions", 7), ("arris:wild_tomatoes", 4), ("arris:wild_potatoes", 12))
STEW = "minecraft:suspicious_stew"


def mcdk_test_wild_stews():
    recipeComp = compFactory.CreateRecipe(levelId)
    found, problems = {}, []
    for crop, _aux in STEWS:
        raw = recipeComp.GetRecipesByInput(crop, "crafting_table", 0, -1)
        found[crop] = repr(raw)
        if STEW not in found[crop]:
            problems.append(crop)
    return {"case": "wild_stews", "ok": not problems, "problems": problems, "recipes": found}
