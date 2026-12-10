# -*- coding: utf-8 -*-
"""McdkFeedTest - 狗粮 / 马饲料：准星对着不喂、真点一下喂一次、冒 5 颗星星（对照表 C-039 / C-257）的游戏内自检（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。只量键鼠（触屏、手柄量不了）。喂食接 PlayerDoInteractServerEvent
（真点了、生物的 minecraft:interact 有一条对上才来；那一条由 Server/AnimalFood 并进去，Shared/Rules/FeedInteract.py）；原来接的 PlayerInteractServerEvent
准星对上就来，2026-12-10 主会话实机：对准驯服的马、不点，0.05 秒后饲料 16 -> 15。三组（kind）：驯服的 "horse"、驯服的 "wolf"、没驯服的 "wild_wolf"：
    from arrisFarmersDelightScripts.Server.Debug import McdkFeedTest as T
    return T.mcdk_test_feed_start("horse")    # 摆好；等 1 秒以上
    return T.mcdk_test_feed_aim()             # 脚本把视角转过去对准它，不点；等 3 秒
    return T.mcdk_test_feed_mark("hover")     # 投递一下右键（准星在它身上），等 2 秒
    return T.mcdk_test_feed_mark("click")     # （可选，驯服的两组：再投递一下右键，等 2 秒，T.mcdk_test_feed_mark("vanilla")）
    return T.mcdk_test_feed_collect()         # 交回全部读数，删掉它，手里、游戏模式、饥饿值换回原来的
start：玩家脚下往南 2.3 格生成一只（关 AI），定义栈里没有 +minecraft:horse_adult / +minecraft:wolf_adult（脚本生成的马有两成是幼年的）就删了重来、
最多 14 次；驯服的两组 SetEntityTamed 再触发原版的 minecraft:on_tame（2026-12-10 实机：只 SetEntityTamed 的狼 IsTamed() 还是 False、马的返回 False）。
切生存（mark("click") 读完当场切回）、饥饿值 8（点歪了玩家会开始吃狗粮）、手里 16 个饲料、朝北仰头 60°（背对着它）；没摆上（没生成、14 次都不是成年的）
直接返回 ok 为假。aim：玩家朝南、俯角马 12°、狼 28°（北边 2.3 格时准星读到的是实体，2026-12-10 实机）。
每一步的读数：hand（[物品, 数量]）、fed（Livestock 喂了几次：喂食声音的次数）、bursts（[(粒子, 几颗)]）、aim_events（PlayerInteractServerEvent 几次，只记）、
interacts（PlayerDoInteractServerEvent 来时手里的物品）、try_uses（ServerItemTryUseEvent 几次：比如开始吃狗粮）、interact（它身上的 minecraft:interact：
条数 count、本包那一条在不在 ours、是不是第 0 条 first、该有几条 expected）、bribeable（本包旧的喂食记号还在不在，别的模组的不算）、tamed、stack（定义栈）。
expected = 1 + 这一组写明的那一处（KINDS 最后一项：马 minecraft:horse_tamed、驯服的狼 minecraft:wolf_armorable、野狼没有）在定义里写的条数（AnimalFood._feeds[类型]
.places；本机原版 5 / 4 / 1），定义里没有那一处（别的包改了定义）是 None、collect 不算过。不照定义栈折：2026-12-10 主会话实机，我们打上去以后只带这一个组件的组
（狼的 +minecraft:wolf_armorable）不在 GetEntityDefinitions() 的列表里了，照栈折狼是 1（实际 4 条，是对的）；带很多组件的组（马的 horse_tamed）照旧列着。
算过的标准（每一步的 ok）：hover：手里还是 16、fed 0、try_uses 0。
    click：驯服的——手里 15、fed 1、正好一撮 5 颗 arris:star、interacts 里有饲料、try_uses 0；没驯服的——手里 16、fed 0、interacts 里有狗粮（点到的是并进去的
    那一条）、try_uses 0（玩家没开始吃）。驯服的两组读完以后用 SpawnItemToPlayerCarried 把手里换成 1 个马铠 / 狼铠，读回是不是它（armor_in_hand）：
    2026-12-10 实机，SetEntityItem(CARRIED)（Helpers.Engine.SetCarriedItem）换马铠 / 狼铠返回 False、手里还是饲料（换成马饲料返回 True；
    minecraft:horsearmoriron 也是 False），SpawnItemToPlayerCarried 返回 True、读回就是它。
    vanilla（可选）：再点一下，interacts 里有马铠 / 狼铠、fed 还是 1：原版那几条交互并过以后还管用（PlayerDoInteractServerEvent 对哪一条交互都来）；
    armor_in_hand 为假时判不过、why 写明是没换上（不是交互不管用）。collect：做过的几步都 ok，ours、first 为真，count == expected（不是 None），bribeable 为假。
要人看的：点那一下冒 5 颗黄色的四角星，往上飘约 0.6 格、不到 1 秒没了。量完看一眼 collect 的 restored（开发世界是和平难度：生存那几秒里没有怪）。
2026-12-10 主会话实机（3.10.0.467018 单机，没装前置包，键鼠投递；喂食本身三组都对，自检这两处是那次之后改的）：horse hover 16、fed 0、try_uses 0、
aim_events 1，click 15、fed 1、5 颗星、interacts ["arris:horse_feed"]，count 5、本包那条第 0 个，vanilla（换上马铠以后）多一项 minecraft:iron_horse_armor、fed 还是 1；
wolf 同样（count 4 = 本包 1 + 装 / 卸 / 修狼铠 3，vanilla 多 minecraft:wolf_armor）；wild_wolf click 手里 16、fed 0、try_uses 0、interacts ["arris:dog_food"]、count 1。
"""
import json
import time

