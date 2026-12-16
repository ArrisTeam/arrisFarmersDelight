# -*- coding: utf-8 -*-
# runner: both
"""作物生长的游戏内自检（Server/Debug/McdkGrowthTest）离线跑一遍：不是测规则本身（那在 test_raw_light.py、test_crop_light.py……），
是保证自检代码没有拼写错误、返回里的字段名和判定对得上文件头写的。假引擎是 tests/farmengine.py，再补上自检多用的几个接口。

PlayerUseItemToPos 照 test_colony_selftest 的样子模拟：先发 ServerItemUseOnEvent（处理函数置 ret 就不种），没拦下时引擎在点的那一面外面那一格种下
种子的作物（物品 JSON 的 crop_result）。亮度：light 里没写的格子按 15，石盒里写 0。
"""
from __future__ import print_function

import fdtest
import farmengine
from farmkit import ScriptRng

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, PLAYER = farmengine.install(LEVEL)
FOOT = [20.5, 64.0, -30.5]
WORLD = {"dim": 0}
ENTITIES = {}
COMMANDS = []
PLANTS = {"arris:cabbage_seeds": "arris:cabbages_stage0"}


class _Enum(object):
    class ItemPosType(object):
        CARRIED = 2


class _ServerApi(object):
    @staticmethod
    def GetPlayerList():
        return ["p1"]

    @staticmethod
    def GetEngineActor():
        return dict((entityId, {"identifier": info[0], "dimensionId": info[1]}) for entityId, info in ENTITIES.items())


def _setCarried(playerId, itemDict):
    LEVEL.hands[playerId] = dict(itemDict) if itemDict and itemDict.get("count", 0) > 0 else None
    return True


class _ActingBlockInfo(object):
    """CreateBlockInfo(玩家 id)：比 farmengine 的多一个 PlayerUseItemToPos。"""

    def __init__(self, base, playerId):
        self.base, self.playerId = base, playerId

    def __getattr__(self, name):
        return getattr(self.base, name)

    def PlayerUseItemToPos(self, pos, posType, slotPos, facing):
        assert posType == 2 and slotPos == 0 and facing == 1, (posType, slotPos, facing)
        item = LEVEL.hands.get(self.playerId)
        ground = LEVEL.nameAt(pos, WORLD["dim"])
        args = {"itemDict": dict(item), "blockName": ground, "x": pos[0], "y": pos[1], "z": pos[2], "face": facing,
                "dimensionId": WORLD["dim"], "entityId": self.playerId, "ret": False}
        Registry.dispatch("ServerItemUseOnEvent", args, ground)
        cell = (pos[0], pos[1] + 1, pos[2])
        if not args["ret"] and item["newItemName"] in PLANTS and LEVEL.nameAt(cell, WORLD["dim"]) == farmengine.AIR:
            LEVEL.put(cell, PLANTS[item["newItemName"]], WORLD["dim"])
        return True


_baseInfo = ENGINE.compFactory.CreateBlockInfo
ENGINE.compFactory.CreateBlockInfo = lambda target: _ActingBlockInfo(_baseInfo(target), target) if target == "p1" else _baseInfo(target)
ENGINE.compFactory.CreatePos = lambda target: type("Pos", (object,), {"GetFootPos": staticmethod(
    lambda: tuple(FOOT) if target == "p1" else ENTITIES[target][2])})()
ENGINE.compFactory.CreateDimension = lambda target: type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: WORLD["dim"])})()
ENGINE.compFactory.CreateCommand = lambda levelId: type("Cmd", (object,), {
    "SetCommand": staticmethod(lambda command, *rest: COMMANDS.append(command) or True)})()
ENGINE.compFactory.CreateItem = lambda target: type("Item", (object,), {
    "GetDroppedItem": staticmethod(lambda entityId, userData=False: dict(ENTITIES[entityId][3]))})()
ENGINE.serverApi = _ServerApi()
ENGINE.ItemPosType = _Enum.ItemPosType
ENGINE.SetCarriedItem = _setCarried
ENGINE.DestroyEntity = lambda entityId: ENTITIES.pop(entityId, None) is not None
PLAYER.ResetPlayerUsedCD = lambda playerId: None

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")                   # 种子的处理函数（ServerItemUseOnEvent）、随机刻的（CropTicks 由它导入）在这里登记
CropTicks = fdtest.load("Server.CropTicks")
SelfTest = fdtest.load("Server.Debug.McdkGrowthTest")


