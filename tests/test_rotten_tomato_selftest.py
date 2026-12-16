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
    world.setBlock(12, 94, 21, "minecraft:dirt", states={"dirt_type": "coarse"}, aux=1)    # 砂土：收场时按方块状态放回（SceneUndo），不按 aux
    start = T.mcdk_test_tomato_knock_start()
    assert start["ok"] is True and start["floor"] == (10, 94, 20), start
    assert world.modes["p1"] == 0 and world.blockName(12, 94, 21) == T.STONE, "切到生存、地面铺好"
    assert T.mcdk_test_tomato_knock_collect()["error"] == "too early"
    world.runTimers()                                                       # 1 秒后两发
    assert sorted((spawner, name) for spawner, name, _param in world.shots) == [("mob1", T.RottenTomato.ITEM), ("p1", T.RottenTomato.ITEM)]
    world.runTimers()                                                       # 再过 0.8 秒：记位置、还原
    assert world.modes["p1"] == 1 and world.feet["p1"] == (10.3, 64.0, 20.7), "切回原来的模式、放回原处"
    assert world.destroyed == ["mob1"] and world.blockName(12, 94, 21) == "minecraft:dirt" and world.blockName(13, 94, 20) == "minecraft:air"
    assert world.blocks[(0, 12, 94, 21)]["states"] == {"dirt_type": "coarse"}, "按方块状态放回"
    result = T.mcdk_test_tomato_knock_collect()
    assert result["ok"] is True and result["not_restored"] == [], result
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
    assert start["not_restored"] == [], start["not_restored"]


def testTheDispenserSelfTestLoadsTwoDispensersPowersThemAndPutsEverythingBack():
    _setUp()
    Registry.registerHandler("AddEntityServerEvent", priority=-100)(T._noteDispensed)
    containers = {}
    baseItem = world._Item

    def _Item(target):
        methods = dict(baseItem(target))

        def spawn(itemDict, slot, pos, dim=0):
            if itemDict:
                containers.setdefault(tuple(pos), {})[slot] = dict(itemDict)
            else:
                containers.get(tuple(pos), {}).pop(slot, None)
            return True

        methods.update(SpawnItemToContainer=spawn,
                       GetContainerItem=lambda pos, slot, dim=0, getUserData=False: containers.get(tuple(pos), {}).get(slot))
        return methods

    world._Item = _Item
    try:
        start = T.mcdk_test_tomato_dispense_start()
        assert start["ok"] is True and sorted(start["cells"]) == ["snowball", "tomato"], start
        tomato, snowball = start["cells"]["tomato"], start["cells"]["snowball"]
        assert world.blockName(*tomato) == T.DISPENSER and containers[tomato][0]["itemName"] == T.RottenTomato.ITEM
        world.runTimers()                                                   # 0.5 秒：旁边放红石块
        assert world.blockName(tomato[0], tomato[1], tomato[2] - 1) == T.REDSTONE
        # 假装引擎：雪球那台射出一个雪球，烂番茄那台吐出一个掉落物（现在的样子）
        containers[snowball][0]["count"] -= 1
        containers[tomato][0]["count"] -= 1
        Registry.dispatch("AddEntityServerEvent", {"id": "e1", "posX": snowball[0] + 0.5, "posY": snowball[1] + 1.2, "posZ": snowball[2] + 0.5,
                                                   "dimensionId": 0, "engineTypeStr": "minecraft:snowball"})
        Registry.dispatch("AddEntityServerEvent", {"id": "e2", "posX": tomato[0] + 0.5, "posY": tomato[1] + 1.2, "posZ": tomato[2] + 0.5,
                                                   "dimensionId": 0, "engineTypeStr": "minecraft:item", "itemName": T.RottenTomato.ITEM})
        world.runTimers()                                                   # 2.5 秒后：读数、还原
        result = T.mcdk_test_tomato_dispense_collect()
    finally:
        world._Item = baseItem
    assert result["ok"] is True and result["tomato_shot"] is False and result["tomato_dropped"] is True and result["not_restored"] == [], result
    assert result["left"] == {"tomato": 3, "snowball": 3} and "e2" in world.destroyed, "吐出来的掉落物删掉"
    assert world.blockName(*tomato) == "minecraft:air" and world.blockName(tomato[0], tomato[1], tomato[2] - 1) == "minecraft:air"
    assert not any(containers.get(tomato, {}).values()), "发射器清空了再拆"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
