# -*- coding: utf-8 -*-
# runner: both
"""沃土耕地上的南瓜茎、西瓜茎的游戏内自检（Server/Debug/McdkStemTest）离线跑一遍：不是测规则（那在 test_stems_*），是保证自检代码没有拼写错误、
返回里的字段名和判定对得上文件头写的。假引擎在 farmengine 上多做几样：SetBlockNew 通知邻居时给四周发 BlockNeighborChangedServerEvent，
石头、地毯记下碰撞盒（沃土耕地上面压了东西的判定要读）；PlayerUseItemToPos 什么都不发（实机：它不发 ItemUseOnAfterServerEvent，
自检退到直接调处理函数）；随机刻、下一刻的定时器由测试自己发。"""
from __future__ import print_function

import fdtest
import farmengine
from farmkit import ScriptRng

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, PLAYER = farmengine.install(LEVEL)
FOOT = (20.5, 64.0, 30.5)
SIDES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
BOXES = {"minecraft:stone": ((0, 0, 0), (1, 1, 1)), "minecraft:white_carpet": ((0, 0, 0), (1, 0.0625, 1))}
MOIST, STEM7 = "arris:rich_soil_farmland_moist", "arris:rich_soil_pumpkin_stem7"


class _Enum(object):
    class ItemPosType(object):
        CARRIED = 2


class _ServerApi(object):
    @staticmethod
    def GetPlayerList():
        return ["p1"]

    @staticmethod
    def GetMinecraftEnum():
        return _Enum


class _Acting(object):
    def __init__(self, base):
        self.base = base

    def __getattr__(self, name):
        return getattr(self.base, name)

    def SetBlockNew(self, pos, blockDict, handling=0, dimensionId=0, isLegacy=False, updateNeighbors=True):
        before = LEVEL.nameAt(pos, dimensionId)
        self.base.SetBlockNew(pos, blockDict, handling, dimensionId, isLegacy, updateNeighbors)
        if blockDict["name"] in BOXES:
            low, high = BOXES[blockDict["name"]]
            LEVEL.collisions[(dimensionId,) + tuple(pos)] = {"min": [pos[i] + low[i] for i in range(3)], "max": [pos[i] + high[i] for i in range(3)]}
        else:
            LEVEL.collisions.pop((dimensionId,) + tuple(pos), None)
        if not updateNeighbors:
            return True
        for dx, dy, dz in SIDES:
            cell = (pos[0] + dx, pos[1] + dy, pos[2] + dz)
            name = LEVEL.nameAt(cell, dimensionId)
            if name == farmengine.AIR:
                continue
            args = {"blockName": name, "posX": cell[0], "posY": cell[1], "posZ": cell[2], "neighborPosX": pos[0], "neighborPosY": pos[1],
                    "neighborPosZ": pos[2], "fromBlockName": before, "toBlockName": blockDict["name"], "fromBlockAuxValue": 0,
                    "toBlockAuxValue": 0, "dimensionId": dimensionId}
            Registry.dispatch("BlockNeighborChangedServerEvent", args, name)
        return True

    def PlayerUseItemToPos(self, pos, posType, slotPos, facing):
        return True


class _Item(object):
    def __init__(self, base, playerId):
        self.base, self.playerId = base, playerId

    def __getattr__(self, name):
        return getattr(self.base, name)

    def GetPlayerItem(self, posType, slot, getUserData=False):
        item = LEVEL.hands.get(self.playerId)
        return dict(item) if item else None

    def SetEntityItem(self, posType, item, slot):
        if item:
            LEVEL.hands[self.playerId] = dict(item)
        else:
            LEVEL.hands.pop(self.playerId, None)
        return True


class _Command(object):
    def SetCommand(self, command):
        LEVEL.tips.append(("command", command))
        return True


_base = ENGINE.compFactory
_blockInfo, _item = _base.CreateBlockInfo, _base.CreateItem
_base.CreateBlockInfo = lambda target: _Acting(_blockInfo(target))
_base.CreateItem = lambda target: _Item(_item(target), target)
_base.CreateCommand = lambda target: _Command()
_base.CreatePos = lambda target: type("Pos", (object,), {"GetFootPos": staticmethod(lambda: FOOT)})()
_base.CreateDimension = lambda target: type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: 0)})()
ENGINE.serverApi = _ServerApi()
PLAYER.ResetPlayerUsedCD = lambda playerId: None


def _useOne(playerId, itemDict):
    """真的 SetNotCreateItem：创造模式不扣；扣一个再写回手里（farmengine 的只改传进来的字典）。"""
    if playerId in LEVEL.creative:
        return
    itemDict["count"] -= 1
    LEVEL.hands[playerId] = dict(itemDict)


PLAYER.SetNotCreateItem = _useOne

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")
CropTicks = fdtest.load("Server.CropTicks")
RichSoil = fdtest.load("Server.RichSoil")
SelfTest = fdtest.load("Server.Debug.McdkStemTest")


def _fresh(creative=True):
    """creative：开发世界里玩家是创造模式（2026-12-09 实机就是在创造模式下跑的）。"""
    LEVEL.__init__()
    SelfTest._run.clear()                                             # 前一个用例断言失败、没走到 collect 时留下的
    LEVEL.hands["p1"] = {"newItemName": "minecraft:stick", "newAuxValue": 0, "count": 1}
    LEVEL.fill("minecraft:grass_block", (18, 63, 28), (36, 63, 42))
    if creative:
        LEVEL.creative.add("p1")
    return LEVEL


def _tick(pos):
    """pos 那一格来一次随机刻（亮度 15）。"""
    name = LEVEL.nameAt(pos)
    args = {"fullName": name, "blockName": name, "posX": pos[0], "posY": pos[1], "posZ": pos[2], "dimensionId": 0, "brightness": 15, "auxValue": 0}
    Registry.dispatch("BlockRandomTickServerEvent", args, name)