def _fresh(dim=0):
    LEVEL.__init__()
    ENTITIES.clear()
    del COMMANDS[:]
    SelfTest._run.clear()                                         # 上一个用例断言失败时没走到 collect：别连累后面的
    CropTicks.random = ScriptRng(randoms=[0.99])                  # 随机刻里不长：结果不靠运气
    WORLD["dim"] = dim
    LEVEL.put((20, 63, -31), "minecraft:grass_block", dim)        # 玩家脚下那一列最高的方块：上面一格露天
    return LEVEL


# ---------------- 夜里的亮度 ----------------

def testTheLightCheckPassesWhenTheReadingPlusTheDarkeningIsFifteen():
    level = _fresh()
    for time, raining, thundering, reading in ((6000, False, False, 15), (13000, False, False, 9), (18000, False, False, 4),
                                               (6000, True, False, 12), (6000, True, True, 10)):
        level.time, level.raining, level.thundering = time, raining, thundering
        level.light[(0, 20, 64, -31)] = reading
        result = SelfTest.mcdk_test_growth_light()
        assert result["ok"] is True, result
        assert result["cell"] == [20, 64, -31] and result["reading"] == reading and result["raw"] == 15, result
        assert result["reading_plus_darken"] == 15 and result["time_of_day"] == time, result
    level.time = 24000 * 2 + 13000
    level.raining = level.thundering = False
    level.light[(0, 20, 64, -31)] = 9
    result = SelfTest.mcdk_test_growth_light()
    assert result["ok"] is True and result["time"] == 24000 * 2 + 13000 and result["time_of_day"] == 13000, result


def testTheLightCheckFailsWhenTheEngineDarkensDifferently():
    level = _fresh()
    level.time = 18000
    level.light[(0, 20, 64, -31)] = 6                            # 引擎要是只压暗 9：对不上
    result = SelfTest.mcdk_test_growth_light()
    assert result["ok"] is False and result["darken"] == 11 and result["reading_plus_darken"] == 17, result


def testNoDarkeningInTheNether():
    level = _fresh(dim=1)
    level.time = 18000
    level.light[(1, 20, 64, -31)] = 4
    result = SelfTest.mcdk_test_growth_light()
    assert result["ok"] is True and result["raw"] == 4 and result["sky_light"] is False, result


# ---------------- 种下和存活要有光 ----------------

def _darkBox(level):
    """石盒里（盒里 3×3、上面两格）的亮度写 0：自检摆的盒子封死了。返回盒子的西北角。"""
    x0, y, z0 = 18, 67, -29                                       # 脚下 (20, 64, -31) 往西 2、往上 3、往南 2
    for dx in range(1, 4):
        for dz in range(1, 4):
            for up in (0, 1, 2):
                level.light[(0, x0 + dx, y + up, z0 + dz)] = 0
    return x0, y, z0


def _spawnSeedWhereACropWasDropped(level, before):
    for pos, name, dim, handling, _neighbors in level.setCalls[before:]:
        if handling == 1 and name == farmengine.AIR:
            ENTITIES["e%d" % (len(ENTITIES) + 1)] = ("minecraft:item", dim, (pos[0] + 0.5, pos[1], pos[2] + 0.5),
                                                     {"newItemName": "arris:cabbage_seeds", "count": 1})


