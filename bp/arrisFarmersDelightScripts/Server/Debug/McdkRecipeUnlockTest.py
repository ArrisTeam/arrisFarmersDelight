# -*- coding: utf-8 -*-
"""McdkRecipeUnlockTest - 工作台配方的解锁条件（配方 JSON 的 unlock，2026-12-17 照 JE 的配方进度写的）在游戏里管不管用（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。网易没有读"这个玩家解锁了哪些配方"的接口，照玉米乐事的探针 McdkRecipeUnlockProbe 用命令读：
/recipe take 成功 = 原来是解锁的（马上 give 回去）；失败再试 /recipe give：成功 = 原来锁着（马上 take 回去）；也失败 = 解锁不了或者没有这条
（引擎的 commands.recipes.notUnlockable / notFound）。读完状态不变。
    from arrisFarmersDelightScripts.Server.Debug import McdkRecipeUnlockTest as T
    return T.mcdk_test_unlock_states()          # 本包每份工作台配方（行为包 recipes/arris_*.json，经 Helpers/PackJson 读）对第一个玩家读一遍
    return T.mcdk_test_unlock_trigger_start()   # SAMPLES 几份先 /recipe take 掉，再往背包各塞一件解锁它的东西
    # 等一两秒（引擎每刻看背包变了什么）
    return T.mcdk_test_unlock_trigger_check()   # SAMPLES 都解锁了；塞的东西 /clear 收回
mcdk_test_unlock_states 的 ok：写了物品 unlock 的都是 locked / unlocked（unavailable 是解锁要求作废：unlock 里有一项引擎认不出，
这份配方永远进不了配方书）；没写 unlock 的（JE 没有解锁进度的那几份，1.12 格式）都是 unlocked。
trigger 的样本照解锁物品的种类挑：旧格式的自定义物品（粗布 → 竹篮）、新格式带方块状态的自定义方块（草捆 → 拆回草秆）、原版方块
（橡木活板门 → 橡木橱柜）、原版物品（蜂蜜瓶 → 蜂蜜曲奇）、JE 要四样同时都有的水果沙拉（只塞一个苹果：基岩版拿到任一样就解锁）。
unlock 一项都没写 data（通配），2026-12-17 以前写过 unlock 的有序配方都带 data 0、无序配方都没写，所以这几样都没在游戏里量过；
2026-12-17 量过的只有带 data 0 的金合欢木活板门解锁金合欢木橱柜（玉米乐事的探针）。
每次 /recipe give 都可能弹一次"新配方已解锁！"（弹几个没量过）。配方书里看不看得到、搜不搜得到、提示画的是什么，脚本读不到，要截图。
"""
import json

from ..Helpers import PackJson
from ..Helpers.Engine import compFactory, levelId, serverApi

FOLDER = "recipes"
PREFIX = "arris_"
NAMESPACE = "arris:"
CRAFTING = ("minecraft:recipe_shaped", "minecraft:recipe_shapeless")
ALWAYS = {"context": "AlwaysUnlocked"}
SAMPLES = (("arris:basket", "arris:canvas"), ("arris:straw_item", "arris:straw_bale"), ("arris:oak_cabinet", "minecraft:trapdoor"),
           ("arris:honey_cookie", "minecraft:honey_bottle"), ("arris:fruit_salad", "minecraft:apple"))
_state = {"player": None, "given": []}


def _player(playerId):
    players = serverApi.GetPlayerList() or []
    return playerId if playerId is not None else (players[0] if players else None)


def _command(text, playerId):
    return bool(compFactory.CreateCommand(levelId).SetCommand(text, playerId, False))


def state(recipeId, playerId):
    """这份配方对这个玩家：unlocked / locked / unavailable（解锁不了或者没有这条）。读完状态不变。"""
    if _command("/recipe take @s %s" % recipeId, playerId):
        _command("/recipe give @s %s" % recipeId, playerId)
        return "unlocked"
    if _command("/recipe give @s %s" % recipeId, playerId):
        _command("/recipe take @s %s" % recipeId, playerId)
        return "locked"
    return "unavailable"


