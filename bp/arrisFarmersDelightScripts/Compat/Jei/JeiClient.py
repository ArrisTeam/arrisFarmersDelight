# -*- coding: utf-8 -*-
"""JeiClient - JEI 联动入口：界面系统就绪后登记五类配方（JE 的烹饪、砧板、分解，这边另有煎锅、炉灶）；沉浸式交互前置联动上、砧板站点开着时再登记"砧板摆盘"（客户端）

单独在 modMain 里登记，Client/ 不导入 Compat/；未安装 arrisJei 时什么都不做。
"砧板摆盘"是 Hands-On Delight 的内容（它的 JEI 插件）：没装前置包、前置包太旧、配置里关了砧板站点时不登记，JEI 照农夫乐事原样；
联动的判定可能比界面就绪晚，所以等判定出来再看（HandsOnMode.whenDecided）。
JE 的催化剂（JEIPlugin.registerRecipeCatalysts，HoD 的砧板 -> 砧板摆盘）：新的 arrisJei 上登正式的催化剂（Catalysts；栏里照 JE 只列玩家拿得到的
物品：煎锅的物品、StoveList 里点着的炉灶）——各类登完叫 _extras，物品列表到了（ITEM_LIST_READY）、表同步并进了新的炉灶（SyncTables.watch）时
再对一遍炉灶；说明页（IngredientInfo）、堆肥页（Composting）、只用来显示的物品强制藏起来（Hidden）也在 _extras 里登。旧版 arrisJei 照蟹农的捕蟹笼那样用"用途"顶：
按厨锅、砧板、煎锅（物品和方块）、炉灶（StoveList 里的和熄着的，下游的也算）、有机肥查用途是那一类的全部页（各类的懒加载函数）。
"""
from . import Catalysts, Composting, Hidden, IngredientInfo
from .Registry import GetJeiApiModule
from ...QuModLibs.Client import Listen
from ...Shared.Rules import HandsOnMode, SyncTables
from ...Shared.Rules import HandsOnOptions as Options
from .BoardAssembly import RegisterBoardAssemblyRecipes
from .CookingPot import RegisterCookingPotRecipes
from .CuttingBoard import RegisterCuttingBoardRecipes
from .Decomposition import RegisterDecompositionRecipes
from .Skillet import RegisterSkilletRecipes
from .Stove import RegisterStoveRecipes


@Listen("UiInitFinished")
def OnUiInitFinished(args):
    RegisterCuttingBoardRecipes()
    RegisterCookingPotRecipes()
    RegisterSkilletRecipes()
    RegisterStoveRecipes()
    RegisterDecompositionRecipes()
    _extras()
    HandsOnMode.whenDecided("client", _whenDecided)


def _extras():
    """各类登完：催化剂、物品说明页（C-316）、堆肥页、只用来显示的物品藏起来；新 arrisJei 上物品列表到了再对一遍，表同步并进新内容时也对（单人游戏两端共用一份表，没有表同步）。"""
    registry = GetJeiApiModule()
    if not registry:
        return
    Catalysts.register(registry)
    IngredientInfo.register(registry)
    Composting.register(registry)
    Hidden.register(registry)
    SyncTables.watch(_tablesChanged)
    if getattr(registry, "ITEM_LIST_READY", False):
        registry.whenItemListReady(_itemsReady)


def _itemsReady():
    """物品列表到了（arrisJei 的 whenItemListReady）：下游的炉灶、堆肥物品多半早就登了，再对一遍。"""
    registry = GetJeiApiModule()
    if registry:
        Catalysts.refreshStoves(registry)
        Composting.register(registry)


def _tablesChanged(name):
    """表同步并进了新内容（Client/TableSync 叫）：炉灶表（StoveList）变了，炉灶的催化剂整份再换；堆肥表变了，堆肥页再对一遍。"""
    registry = GetJeiApiModule()
    if registry and name == "StoveList":
        Catalysts.refreshStoves(registry)
    elif registry and name == "ComposterItemDict":
        Composting.register(registry)


def _whenDecided(mode):
    if mode == HandsOnMode.LINKED and Options.cuttingBoard():
        RegisterBoardAssemblyRecipes(Options.removeCraftingRecipes())
