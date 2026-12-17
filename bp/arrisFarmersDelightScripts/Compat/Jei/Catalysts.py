# -*- coding: utf-8 -*-
"""Catalysts - JEI 的催化剂（工作站物品）：照 JE 登进 arrisJei 的正式口；旧版 arrisJei 上退回"按用途给全部页"（客户端）

JE 农夫乐事 JEIPlugin.java:72-77：厨锅 -> 烹饪，砧板 -> 砧板，炉灶、煎锅 -> 营火烹饪，有机肥 -> 分解；HoD 的 HandsOnJeiPlugin.java:43-44：
砧板 -> 砧板摆盘（BoardAssembly 登那一类时自己登）。这边的营火烹饪分成了"煎锅""炉灶"两类，炉灶、煎锅另照 JE 挂到 arrisJei 内置的营火（campfire）上。
新的 arrisJei（能力标志 RECIPE_CATALYSTS）：配方页左边列出催化剂，对催化剂查用途（U）时并进这一类的全部配方（各类登的 SetAllRecipes 现给）。
催化剂栏照 JE 只列玩家拿得到的物品（JE 的 JEIPlugin 只登物品；2026-12-17 定的）：煎锅只登玩家拿的物品 arris:skillet_item，不登放下的方块
arris:skillet；炉灶只登 StoveList 里点着的（下游 registerStove / 兼容入口追加的也算），不登熄着的孪生方块。炉灶是活的："炉灶"一类用
setRecipeCatalysts 整份换；营火那一类只增删我们挂过的炉灶（setRecipeCatalysts 会连营火、灵魂营火这些原版的一起换掉）。
表同步并进新的炉灶、物品列表到了的时候 JeiClient 再叫 refreshStoves 对一遍（单人游戏两端共用一份表，没有表同步）。
旧的 arrisJei 没有这个口：这里什么都不做，各类的懒加载函数照旧"按催化剂查用途给全部页"（各类登记时看 formal）；那条路在栏里看不见，
煎锅两个名字（SKILLET_USES）、熄着的炉灶（GrillBlocks.isGrill）都照旧给全部页。
"""
from ...Shared.Data.Cooking import StoveList

POT = ("arris:cooking_pot",)
BOARD = ("arris:cutting_board",)
SKILLET = ("arris:skillet_item",)                       # 催化剂栏里的：玩家拿的物品
SKILLET_USES = SKILLET + ("arris:skillet",)              # 旧版 arrisJei 按用途近似的：再加放下的方块
COMPOST = ("arris:organic_compost_stage0",)
STOVE, CAMPFIRE = "stove", "campfire"                    # "炉灶"一类；arrisJei 内置的营火烹饪
FIXED = (("cooking_pot", POT), ("cutting_board", BOARD), ("skillet", SKILLET), (CAMPFIRE, SKILLET), ("decomposition", COMPOST))
_hung = {"stoves": []}                                   # 挂到营火上的炉灶：表变了只撤这些


def formal(registry):
    """这个 arrisJei 有没有正式的催化剂口（旧版没有）。"""
    return bool(getattr(registry, "RECIPE_CATALYSTS", False))


def stoves():
    """催化剂栏里的炉灶：StoveList 里点着的（查的那一刻现读，下游登记的也在），熄着的孪生方块不算。"""
    found = []
    for name in StoveList:
        if name and name not in found:
            found.append(name)
    return found


def register(registry):
    """登全部催化剂（重复登只算一次）；旧版 arrisJei 上什么都不做，返回 False。"""
    if not formal(registry):
        return False
    for recipeType, items in FIXED:
        for item in items:
            registry.registerRecipeCatalyst(item, recipeType)
    return refreshStoves(registry)


def refreshStoves(registry):
    """"炉灶"一类的催化剂整份换成现在的 stoves()；营火上撤掉不再是炉灶的、挂上现在的。旧版 arrisJei 上什么都不做，返回 False。"""
    if not formal(registry):
        return False
    now = stoves()
    registry.setRecipeCatalysts(STOVE, now)
    for name in _hung["stoves"]:
        if name not in now:
            registry.unregisterRecipeCatalyst(name, CAMPFIRE)
    for name in now:
        registry.registerRecipeCatalyst(name, CAMPFIRE)
    _hung["stoves"] = now
    return True
