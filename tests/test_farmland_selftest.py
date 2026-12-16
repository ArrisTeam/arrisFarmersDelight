# -*- coding: utf-8 -*-
# runner: both
"""干耕地自检（Server/Debug/McdkFarmlandTest，场景工具 Server/Debug/GrowthScene）离线跑一遍：不是测规则本身（那在 test_farmland_keep.py、
test_farmland_trample.py），是保证自检代码没有拼写错误、返回里的字段名和判定对得上文件头写的。

假引擎是 tests/farmengine.py（实体放在 LEVEL.actors），再补上自检多用的几个接口；引擎自己做的事这里手动模拟：耕地干透 / 被踩时先换成泥土、
给上面的作物发邻居事件（fromBlockAuxValue 是耕地原来的湿度）、再发 FarmBlockToDirtBlockServerEvent（2026-12-07 实机的先后），
作物被打掉时掉一个卷心菜种子（战利品表）；猪落地那一刻脚在耕地顶面、竖直速度 0.0，站着的 -0.078（2026-12-09 实机）。
"""
from __future__ import print_function

import fdtest
import farmengine

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, _PLAYER = farmengine.install(LEVEL)
FOOT = (10.5, 64.0, 20.5)
COMMANDS = []
STANDING, LANDED = (0.0, -0.078, 0.0), (0.0, 0.0, 0.0)


class _ServerApi(object):
    @staticmethod
    def GetPlayerList():
        return ["p1"]

    @staticmethod
    def GetEngineActor():
        return dict((entityId, {"identifier": info["identifier"], "dimensionId": info["dimensionId"]}) for entityId, info in LEVEL.actors.items())


def _footOf(target):
    return FOOT if target == "p1" else (LEVEL.actors[target]["pos"] if target in LEVEL.actors else None)


ENGINE.serverApi = _ServerApi()
ENGINE.DestroyEntity = lambda entityId: LEVEL.actors.pop(entityId, None) is not None
ENGINE.System.CreateEngineEntityByTypeStr = staticmethod(lambda name, pos, rot, dim: LEVEL.addActor(name, pos, dim, motion=STANDING))
ENGINE.compFactory.CreatePos = lambda target: type("Pos", (object,), {"GetFootPos": staticmethod(lambda: _footOf(target))})()
ENGINE.compFactory.CreateDimension = lambda target: type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: 0)})()
ENGINE.compFactory.CreateCommand = lambda levelId: type("Cmd", (object,), {
    "SetCommand": staticmethod(lambda command, *rest: COMMANDS.append(command) or True)})()
ENGINE.compFactory.CreateItem = lambda target: type("Item", (object,), {
    "GetDroppedItem": staticmethod(lambda entityId, userData=False: dict(LEVEL.actors[entityId]["item"] or {}))})()

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")
SelfTest = fdtest.load("Server.Debug.McdkFarmlandTest")
CABBAGE = "arris:cabbages_stage0"


def _fresh():
    LEVEL.__init__()
    del COMMANDS[:]
    return LEVEL


def _pigs():
    return [entityId for entityId, info in LEVEL.actors.items() if info["identifier"] == "minecraft:pig"]


def _engineTurnsToDirt(level, ground, reason, moisture=0):
    """引擎把 ground 那一格耕地（原来的湿度 moisture）换成泥土：上面的作物先收到邻居事件，再来 FarmBlockToDirtBlockServerEvent；
    作物被打掉就掉一个种子。"""
    crop = (ground[0], ground[1] + 1, ground[2])
    name = level.nameAt(crop)
    level.put(ground, "minecraft:dirt")
    Registry.dispatch("BlockNeighborChangedServerEvent", {
        "blockName": name, "auxValue": 0, "posX": crop[0], "posY": crop[1], "posZ": crop[2], "dimensionId": 0,
        "neighborPosX": ground[0], "neighborPosY": ground[1], "neighborPosZ": ground[2],
        "fromBlockName": "minecraft:farmland", "fromBlockAuxValue": moisture, "toBlockName": "minecraft:dirt", "toAuxValue": 0}, name)
    Registry.dispatch("FarmBlockToDirtBlockServerEvent", {"dimension": 0, "x": ground[0], "y": ground[1], "z": ground[2], "setBlockType": reason})
    level.runTimers()
    if level.nameAt(crop) == farmengine.AIR:
        level.addActor("minecraft:item", (crop[0] + 0.5, crop[1], crop[2] + 0.5), living=False,
                       item={"newItemName": "arris:cabbage_seeds", "count": 1})


def _landOn(ground):
    """一只猪落到 ground 那一格耕地上：脚在顶面、竖直速度 0。"""
    pig = [entityId for entityId in _pigs() if LEVEL.actors[entityId]["pos"][0] == ground[0] + 0.5
           and LEVEL.actors[entityId]["pos"][2] == ground[2] + 0.5][0]
    LEVEL.actors[pig].update(pos=(ground[0] + 0.5, ground[1] + 0.9375, ground[2] + 0.5), motion=LANDED)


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
    assert result["ok"] is True and result["exercised"] is True and result["events"] == {"1": 3} and result["not_restored"] == [], result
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


