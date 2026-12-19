# -*- coding: utf-8 -*-
"""McdkJeiTest - JEI 配方页、悬停提示的游戏内自检（客户端）：测试函数，仅供 MCDK-MCP 的 execute_code（is_client 为 true）/ 开发调试调用

不会自动运行，没有 RPC 端点，不改世界，不用等（进世界、JEI 界面就绪之后调）。mcdk_test_jei_texts() 回答离线定不了的几件事：
- lang：这一波新加的语言键 GetChinese 读回来的原样（repr）。jei.farmersdelight.chance 语言文件里写的是 "%s%%的概率" / "%s%% chance"：
  引擎要是在读语言文件时把 %% 折成了 %，这里读回 "%s%的概率"，Python 填不上，砧板页那一行就退回代码里的中文（英文游戏里也是中文）；
- chanceLine：砧板页上 10% 的产物最后那一行填出来是什么（中文游戏 "10%%的概率"、英文 "10%% chance"；%% 是给 label 的，画出来是一个 %）；
- tips：九样"可放置"的物品在客户端线程读回的 customTips（同 Server/Debug/McdkTipsTest，那边在服务端线程读；单机时跨端问给 None）；
- jei：装了 arrisJei 时，注册表里"分解"分类登记了没有、按沃土查来源 / 按有机肥查用途各几条；砧板分类按野生洋葱（有 10% 的产物）查用途几条。
  没装 JEI 时 installed 是 False。
ok：chanceLine 是上面两种之一、九样 customTips 都是 "§8§o可放置"、装了 JEI 时分解分类登记了、三个查询各 1 条。
页面画成什么样（分解页的位置、三个小图标的悬停字、催化剂轮播；砧板页有概率那格的格子纹和金色那一行）要人看：JEI 里查沃土 / 野生洋葱。
    from arrisFarmersDelightScripts.Client.Debug import McdkJeiTest as T
    return T.mcdk_test_jei_texts()
mcdk_test_jei_pages()（进世界 10 秒以后调：表同步、标签的引擎口、arrisJei 的物品列表都到了）只读注册表，回答农夫乐事的几类配方在 JEI 里对不对：
- categories：烹饪、砧板、煎锅、炉灶、分解五类，联动上、HoD 配置里砧板站点开着时再加砧板摆盘，各报 registered、formal（新的 arrisJei：有正式的
  催化剂和"交出全部配方"）、want（照农夫乐事现在的表数出来该有几页，不经 Compat/Jei 的查法）、uses（在这一类的每个催化剂上按 U 有几页：新版是
  登了这个催化剂时这一类全部配方的条数（getRecipeCatalysts、getAllRecipes），旧版是按它查用途几页）、notOpening（按 U 打不开这一类的催化剂：新版是
  没登上的，旧版是 getAllRecipeByInput 里没有这一类的）、lostByResult（按成品查不到自己那一页的，最多列 10 个）。催化剂（JE 的
  JEIPlugin.registerRecipeCatalysts，HoD 的砧板 -> 砧板摆盘；新版的栏里照 JE 只列玩家拿得到的物品）：厨锅；砧板；煎锅的物品 arris:skillet_item；
  炉灶是 StoveList 里点着的（下游登记的也算）；有机肥。旧版按用途近似时，放下的煎锅方块 arris:skillet、熄着的炉灶也算，也照查；
- campfire：新版上营火（arrisJei 内置）那一类的催化剂里有没有煎锅的物品和全部点着的炉灶（missing 列没挂上的）；
- hidden：新版上放下的煎锅方块、熄着的炉灶不该出现在哪一类的催化剂栏里（shown 列出现了的）；
- eggs：按煎蛋查来源，煎锅那一类 1 页；炉灶那一类炉灶站点在时 0 页（烤架不收蛋），不在时 1 页（照 JE）；
- info：新版（INGREDIENT_INFO）上 C-316 的 16 页说明，每件物品按来源查得到「信息」页（missing 列查不到的）；
- compost：新版（COMPOSTING_RECIPES）上堆肥表的每一条，按用途查「堆肥」页概率对得上（wrong 列对不上的，最多 10 个）；
- looks：只用来显示的 5 件物品（两种菌落的平面物品、蛋的三档小图标，Compat/Jei/Hidden）都强制藏了（notHidden 空）；
- assemblyShown：砧板摆盘登记了没有，要和"联动上、砧板站点开着"一致；另报 linked、stoveStation、tagsReady、tagGeneration、itemListReady。
ok：上面全对（旧版 arrisJei 上 campfire / hidden / info / compost 报 available False，不算进去；更老的没有强制隐藏，looks 也是）。没装 arrisJei 时 installed 是 False、ok 是 True。
mcdk_test_jei_open(name, recipeType=None)：照在 name 上按 U 那样打开它的用途界面（openJeiItemRecipeUI，下一帧才推界面），报开没开；
截图看完按 Esc 关（后台游戏：mc_input 发 esc，直到 clientApi.GetTopUI() 是 hud_screen）。
    return T.mcdk_test_jei_pages()
    return T.mcdk_test_jei_open("arris:stove", "stove")
"""
from ..Engine import clientApi, compFactory, levelId
from ...Shared.Data.Cooking import StoveList, StoveUnlitDict
from ...Shared.Data.CookingPotRecipes import CookingPotRecipeList
from ...Shared.Data.Farming import ComposterItemDict
from ...Shared.Rules import CookingPot as PotRules
from ...Shared.Rules import CuttingRecipes, DishJei, GrillStation, HandsOnMode, ItemTags, StationBooks
from ...Shared.Rules import HandsOnOptions as Options

