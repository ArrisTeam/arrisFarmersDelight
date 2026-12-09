# -*- coding: utf-8 -*-
# runner: both
"""烂番茄击退的游戏内自检（Server/Debug/McdkRottenTomatoTest）离线整条跑一遍：不是测击退本身（那在 test_rotten_tomato.py），
是保证自检代码没有拼写错误、两发打的是对的目标、切回原来的模式和还原场地都在定时器那一步里做了、探针排在真正的处理函数后面。
假引擎：射出去的烂番茄当场打中目标（照引擎的顺序走一遍 DamageEvent：先 Tools.OnRottenTomatoKnock，再探针），knock 还开着的目标往东挪 0.6 格。
"""
from __future__ import print_function

import sys

import fakeengine
import fdtest

world = fakeengine.install()
engine = sys.modules[fakeengine.ENGINE_MODULE]
world.modes = {}
world.feet = {}
world.shots = []
_spawned = []


def _install():
    basePlayer, basePos, baseGame = world._Player, world._Pos, world._Game

    def _Player(target):
        methods = dict(basePlayer(target))
        methods["SetPlayerGameType"] = lambda mode: world.modes.__setitem__(target, mode) or True
        return methods

    def _Pos(target):
        methods = dict(basePos(target))
        methods["GetFootPos"] = lambda: world.feet.get(target, (10.3, 64.0, 20.7))
        methods["SetFootPos"] = lambda pos: world.feet.__setitem__(target, tuple(pos)) or True
        return methods

    def _Game(target):
        methods = dict(baseGame(target))
        methods["GetPlayerGameType"] = lambda playerId: world.modes.get(playerId, 1)
        return methods

    def _Projectile(target):
        def create(spawnerId, name, param=None):
            world.shots.append((spawnerId, name, param))
            hit = [entityId for entityId, foot in world.feet.items()
                   if abs(foot[0] - (param["position"][0] + 2.0)) < 1e-6 and abs(foot[2] - param["position"][2]) < 1e-6 and entityId != spawnerId]
            projectileId = "proj%d" % len(world.shots)
            world.addEntity(projectileId, name)
            for targetId in hit:
                args = {"srcId": spawnerId, "projectileId": projectileId, "entityId": targetId, "damage": 0, "cause": "projectile",
                        "knock": True, "ignite": False}
                Registry.dispatch("DamageEvent", args)
                if args["knock"]:
                    x, y, z = world.feet[targetId]
                    world.feet[targetId] = (x + 0.6, y, z)
            return projectileId
        return {"CreateProjectileEntity": create}

    def spawnEntity(typeStr, pos, rot, dim=0, isNpc=False):
        entityId = "mob%d" % (len(_spawned) + 1)
        _spawned.append(entityId)
        world.addEntity(entityId, typeStr)
        world.feet[entityId] = tuple(pos)
        return entityId

    world._Player, world._Pos, world._Game, world._Projectile = _Player, _Pos, _Game, _Projectile
    engine.System.CreateEngineEntityByTypeStr = spawnEntity


_install()
Registry = fdtest.load("Server.EventRegistry")
Tools = fdtest.load("Server.Tools")
T = fdtest.load("Server.Debug.McdkRottenTomatoTest")


def _setUp():
    Registry.clearAll()
    Registry.registerHandler("DamageEvent")(Tools.OnRottenTomatoKnock)
    Registry.registerHandler("DamageEvent", priority=-100)(T._noteTomatoHits)
    for table in (world.players, world.entities, world.blocks, world.modes, world.feet):
        table.clear()
    world.timers = []
    world.destroyed[:] = []
    world.shots[:] = []
    T._run.clear()
    world.addPlayer("p1")
    world.feet["p1"] = (10.3, 64.0, 20.7)


def testTheSelfTestRunsEndToEndAndRestoresEverything():
    _setUp()
    world.setBlock(12, 94, 21, "minecraft:dirt")
    start = T.mcdk_test_tomato_knock_start()
    assert start["ok"] is True and start["floor"] == (10, 94, 20), start
    assert world.modes["p1"] == 0 and world.blockName(12, 94, 21) == T.STONE, "切到生存、地面铺好"
    assert T.mcdk_test_tomato_knock_collect()["error"] == "too early"
    world.runTimers()                                                       # 1 秒后两发
    assert sorted((spawner, name) for spawner, name, _param in world.shots) == [("mob1", T.RottenTomato.ITEM), ("p1", T.RottenTomato.ITEM)]
    world.runTimers()                                                       # 再过 0.8 秒：记位置、还原
    assert world.modes["p1"] == 1 and world.feet["p1"] == (10.3, 64.0, 20.7), "切回原来的模式、放回原处"
    assert world.destroyed == ["mob1"] and world.blockName(12, 94, 21) == "minecraft:dirt" and world.blockName(13, 94, 20) == "minecraft:air"
    result = T.mcdk_test_tomato_knock_collect()
    assert result["ok"] is True, result
    assert sorted(result["damage_events"]) == [("minecraft:pig", T.RottenTomato.ITEM, True), ("minecraft:player", T.RottenTomato.ITEM, False)]
    assert result["moved"] == {"player": 0.0, "pig": 0.6}


def testAMissingFloorIsReportedAndPutBack():
    _setUp()
    baseBlockInfo = world._BlockInfo

    def _BlockInfo(target):
        methods = dict(baseBlockInfo(target))
        methods["SetBlockNew"] = lambda pos, blockDict, handling=0, dim=0, *rest: True     # 区块没好：写方块悄悄失败
        return methods

    world._BlockInfo = _BlockInfo
    try:
        start = T.mcdk_test_tomato_knock_start()
    finally:
        world._BlockInfo = baseBlockInfo
    assert start["ok"] is False and start["not_placed"] and world.timers == [] and world.modes.get("p1", 1) == 1


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
