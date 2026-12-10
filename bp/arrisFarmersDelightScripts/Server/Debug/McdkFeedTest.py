# -*- coding: utf-8 -*-
"""McdkFeedTest - 狗粮 / 马饲料：准星对着不喂、真点一下喂一次、冒 5 颗星星（对照表 C-039 / C-257）的游戏内自检（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。只量键鼠（触屏、手柄量不了）。
为什么有它：2026-12-10 主会话实机，喂食原来接 PlayerInteractServerEvent，那个事件在准星对上实体时就来、不用点：拿着马饲料对准驯服的马、
不点，0.05 秒后饲料 16 -> 15。现在喂食接 PlayerDoInteractServerEvent（真点了、生物的 minecraft:interact 有一条对上才来），
那一条由 Server/AnimalFood 并进去（Shared/Rules/FeedInteract.py）。三组（kind）：驯服的 "horse"、驯服的 "wolf"、没驯服的 "wild_wolf"，一组五步：
    from arrisFarmersDelightScripts.Server.Debug import McdkFeedTest as T
    return T.mcdk_test_feed_start("horse")    # 摆好；等 1 秒以上
    return T.mcdk_test_feed_aim()             # 脚本把视角转过去对准它，不点；等 3 秒
    return T.mcdk_test_feed_mark("hover")     # 投递一下右键（准星在它身上），等 2 秒
    return T.mcdk_test_feed_mark("click")     # （可选，驯服的两组：再投递一下右键，等 2 秒，T.mcdk_test_feed_mark("vanilla")）
    return T.mcdk_test_feed_collect()         # 交回全部读数，删掉它，手里、游戏模式、饥饿值换回原来的
start：第一个玩家脚下往南 2.3 格生成一只（关了 AI），定义栈里没有成年的那一组（+minecraft:horse_adult / +minecraft:wolf_adult，脚本生成的马有两成是幼年的）
就删了重来、最多 14 次；驯服的两组 SetEntityTamed 记主人、再触发原版的 minecraft:on_tame（2026-12-10 实机：脚本 SetEntityTamed 的狼 IsTamed() 还是 False、
马的返回 False）。切到生存模式（扣不扣东西要生存才看得出；mark("click") 读完当场切回去），饥饿值 8（狗粮吃得下：点歪了玩家会开始吃），
手里 16 个狗粮 / 马饲料，玩家转向正北、仰头 60°（背对着它）。没摆上（没生成出来、14 次都不是成年的）直接返回 ok 为假。
aim：玩家转向正南、俯角马 12°、狼 28°（站在北边 2.3 格时准星读到的是实体，2026-12-10 实机），返回当场的读数。
每一步的读数：hand（手里 [物品, 数量]）、fed（Livestock 喂了几次：放喂食声音的次数）、bursts（星星：[(粒子, 几颗)]）、
aim_events（PlayerInteractServerEvent 来了几次：准星对上就来，只记）、interacts（PlayerDoInteractServerEvent 来时手里的物品）、
try_uses（ServerItemTryUseEvent 几次：玩家对着空气用了手里的东西，比如开始吃狗粮）、interact（它身上的 minecraft:interact：条数 count、
本包那一条在不在 ours、该有几条 expected = 1 + 定义里现在提供它的那一处写的条数）、bribeable（旧的喂食记号还在不在）、tamed（IsTamed()）、stack（定义栈）。
算过的标准（每一步的 ok）：
    hover：手里还是 16、fed 0、try_uses 0。
    click：驯服的——手里 15、fed 1、bursts 正好一撮 5 颗 arris:star、interacts 里有饲料、try_uses 0；没驯服的——手里 16、fed 0、interacts 里有狗粮
           （点到的是并进去的那一条）、try_uses 0（玩家没开始吃）。
    vanilla（可选）：mark("click") 把手里换成 1 个马铠 / 狼铠；再点一下，interacts 里有它就是原版那几条交互并过以后还管用（PlayerDoInteractServerEvent
           对哪一条交互都来，官方文档：挤奶、点苦力怕也来）。
    collect：上面做过的几步都 ok，interact.ours 为真、count == expected，bribeable 为假。
要人看的：点那一下它身上冒 5 颗黄色的四角星（FD 的 star.png），往上飘约 0.6 格、不到 1 秒没了。
量完看一眼游戏模式、饥饿值换回来了没有（collect 的 restored）。开发世界是和平难度：生存模式那几秒里没有怪。
"""
import json
import time