JEI = "arrisFarmersDelightScripts.Compat.Jei."      # Client 不许静态导入 Compat：运行时取（同 Server/Debug/McdkAdvTest）
PLACEABLE = "§8§o可放置"
TYPES = ("cooking_pot", "cutting_board", "skillet", "stove", "decomposition")
ASSEMBLY = "board_assembly"
# JE 的催化剂（JEIPlugin.java:72-77；HoD 的 HandsOnJeiPlugin.java:43-44）：炉灶那一类的在 _catalysts 里现算
CATALYSTS = {"cooking_pot": ("arris:cooking_pot",), "cutting_board": ("arris:cutting_board",), "skillet": ("arris:skillet_item",),
             "decomposition": ("arris:organic_compost_stage0",), ASSEMBLY: ("arris:cutting_board",)}
SKILLET_BLOCK = "arris:skillet"     # 放下的煎锅方块：旧版按用途近似时也算，新版的栏里不列（照 JE 只列玩家拿得到的物品）
FRIED_EGG = "arris:fried_egg"
ITEMS = ("arris:apple_pie_item", "arris:sweet_berry_cheesecake_item", "arris:chocolate_pie_item",
         "arris:roast_chicken_block_stage0", "arris:stuffed_pumpkin_block_stage0", "arris:honey_glazed_ham_block_stage0",
         "arris:shepherds_pie_block_stage0", "arris:gleaming_salad_block_stage0", "arris:rice_roll_medley_block_stage0")


def _bytes(text):
    return text.encode("utf-8") if isinstance(text, type(u"")) else text


def _jei(Decomposition):
    registry = clientApi.ImportModule(JEI + "Registry").GetJeiApiModule()
    if not registry:
        return {"installed": False}
    return {"installed": True, "decomposition": registry.getRecipeType(Decomposition.TAG) is not None,
            "byResult": len(registry.getRecipeByResult(Decomposition.TAG, Decomposition.RICH_SOIL) or ()),
            "byInput": len(registry.getRecipeByInput(Decomposition.TAG, Decomposition.COMPOST) or ()),
            "onions": len(registry.getRecipeByInput("cutting_board", ("arris:wild_onions", 0)) or ())}


def mcdk_test_jei_texts():
    """测试函数：新语言键读回的原样、概率那一行、客户端读回的 customTips、JEI 里的分解分类；返回结构化结果。"""
    CuttingBoard, Decomposition = clientApi.ImportModule(JEI + "CuttingBoard"), clientApi.ImportModule(JEI + "Decomposition")
    keys = (CuttingBoard.CHANCE[0], Decomposition.TITLE[0]) + tuple(words[0] for _name, words in Decomposition.TIPS)
    game = compFactory.CreateGame(levelId)
    lang = dict((key, repr(game.GetChinese(key))) for key in keys)
    line = CuttingBoard.chanceLine(0.1)
    tips = {}
    for name in ITEMS:
        info = compFactory.CreateItem(levelId).GetItemBasicInfo(name, 0)
        tipsOf = info.get("customTips") if info else None
        tips[name] = {"tips": repr(tipsOf), "ok": _bytes(tipsOf) == PLACEABLE}
    jei = _jei(Decomposition)
    jeiOk = not jei["installed"] or (jei["decomposition"] and jei["byResult"] == 1 and jei["byInput"] == 1 and jei["onions"] == 1)
    lineOk = _bytes(line) in ("10%%的概率", "10%% chance")
    return {"case": "jei_texts", "ok": lineOk and all(row["ok"] for row in tips.values()) and jeiOk,
            "lang": lang, "chanceLine": repr(line), "chanceLineOk": lineOk, "tips": tips, "jei": jei}


