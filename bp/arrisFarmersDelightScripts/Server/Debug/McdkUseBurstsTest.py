# -*- coding: utf-8 -*-
"""McdkUseBurstsTest - 喂狗粮 / 马饲料的星星（对照表 C-039 / C-257）、堆肥桶的堆肥粒子（C-121）的游戏内演示（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。粒子只能看，这里把场面摆好、记下发生了什么。
一、喂食的星星（三步，中间要人投递一下右键）：
    from arrisFarmersDelightScripts.Server.Debug import McdkUseBurstsTest as T
    return T.mcdk_test_feed_stars_start("horse")   # 或 "wolf"：摆好、驯服、手里换上饲料，玩家朝南、俯角对准它
    # ……等 0.5 秒以上，投递一下右键（准星要在它身上）……
    return T.mcdk_test_feed_stars_collect()        # 交回记下的东西，删掉它、手里换回原来的东西
start：在第一个玩家脚下往南 2.3 格生成一只（关了 AI，不走开），SetEntityTamed 记主人、再触发原版的驯服事件 minecraft:on_tame
（wolf.json / horse.json 里都叫这个：去掉 *_wild 组、加上驯服的组），手里换成 16 个狗粮 / 马饲料，玩家转向正南、俯角狼 28°、马 12°
（2026-12-10 主会话实机：站在北边 2.3 格时这两个角准星读到的是实体）。0.5 秒后读 IsTamed() 和定义栈。
start 之后到 collect 之间：Server/Livestock 广播的每一撮星星（particle、几处）记进 bursts；PlayerInteractServerEvent（排在 Livestock 后面、只记）
记进 interacts：(start 之后几秒, 手里的物品, Livestock 处理完的 cancel)。
collect 返回 tamed（0.5 秒时的 IsTamed()）、stack（定义栈）、interacts、bursts、effects（它身上的效果）。
ok：tamed 为真、bursts 里至少一撮、每撮 5 处、都是 arris:star。看什么（要人看）：每喂一次它身上冒 5 颗黄色的四角星（FD 的 star.png），
往上飘约 0.6 格、不到 1 秒没了，暗处跟着暗；JE 是同样 5 颗、在生物的碰撞箱范围里（横向到整个宽、竖直从脚下往上 0.8 到头顶往上 0.8）。
interacts 顺便量一下右键来几次：2026-12-10 主会话投递一下右键喂马，声音和星星各来了两次（创造模式没扣东西）——PlayerInteractServerEvent
引擎只在 Player::interact 开头发（Strata 事件表），两次就是客户端发了两次交互；JE 按住右键也是每 4 刻（rightClickDelay）再交互一次、每次喂一份，
所以先看两次之间隔了多久、和投递的按住时长对不对得上。
2026-12-10 主会话实机（上一版的 show）：PlayerUseItemToEntity 对狼、马都返回 False，也不来 PlayerInteractServerEvent，所以改成真右键；
马的 SetEntityTamed 返回 False；狼的返回 True、主人也对，但 IsTamed() 还是 False（定义栈里还是 +minecraft:wolf_wild），所以加了驯服事件。
二、堆肥桶的粒子（一步）：
    return T.mcdk_test_composter_fill_show()    # 玩家正南 3 格放一个堆肥桶，每 0.5 秒涨一层、冒一撮堆肥粒子，4 秒后还原那一格（看什么写在函数的说明里）
"""
import math
import random
import time

from .. import Livestock
from ..EventRegistry import registerHandler
from ..Helpers.Engine import compFactory, levelId, serverApi, System, DestroyEntity, GetCarriedItem, SetCarriedItem
from ..Helpers.Fx import ToAllPlayerBurst
from ...Shared.Rules import Composter as ComposterRules
from ...Shared.Rules import UseBursts

EVERY = 0.5
GAP = 2.3
TAME_EVENT = "minecraft:on_tame"
FEEDS = {"wolf": ("minecraft:wolf", "arris:dog_food", 28.0), "horse": ("minecraft:horse", "arris:horse_feed", 12.0)}
_run = {}


@registerHandler("PlayerInteractServerEvent", priority=-100)
def _noteInteract(args):
    # 只记、不改：排在 Livestock.OnFeedTamedAnimal（优先级 0）后面
    run = _run.get("stars")
    if run is None or args.get("victimId") != run["mob"]:
        return
    run["interacts"].append((round(time.time() - run["started"], 3), (args.get("itemDict") or {}).get("newItemName"), args.get("cancel")))


def _recordBurst(dimensionId, particle, positions):
    run = _run.get("stars")
    if run is not None:
        run["bursts"].append((round(time.time() - run["started"], 3), particle, len(positions)))
    return ToAllPlayerBurst(dimensionId, particle, positions)


def _readTamed():
    run = _run.get("stars")
    if run is not None:
        definitions = compFactory.CreateEntityDefinitions(run["mob"])
        run["tamed"], run["stack"] = definitions.IsTamed(), definitions.GetEntityDefinitions()


