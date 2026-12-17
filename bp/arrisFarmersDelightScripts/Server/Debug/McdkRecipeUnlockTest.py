# -*- coding: utf-8 -*-
"""McdkRecipeUnlockTest - 工作台配方的解锁条件（配方 JSON 的 unlock，2026-12-17 照 JE 的配方进度写的）在游戏里管不管用（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。只认本包自己的工作台配方：表是 UnlockCases.RECIPES（tools/gen_crafts.py 从 bp/recipes 生成）。
以前按行为包里 arris_ 开头的文件名取，农夫暇事的配方文件也叫 arris_*.json、标识符也是 arris:，第十五轮把它的 23 份也读了进来（读到 28 份一直显示的，应该是 5 份）。

锁没锁、解没解锁，脚本读不到，只能看配方书：网易没有读"这个玩家解锁了哪些配方"的接口；/recipe take、/recipe give 的返回值不可靠
（第十三轮单条命令报的和前后读到的对不上，第十五轮同一份配方连着读两次会翻过来，锁着的从 40 份变成 81 份；引擎把这两条命令交给解锁系统、
下一刻才做，Strata 引擎知识库 08_recipes/types/unlock.md §3）。这里不拿命令的返回值判断任何东西，也不报"锁着 / 解锁了"这样的读数，
要看的地方写 lockState = "只能看配方书"。
    from arrisFarmersDelightScripts.Server.Debug import McdkRecipeUnlockTest as T
    return T.mcdk_test_unlock_items()          # 读得准的两样：每份配方引擎登记上了没有（GetRecipeByRecipeId），unlock 里每样东西引擎认不认得
                                               # （GetItemBasicInfo；认不出一样，整条解锁要求作废，那份配方永远进不了配方书）。ok 是两样都对
看配方书的三步（新玩家最好，老玩家先锁上）：
    return T.mcdk_test_unlock_scene_lock()     # SAMPLES 几份 /recipe take（不看返回值）；开背包的配方书，看「农夫乐事 Arris」页签里这几份应当没有（配方书的搜索不管锁没锁都列出来，只有各包自己的页签跟着解锁走）
    return T.mcdk_test_unlock_scene_give()     # 往背包各塞一件解锁它的东西（ok：读背包，各多了一件）；一秒内右上角弹「新配方已解锁！」，「农夫乐事 Arris」页签里有了
    return T.mcdk_test_unlock_scene_clear()    # 塞的东西各收回一件（ok：读背包，回到塞之前的件数）
一直显示的 5 份（ALWAYS：水桶揉面团、三份迷之炖菜、农夫乐事说明书）配方书里随时都在。
样本照解锁物品的种类挑：旧格式的自定义物品（粗布 → 竹篮）、新格式带方块状态的自定义方块（草捆 → 拆回草秆）、原版方块（橡木活板门 → 橡木橱柜）、
原版物品（蜂蜜瓶 → 蜂蜜曲奇）、JE 要四样同时都有的水果沙拉（只塞一个苹果：基岩版拿到任一样就解锁）。弹几次提示、提示上画的是什么，要截图。
"""
from . import UnlockCases
from ..Helpers.Engine import ItemPosType, compFactory, levelId, serverApi

CRAFTING_TABLE = "crafting_table"
LOOK = "只能看配方书"
SAMPLES = (("arris:basket", "arris:canvas"), ("arris:straw_item", "arris:straw_bale"), ("arris:oak_cabinet", "minecraft:trapdoor"),
           ("arris:honey_cookie", "minecraft:honey_bottle"), ("arris:fruit_salad", "minecraft:apple"))
_state = {"player": None, "before": {}}


def _player(playerId):
    players = serverApi.GetPlayerList() or []
    return playerId if playerId is not None else (players[0] if players else None)


def _command(text, playerId):
    """发一条命令，返回值不看（见文件头）。"""
    compFactory.CreateCommand(levelId).SetCommand(text, playerId, False)


def _counts(playerId, names):
    """背包里这几样各有几件（读背包）。"""
    found = dict((name, 0) for name in names)
    for item in compFactory.CreateItem(playerId).GetPlayerAllItems(ItemPosType.INVENTORY, False) or ():
        if item and item.get("newItemName") in found:
            found[item["newItemName"]] += item.get("count", 0)
    return found


