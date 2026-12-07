# -*- coding: utf-8 -*-
# runner: both
"""干耕地自检（Server/Debug/McdkFarmlandTest，场景工具 Server/Debug/GrowthScene）离线跑一遍：不是测规则本身（那在 test_farmland_keep.py），
是保证自检代码没有拼写错误、返回里的字段名和判定对得上文件头写的。

假引擎是 tests/farmengine.py，再补上自检多用的几个接口；引擎自己做的事这里手动模拟：耕地干透 / 被踩时先换成泥土、给上面的作物发邻居事件、
再发 FarmBlockToDirtBlockServerEvent（2026-12-07 实机的先后），作物被打掉时掉一个卷心菜种子（战利品表）。
"""
from __future__ import print_function

import fdtest
import farmengine

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, _PLAYER = farmengine.install(LEVEL)
FOOT = (10.5, 64.0, 20.5)
ENTITIES = {}                                      # 实体 id → {"identifier", "dimensionId", "pos", "item"}
COMMANDS = []


class _ServerApi(object):
    @staticmethod
    def GetPlayerList():
        return ["p1"]

    @staticmethod
    def GetEngineActor():
        return dict((entityId, {"identifier": info["identifier"], "dimensionId": info["dimensionId"]}) for entityId, info in ENTITIES.items())


def _spawn(identifier, pos, dim, item=None):
    entityId = "e%d" % (len(ENTITIES) + 1)
    ENTITIES[entityId] = {"identifier": identifier, "dimensionId": dim, "pos": tuple(pos), "item": item}
    return entityId


def _footOf(target):
    return FOOT if target == "p1" else (ENTITIES[target]["pos"] if target in ENTITIES else None)


ENGINE.serverApi = _ServerApi()
ENGINE.DestroyEntity = lambda entityId: ENTITIES.pop(entityId, None) is not None
ENGINE.System.CreateEngineEntityByTypeStr = staticmethod(lambda name, pos, rot, dim: _spawn(name, pos, dim))
ENGINE.compFactory.CreatePos = lambda target: type("Pos", (object,), {"GetFootPos": staticmethod(lambda: _footOf(target))})()
ENGINE.compFactory.CreateDimension = lambda target: type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: 0)})()
ENGINE.compFactory.CreateCommand = lambda levelId: type("Cmd", (object,), {
    "SetCommand": staticmethod(lambda command, *rest: COMMANDS.append(command) or True)})()
ENGINE.compFactory.CreateItem = lambda target: type("Item", (object,), {
    "GetDroppedItem": staticmethod(lambda entityId, userData=False: dict(ENTITIES[entityId]["item"] or {}))})()

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")
SelfTest = fdtest.load("Server.Debug.McdkFarmlandTest")
CABBAGE = "arris:cabbages_stage0"


def _fresh():
    LEVEL.__init__()
    ENTITIES.clear()
    del COMMANDS[:]
    return LEVEL


def _engineTurnsToDirt(level, ground, reason):
    """引擎把 ground 那一格耕地换成泥土：上面的作物先收到邻居事件，再来 FarmBlockToDirtBlockServerEvent；作物被打掉就掉一个种子。"""
    crop = (ground[0], ground[1] + 1, ground[2])
    name = level.nameAt(crop)
    level.put(ground, "minecraft:dirt")
    Registry.dispatch("BlockNeighborChangedServerEvent", {
        "blockName": name, "auxValue": 0, "posX": crop[0], "posY": crop[1], "posZ": crop[2], "dimensionId": 0,
        "neighborPosX": ground[0], "neighborPosY": ground[1], "neighborPosZ": ground[2],
        "fromBlockName": "minecraft:farmland", "fromBlockAuxValue": 0, "toBlockName": "minecraft:dirt", "toAuxValue": 0}, name)
    Registry.dispatch("FarmBlockToDirtBlockServerEvent", {"dimension": 0, "x": ground[0], "y": ground[1], "z": ground[2], "setBlockType": reason})
    level.runTimers()
    if level.nameAt(crop) == farmengine.AIR:
        _spawn("minecraft:item", (crop[0] + 0.5, crop[1], crop[2] + 0.5), 0, {"newItemName": "arris:cabbage_seeds", "count": 1})