from ...QuModLibs.Server import ListenForEvent
from .. import AnimalFood, Livestock
from ..EventRegistry import registerHandler
from ..Helpers.Engine import compFactory, levelId, serverApi, System, DestroyEntity, GetCarriedItem, SetCarriedItem
from ..Helpers.Fx import ToAllPlayerBurst, ToAllPlayerPlaySound
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Data.Mobs import FEED_INTERACTIONS
from ...Shared.Rules import FeedInteract, UseBursts

GAP = 2.3
TRIES = 14
STACK = 16
HUNGRY = 8.0
SURVIVAL = 0
TAME_EVENT = "minecraft:on_tame"
# kind -> (实体, 定义栈里成年的那一组, 饲料, 对准的俯角, 驯服不驯服, 可选那一步换上的原版物品)
KINDS = {
    "horse": ("minecraft:horse", "+minecraft:horse_adult", "arris:horse_feed", 12.0, True, "minecraft:iron_horse_armor"),
    "wolf": ("minecraft:wolf", "+minecraft:wolf_adult", "arris:dog_food", 28.0, True, "minecraft:wolf_armor"),
    "wild_wolf": ("minecraft:wolf", "+minecraft:wolf_adult", "arris:dog_food", 28.0, False, None),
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
    entityType, adult, food, _pitch, tamed, _vanilla = KINDS[kind]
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


def _interactNow(run):
    """它身上现在的 minecraft:interact：条数、本包那一条在不在、该有几条（1 + 定义里现在提供它的那一处写的条数，不算 AddActorComponent 打的）。"""
    entityType = KINDS[run["kind"]][0]
    components = compFactory.CreateEntityEvent(run["mob"]).GetComponents() or {}
    entries = FeedInteract.entriesOf(components.get(FeedInteract.INTERACT))
    mine = json.loads(json.dumps(FEED_INTERACTIONS[entityType]))
    plan = AnimalFood._feeds.get(entityType)
    stack = compFactory.CreateEntityDefinitions(run["mob"]).GetEntityDefinitions()
    below = None
    if plan is not None and isinstance(stack, (list, tuple)):
        where = FeedInteract.provider(plan, [entry for entry in stack if "##netease::" not in entry])
        below = len(plan.places.get(where, ())) if where is not None else 0
    return {"count": len(entries), "ours": mine in entries, "expected": None if below is None else below + 1}, components, stack


def _reading(run):
    item = GetCarriedItem(run["player"]) or {}
    interact, components, stack = _interactNow(run)
    notes = run["notes"]
    return {"t": _now(run), "hand": [item.get("newItemName"), item.get("count", 0)], "fed": len(run["sounds"]), "bursts": list(run["bursts"]),
            "aim_events": len([note for note in notes if note[1] == "aim"]),
            "interacts": [note[2] for note in notes if note[1] == "interact"],
            "try_uses": len([note for note in notes if note[1] == "try_use"]), "interact": interact,
            "bribeable": FeedInteract.MARKER in components, "tamed": compFactory.CreateEntityDefinitions(run["mob"]).IsTamed(), "stack": stack}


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
    if label == "hover":
        return count == STACK and fed == 0 and tries == 0
    if label == "click" and tamed:
        return count == STACK - 1 and fed == 1 and reading["bursts"] == [(UseBursts.STAR, UseBursts.STAR_COUNT)] \
            and food in reading["interacts"] and tries == 0
    if label == "click":
        return count == STACK and fed == 0 and food in reading["interacts"] and tries == 0
    return vanilla is not None and vanilla in reading["interacts"]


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
            SetCarriedItem(run["player"], {"newItemName": vanilla, "newAuxValue": 0, "count": 1})
            result["next"] = "（可选）再投递一下右键、等 2 秒调 mcdk_test_feed_mark('vanilla')；不做就直接 mcdk_test_feed_collect()"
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
    ok = "hover" in marks and "click" in marks and all(marks[label]["ok"] for label in done) \
        and interact["ours"] and interact["count"] == interact["expected"] and not final["bribeable"]
    return {"case": "feed", "ok": ok, "kind": run["kind"], "marks": marks, "final": final, "notes": run["notes"],
            "restored": {"mode": run["mode"], "hunger": run["hunger"]}}