def always():
    """没写 unlock、一直显示的配方（JE 没有解锁进度的）。"""
    return sorted(recipeId for recipeId, unlock in UnlockCases.RECIPES.items() if unlock is None)


def mcdk_test_unlock_items():
    """本包每份工作台配方引擎登记上了没有；unlock 里每样东西引擎的物品表里有没有（认不出的那一份列在 unknownUnlockItems）。"""
    recipe, item = compFactory.CreateRecipe(levelId), compFactory.CreateItem(levelId)
    known, unregistered, unknown = {}, [], {}
    for recipeId, unlock in sorted(UnlockCases.RECIPES.items()):
        if not recipe.GetRecipeByRecipeId(recipeId, CRAFTING_TABLE):
            unregistered.append(recipeId)
        for name in unlock or ():
            if name not in known:
                known[name] = bool(item.GetItemBasicInfo(name, 0))
            if not known[name]:
                unknown.setdefault(recipeId, []).append(name)
    return {"case": "recipe_unlock_items", "ok": not unregistered and not unknown, "recipes": len(UnlockCases.RECIPES),
            "always": always(), "unlockItems": len(known), "unregistered": unregistered, "unknownUnlockItems": unknown, "lockState": LOOK}


def mcdk_test_unlock_scene_lock(playerId=None):
    """SAMPLES 几份 /recipe take：下一刻才生效、命令的返回值不可靠，锁没锁上没有读数（ok 是 None），开配方书看。"""
    playerId = _player(playerId)
    if playerId is None:
        return {"case": "recipe_unlock_scene", "step": "lock", "ok": False, "error": "没有玩家"}
    for recipeId, _item in SAMPLES:
        _command("/recipe take @s %s" % recipeId, playerId)
    return {"case": "recipe_unlock_scene", "step": "lock", "ok": None, "player": playerId, "lockState": LOOK,
            "recipes": [recipeId for recipeId, _item in SAMPLES],
            "look": "开背包的配方书，看「农夫乐事 Arris」页签，这几份应当没有", "next": "看完调 mcdk_test_unlock_scene_give()"}


def mcdk_test_unlock_scene_give(playerId=None):
    """往背包各塞一件解锁 SAMPLES 的东西；ok 是读背包看各多了一件。解没解锁看配方书和右上角的提示。"""
    playerId = _player(playerId)
    if playerId is None:
        return {"case": "recipe_unlock_scene", "step": "give", "ok": False, "error": "没有玩家"}
    names = [item for _recipeId, item in SAMPLES]
    before = _counts(playerId, names)
    itemComp = compFactory.CreateItem(playerId)
    for name in names:
        itemComp.SpawnItemToPlayerInv({"newItemName": name, "newAuxValue": 0, "count": 1}, playerId)
    after = _counts(playerId, names)
    arrived = dict((name, after[name] - before[name]) for name in names)
    _state.update(player=playerId, before=dict((name, before[name]) for name in names if arrived[name] > 0))
    return {"case": "recipe_unlock_scene", "step": "give", "ok": all(count == 1 for count in arrived.values()), "arrived": arrived,
            "lockState": LOOK, "recipes": [recipeId for recipeId, _item in SAMPLES],
            "look": "一秒内右上角弹「新配方已解锁！」，「农夫乐事 Arris」页签里有这几份", "next": "看完调 mcdk_test_unlock_scene_clear()"}


def mcdk_test_unlock_scene_clear():
    """塞进去的东西各收回一件；ok 是读背包看回到塞之前的件数。"""
    playerId, before = _state["player"], _state["before"]
    if playerId is None:
        return {"case": "recipe_unlock_scene", "step": "clear", "ok": False, "error": "先调 mcdk_test_unlock_scene_give()"}
    for name in sorted(before):
        _command("/clear @s %s -1 1" % name, playerId)
    after = _counts(playerId, sorted(before))
    extra = dict((name, after[name] - before[name]) for name in before)
    _state.update(player=None, before={})
    return {"case": "recipe_unlock_scene", "step": "clear", "ok": not any(extra.values()), "extraLeft": extra}