def testTheDryFieldKeepsItsCropsAndFarmland():
    level = _fresh()
    start = SelfTest.mcdk_test_farmland_dry_start()
    assert start["ok"] is True and COMMANDS == ["/gamerule randomtickspeed 40"], start
    x, y, z = start["cabbage_at"]
    assert level.nameAt((x, y, z)) == "minecraft:farmland" and level.nameAt((x, y + 1, z)) == CABBAGE
    wx, wy, wz = start["wheat_at"]
    assert level.nameAt((wx + 7, wy + 1, wz + 7)) == "minecraft:wheat"
    assert SelfTest.mcdk_test_farmland_dry_start()["error"].startswith("already running")
    for dx in range(3):                                            # 三格干透：放回耕地，作物留着
        _engineTurnsToDirt(level, (x + dx, y, z), 1)
    result = SelfTest.mcdk_test_farmland_dry_collect()
    assert result["ok"] is True and result["exercised"] is True and result["events"] == {"1": 3}, result
    assert result["cabbage"]["ground"] == {"minecraft:farmland": 64} and result["waiting"] == 0, result
    assert COMMANDS[-1] == "/gamerule randomtickspeed 1"
    assert level.nameAt((x, y, z)) == farmengine.AIR and level.nameAt((x, y + 1, z)) == farmengine.AIR, "场景换回原来的（空气）"
    assert SelfTest.mcdk_test_farmland_dry_collect()["error"] == "not started"


def testTheDryFieldFailsWhenACropIsLost():
    level = _fresh()
    start = SelfTest.mcdk_test_farmland_dry_start()
    x, y, z = start["cabbage_at"]
    level.put((x, y + 1, z), farmengine.AIR)
    result = SelfTest.mcdk_test_farmland_dry_collect()
    assert result["ok"] is False and result["exercised"] is False, result


def testTramplingDropsTheCropsOnTheTrampledCells():
    level = _fresh()
    start = SelfTest.mcdk_test_farmland_trample_start()
    assert start["ok"] is True and start["pigs"] == 36, start
    x, y, z = start["patch_at"]
    assert sum(1 for info in ENTITIES.values() if info["identifier"] == "minecraft:pig") == 36
    for dz in range(4):
        _engineTurnsToDirt(level, (x + 1, y, z + dz), 0)
    result = SelfTest.mcdk_test_farmland_trample_collect()
    assert result["ok"] is True and result["exercised"] is True, result
    assert (result["trampled"], result["crops_on_dirt"], result["crops_on_farmland"], result["seeds"]) == (4, 0, 32, 4), result
    assert result["events"] == {"0": 4} and result["items_removed"] == 4
    assert not ENTITIES, "猪和掉落物都删了"
    assert level.nameAt((x, y, z)) == farmengine.AIR


def testAFailedPlacementIsReportedAndUndone():
    level = _fresh()
    real = ENGINE.compFactory.CreateBlockInfo
    original = real("level").SetBlockNew

    class _Lossy(object):
        def __init__(self, base):
            self.base = base

        def __getattr__(self, name):
            return getattr(self.base, name)

        def SetBlockNew(self, pos, blockDict, *rest):
            if blockDict["name"] == CABBAGE:
                return False                                       # 进世界头几秒：写方块悄悄失败
            return original(pos, blockDict, *rest)
    ENGINE.compFactory.CreateBlockInfo = lambda target: _Lossy(real(target))
    try:
        result = SelfTest.mcdk_test_farmland_dry_start()
    finally:
        ENGINE.compFactory.CreateBlockInfo = real
    assert result["ok"] is False and result["error"] == "not_placed" and result["wrong"], result
    assert all(name == farmengine.AIR for name in level.blocks.values()), "摆了一半的收回去"
    assert SelfTest.mcdk_test_farmland_dry_collect()["error"] == "not started"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
