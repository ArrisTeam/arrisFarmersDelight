# -*- coding: utf-8 -*-
"""McdkSoundTest - 声音批的游戏内自检：服务端发给客户端的放声调用是什么（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。只核"发出去的是什么"，声音本身要人听：给 Server/Helpers/Fx 的 Call 套一层记录（ToAllPlayerPlaySound /
ToPlayerPlaySound 都经它），在第一个玩家脚边 +z 9 那一行、+x 3 到 +x 23 隔一格摆一个（每格下面换成石头，番茄那格是耕地；原来的方块记着），依次触发：
    cabinet       橡木橱柜：拿木棍 PlayerUseItemToPos 点（走原版的 use 和本包的 ServerBlockUseEvent；客户端会不会弹出橱柜的界面没量过，弹了按 Esc 关掉）。
                  右键这一下本身不再响（开门 / 关门声改成客户端报开 / 关、Server/CabinetDoors 按人头放，在柜门那一面，见 McdkCabinetTest），这一格期望没有声音；
                  界面真弹出来了的话开门声落在柜门那一面，算在 elsewhere
    pie_slice     苹果派：拿铁刀点
    pie_eat       另一个苹果派：拿木棍点（创造模式或者不饱才吃得下，返回里有 hunger / creative；吃了会有速度效果，collect 去掉）
    cake_slice    蛋糕：拿铁刀点
    tomato        熟番茄（arris:budding_tomatoes_stage6，下面是耕地）：拿木棍点
    gate          关着的绳栅栏门：拿木棍点两下（开一声、关一声）
    stove_flint / stove_shovel / stove_charge / stove_bucket   四座炉灶（熄着 / 点着 / 熄着 / 点着）：直接调 Server/StoveFire.OnStoveFire（点火 / 灭火的入口），
                  手上分别是打火石、铁锹、火焰弹、水桶（不用 PlayerUseItemToPos：它走不走 ServerItemUseOnEvent 没量过）
    skillet       SetBlockNew 放一口煎锅，听 Server/Skillet.OnServerSkilletCreate（ServerPlaceBlockEntityEvent）放的那一声。玩家潜行放煎锅也是
                  SetBlockNew 放的（Server/ItemToBlock.OnPlaceItemAsBlock），这个事件 SetBlockNew 放的方块来不来没量过：这一项 sent 为空，
                  就是事件不来，游戏里放煎锅也一直没有这一声
三步，中间要等（一个函数里不能等）：
    from arrisFarmersDelightScripts.Server.Debug import McdkSoundTest as T
    return T.mcdk_test_sound_start()        # 摆场地（橱柜那一格只清成空气，0.5 秒后定时放橱柜），核对摆上了没有
    return T.mcdk_test_sound_trigger()      # 约 2 秒后：核对橱柜摆上了，套上记录，依次触发，当场读一次
    return T.mcdk_test_sound_collect()      # 再约 3 秒后：再读一次（引擎晚到的也算），撤掉记录，换回原来的方块、手上的东西，删掉这一排上新掉的东西
橱柜分两步放是官方文档要的：自定义箱子用 SetBlockNew 放要先放空气、延后再放；刚放下的箱子马上 PlayerUseItemToPos 去开，客户端还没有这个方块，
服务端和客户端不同步，之后别的容器和背包都打不开。trigger 报 missing（橱柜还没摆上）时什么都没触发，等一下再调 trigger；不想跑了直接 collect 还原。
trigger / collect 的返回：cases 里每一项 sent（发出去的：声音名、交给引擎的音量、音调、位置、发给谁）、heard（乘回定义自带的那一份：
Shared/Rules/SoundMix.BUILT_IN）、expect（JE 听到的数，音调随机的写范围）和 ok；按发出去的位置是不是那一格的中心认是哪一项的，没发出来的 sent 为空、ok 假；
elsewhere 是位置不在任何一格中心的（比如铁锹用坏的 random.break）。算过：顶上的 ok 为真（每一项都 ok）。
collect 先换回方块、再删新掉的东西：换掉煎锅那一格时它会掉一把新煎锅（Server/SkilletItem.dropStored）。collect（和 start 没摆上、
还原了的那次）的返回里 not_restored 是没放回去的格子（SceneUndo，不影响 ok）。
没触发、要人在游戏里点的：手持煎锅的嗞嗞（按住右键煎）、煎锅打人、背刺、喂狗粮 / 马饲料、锄沃土（ItemUseOnAfterServerEvent，PlayerUseItemToPos 不发它）、
厨锅的沸腾声（客户端模型动画放的，服务端什么都不发）、砧板切一件。
别和别的自检同时跑（共用 Fx.Call）；格子在 +z 9，和 McdkStoveFireTest（+z 17）、McdkColonyTest（-z 4）错开。
"""
import math
import time

from . import SceneUndo
from .. import StoveFire
from ..Helpers import Fx
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, DestroyEntity, GetBlockEntityData, GetCarriedItem, \
    GetEngineTypeStr, SetCarriedItem
from ..Helpers.Player import IsCreative, ResetPlayerUsedCD
from ..Stove import InitStoveData
from ...Shared.Rules import SoundMix

