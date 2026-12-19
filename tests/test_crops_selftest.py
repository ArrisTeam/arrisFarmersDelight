# -*- coding: utf-8 -*-
# runner: both
"""ext.crops 的游戏内自检（Server/Debug/McdkCropsTest）离线跑一遍：不是测接口本身（那在 test_extension_crops），是保证自检代码没有拼写错误、
返回里的字段名和判定对得上文件头写的。假引擎是 tests/farmengine.py，再补上自检多用的几样：玩家和他脚下、掉落物实体（GetEngineActor /
GetDroppedItem / 删掉）、SetBlockNew 旧方块处理 1 时照战利品表掉的东西（只做卷心菜、稻穗两样）、稻苗类放进水里液体层还是水
（方块带 netease:water_source，实机见 docs/ARCHITECTURE.md 的含水一条）。"""
from __future__ import print_function

import fdtest
import farmengine

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, _PLAYER = farmengine.install(LEVEL)
FOOT = (20.5, 64.0, -30.5)
WATER = "minecraft:water"
LOOT = {"arris:cabbages_stage7": (("arris:cabbage", 1), ("arris:cabbage_seeds", 2)), "arris:rice_upper_crop_stage3": (("arris:rice_panicle", 1),)}
WATERLOGGED = ("arris:rice_stage0", "arris:rice_stage3", "arris:rice_supporting")
DROPS = {}                       # 掉落物实体 → (物品名, 个数, 维度, 脚下)
REFUSED = set()                  # 写不上的格子（进世界头几秒、离玩家太远时实机会这样）


class _ServerApi(object):
    @staticmethod
    def GetPlayerList():
        return ["p1"]

    @staticmethod
    def GetEngineActor():
        return dict((entityId, {"identifier": "minecraft:item", "dimensionId": drop[2]}) for entityId, drop in DROPS.items())


_create = ENGINE.System.CreateEngineItemEntity


def _spawn(itemDict, dimensionId, pos):
    entityId = _create(itemDict, dimensionId, pos)
    DROPS[entityId] = (itemDict["itemName"], itemDict.get("count", 1), dimensionId, tuple(pos))
    return entityId


_setBlockNew = farmengine._BlockInfo.SetBlockNew


def _acting(self, pos, blockDict, handling=0, dimensionId=0, isLegacy=False, updateNeighbors=True):
    if (dimensionId,) + tuple(pos) in REFUSED:
        return False
    before = LEVEL.nameAt(pos, dimensionId)
    if before in WATERLOGGED and (dimensionId,) + tuple(pos) in LEVEL.water and blockDict["name"] not in WATERLOGGED:
        LEVEL.water.discard((dimensionId,) + tuple(pos))         # 泡在水里的写成别的：只换掉方块，液体层那格水冒上来（2026-12-19 实机）
        blockDict = {"name": WATER, "aux": 0}
    _setBlockNew(self, pos, blockDict, handling, dimensionId, isLegacy, updateNeighbors)
    if blockDict["name"] == WATER:                              # 水的 aux 就是 liquid_depth（2026-12-10 实机：aux 3 读回 liquid_depth 3）
        LEVEL.put(pos, WATER, dimensionId, liquid_depth=blockDict.get("aux") or 0)
    if before == WATER and blockDict["name"] in WATERLOGGED:
        LEVEL.water.add((dimensionId,) + tuple(pos))
    if handling == 1:
        for name, count in LOOT.get(before, ()):
            _spawn({"itemName": name, "count": count}, dimensionId, (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5))
    return True


ENGINE.System.CreateEngineItemEntity = staticmethod(_spawn)
farmengine._BlockInfo.SetBlockNew = _acting
farmengine._Item.GetDroppedItem = lambda self, entityId, getUserData=False: {"newItemName": DROPS[entityId][0], "count": DROPS[entityId][1]}
ENGINE.compFactory.CreatePos = lambda target: type("Pos", (object,), {"GetFootPos": staticmethod(
    lambda: FOOT if target == "p1" else DROPS[target][3])})()
ENGINE.compFactory.CreateDimension = lambda target: type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: 0)})()
ENGINE.serverApi = _ServerApi()
ENGINE.DestroyEntity = lambda entityId: DROPS.pop(entityId, None) is not None

Crops = fdtest.load("Server.Crops")
fdtest.load("Server.ExtensionCrops")                       # 导入时把农夫乐事那一半交给门面（同 ModServer）
SelfTest = fdtest.load("Server.Debug.McdkCropsTest")
CELL = (20, 64, -31)


def _fresh():
    LEVEL.__init__()
    DROPS.clear()
    REFUSED.clear()
    SelfTest._run.clear()
    Crops.probability = lambda percent: False                   # 摘番茄不出烂番茄：结果不靠运气
    LEVEL.put((CELL[0], CELL[1] - 1, CELL[2]), "minecraft:grass_block")
    return LEVEL


def _cell(name):
    return SelfTest._cells(CELL)[name]