from ...QuModLibs.Server import ListenForEvent
from .. import AnimalFood, Livestock
from ..EventRegistry import registerHandler
from ..Helpers.Engine import compFactory, levelId, serverApi, System, DestroyEntity, GetCarriedItem, SetCarriedItem
from ..Helpers.Fx import ToAllPlayerBurst, ToAllPlayerPlaySound
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Data.Mobs import FEED_INTERACTIONS, FEED_USERS
from ...Shared.Rules import FeedInteract, UseBursts

GAP = 2.3
TRIES = 14
STACK = 16
HUNGRY = 8.0
SURVIVAL = 0
TAME_EVENT = "minecraft:on_tame"
# kind -> (实体, 定义栈里成年的那一组, 饲料, 对准的俯角, 驯服不驯服, 可选那一步换上的原版物品, 并过以后跟在本包那条后面的是定义里哪一处的条目)
KINDS = {
    "horse": ("minecraft:horse", "+minecraft:horse_adult", "arris:horse_feed", 12.0, True, "minecraft:iron_horse_armor", "minecraft:horse_tamed"),
    "wolf": ("minecraft:wolf", "+minecraft:wolf_adult", "arris:dog_food", 28.0, True, "minecraft:wolf_armor", "minecraft:wolf_armorable"),
    "wild_wolf": ("minecraft:wolf", "+minecraft:wolf_adult", "arris:dog_food", 28.0, False, None, None),
}
_run = {}
_listened = []


def _now(run):
    return round(time.time() - run["started"], 3)


def _note(what, entityId, playerId, itemDict):
    run = _run.get("feed")
    if run is not None and (entityId == run["mob"] or (entityId is None and playerId == run["player"])):
        run["notes"].append((_now(run), what, (itemDict or {}).get("newItemName")))


def _onAim(args):
    _note("aim", args.get("victimId"), None, args.get("itemDict"))


def _onTryUse(args):
    _note("try_use", None, args.get("playerId"), args.get("itemDict"))


@registerHandler("PlayerDoInteractServerEvent", priority=-100)
def _noteInteract(args):
    # 只记、不改：排在 Livestock.OnFeedTamedAnimal（优先级 0）后面
    _note("interact", args.get("interactEntityId"), None, args.get("itemDict"))


def _recordSound(dimensionId, pos, soundName, volume=None, pitch=None):
    run = _run.get("feed")
    if run is not None:
        run["sounds"].append((_now(run), soundName))
    return ToAllPlayerPlaySound(dimensionId, pos, soundName, volume, pitch)


def _recordBurst(dimensionId, particle, positions):
    run = _run.get("feed")
    if run is not None:
        run["bursts"].append((particle, len(positions)))
    return ToAllPlayerBurst(dimensionId, particle, positions)