# ---------------------------------------------------------------- 几类配方、催化剂

def _formal(registry):
    """新的 arrisJei：有正式的催化剂和"交出全部配方"。"""
    return bool(getattr(registry, "RECIPE_CATALYSTS", False) and getattr(registry, "ALL_RECIPES", False))


def _catalysts(formal):
    """{类名: 催化剂物品名}：炉灶是 StoveList 里点着的（现读，下游登记的也在）。旧版按用途近似时煎锅的方块、熄着的孪生方块也算。"""
    if formal:
        return dict(CATALYSTS, stove=tuple(StoveList))
    unlit = tuple(StoveUnlitDict[lit] for lit in StoveList if lit in StoveUnlitDict)
    return dict(CATALYSTS, skillet=CATALYSTS["skillet"] + (SKILLET_BLOCK,), stove=tuple(StoveList) + unlit)


def _expected():
    """每一类照农夫乐事现在的表该有几页（从 Shared 的表直接数，不经 Compat/Jei 的查法）。"""
    groups = StationBooks.cookGroups()
    station = Options.stove()
    return {"cooking_pot": len([row for row in CookingPotRecipeList if PotRules.isLive(row) and PotRules.framesOf(row)]),
            "cutting_board": len([key for key, _data in CuttingRecipes.allEntries() if isinstance(key, tuple) or StationBooks.tagInputs(key)]),
            "skillet": len(groups),
            "stove": len([raws for raws, _result in groups if not station or GrillStation.canGrill(raws[0])]),
            "decomposition": 1,
            ASSEMBLY: len(DishJei.recipes())}


def _resultOf(recipeType, page):
    """这一页的成品 (物品名, aux)：按它查来源该查得到这一页。"""
    if recipeType == "cooking_pot":
        return (page["CookResult"][0], page["CookResult"][1])
    if recipeType in ("skillet", "stove"):
        return (page["output"], 0)
    recipe = page["recipe"]
    if recipeType == "cutting_board":
        first = recipe["output"]["itemList"][0]
        return (first.get("itemName", ""), first.get("itemAux", 0))
    return tuple(recipe["result"] if recipeType == ASSEMBLY else recipe["output"])


def _category(registry, recipeType, want, catalysts):
    """一类：登记了没有、在每个催化剂上按 U 有几页、按 U 打不开的催化剂、每页按成品查不查得到它自己。"""
    if registry.getRecipeType(recipeType) is None:
        return {"registered": False, "ok": False}
    if _formal(registry):
        pages = registry.getAllRecipes(recipeType) or []
        hung = registry.getRecipeCatalysts(recipeType) or []
        notOpening = [name for name in catalysts if (name, None) not in hung]
        uses = dict((name, 0 if name in notOpening else len(pages)) for name in catalysts)
    else:
        pages = registry.getRecipeByInput(recipeType, (catalysts[0], 0)) or []
        uses = dict((name, len(registry.getRecipeByInput(recipeType, (name, 0)) or ())) for name in catalysts)
        notOpening = [name for name in catalysts if recipeType not in (registry.getAllRecipeByInput((name, 0)) or {})]
    lost = [repr(_resultOf(recipeType, page)) for page in pages
            if page not in (registry.getRecipeByResult(recipeType, _resultOf(recipeType, page)) or ())]
    return {"registered": True, "formal": _formal(registry), "want": want, "uses": uses, "notOpening": notOpening, "lostByResult": lost[:10],
            "ok": want > 0 and all(count == want for count in uses.values()) and not notOpening and not lost}


def _campfire(registry, stoves):
    """新版：营火那一类挂没挂上煎锅的物品和全部点着的炉灶。"""
    if not getattr(registry, "RECIPE_CATALYSTS", False):
        return {"available": False, "ok": True}
    hung = registry.getRecipeCatalysts("campfire") or []
    missing = [name for name in CATALYSTS["skillet"] + tuple(stoves) if (name, None) not in hung]
    return {"available": True, "missing": missing, "ok": not missing}


