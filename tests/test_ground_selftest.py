# -*- coding: utf-8 -*-
# runner: both
"""野生作物、野生稻、蘑菇菌落放得下放不下的游戏内自检（Server/Debug/McdkGroundTest）离线跑一遍：不是测规则本身（那在
test_wild_crops_server.py、test_colony_ground.py），是保证自检的场景核对、返回里的字段名和判定对得上文件头写的。

假引擎照 3.10 实机的读数（2026-12-10 实机量的）：写 minecraft:flowing_water、aux 3 读回来是 minecraft:water、aux 3、liquid_depth 3，
水源 minecraft:water aux 0 读回来 liquid_depth 0；石头 solid、挡光 15，玻璃都不是。_failing 里的格子写不上（SetBlockNew 返回 False、
什么都没变：进世界头几秒、离玩家 5 个区块以外就是这样），放 ALL 是哪一格都写不上。
PlayerUseItemToPos：先发 ServerItemUseOnEvent（处理函数置 ret 就不放、返回 False），上面那一格是空气或水时发
ServerEntityTryPlaceBlockEvent（置 cancel 就不放、返回 False），放下手里的方块，再发 EntityPlaceBlockAfterServerEvent。
"""
from __future__ import print_function

import fdtest
import undokit
import farmengine

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, PLAYER = farmengine.install(LEVEL)
WATER, FLOWING = "minecraft:water", "minecraft:flowing_water"
STICK = {"newItemName": "minecraft:stick", "newAuxValue": 0, "count": 5}
FOOT = (40.5, 70.0, -12.5)
ALL = "all"
_aux = {}            # (维度, x, y, z) → 写下去的 aux
_failing = []        # 写不上的格子
_uses = []           # PlayerUseItemToPos 收到的 (地面坐标, 手里的物品名)


class _Enum(object):
    class ItemPosType(object):
        CARRIED = 2


class _ServerApi(object):
    @staticmethod
    def GetPlayerList():
        return ["p1"]


class _Blocks(object):
    """CreateBlockInfo(…)：farmengine 的加上 aux、水的读数、写不上的格子；玩家的多一个 PlayerUseItemToPos。"""

    def __init__(self, base, target):
        self.base, self.target = base, target

    def __getattr__(self, name):
        return getattr(self.base, name)

    def GetBlockNew(self, pos, dim):
        return {"name": LEVEL.nameAt(pos, dim), "aux": _aux.get((dim,) + tuple(pos), 0)}

    def SetBlockNew(self, pos, blockDict, handling=0, dimensionId=0, isLegacy=False, updateNeighbors=True):
        if ALL in _failing or tuple(pos) in _failing:
            return False
        name, aux = blockDict["name"], blockDict.get("aux", 0)
        if name in (WATER, FLOWING):
            LEVEL.put(pos, WATER, dimensionId, liquid_depth=aux)
        else:
            LEVEL.put(pos, name, dimensionId)
        _aux[(dimensionId,) + tuple(pos)] = aux
        return True

    def PlayerUseItemToPos(self, pos, posType, slotPos, facing):
        assert self.target == "p1" and posType == 2 and slotPos == 0 and facing == 1, (self.target, posType, slotPos, facing)
        name = LEVEL.hands["p1"]["newItemName"]
        _uses.append((tuple(pos), name))
        use = {"itemDict": LEVEL.readItem(LEVEL.hands["p1"], True), "blockName": LEVEL.nameAt(pos), "x": pos[0], "y": pos[1], "z": pos[2],
               "face": facing, "dimensionId": 0, "entityId": "p1", "ret": False}
        Registry.dispatch("ServerItemUseOnEvent", use, use["blockName"])
        cell = (pos[0], pos[1] + 1, pos[2])
        if use["ret"] or LEVEL.nameAt(cell) not in (farmengine.AIR, WATER):
            return False
        place = {"fullName": name, "x": cell[0], "y": cell[1], "z": cell[2], "dimensionId": 0, "entityId": "p1", "cancel": False}
        Registry.dispatch("ServerEntityTryPlaceBlockEvent", place, name)
        if place["cancel"]:
            return False
        LEVEL.put(cell, name)
        _aux.pop((0,) + cell, None)
        Registry.dispatch("EntityPlaceBlockAfterServerEvent", dict(place, blockName=name, auxData=0, face=facing), name)
        return True


_baseInfo = ENGINE.compFactory.CreateBlockInfo
ENGINE.compFactory.CreateBlockInfo = lambda target: _Blocks(_baseInfo(target), target)
ENGINE.compFactory.CreatePos = lambda target: type("Pos", (object,), {"GetFootPos": staticmethod(lambda: FOOT)})()
ENGINE.compFactory.CreateDimension = lambda target: type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: 0)})()
ENGINE.serverApi = _ServerApi()
ENGINE.ItemPosType = _Enum.ItemPosType
PLAYER.ResetPlayerUsedCD = lambda playerId: None

Registry = fdtest.load("Server.EventRegistry")
fdtest.load("Server.WildCrops")
fdtest.load("Server.MushroomColony")
SelfTest = fdtest.load("Server.Debug.McdkGroundTest")
COLONY = "arris:brown_mushroom_colony"
DARK = ("colony_stone_dark", "colony_glass_dark")