def _spawn(entityType, adult, pos, dim):
    """生成一只成年的；(实体, 试了几次)，没成：(None, 试了几次)。"""
    for attempt in range(1, TRIES + 1):
        entityId = System.CreateEngineEntityByTypeStr(entityType, pos, (0.0, 180.0), dim)
        if not entityId:
            return None, attempt
        if adult in (compFactory.CreateEntityDefinitions(entityId).GetEntityDefinitions() or ()):
            return entityId, attempt
        DestroyEntity(entityId)
    return None, TRIES


def mcdk_test_feed_start(kind="horse"):
    players = serverApi.GetPlayerList()
    if not players or kind not in KINDS:
        return {"case": "feed_start", "ok": False, "error": "no player" if not players else "kind 是 %s 之一" % sorted(KINDS)}
    if _run.get("feed"):
        return {"case": "feed_start", "ok": False, "error": "上一次还没 collect"}
    playerId = players[0]
    entityType, adult, food, _pitch, tamed = KINDS[kind][:5]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    entityId, tries = _spawn(entityType, adult, (x, y, z + GAP), dim)
    if entityId is None:
        return {"case": "feed_start", "ok": False, "not_placed": [entityType], "tries": tries}
    if not _listened:
        _listened.append(True)
        ListenForEvent("PlayerInteractServerEvent", None, _onAim)
        ListenForEvent("ServerItemTryUseEvent", None, _onTryUse)
    compFactory.CreateControlAi(entityId).SetBlockControlAi(False, False)
    owner = event = None
    if tamed:
        owner = compFactory.CreateTame(entityId).SetEntityTamed(playerId, entityId)
        event = compFactory.CreateEntityEvent(entityId).TriggerCustomEvent(entityId, TAME_EVENT)
    player = compFactory.CreatePlayer(playerId)
    _run["feed"] = {"kind": kind, "player": playerId, "mob": entityId, "started": time.time(), "hand": GetCarriedItem(playerId, True),
                    "mode": compFactory.CreateGame(levelId).GetPlayerGameType(playerId), "hunger": player.GetPlayerHunger(),
                    "restored": False, "notes": [], "sounds": [], "bursts": [], "marks": {}}
    player.SetPlayerGameType(SURVIVAL)
    player.SetPlayerHunger(HUNGRY)
    SetCarriedItem(playerId, {"newItemName": food, "newAuxValue": 0, "count": STACK})
    compFactory.CreateRot(playerId).SetRot((-60.0, 180.0))
    ResetPlayerUsedCD(playerId)
    Livestock.ToAllPlayerBurst, Livestock.ToAllPlayerPlaySound = _recordBurst, _recordSound
    return {"case": "feed_start", "ok": True, "kind": kind, "mob": entityId, "tries": tries, "owner_set": owner, "tame_event": event,
            "next": "等 1 秒以上调 mcdk_test_feed_aim()"}


def _expected(entityType, place):
    """该有几条：1 + 这一组写明的那一处在定义里写的条数；没有那一处的组是 1；定义里没有那一处（别的包改了定义）、定义读不到是 None。"""
    places = getattr(AnimalFood._feeds.get(entityType), "places", None) or {}
    return 1 if place is None else (1 + len(places[place]) if place in places else None)


def _interactNow(run):
    """它身上现在的 minecraft:interact：条数、本包那一条在不在、是不是第 0 条、该有几条（_expected）。"""
    entityType, place = KINDS[run["kind"]][0], KINDS[run["kind"]][6]
    components = compFactory.CreateEntityEvent(run["mob"]).GetComponents() or {}
    entries = FeedInteract.entriesOf(components.get(FeedInteract.INTERACT))
    mine = json.loads(json.dumps(FEED_INTERACTIONS[entityType]))
    stack = compFactory.CreateEntityDefinitions(run["mob"]).GetEntityDefinitions()
    return {"count": len(entries), "ours": mine in entries, "first": bool(entries) and entries[0] == mine,
            "expected": _expected(entityType, place)}, components, stack


def _reading(run):
    item = GetCarriedItem(run["player"]) or {}
    interact, components, stack = _interactNow(run)
    notes = run["notes"]
    return {"t": _now(run), "hand": [item.get("newItemName"), item.get("count", 0)], "fed": len(run["sounds"]), "bursts": list(run["bursts"]),
            "aim_events": len([note for note in notes if note[1] == "aim"]), "interacts": [note[2] for note in notes if note[1] == "interact"],
            "try_uses": len([note for note in notes if note[1] == "try_use"]), "interact": interact,
            "bribeable": bool(FeedInteract.stale(components, FEED_USERS)), "tamed": compFactory.CreateEntityDefinitions(run["mob"]).IsTamed(), "stack": stack}


