# -*- coding: utf-8 -*-
# runner: both
"""摆一片作物田的自检工具（Server/Debug/McdkCropFieldTest，场景工具 Server/Debug/GrowthScene）离线跑一遍：
不是测规则，是保证工具没有拼写错误、摆的田和文件头写的一样（位置、水源、地面的 aux、株数）、read / clear 报的和做的对得上。
假引擎是 tests/farmengine.py，再补上自检多用的几个接口。
"""
from __future__ import print_function

import fdtest
import farmengine

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, _PLAYER = farmengine.install(LEVEL)
FOOT = (10.5, 64.0, 20.5)


class _ServerApi(object):
    @staticmethod
    def GetPlayerList():
        return ["p1"]


ENGINE.serverApi = _ServerApi()
ENGINE.compFactory.CreatePos = lambda target: type("Pos", (object,), {"GetFootPos": staticmethod(lambda: FOOT)})()
ENGINE.compFactory.CreateDimension = lambda target: type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: 0)})()

Field = fdtest.load("Server.Debug.McdkCropFieldTest")
CABBAGE = "arris:cabbages_stage"


def _fresh():
    LEVEL.__init__()
    Field._field.clear()
    return LEVEL


def _auxOf(level, pos):
    """SetBlockNew 最后一次给 pos 放的方块字典里的 aux。"""
    found = [blockDict.get("aux") for placed, blockDict, _dim in level.placed if placed == tuple(pos)]
    return found[-1] if found else None


def testTheWaterLineKeepsEveryCellWithinFourBlocks():
    for size in range(3, 41):
        line = Field.waterLine(size)
        assert all(0 < index < size - 1 for index in line), (size, line)                   # 不放在最外圈
        assert all(min(abs(cell - index) for index in line) <= 4 for cell in range(size)), (size, line)
    assert Field.waterLine(16) == [4, 13]


def testAWetFieldOfCabbages():
    level = _fresh()
    start = Field.mcdk_test_field_start()
    assert start["ok"] is True and start["crops"] == 252 and start["water"] == 4, start
    x0, y, z0 = start["at"]
    assert (x0, y, z0) == (10 - 40, 64 + 24, 20 - 8), start
    assert level.nameAt((x0 + 4, y, z0 + 4)) == "minecraft:water" and level.nameAt((x0 + 4, y + 1, z0 + 4)) == farmengine.AIR
    assert level.nameAt((x0, y, z0)) == "minecraft:farmland" and _auxOf(level, (x0, y, z0)) == 7
    assert level.nameAt((x0, y + 1, z0)) == CABBAGE + "0" and level.nameAt((x0, y - 1, z0)) == "minecraft:stone"
    assert Field.mcdk_test_field_start()["error"].startswith("a field is already there")
    level.put((x0, y + 1, z0), CABBAGE + "3").put((x0 + 1, y + 1, z0), farmengine.AIR).put((x0 + 1, y, z0), "minecraft:dirt")
    level.time += 1200
    read = Field.mcdk_test_field_read()
    assert read["ok"] is True and read["stages"] == {CABBAGE + "0": 250, CABBAGE + "3": 1, farmengine.AIR: 1}, read
    assert read["ground"] == {"minecraft:farmland": 251, "minecraft:dirt": 1} and read["game_ticks"] == 1200, read
    cleared = Field.mcdk_test_field_clear()
    assert cleared["ok"] is True and cleared["not_restored"] == [], cleared
    assert all(name == farmengine.AIR for name in level.blocks.values()), "场景换回原来的（空气）"
    assert Field.mcdk_test_field_read()["error"].startswith("no field") and Field.mcdk_test_field_clear()["ok"] is False


def testADryRichSoilFieldOfVanillaWheat():
    level = _fresh()
    start = Field.mcdk_test_field_start("minecraft:wheat", 4, False, "arris:rich_soil_farmland", aux=2)
    assert start["ok"] is True and start["crops"] == 16 and start["water"] == 0, start
    x0, y, z0 = start["at"]
    assert level.nameAt((x0 + 3, y, z0 + 3)) == "arris:rich_soil_farmland" and _auxOf(level, (x0 + 3, y + 1, z0 + 3)) == 2
    wet = _fresh()
    assert Field.mcdk_test_field_start("arris:onions_stage0", 3, True, "arris:rich_soil_farmland")["ok"] is True
    assert "arris:rich_soil_farmland_moist" in wet.blocks.values() and "minecraft:water" in wet.blocks.values()


def testAFailedPlacementIsReportedAndUndone():
    level = _fresh()
    real = ENGINE.compFactory.CreateBlockInfo

    class _Lossy(object):
        def __init__(self, base):
            self.base = base

        def __getattr__(self, name):
            return getattr(self.base, name)

        def SetBlockNew(self, pos, blockDict, *rest):
            if blockDict["name"] == "minecraft:water":
                return False                                       # 进世界头几秒：写方块悄悄失败
            return self.base.SetBlockNew(pos, blockDict, *rest)
    ENGINE.compFactory.CreateBlockInfo = lambda target: _Lossy(real(target))
    try:
        result = Field.mcdk_test_field_start()
    finally:
        ENGINE.compFactory.CreateBlockInfo = real
    assert result["ok"] is False and result["error"] == "not_placed" and result["wrong"] and result["not_restored"] == [], result
    assert not Field._field and all(name == farmengine.AIR for name in level.blocks.values()), "摆了一半的收回去"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
