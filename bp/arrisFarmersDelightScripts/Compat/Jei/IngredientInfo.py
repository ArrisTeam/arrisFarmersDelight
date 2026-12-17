# -*- coding: utf-8 -*-
"""IngredientInfo - JEI 的物品说明页：照 JE 的 JEIPlugin.addIngredientInfo 登进 arrisJei（客户端；对照表 C-316）

JE JEIPlugin.java:52-68，一共 16 次：面团、草秆、火腿、烟熏火腿、五把刀各一页（火腿两件同一句、五把刀同一句：addIngredientInfoEach），
七种野生作物各和它的作物共用一页（卷心菜另加卷心菜叶，稻米另加稻穗：addIngredientInfo）。字是 JE 的 jei.farmersdelight.info.* 这 11 个键，
两份语言文件照 JE zh_cn.json / en_us.json 第 365–375 行的原文（JE 里的 \\n 照写，引擎读语言文件时换成换行）。
新的 arrisJei（能力标志 INGREDIENT_INFO）：查这些物品的来源或用途时，「信息」页签里出这一页；旧版没有说明页，什么都不做。
一模一样的登两次 arrisJei 只记一次，JeiClient 物品列表到了再登一遍也没事。
"""
KEY = "jei.farmersdelight.info."
KNIVES = ("arris:flint_knife", "arris:iron_knife", "arris:diamond_knife", "arris:netherite_knife", "arris:golden_knife")
EACH = (                                                     # 一件一页（几件同一句）
    (("arris:wheat_dough",), "dough"),
    (("arris:straw",), "straw"),
    (("arris:ham", "arris:smoked_ham"), "ham"),
    (KNIVES, "knife"),
)
SHARED = (                                                   # 一组一页
    (("arris:wild_cabbages", "arris:cabbage", "arris:cabbage_leaf"), "wild_cabbages"),
    (("arris:wild_beetroots", "minecraft:beetroot"), "wild_beetroots"),
    (("arris:wild_carrots", "minecraft:carrot"), "wild_carrots"),
    (("arris:wild_onions", "arris:onion"), "wild_onions"),
    (("arris:wild_potatoes", "minecraft:potato"), "wild_potatoes"),
    (("arris:wild_tomatoes", "arris:tomato"), "wild_tomatoes"),
    (("arris:wild_rice", "arris:rice", "arris:rice_panicle"), "wild_rice"),
)


def register(registry):
    """登全部说明页；旧版 arrisJei 上什么都不做，返回 False。"""
    if not getattr(registry, "INGREDIENT_INFO", False):
        return False
    for items, key in EACH:
        registry.addIngredientInfoEach(list(items), KEY + key)
    for items, key in SHARED:
        registry.addIngredientInfo(list(items), KEY + key)
    return True
