# -*- coding: utf-8 -*-
"""McdkUseBurstsTest - 喂狗粮 / 马饲料的星星（对照表 C-039 / C-257）给人看的游戏内演示（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。粒子只能看，这里只把场面摆出来、反复喂，方便截图：
    from arrisFarmersDelightScripts.Server.Debug import McdkUseBurstsTest as T
    return T.mcdk_test_feed_stars_show()        # 当场返回；之后 6 秒里每 0.5 秒喂一次，6 秒后删掉两只、手里换回原来的东西
在第一个玩家正南 3 格生成一只狼、东南 3 格一匹马（都关了 AI，不走开），脚本驯服（SetEntityTamed），手里换成狗粮 / 马饲料，
PlayerUseItemToEntity 喂（走 PlayerInteractServerEvent → Server/Livestock.OnFeedTamedAnimal，和真右键同一条路）。玩家面朝南（yaw 0）就看得见。
返回 wolf / horse（实体 id）、tamed（SetEntityTamed 的返回）、fed（第一次 PlayerUseItemToEntity 的返回）。
看什么：每喂一次，狼 / 马身上冒 5 颗白色的四角星（FD 的 star.png），一闪往上飘约 0.6 格、不到 1 秒没了，暗处跟着暗；JE 是同样 5 颗、在生物的
碰撞箱范围里（横向到整个宽、竖直从脚下往上 0.8 到头顶往上 0.8）。创造模式不扣物品。
"""
import math

from ..Helpers.Engine import compFactory, levelId, serverApi, System, DestroyEntity, GetCarriedItem, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD

SHOW_SECONDS, EVERY = 6.0, 0.5
CASES = (("wolf", "minecraft:wolf", "arris:dog_food", (0.0, 3.0)), ("horse", "minecraft:horse", "arris:horse_feed", (3.0, 3.0)))
_run = {}


def _feed(name):
    run = _run.get("stars")
    playerId = run["player"]
    entityId = run["mobs"][name]
    SetCarriedItem(playerId, {"newItemName": dict((case[0], case[2]) for case in CASES)[name], "newAuxValue": 0, "count": 16})
    ResetPlayerUsedCD(playerId)
    return compFactory.CreateBlockInfo(playerId).PlayerUseItemToEntity(entityId)


def _tick(left):
    run = _run.get("stars")
    if run is None:
        return
    if left <= 0:
        for entityId in run["mobs"].values():
            DestroyEntity(entityId)
        SetCarriedItem(run["player"], run["hand"] or {"newItemName": "minecraft:air", "count": 0})
        _run.pop("stars")
        return
    for name in run["mobs"]:
        _feed(name)
    compFactory.CreateGame(levelId).AddTimer(EVERY, _tick, left - EVERY)


def mcdk_test_feed_stars_show():
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "feed_stars_show", "ok": False, "error": "no player"}
    if _run.get("stars"):
        return {"case": "feed_stars_show", "ok": False, "error": "上一次还在演"}
    playerId = players[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    run = {"player": playerId, "hand": GetCarriedItem(playerId, True), "mobs": {}}
    tamed = {}
    for name, kind, _food, (dx, dz) in CASES:
        entityId = System.CreateEngineEntityByTypeStr(kind, (math.floor(x) + dx + 0.5, y, math.floor(z) + dz + 0.5), (0.0, 180.0), dim)
        if entityId:
            compFactory.CreateControlAi(entityId).SetBlockControlAi(False, False)
            tamed[name] = compFactory.CreateTame(entityId).SetEntityTamed(playerId, entityId)
            run["mobs"][name] = entityId
    if len(run["mobs"]) != len(CASES):
        for entityId in run["mobs"].values():
            DestroyEntity(entityId)
        return {"case": "feed_stars_show", "ok": False, "not_placed": [case[0] for case in CASES if case[0] not in run["mobs"]]}
    _run["stars"] = run
    compFactory.CreateRot(playerId).SetRot((10.0, 0.0))
    fed = dict((name, _feed(name)) for name in run["mobs"])
    compFactory.CreateGame(levelId).AddTimer(EVERY, _tick, SHOW_SECONDS - EVERY)
    return {"case": "feed_stars_show", "ok": all(fed.values()), "wolf": run["mobs"]["wolf"], "horse": run["mobs"]["horse"], "tamed": tamed, "fed": fed}