def _cell(case):
    return (int(FOOT[0]) + dict(SelfTest.CELLS)[case], int(FOOT[1]), int(FOOT[2]) - 8)


def _fresh():
    LEVEL.__init__()
    LEVEL.fill("minecraft:grass_block", (10, 69, -22), (40, 69, -18))
    LEVEL.basic.update({"minecraft:stone": {"solid": True, "blockLightAbsorption": 15},
                        "minecraft:glass": {"solid": False, "blockLightAbsorption": 0}})
    for case in DARK:
        LEVEL.light[(0,) + _cell(case)] = 0
    LEVEL.hands["p1"] = dict(STICK)
    _aux.clear()
    del _failing[:]
    del _uses[:]
    SelfTest._run.clear()
    return dict((key, name) for key, name in LEVEL.blocks.items())


def _sameWorld(before):
    """场地动过的格子都换回原来的方块了（换回空气的格子 farmengine 记成写了空气）。"""
    keys = set(before) | set(LEVEL.blocks)
    changed = [key for key in keys if LEVEL.blocks.get(key, farmengine.AIR) != before.get(key, farmengine.AIR)]
    return not changed, changed


def testTheFlowingWaterCellCountsAsPlacedAndTheWholeRunPasses():
    # 改之前：场景核对拿 minecraft:flowing_water 比读回来的 minecraft:water，rice_flowing 判成没摆上，start 的 ok 是 False
    before = _fresh()
    started = SelfTest.mcdk_test_ground_start()
    assert started["scene"] == dict((case, True) for case, _dx in SelfTest.CELLS), started
    assert started["ok"] is True and all(started["checks"].values()), started
    assert started["water"]["rice_flowing"] == {"block": {"name": WATER, "aux": 3}, "states": {"liquid_depth": 3}}, started["water"]
    assert started["water"]["rice_source"] == {"block": {"name": WATER, "aux": 0}, "states": {"liquid_depth": 0}}, started["water"]
    assert started["used"] == {"carrots_rich_farmland": True, "rice_source": True, "rice_flowing": False}, started["used"]
    assert LEVEL.hands["p1"] == STICK, "手上的东西还原了"
    collected = SelfTest.mcdk_test_ground_collect()
    assert collected["ok"] is True and collected["exercised"] is True and collected["not_restored"] == [], collected
    assert collected["seen"] == {"colony_stone_dark": COLONY, "colony_stone_open": farmengine.AIR,
                                 "colony_glass_dark": farmengine.AIR}, collected
    same, changed = _sameWorld(before)
    assert same, changed
    assert SelfTest.mcdk_test_ground_collect()["error"] == "not started"


def testWhenNoWriteLandsStartStopsWithoutUsingAnything():
    # 改之前：场景全没摆上也照常往下走，当场拿野生胡萝卜 / 野生稻去点，collect 还会拿 start 读到的方块去"还原"
    before = _fresh()
    _failing.append(ALL)
    started = SelfTest.mcdk_test_ground_start()
    assert started["ok"] is False and "场景没摆上" in started["error"] and "过几秒再调" in started["error"], started
    assert not any(started["scene"].values()) and started["missing"] and started["not_restored"] == [], started
    assert "checks" not in started and "used" not in started, started
    assert _uses == [] and LEVEL.hands["p1"] == STICK, _uses
    assert SelfTest.mcdk_test_ground_collect()["error"] == "not started"
    same, changed = _sameWorld(before)
    assert same, changed


def testAPartlyPlacedSceneIsPutBackAndNothingIsUsed():
    # 只有流水那一格下面的泥土写不上：别的格子已经摆了，start 要换回去再返回
    before = _fresh()
    flowing = _cell("rice_flowing")
    _failing.append((flowing[0], flowing[1] - 1, flowing[2]))
    started = SelfTest.mcdk_test_ground_start()
    assert started["ok"] is False and started["scene"]["rice_flowing"] is False, started
    assert [entry for entry in started["missing"] if entry[0] == "rice_flowing"] == started["missing"], started["missing"]
    assert all(placed for case, placed in started["scene"].items() if case != "rice_flowing"), started["scene"]
    assert _uses == [] and LEVEL.hands["p1"] == STICK, _uses
    same, changed = _sameWorld(before)
    assert same, changed
    del _failing[:]
    assert SelfTest.mcdk_test_ground_start()["ok"] is True, "写得上以后再调 start 就照常跑"
    SelfTest.mcdk_test_ground_collect()


def testTwoStartsInARowAreRefused():
    _fresh()
    SelfTest.mcdk_test_ground_start()
    assert SelfTest.mcdk_test_ground_start()["error"] == "already running"
    SelfTest.mcdk_test_ground_collect()


def testTheSceneComesBackByBlockStates():
    """场地里每一格原来是置了 update_bit 的橡木树叶（undokit.Watch 在自检记下它之前换上）：收场以后按方块状态放回（SceneUndo），
    名字、方块状态都一样——按 (名字, aux) 放回会写成别的树叶。"""
    watch = undokit.Watch(fdtest.load("Server.Debug.SceneUndo"), undokit.farmLevel(LEVEL))
    try:
        _fresh()
        assert SelfTest.mcdk_test_ground_start()["ok"] is True
        SelfTest.mcdk_test_ground_collect()
    finally:
        watch.close()
    assert watch.cells and not watch.wrong(), watch.wrong()[:5]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