def testTramplingDropsTheCropsOnTheTrampledCellsOfBothPatches():
    level = _fresh()
    start = SelfTest.mcdk_test_farmland_trample_start()
    assert start["ok"] is True and start["pigs"] == 72 and len(_pigs()) == 72, start
    wx, y, wz = start["patches_at"]["wet"]
    dx0, _y, dz0 = start["patches_at"]["dry"]
    assert level.nameAt((wx, y, wz)) == "minecraft:farmland" and level.nameAt((wx - 1, y + 8, wz)) == "minecraft:glass", "外圈玻璃墙 8 格高"
    for dz in range(3):                                            # 湿的：猪落下来踩坏（事件是 1），邻居事件里湿度 7 → 当场拆
        _landOn((wx + 1, y, wz + dz))
        _engineTurnsToDirt(level, (wx + 1, y, wz + dz), 1, moisture=7)
    for dz in range(2):                                            # 干的：事件是 1，上面那只猪刚落地 → 拆
        _landOn((dx0 + 2, y, dz0 + dz))
        _engineTurnsToDirt(level, (dx0 + 2, y, dz0 + dz), 1)
    result = SelfTest.mcdk_test_farmland_trample_collect()
    assert result["ok"] is True and result["exercised"] is True and result["not_restored"] == [], result
    wet, dry = result["patches"]["wet"], result["patches"]["dry"]
    assert (wet["trampled"], wet["crops_on_dirt"], wet["crops_on_farmland"], wet["lost"], wet["seeds"]) == (3, 0, 33, 0, 3), wet
    assert (dry["trampled"], dry["crops_on_dirt"], dry["crops_on_farmland"], dry["lost"], dry["seeds"]) == (2, 0, 34, 0, 2), dry
    assert wet["events"] == {"1": 3} and dry["events"] == {"1": 2}, result
    assert dry["above"]["with_creatures"] == 2 and dry["above"]["landed"] == 2 and dry["above"]["speeds"] == {"0.0": 2}, dry
    assert result["items_removed"] == 5 and not LEVEL.actors, "猪和掉落物都删了"
    assert level.nameAt((wx, y, wz)) == farmengine.AIR and level.nameAt((wx - 1, y + 8, wz)) == farmengine.AIR


def testTramplingFailsWhenNothingWasTrampledOrACropOnFarmlandIsLost():
    # 2026-12-07 那一轮的做法（1 一律当自然干掉、放回耕地）在游戏里就是"一格都没踩坏"：exercised 是 False
    level = _fresh()
    start = SelfTest.mcdk_test_farmland_trample_start()
    wx, y, wz = start["patches_at"]["wet"]
    level.put((wx, y + 1, wz), farmengine.AIR)                     # 耕地还在、作物没了
    result = SelfTest.mcdk_test_farmland_trample_collect()
    assert result["ok"] is False and result["exercised"] is False and result["patches"]["wet"]["lost"] == 1, result


def testStandingPigsDoNotTrampleTheDryField():
    level = _fresh()
    start = SelfTest.mcdk_test_farmland_standing_start()
    assert start["ok"] is True and start["pigs"] == 36 and COMMANDS == ["/gamerule randomtickspeed 40"], start
    x, y, z = start["patch_at"]
    assert all(abs(LEVEL.actors[pig]["pos"][1] - (y + 0.94)) < 1e-9 for pig in _pigs()), "贴着耕地放（不摔）"
    for dx in range(4):                                            # 四格自己干掉：上面站着猪（-0.078），放回耕地
        _engineTurnsToDirt(level, (x + dx, y, z), 1)
    result = SelfTest.mcdk_test_farmland_standing_collect()
    assert result["ok"] is True and result["exercised"] is True and result["not_restored"] == [], result
    assert result["crop"] == {CABBAGE: 36} and result["ground"] == {"minecraft:farmland": 36} and result["events"] == {"1": 4}, result
    assert result["above"] == {"with_creatures": 4, "speeds": {"-0.078": 4}, "feet": {"0.94": 4}, "landed": 0}, result
    assert COMMANDS[-1] == "/gamerule randomtickspeed 1" and not LEVEL.actors and result["waiting"] == 0
    assert level.nameAt((x, y, z)) == farmengine.AIR


def testAStandingPigTakenForALandingIsReported():
    # 站着的猪某一刻竖直速度正好 0：那一格的作物被当成踩坏打掉——ok 是 False，above.landed 数得出来
    level = _fresh()
    start = SelfTest.mcdk_test_farmland_standing_start()
    x, y, z = start["patch_at"]
    _landOn((x, y, z))
    _engineTurnsToDirt(level, (x, y, z), 1)
    result = SelfTest.mcdk_test_farmland_standing_collect()
    assert result["ok"] is False and result["above"]["landed"] == 1, result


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
        standing = SelfTest.mcdk_test_farmland_standing_start()
    finally:
        ENGINE.compFactory.CreateBlockInfo = real
    assert result["ok"] is False and result["error"] == "not_placed" and result["wrong"] and result["not_restored"] == [], result
    assert standing["error"] == "not_placed" and not LEVEL.actors, "摆不上就不放猪"
    assert all(name == farmengine.AIR for name in level.blocks.values()), "摆了一半的收回去"
    assert SelfTest.mcdk_test_farmland_dry_collect()["error"] == "not started"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