def _text(path):
    """引擎列出来的路径照原样读；读不到、路径里又没有目录那一层的，补上再读（PackJson 的说明：带不带这一层没单独看过）。"""
    text = PackJson.read(path)
    if text is None and "/" not in path.replace("\\", "/"):
        text = PackJson.read(FOLDER + "/" + path)
    return text


def craftingRecipes():
    """行为包里本包的工作台配方：{标识符: unlock 写的什么（没写是 None）}；读不到行为包的文件（引擎没有那条路）是 None。"""
    entries = PackJson.listing(FOLDER)
    if entries is None:
        return None
    found = {}
    for path in entries:
        name = path.replace("\\", "/").split("/")[-1]
        if not (name.startswith(PREFIX) and name.endswith(".json")):
            continue
        text = _text(path)
        doc = json.loads(text) if text else {}
        for kind in CRAFTING:
            body = doc.get(kind)
            if not isinstance(body, dict):
                continue
            identifier = str(body.get("description", {}).get("identifier", ""))      # py2 的 json 给 unicode，命令里拼 str
            if identifier.startswith(NAMESPACE):
                found[identifier] = body.get("unlock")
    return found


def _alwaysUnlocked(unlock):
    return unlock is None or unlock == ALWAYS


def mcdk_test_unlock_states(playerId=None):
    """每份工作台配方读一遍：写了物品 unlock 的不能是 unavailable，没写的（一直解锁）要是 unlocked。"""
    playerId, recipes = _player(playerId), craftingRecipes()
    if playerId is None or not recipes:
        return {"case": "recipe_unlock_states", "ok": False,
                "error": "没有玩家" if playerId is None else "读不到行为包里的 recipes/（Helpers/PackJson 没有那条路）"}
    states, counts, problems = {}, {}, []
    for recipeId, unlock in sorted(recipes.items()):
        found = states[recipeId] = state(recipeId, playerId)
        counts[found] = counts.get(found, 0) + 1
        wanted = ("unlocked",) if _alwaysUnlocked(unlock) else ("locked", "unlocked")
        if found not in wanted:
            problems.append({"recipe": recipeId, "state": found, "unlock": unlock})
    always = dict((recipeId, states[recipeId]) for recipeId, unlock in recipes.items() if _alwaysUnlocked(unlock))
    return {"case": "recipe_unlock_states", "ok": not problems, "player": playerId, "checked": len(recipes), "counts": counts,
            "always": always, "problems": problems}


def mcdk_test_unlock_trigger_start(playerId=None):
    """SAMPLES 先 take 掉（读一遍确认锁着），再往背包各塞一件解锁它的东西；引擎下一刻看到背包变了才解锁，过一两秒再 check。"""
    playerId = _player(playerId)
    if playerId is None:
        return {"case": "recipe_unlock_trigger", "ok": False, "error": "没有玩家"}
    for recipeId, _item in SAMPLES:
        _command("/recipe take @s %s" % recipeId, playerId)
    taken = dict((recipeId, state(recipeId, playerId)) for recipeId, _item in SAMPLES)
    itemComp = compFactory.CreateItem(playerId)
    given = dict((item, bool(itemComp.SpawnItemToPlayerInv({"newItemName": item, "newAuxValue": 0, "count": 1}, playerId)))
                 for _recipeId, item in SAMPLES)
    _state.update(player=playerId, given=sorted(item for item, done in given.items() if done))
    return {"case": "recipe_unlock_trigger", "ok": all(found == "locked" for found in taken.values()) and all(given.values()),
            "taken": taken, "given": given, "next": "等一两秒调 mcdk_test_unlock_trigger_check()"}


def mcdk_test_unlock_trigger_check():
    """SAMPLES 都解锁了没有；塞进去的东西各收回一件。"""
    playerId = _state["player"]
    if playerId is None:
        return {"case": "recipe_unlock_trigger", "ok": False, "error": "先调 mcdk_test_unlock_trigger_start()"}
    states = dict((recipeId, state(recipeId, playerId)) for recipeId, _item in SAMPLES)
    cleared = dict((item, _command("/clear @s %s -1 1" % item, playerId)) for item in _state["given"])
    _state.update(player=None, given=[])
    return {"case": "recipe_unlock_trigger", "ok": all(found == "unlocked" for found in states.values()), "states": states,
            "cleared": cleared}