UP = 1
ROW_Z = 9
STICK, KNIFE = "minecraft:stick", "arris:iron_knife"
STOVES = ("arris:stove", "arris:stove_extinguish")
CHESTS = ("arris:oak_cabinet",)              # netease:block_chest：先放空气、延后再放（官方文档）
CHEST_AFTER = 0.5                            # start 之后几秒放橱柜
# (项, x 偏移, 摆的方块, 下面的方块, (怎么触发, 手上的东西 / 放的方块), 期望 [(声音名, 听到的音量, 听到的音调或 (最低, 最高))])
CASES = (
    ("cabinet", 3, "arris:oak_cabinet", "minecraft:stone", ("use", STICK), []),
    ("pie_slice", 5, "arris:apple_pie", "minecraft:stone", ("use", KNIFE), [("dig.cloth", 0.8, 0.8)]),
    ("pie_eat", 7, "arris:apple_pie", "minecraft:stone", ("use", STICK), [("random.eat", 0.8, 0.8)]),
    ("cake_slice", 9, "minecraft:cake", "minecraft:stone", ("use", KNIFE), [("dig.cloth", 0.8, 0.8)]),
    ("tomato", 11, "arris:budding_tomatoes_stage6", "minecraft:farmland", ("use", STICK), [("block.sweet_berry_bush.pick", 1.0, (0.8, 1.2))]),
    ("gate", 13, "arris:rope_fence_gate", "minecraft:stone", ("use2", STICK), [("leashknot.break", 1.0, (0.9, 1.0)), ("leashknot.place", 1.0, (0.9, 1.0))]),
    ("stove_flint", 15, "arris:stove_extinguish", "minecraft:stone", ("fire", "minecraft:flint_and_steel"), [("fire.ignite", 1.0, (0.8, 1.2))]),
    ("stove_shovel", 17, "arris:stove", "minecraft:stone", ("fire", "minecraft:iron_shovel"), [("random.fizz", 0.5, (1.8, 2.0))]),
    ("stove_charge", 19, "arris:stove_extinguish", "minecraft:stone", ("fire", "minecraft:fire_charge"), [("mob.ghast.fireball", 1.0, (0.8, 1.2))]),
    ("stove_bucket", 21, "arris:stove", "minecraft:stone", ("fire", "minecraft:water_bucket"), [("random.fizz", 1.0, 1.0)]),
    ("skillet", 23, None, "minecraft:stone", ("place", "arris:skillet"), [("block.lantern.place", 1.0, 0.88)]),
)
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _set(pos, name, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name}, 0, dim)


def _record(sent):
    """套在 Fx.Call 上：OnPlaySound 记下来（发给谁、载荷），照样发出去。返回原来的 Call。"""
    original = Fx.Call

    def call(target, endpoint, data=None, original=original):
        if endpoint == "OnPlaySound":
            sent.append((target, dict(data)))
        return original(target, endpoint, data)

    Fx.Call = call
    return original