def _ripen(start):
    """两株满龄的茎各来一次掷中、挑北边的随机刻（游戏里是规则值 200 等 25 秒）。"""
    CropTicks.random = ScriptRng(randoms=[0.0], ints=[0])
    for x in (26, 29):
        _tick((x, 65, 38))


def _cells():
    return SelfTest._cells((20, 64, 30))


def _growGround(fruit):
    """那株茎脚下 3×3 里的耕地：北边那格是泥土，不算，8 格。"""
    x, y, z = _cells()["grow_" + fruit]
    return [(x + dx, y, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if (dx, dz) != (0, -1)]


def testTheSelfTestPassesWhenEverythingWorks():
    level = _fresh()
    start = SelfTest.mcdk_test_stem_start()
    assert start["ok"], start
    assert start["plant"]["pumpkin"]["via"] == "handler" and start["detach_now"] == "arris:rich_soil_pumpkin_stem7"
    assert start["plant"]["pumpkin"]["count"] == 3, "种的那一下在生存模式：创造模式照 JE 不扣种子"
    assert start["mode"] == [1, 1] and "p1" in level.creative, "种完当场切回创造模式（别留到 collect：生存模式会挨打）"
    _ripen(start)
    collect = SelfTest.mcdk_test_stem_collect()
    assert collect["ok"] and collect["not_restored"] == [], (collect["checks"], collect["not_restored"])
    assert ("command", "/gamerule randomtickspeed 1") in level.tips and level.hands["p1"]["newItemName"] == "minecraft:stick"
    assert level.nameAt((26, 65, 37)) == "minecraft:air" and level.nameAt((26, 64, 38)) == "minecraft:air", "场地换回原样"
    assert SelfTest.mcdk_test_stem_collect()["error"] == "not started"


def testAPlayerInSurvivalStaysInSurvival():
    level = _fresh(creative=False)
    start = SelfTest.mcdk_test_stem_start()
    assert start["ok"] and start["mode"] == [0, 0] and "p1" not in level.creative, start
    SelfTest.mcdk_test_stem_collect()


def testTheGroundUnderTheGrowingStemsStaysWetFarmland():
    """实机：没水的湿沃土耕地规则值 200 时几秒就干，干了长得慢，20 秒里结不出瓜的不少；挡在东、南、西的要是石头，下一刻那三格就变回沃土（A-143）。
    这边：一格水源让 8 格耕地一直湿着，挡的是地毯（不算压住）。"""
    level = _fresh()
    SelfTest.mcdk_test_stem_start()
    level.runTimers()                                                # 下一刻：压住的沃土耕地变回沃土
    ground = _growGround("pumpkin") + _growGround("melon")
    assert [level.nameAt(pos) for pos in ground] == [MOIST] * 16, "东、南、西挡着的不压住耕地"
    previous = RichSoil.random
    RichSoil.random = ScriptRng(randoms=[0.0])                       # 0.0 < dryChance：没水的话这一下就干了
    try:
        for pos in ground:
            _tick(pos)
    finally:
        RichSoil.random = previous
    assert [level.nameAt(pos) for pos in ground] == [MOIST] * 16, "旁边有水：不干"
    collect = SelfTest.mcdk_test_stem_collect()
    assert collect["checks"]["grow_wet"] and collect["grow"]["pumpkin"]["moist"] == 8 and collect["grow"]["melon"]["moist"] == 8
    assert collect["grow"]["pumpkin"]["sides"] == ["minecraft:white_carpet"] * 3


def testTheWaterCannotFlowAnywhere():
    level = _fresh()
    SelfTest.mcdk_test_stem_start()
    water = [pos for pos, name in [(key[1:], name) for key, name in level.blocks.items()] if name == "minecraft:water"]
    assert len(water) == 1, water
    x, y, z = water[0]
    for side in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y - 1, z)):
        assert level.nameAt(side) not in (farmengine.AIR, "minecraft:water"), side
    for pos in _growGround("pumpkin") + _growGround("melon"):
        assert max(abs(pos[0] - x), abs(pos[2] - z)) <= 4 and pos[1] == y, "水平 4 格以内、同一层（RichSoilRules.hydrationCells）"
    SelfTest.mcdk_test_stem_collect()
    assert level.nameAt((x, y, z)) == farmengine.AIR, "水换回原来的"


def testTheDetachedStemCannotFruitAgain():
    """实机：摘掉东边的瓜以后茎当场变回满龄，规则值 200 下 20 秒里又往东结了一个。这边摘完东边堵上，北、南、西本来就堵着：
    哪个方向都结不出来。地形起伏时旁边那一层可能是草方块（瓜结得下去），这里垫上试。"""
    level = _fresh()
    x, y, z = _cells()["detach"]
    for pos in ((x - 1, y, z), (x, y, z - 1), (x, y, z + 1)):
        level.put(pos, "minecraft:grass_block")
    start = SelfTest.mcdk_test_stem_start()
    assert start["detach_now"] == STEM7
    for facing in range(4):                                          # 北、东、南、西各挑一次，每次都掷中
        CropTicks.random = ScriptRng(randoms=[0.0], ints=[facing])
        _tick((x, y + 1, z))
    collect = SelfTest.mcdk_test_stem_collect()
    assert collect["detach_later"] == STEM7 and collect["checks"]["detach_later"], collect["detach_later"]


def testNoFruitIsAFailure():
    _fresh()
    SelfTest.mcdk_test_stem_start()
    collect = SelfTest.mcdk_test_stem_collect()
    assert not collect["ok"] and collect["checks"]["grow_pumpkin"] is False and collect["checks"]["detach_later"] is True


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