def testInDaylightTheBoxRefusesSeedsAndDropsItsCrops():
    level = _fresh()
    x0, y, z0 = _darkBox(level)
    start = SelfTest.mcdk_test_growth_dark_start()
    assert start["ok"] is True and start["box_at"] == [x0, y - 1, z0] and not COMMANDS, start      # start 只摆、不判
    calls = len(level.setCalls)
    check = SelfTest.mcdk_test_growth_dark_check()
    assert check["ok"] is True and check["expect_dark"] is True and check["inside_reading"] == 0, check
    assert check["seen"]["refused_inside"] is True and check["seen"]["refused_outside"] is False, check
    assert check["seen"]["dark_tick_after"] == farmengine.AIR and check["seen"]["open_tick_after"].startswith("arris:cabbages_stage"), check
    assert check["seen"]["real_inside"] == [True, farmengine.AIR], check
    assert check["seen"]["real_outside"] == [True, "arris:cabbages_stage0"], check
    assert COMMANDS == ["/gamerule randomtickspeed 40"] and LEVEL.hands.get("p1") is None
    assert SelfTest.mcdk_test_growth_dark_check()["error"] == "already checked"
    _spawnSeedWhereACropWasDropped(level, calls)
    wait = (x0 + 3, y + 1, z0 + 1)                               # 真的随机刻来了：盒里另一株也掉了
    before = len(level.setCalls)
    Registry.dispatch("BlockRandomTickServerEvent", {"fullName": "arris:cabbages_stage3", "blockName": "arris:cabbages_stage3",
                                                     "posX": wait[0], "posY": wait[1], "posZ": wait[2], "dimensionId": 0,
                                                     "brightness": 0, "auxValue": 0}, "arris:cabbages_stage3")
    _spawnSeedWhereACropWasDropped(level, before)
    result = SelfTest.mcdk_test_growth_dark_collect()
    assert result["ok"] is True and result["seeds"] == 2 and result["items_removed"] == 2 and result["not_restored"] == [], result
    assert COMMANDS[-1] == "/gamerule randomtickspeed 1" and not ENTITIES
    assert level.nameAt(wait) == farmengine.AIR and level.nameAt((x0, y - 1, z0)) == farmengine.AIR, "场景换回原来的（空气）"


def testAtNightTheBoxIsEstimatedTooBrightAndThatIsExpected():
    level = _fresh()
    _darkBox(level)
    level.time = 18000
    assert SelfTest.mcdk_test_growth_dark_start()["ok"] is True
    check = SelfTest.mcdk_test_growth_dark_check()
    assert check["ok"] is True and check["expect_dark"] is False, check
    assert check["seen"]["refused_inside"] is False and check["seen"]["dark_tick_after"].startswith("arris:cabbages_stage"), check
    result = SelfTest.mcdk_test_growth_dark_collect()
    assert result["ok"] is True and result["dark_wait_after"].startswith("arris:cabbages_stage"), result


def testTheCheckWaitsUntilTheEngineHasDarkenedTheBox():
    # 摆好以后引擎要过多久才把盒里的光算好没量过：读到的不是 0 时 check 什么都不做，过一会儿再调
    level = _fresh()
    assert SelfTest.mcdk_test_growth_dark_start()["ok"] is True
    calls = len(level.setCalls)
    early = SelfTest.mcdk_test_growth_dark_check()
    assert early["ok"] is False and early["error"] == "not_dark_yet" and early["inside_reading"] == 15, early
    assert len(level.setCalls) == calls and not COMMANDS, "没判、没种、没改规则值"
    _darkBox(level)
    assert SelfTest.mcdk_test_growth_dark_check()["ok"] is True
    result = SelfTest.mcdk_test_growth_dark_collect()                  # 这里没有真的随机刻：盒里另一株还在，collect 照实判不过
    assert "error" not in result and result["checks"] == {"dark_wait": False, "open_tick": True}, result


def testCollectWithoutACheckOnlyPutsTheSceneBack():
    level = _fresh()
    assert SelfTest.mcdk_test_growth_dark_start()["ok"] is True
    result = SelfTest.mcdk_test_growth_dark_collect()
    assert result["ok"] is False and result["error"] == "not checked" and not COMMANDS, result
    assert all(name == farmengine.AIR for key, name in level.blocks.items() if key[2] > 64), "场景换回原来的（空气）"
    assert SelfTest.mcdk_test_growth_dark_check()["error"] == "not started"


def testTheDarkCheckIsReportedWhenTheBoxIsNotPlaced():
    level = _fresh()
    real = ENGINE.compFactory.CreateBlockInfo

    class _Lossy(object):
        def __init__(self, base):
            self.base = base

        def __getattr__(self, name):
            return getattr(self.base, name)

        def SetBlockNew(self, pos, blockDict, *rest):
            if blockDict["name"] == "minecraft:stone":
                return False
            return self.base.SetBlockNew(pos, blockDict, *rest)
    ENGINE.compFactory.CreateBlockInfo = lambda target: _Lossy(real(target))
    try:
        result = SelfTest.mcdk_test_growth_dark_start()
    finally:
        ENGINE.compFactory.CreateBlockInfo = real
    assert result["ok"] is False and result["error"] == "not_placed" and result["not_restored"] == [], result
    assert SelfTest.mcdk_test_growth_dark_collect()["error"] == "not started"
    assert all(name == farmengine.AIR for key, name in level.blocks.items() if key[2] > 64), "摆了一半的收回去"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