def mcdk_test_feed_aim():
    run = _run.get("feed")
    if run is None:
        return {"case": "feed_aim", "ok": False, "error": "先调 mcdk_test_feed_start"}
    compFactory.CreateRot(run["player"]).SetRot((KINDS[run["kind"]][3], 0.0))
    run["marks"]["aim"] = dict(_reading(run), ok=True)
    return dict(run["marks"]["aim"], case="feed_aim", next="等 3 秒调 mcdk_test_feed_mark('hover')")


def _restore(run):
    if not run["restored"]:
        run["restored"] = True
        player = compFactory.CreatePlayer(run["player"])
        player.SetPlayerGameType(run["mode"])
        player.SetPlayerHunger(run["hunger"])


def _judge(run, label, reading):
    food, tamed, vanilla = KINDS[run["kind"]][2], KINDS[run["kind"]][4], KINDS[run["kind"]][5]
    count, fed, tries = reading["hand"][1], reading["fed"], reading["try_uses"]
    if label == "vanilla" and not run.get("armor"):
        reading["why"] = "手里的马铠 / 狼铠没换上（mark('click') 的 armor_in_hand 为假），这一步说明不了交互管不管用"
        return False
    if label == "hover":
        return count == STACK and fed == 0 and tries == 0
    if label == "click" and tamed:
        return count == STACK - 1 and fed == 1 and reading["bursts"] == [(UseBursts.STAR, UseBursts.STAR_COUNT)] \
            and food in reading["interacts"] and tries == 0
    if label == "click":
        return count == STACK and fed == 0 and food in reading["interacts"] and tries == 0
    return vanilla is not None and vanilla in reading["interacts"] and fed == 1


def mcdk_test_feed_mark(label):
    run = _run.get("feed")
    if run is None or label not in ("hover", "click", "vanilla"):
        return {"case": "feed_mark", "ok": False, "error": "先调 mcdk_test_feed_start" if run is None else "label 是 hover、click 或 vanilla"}
    reading = _reading(run)
    reading["ok"] = _judge(run, label, reading)
    run["marks"][label] = reading
    result = dict(reading, case="feed_mark", label=label)
    if label == "click":
        _restore(run)
        vanilla = KINDS[run["kind"]][5]
        if vanilla:
            spawned = compFactory.CreateItem(run["player"]).SpawnItemToPlayerCarried(
                {"newItemName": vanilla, "newAuxValue": 0, "count": 1}, run["player"])
            run["armor"] = (GetCarriedItem(run["player"]) or {}).get("newItemName") == vanilla
            result["armor_in_hand"], result["armor_spawned"] = run["armor"], spawned
            result["next"] = ("（可选）再投递一下右键、等 2 秒调 mcdk_test_feed_mark('vanilla')；不做就直接 mcdk_test_feed_collect()" if run["armor"]
                              else "手里的马铠 / 狼铠没换上，vanilla 那一步不用做，直接 mcdk_test_feed_collect()")
        else:
            result["next"] = "mcdk_test_feed_collect()"
    elif label == "hover":
        result["next"] = "投递一下右键（准星在它身上），等 2 秒调 mcdk_test_feed_mark('click')"
    return result


def mcdk_test_feed_collect():
    run = _run.pop("feed", None)
    Livestock.ToAllPlayerBurst, Livestock.ToAllPlayerPlaySound = ToAllPlayerBurst, ToAllPlayerPlaySound
    if run is None:
        return {"case": "feed", "ok": False, "error": "先调 mcdk_test_feed_start"}
    final = _reading(run)
    DestroyEntity(run["mob"])
    _restore(run)
    SetCarriedItem(run["player"], run["hand"] or {"newItemName": "minecraft:air", "count": 0})
    marks = run["marks"]
    done = [label for label in ("hover", "click", "vanilla") if label in marks]
    interact = final["interact"]
    ok = "hover" in marks and "click" in marks and all(marks[label]["ok"] for label in done) and interact["ours"] and interact["first"] \
        and interact["expected"] is not None and interact["count"] == interact["expected"] and not final["bribeable"]
    return {"case": "feed", "ok": ok, "kind": run["kind"], "marks": marks, "final": final, "notes": run["notes"],
            "restored": {"mode": run["mode"], "hunger": run["hunger"]}}
