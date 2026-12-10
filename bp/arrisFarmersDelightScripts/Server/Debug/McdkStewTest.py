# -*- coding: utf-8 -*-
"""McdkStewTest - 野生作物做迷之炖菜（对照表 A-092）的配方登记上了没有（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。配方在 bp/recipes/arris_suspicious_stew_from_wild_*.json（三条：野生洋葱 7 抗火、野生番茄 4 中毒、野生土豆 12 反胃，
数是原版迷之炖菜的附加值，原版配方 suspicious_stew_from_allium / lily_of_the_valley / closed_eyeblossom 用的同一个）。一步：
    from arrisFarmersDelightScripts.Server.Debug import McdkStewTest as T
    return T.mcdk_test_wild_stews()
返回 recipes {野生作物: GetRecipesByInput(野生作物, "crafting_table", 0, -1) 的原始返回（repr）}、data {野生作物: 读回的迷之炖菜成品的附加值}；
ok：三种野生作物各查得到一条成品是 minecraft:suspicious_stew、附加值是上面那个数的配方。
2026-12-10 主会话实机：ok，读回的成品是 {'item': 'minecraft:suspicious_stew', 'data': 7 / 4 / 12}（洋葱 / 番茄 / 土豆），附加值读得回来，
所以 2026-12-10 起附加值也算进 ok（这之前写的是"读回写法没量过、不算"）。
吃下去给什么效果、几秒是引擎按附加值写死的（SuspiciousStewItem::applyStewEffect，13 种），要人做一碗吃了看——还没人喝过。
"""
from ..Helpers.Engine import compFactory, levelId

STEWS = (("arris:wild_onions", 7), ("arris:wild_tomatoes", 4), ("arris:wild_potatoes", 12))
STEW = "minecraft:suspicious_stew"


def _stewData(recipes):
    """读回的配方里成品是迷之炖菜的那几条的附加值（实机的写法：[{'result': [{'item': …, 'data': …}], 'ingredients': […]}]）。"""
    found = []
    for recipe in recipes if isinstance(recipes, list) else ():
        for result in (recipe.get("result") or ()) if isinstance(recipe, dict) else ():
            if isinstance(result, dict) and result.get("item") == STEW:
                found.append(result.get("data"))
    return found


def mcdk_test_wild_stews():
    recipeComp = compFactory.CreateRecipe(levelId)
    found, data, problems = {}, {}, []
    for crop, aux in STEWS:
        raw = recipeComp.GetRecipesByInput(crop, "crafting_table", 0, -1)
        found[crop], data[crop] = repr(raw), _stewData(raw)
        if aux not in data[crop]:
            problems.append(crop)
    return {"case": "wild_stews", "ok": not problems, "problems": problems, "data": data, "recipes": found}