def mcdk_test_feed_stars_start(kind="horse"):
    players = serverApi.GetPlayerList()
    if not players or kind not in FEEDS:
        return {"case": "feed_stars_start", "ok": False, "error": "no player" if not players else "kind 是 wolf 或 horse"}
    if _run.get("stars"):
        return {"case": "feed_stars_start", "ok": False, "error": "上一次还没 collect"}
    playerId = players[0]
    entityType, food, pitch = FEEDS[kind]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    entityId = System.CreateEngineEntityByTypeStr(entityType, (x, y, z + GAP), (0.0, 180.0), dim)
    if not entityId:
        return {"case": "feed_stars_start", "ok": False, "not_placed": [entityType]}
    compFactory.CreateControlAi(entityId).SetBlockControlAi(False, False)
    owner = compFactory.CreateTame(entityId).SetEntityTamed(playerId, entityId)
    event = compFactory.CreateEntityEvent(entityId).TriggerCustomEvent(entityId, TAME_EVENT)
    _run["stars"] = {"player": playerId, "mob": entityId, "hand": GetCarriedItem(playerId, True), "started": time.time(),
                     "interacts": [], "bursts": [], "tamed": None, "stack": None}
    Livestock.ToAllPlayerBurst = _recordBurst
    SetCarriedItem(playerId, {"newItemName": food, "newAuxValue": 0, "count": 16})
    compFactory.CreateRot(playerId).SetRot((pitch, 0.0))
    compFactory.CreateGame(levelId).AddTimer(EVERY, _readTamed)
    return {"case": "feed_stars_start", "ok": True, "mob": entityId, "owner_set": owner, "tame_event": event,
            "next": "等 0.5 秒以上，投递一下右键（准星在它身上），再调 mcdk_test_feed_stars_collect"}


def mcdk_test_feed_stars_collect():
    run = _run.pop("stars", None)
    Livestock.ToAllPlayerBurst = ToAllPlayerBurst
    if run is None:
        return {"case": "feed_stars", "ok": False, "error": "先调 mcdk_test_feed_stars_start"}
    effects = [(effect.get("effectName"), effect.get("duration"), effect.get("amplifier"))
               for effect in compFactory.CreateEffect(run["mob"]).GetAllEffects() or ()]
    DestroyEntity(run["mob"])
    SetCarriedItem(run["player"], run["hand"] or {"newItemName": "minecraft:air", "count": 0})
    bursts = run["bursts"]
    ok = bool(run["tamed"]) and bool(bursts) and all(particle == UseBursts.STAR and count == UseBursts.STAR_COUNT for _t, particle, count in bursts)
    return {"case": "feed_stars", "ok": ok, "tamed": run["tamed"], "stack": run["stack"], "interacts": run["interacts"], "bursts": bursts,
            "effects": effects}


# ---- 堆肥桶收东西的粒子（对照表 C-121）----
def _composterTick(level):
    run = _run.get("composter")
    if run is None:
        return
    if level > ComposterRules.READY:
        compFactory.CreateBlockInfo(levelId).SetBlockNew(run["pos"], {"name": run["original"], "aux": 0}, 0, run["dim"])
        _run.pop("composter")
        return
    states = compFactory.CreateBlockState(levelId).GetBlockStates(run["pos"], run["dim"]) or {}
    states["composter_fill_level"] = level
    compFactory.CreateBlockState(levelId).SetBlockStates(run["pos"], states, run["dim"])
    ToAllPlayerBurst(run["dim"], UseBursts.COMPOSTER, UseBursts.composterPositions(run["pos"], level, random))
    compFactory.CreateGame(levelId).AddTimer(EVERY, _composterTick, level + 1)


def mcdk_test_composter_fill_show():
    """玩家正南 3 格放一个堆肥桶，每 0.5 秒涨一层（0 到 7），每层冒一撮堆肥粒子（和 Server/Storage 收东西时同一个广播、同一个位置算法），
    放完还原那一格。看什么：10 颗绿色的小十字闪点，落在堆肥面上方到桶口之间，不到半秒就没了；层数越高越贴着桶口。"""
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "composter_fill_show", "ok": False, "error": "no player"}
    if _run.get("composter"):
        return {"case": "composter_fill_show", "ok": False, "error": "上一次还在演"}
    playerId = players[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    pos = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)) + 3)
    original = (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") or "minecraft:air"
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": "minecraft:composter", "aux": 0}, 0, dim)
    if (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") != "minecraft:composter":
        return {"case": "composter_fill_show", "ok": False, "not_placed": [pos]}
    _run["composter"] = {"pos": pos, "dim": dim, "original": original}
    compFactory.CreateRot(playerId).SetRot((30.0, 0.0))
    _composterTick(0)
    return {"case": "composter_fill_show", "ok": True, "pos": pos}