def _items(row, dim):
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, row[0], row[1], dim) or []
    return set(entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item")


def _trigger(playerId, case, pos, dim):
    how, item = case[4]
    if how == "place":
        return _set(pos, item, dim)
    SetCarriedItem(playerId, {"newItemName": item, "newAuxValue": 0, "count": 1})
    ResetPlayerUsedCD(playerId)
    if how == "fire":
        args = {"itemDict": GetCarriedItem(playerId, True), "blockName": _block(pos, dim)["name"], "x": pos[0], "y": pos[1], "z": pos[2],
                "dimensionId": dim, "entityId": playerId, "face": UP, "ret": False}
        return StoveFire.OnStoveFire(args)
    use = compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos
    used = use(pos, ItemPosType.CARRIED, 0, UP)
    if how == "use2":
        ResetPlayerUsedCD(playerId)
        used = (used, use(pos, ItemPosType.CARRIED, 0, UP))
    return used


def _heard(payload):
    builtVolume, builtPitch = SoundMix.BUILT_IN.get(payload["soundName"], (1.0, 1.0))
    return (payload["soundName"], round(payload.get("volume", 1.0) * builtVolume, 6), round(payload.get("pitch", 1.0) * builtPitch, 6))


def _fits(heard, expect):
    name, volume, pitch = expect
    low, high = pitch if isinstance(pitch, tuple) else (pitch, pitch)
    return heard[0] == name and abs(heard[1] - volume) < 1e-6 and low - 1e-6 <= heard[2] <= high + 1e-6


def _center(pos):
    return (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)


def _verdict(run):
    results, centers = {}, set(_center(pos) for pos in run["cells"].values())
    for case in CASES:
        mine = [(target, payload) for target, payload in run["sent"] if tuple(payload.get("pos") or ()) == _center(run["cells"][case[0]])]
        heard = [_heard(payload) for _target, payload in mine]
        results[case[0]] = {"sent": [(payload["soundName"], payload.get("volume"), payload.get("pitch"), payload.get("pos"), target)
                                     for target, payload in mine],
                            "heard": heard, "expect": case[5],
                            "ok": len(heard) == len(case[5]) and all(_fits(got, want) for got, want in zip(heard, case[5]))}
    elsewhere = [(target, payload) for target, payload in run["sent"] if tuple(payload.get("pos") or ()) not in centers]
    return {"ok": all(result["ok"] for result in results.values()), "cases": results, "elsewhere": elsewhere}


def _build(cells, dim):
    """摆场地：先清上面那格、再换下面、再摆方块（炉灶补上方块实体的键；橱柜只清成空气，_placeChests 延后放）；返回 (原来的方块, 没摆上的)。"""
    saved, missing = [], []
    for case in CASES:
        pos = cells[case[0]]
        below = (pos[0], pos[1] - 1, pos[2])
        saved += [(below, SceneUndo.snapshot(below, dim)), (pos, SceneUndo.snapshot(pos, dim))]
        _set(pos, "minecraft:air", dim)
        _set(below, case[3], dim)
        want = "minecraft:air" if case[2] in CHESTS else case[2]
        if want and want != "minecraft:air":
            _set(pos, want, dim)
            if want in STOVES and GetBlockEntityData(dim, pos):
                InitStoveData(GetBlockEntityData(dim, pos))
        if want and _block(pos, dim)["name"] != want:
            missing.append((case[0], want, _block(pos, dim)["name"]))
    return saved, missing


def _placeChests(run):
    """定时器：start 之后 CHEST_AFTER 秒放橱柜（collect 已经还原过的不放）。"""
    if run.get("done"):
        return
    for case in CASES:
        if case[2] in CHESTS:
            _set(run["cells"][case[0]], case[2], run["dim"])


def _chestsMissing(run):
    return [(case[0], case[2], _block(run["cells"][case[0]], run["dim"])["name"]) for case in CASES
            if case[2] in CHESTS and _block(run["cells"][case[0]], run["dim"])["name"] != case[2]]


def mcdk_test_sound_start():
    """测试函数：摆一排格子（橱柜 0.5 秒后定时放），核对摆上了没有；约 2 秒后调 trigger。"""
    players = serverApi.GetPlayerList()
    if not players or "sound" in _run:
        return {"case": "sound_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)))
    cells = dict((case[0], (base[0] + case[1], base[1], base[2] + ROW_Z)) for case in CASES)
    row = ((base[0] + 2, base[1] - 1, base[2] + ROW_Z - 1), (base[0] + 25, base[1] + 3, base[2] + ROW_Z + 2))
    run = {"cells": cells, "dim": dim, "sent": [], "row": row, "items": _items(row, dim), "player": playerId,
           "hand": GetCarriedItem(playerId, True), "started": time.time()}
    run["saved"], missing = _build(cells, dim)
    if missing:
        return {"case": "sound_start", "ok": False, "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）", "missing": missing,
                "not_restored": _restore(run)}
    _run["sound"] = run
    compFactory.CreateGame(levelId).AddTimer(CHEST_AFTER, _placeChests, run)
    return {"case": "sound_start", "ok": True, "cells": cells, "trigger_after_seconds": 2}


def mcdk_test_sound_trigger():
    """测试函数：橱柜摆上了才套上记录、依次触发、当场读一次；约 3 秒后调 collect。"""
    run = _run.get("sound")
    if not run or run.get("original"):
        return {"case": "sound_trigger", "ok": False, "error": "not started" if not run else "already triggered"}
    missing = _chestsMissing(run)
    if missing:
        return {"case": "sound_trigger", "ok": False, "error": "橱柜还没摆上：等一下再调 trigger，或者 collect 还原", "missing": missing}
    playerId, dim = run["player"], run["dim"]
    run["original"] = _record(run["sent"])
    hunger = compFactory.CreatePlayer(playerId).GetPlayerHunger()
    triggered = dict((case[0], _trigger(playerId, case, run["cells"][case[0]], dim)) for case in CASES)
    result = {"case": "sound_trigger", "triggered": triggered, "hunger": hunger, "creative": IsCreative(playerId), "collect_after_seconds": 3}
    result.update(_verdict(run))
    return result


def _restore(run):
    """先换回原来的方块、手上的东西，再删这一排上新掉的东西（换掉煎锅那一格会掉一把新煎锅）；返回没放回去的格子。"""
    playerId, dim = run["player"], run["dim"]
    run["done"] = True
    failed = SceneUndo.restore(run["saved"], dim)
    SetCarriedItem(playerId, run["hand"])
    compFactory.CreateEffect(playerId).RemoveEffectFromEntity("speed")
    for entityId in _items(run["row"], dim) - run["items"]:
        DestroyEntity(entityId)
    return failed


def mcdk_test_sound_collect():
    """测试函数：再读一遍发出去的放声调用（晚到的也算），撤掉记录，还原场地、手上的东西。"""
    run = _run.pop("sound", None)
    if not run:
        return {"case": "sound_collect", "ok": False, "error": "not started"}
    if run.get("original"):
        Fx.Call = run["original"]
    result = {"case": "sound_collect", "seconds": round(time.time() - run["started"], 1), "triggered": bool(run.get("original"))}
    result.update(_verdict(run))
    result["not_restored"] = _restore(run)
    return result