def _hidden(registry):
    """新版：放下的煎锅方块、熄着的炉灶不在哪一类的催化剂栏里。"""
    if not getattr(registry, "RECIPE_CATALYSTS", False):
        return {"available": False, "ok": True}
    names = (SKILLET_BLOCK,) + tuple(StoveUnlitDict.values())
    shown = sorted(set(key[0] for recipeType in TYPES + (ASSEMBLY, "campfire") for key in registry.getRecipeCatalysts(recipeType) or ()
                       if key[0] in names))
    return {"available": True, "shown": shown, "ok": not shown}


def _info(registry):
    """新版：C-316 的说明页，每件物品按来源查得到「信息」页。"""
    if not getattr(registry, "INGREDIENT_INFO", False):
        return {"available": False, "ok": True}
    Info = clientApi.ImportModule(JEI + "IngredientInfo")
    names = [name for items, _key in Info.EACH + Info.SHARED for name in items]
    missing = [name for name in names if not registry.getRecipeByResult("information", (name, 0))]
    return {"available": True, "items": len(names), "missing": missing, "ok": not missing}


def _compost(registry):
    """新版：堆肥表的每一条在「堆肥」页里概率对得上。"""
    if not getattr(registry, "COMPOSTING_RECIPES", False):
        return {"available": False, "ok": True}
    wrong = []
    for key, chance in ComposterItemDict.items():
        rows = registry.getRecipeByInput("composting", key) or ()
        if not any(row.get("chance") == chance for row in rows if isinstance(row, dict)):
            wrong.append(repr(key))
    return {"available": True, "entries": len(ComposterItemDict), "wrong": wrong[:10], "ok": not wrong}


def _looks(registry):
    """只用来显示的物品都强制藏了没有（更老的 arrisJei 没有强制隐藏）。"""
    if not callable(getattr(registry, "isForceHidden", None)):
        return {"available": False, "ok": True}
    names = clientApi.ImportModule(JEI + "Hidden").ITEMS
    notHidden = [name for name in names if not registry.isForceHidden((name, 0))]
    return {"available": True, "items": len(names), "notHidden": notHidden, "ok": not notHidden}


def mcdk_test_jei_pages():
    """测试函数：农夫乐事的几类在不在、每类几页、在催化剂上按 U 打不打得开那一类、营火、炉灶那一类的蛋、说明页、堆肥页；返回结构化结果。"""
    registry = clientApi.ImportModule(JEI + "Registry").GetJeiApiModule()
    if not registry:
        return {"case": "jei_pages", "ok": True, "installed": False}
    assembly = HandsOnMode.linked() and Options.cuttingBoard()
    want, catalysts = _expected(), _catalysts(_formal(registry))
    found = dict((name, _category(registry, name, want[name], catalysts[name])) for name in TYPES + ((ASSEMBLY,) if assembly else ()))
    eggs = dict((name, len(registry.getRecipeByResult(name, (FRIED_EGG, 0)) or ())) for name in ("skillet", "stove"))
    eggsOk = eggs["skillet"] == 1 and eggs["stove"] == (0 if Options.stove() else 1)
    shown = registry.getRecipeType(ASSEMBLY) is not None
    extras = {"campfire": _campfire(registry, catalysts["stove"]), "hidden": _hidden(registry), "info": _info(registry), "compost": _compost(registry),
              "looks": _looks(registry)}
    ready = registry.isItemListReady() if getattr(registry, "ITEM_LIST_READY", False) else None
    result = {"case": "jei_pages", "installed": True, "linked": HandsOnMode.linked(), "stoveStation": Options.stove(),
              "tagsReady": ItemTags.ready(), "tagGeneration": ItemTags.generation(), "itemListReady": ready, "categories": found, "eggs": eggs,
              "assemblyShown": shown}
    result.update(extras)
    result["ok"] = all(row["ok"] for row in found.values()) and eggsOk and shown == bool(assembly) and all(row["ok"] for row in extras.values())
    return result


def mcdk_test_jei_open(name="arris:cooking_pot", recipeType=None):
    """测试函数：照在 name 上按 U 那样打开它的用途界面，选中 recipeType 那一类（openJeiItemRecipeUI；下一帧才推界面）；返回开没开。"""
    registry = clientApi.ImportModule(JEI + "Registry").GetJeiApiModule()
    if not registry:
        return {"case": "jei_open", "ok": False, "installed": False}
    opened = bool(registry.openJeiItemRecipeUI((name, 0, False, {}), "RecipesByInput", False, recipeType))
    return {"case": "jei_open", "ok": opened, "installed": True, "item": name, "recipeType": recipeType, "opened": opened}
