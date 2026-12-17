# -*- coding: utf-8 -*-
"""Stove - JEI 的炉灶分类（客户端）

JE 的 JEI 没有炉灶这一类，分类名是我们的键；配方页和煎锅的一样（CookPages：一组原料一页，三种蛋并成一页），秒数是炉灶的（JE 按营火配方 30 秒）。
JE 的炉灶是营火烹饪的催化剂（JEIPlugin.registerRecipeCatalysts）：新的 arrisJei 上是正式的催化剂（Catalysts，"炉灶"和营火两类，栏里照 JE 只列
StoveList 里点着的炉灶，下游登记的也算，表同步并进新炉灶时再换）；旧版没有这个口，按炉灶查用途由这里给这一类的全部页，算的是 StoveList 里点着的
和它们熄着的孪生方块（Shared/Rules/GrillBlocks.isGrill），查的那一刻现读。
蛋那一页（grills）：炉灶站点在的时候（联动上、HoD 配置里炉灶站点开着）烤架不收蛋（HoD 的 NOT_ON_GRILL），这一类不列，和站点的书一样；
没有站点时农夫乐事自己的右键照 JE 收蛋（JE 的炉灶是营火烹饪的催化剂，煎蛋那条营火配方就在那一类里），留着。
"""
from . import Catalysts, CookPages
from .Registry import GetJeiApiModule
from ...Client import Texts
from ...Shared.Rules.GrillBlocks import isGrill  # 催化剂：点着的、熄着的炉灶，下游登记的也算
from ...Shared.Rules import HandsOnOptions as Options
from ...Shared.Rules.GrillStation import RECIPE_SECONDS, canGrill  # 一件要多久（JE：煎锅 6 秒、炉灶按营火配方 30 秒）；烤架收不收

TITLE = ("arris_fd.jei.stove", "炉灶")      # 客户端按玩家的语言查，没有时用中文
SECONDS = CookPages.SECONDS                 # 配方页上的"多少秒"：和站点食谱书页脚同一个键


def RegisterStoveRecipes():
    registry = GetJeiApiModule()
    recipeTag = "stove"
    if not registry:
        return
    registry.registerRecipeType(
        recipeTag,
        ("arris:stove", 0),
        Texts.of(*TITLE),
        StoveRecipe,
        "jei_farmers_delight.jeiSkilletAndStoveRecipe",
        55
    )
    CookPages.register(registry, recipeTag, None if Catalysts.formal(registry) else isGrill, grills)


def grills(raw):
    """这一页（第一件原料是 raw）列不列：炉灶站点在时只列烤架收的（StationBooks.grillPages 同一条：按页的第一件判），没有站点时都列。
    查的那一刻现判：联动的判定比界面就绪晚。"""
    return not Options.stove() or canGrill(raw)


class StoveRecipe(CookPages.CookRecipe):
    def seconds(self):
        return RECIPE_SECONDS