def testEverythingPassesWhenTheEngineDoesWhatTheInterfaceSays():
    level = _fresh()
    start = SelfTest.mcdk_test_crops_start()
    assert start["ok"] is True and start["capability"] is True, start
    assert sorted(start["cases"]) == ["boost", "harvest_cabbage", "harvest_rice", "harvest_tomato", "plant_cabbage", "plant_rice", "plant_wheat",
                                      "refused", "refused_rice_flowing", "unripe"], sorted(start["cases"])
    boost = start["cases"]["boost"]
    assert boost["answers"] == [True, False] and boost["capability"] is True and boost["blocks"][1] == "minecraft:wheat", boost
    assert level.particles == [(_cell("boost_cabbage")[0] + 0.5, CELL[1] + 0.5, _cell("boost_cabbage")[2] + 0.5)], "只有催熟的那一格冒骨粉的粒子"
    assert start["cases"]["plant_rice"]["water_kept"] is True and start["cases"]["harvest_rice"]["column"] == ["arris:rice_stage3", "minecraft:air"]
    assert start["cases"]["plant_rice"]["states"] == {"liquid_depth": 0}, "种之前那格是水源"
    assert start["cases"]["refused_rice_flowing"] == {"ok": True, "answer": False, "states": {"liquid_depth": 3}}, "流水（aux 3）种不下稻米"
    flowing = _cell("refused_rice_flowing")
    assert level.nameAt(flowing) == WATER and level.nameAt((flowing[0] - 1, flowing[1], flowing[2])) == "minecraft:stone"
    rice = _cell("harvest_rice")
    assert level.nameAt((rice[0] + 1, rice[1], rice[2])) == "minecraft:stone", "水那一格四面围着石头"
    collect = SelfTest.mcdk_test_crops_collect()
    assert collect["ok"] is True and collect["not_restored"] == [], collect
    assert collect["drops"]["harvest_cabbage"] == {"arris:cabbage": 1, "arris:cabbage_seeds": 2}, collect["drops"]
    assert collect["drops"]["harvest_rice"] == {"arris:rice_panicle": 1} and collect["drops"]["harvest_tomato"]["arris:tomato"] >= 1
    assert DROPS == {} and collect["removed_items"] >= 3 and SelfTest._run == {}
    assert level.nameAt(_cell("plant_rice")) == "minecraft:air" and level.nameAt(_cell("harvest_cabbage")) == "minecraft:air", "换回原来的方块"
    tomato = _cell("harvest_tomato")
    level.put((tomato[0], tomato[1] + 1, tomato[2]), "arris:rope")            # 实机里藤换掉以后下一刻放回的绳子
    (seconds, func, params), = level.timers
    assert seconds == 0.2
    func(*params)
    assert level.nameAt((tomato[0], tomato[1] + 1, tomato[2])) == "minecraft:air", "番茄那一列再换回一次"
    assert SelfTest.mcdk_test_crops_collect() == {"case": "crops_collect", "ok": False, "error": "not_started"}


def testAFailedCaseIsReported():
    level = _fresh()
    cabbage = _cell("plant_cabbage")
    level.light[(0,) + cabbage] = 0                              # 正午读到 0：卷心菜种不下
    start = SelfTest.mcdk_test_crops_start()
    assert start["ok"] is False and start["cases"]["plant_cabbage"]["ok"] is False, start
    assert start["cases"]["plant_cabbage"]["simulated"] is False and start["cases"]["plant_rice"]["ok"] is True
    SelfTest.mcdk_test_crops_collect()


def testAFlowingCellThatReadsAsASourceIsReported():
    """实机要是写 aux 3 的水读回来还是水源（liquid_depth 0）：稻米种得下去，这一项不算过、states 里看得出是怎么读的。"""
    level = _fresh()
    flowing = _cell("refused_rice_flowing")
    real = farmengine._BlockInfo.SetBlockNew

    def _sourceOnly(self, pos, blockDict, handling=0, dimensionId=0, isLegacy=False, updateNeighbors=True):
        written = real(self, pos, blockDict, handling, dimensionId, isLegacy, updateNeighbors)
        if tuple(pos) == flowing and blockDict["name"] == WATER:
            LEVEL.put(pos, WATER, dimensionId)                  # aux 没写进去：读回来 liquid_depth 0
        return written

    farmengine._BlockInfo.SetBlockNew = _sourceOnly
    try:
        start = SelfTest.mcdk_test_crops_start()
    finally:
        farmengine._BlockInfo.SetBlockNew = real
    case = start["cases"]["refused_rice_flowing"]
    assert start["ok"] is False and case["ok"] is False and case["answer"] is True and case["states"] == {"liquid_depth": 0}, case
    assert level.nameAt(flowing) == "arris:rice_stage0"
    SelfTest.mcdk_test_crops_collect()


def testANotPlacedSceneIsTakenBackAtOnce():
    level = _fresh()
    rice = _cell("harvest_rice")
    REFUSED.add((0,) + rice)                                     # 稻穗下面那一格写不上
    start = SelfTest.mcdk_test_crops_start()
    assert start["ok"] is False and start["error"] == "not_placed" and start["wrong"] and start["not_restored"] == [], start
    assert level.nameAt((rice[0], rice[1] - 1, rice[2])) == "minecraft:air" and SelfTest._run == {}, "摆了的都换回去"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
