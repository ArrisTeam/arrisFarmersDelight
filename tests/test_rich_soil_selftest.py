# -*- coding: utf-8 -*-
# runner: both
"""沃土 / 沃土耕地的游戏内自检（Server/Debug/McdkRichSoilTest）离线跑一遍：不是测规则本身（那在 test_rich_soil_rules / test_rich_soil_glue），
是保证自检代码没有拼写错误、返回里的字段名和判定对得上文件头写的。

假引擎在 farmengine 上多做几样：SetBlockNew 通知邻居时给下面那一格发 BlockNeighborChangedServerEvent；PlayerUseItemToPos 先发
ServerItemUseOnEvent（itemUseOn 关掉就不发、也不放）；UseItemToPos 拿骨粉催洞穴藤蔓照基岩版 CaveVinesBlock::onFertilized；GetBlockCollision 给几样方块的盒子。
"""
from __future__ import print_function

import fdtest
import farmengine

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, PLAYER = farmengine.install(LEVEL)
FOOT = (20.5, 64.0, 30.5)
BOXES = {"minecraft:stone": ((0, 0, 0), (1, 1, 1)), "minecraft:oak_fence": ((0.375, 0, 0.375), (0.625, 1.5, 0.625)),
         "minecraft:pumpkin": ((0, 0, 0), (1, 1, 1)), "minecraft:fence_gate": ((0, 0, 0.375), (1, 1.5, 0.625)),
         "minecraft:white_carpet": ((0, 0, 0), (1, 0.0625, 1)), "minecraft:glass": ((0, 0, 0), (1, 1, 1))}
VINES = ("minecraft:cave_vines", "minecraft:cave_vines_body_with_berries", "minecraft:cave_vines_head_with_berries")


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
    itemUseOn = True

    def __init__(self, base, playerId):
        self.base, self.playerId = base, playerId

    def __getattr__(self, name):
        return getattr(self.base, name)

    def SetBlockNew(self, pos, blockDict, handling=0, dimensionId=0, isLegacy=False, updateNeighbors=True):
        before = LEVEL.nameAt(pos, dimensionId)
        self.base.SetBlockNew(pos, blockDict, handling, dimensionId, isLegacy, updateNeighbors)
        name = blockDict["name"]
        if name in BOXES:
            low, high = BOXES[name]
            LEVEL.collisions[(dimensionId,) + tuple(pos)] = {"min": [pos[i] + low[i] for i in range(3)], "max": [pos[i] + high[i] for i in range(3)]}
        else:
            LEVEL.collisions.pop((dimensionId,) + tuple(pos), None)
        below = (pos[0], pos[1] - 1, pos[2])
        if updateNeighbors and LEVEL.nameAt(below, dimensionId) != farmengine.AIR:
            args = {"blockName": LEVEL.nameAt(below, dimensionId), "posX": below[0], "posY": below[1], "posZ": below[2], "neighborPosX": pos[0],
                    "neighborPosY": pos[1], "neighborPosZ": pos[2], "fromBlockName": before, "toBlockName": name, "fromBlockAuxValue": 0,
                    "toBlockAuxValue": 0, "dimensionId": dimensionId}
            Registry.dispatch("BlockNeighborChangedServerEvent", args, args["blockName"])
        return True

    def PlayerUseItemToPos(self, pos, posType, slotPos, facing):
        item = LEVEL.hands.get(self.playerId)
        ground = LEVEL.nameAt(pos)
        if _Acting.itemUseOn:
            args = {"itemDict": item, "blockName": ground, "x": pos[0], "y": pos[1], "z": pos[2], "face": facing, "dimensionId": 0,
                    "entityId": self.playerId, "ret": False}
            Registry.dispatch("ServerItemUseOnEvent", args, ground)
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


class _Game(object):
    def __init__(self, base):
        self.base = base

    def __getattr__(self, name):
        return getattr(self.base, name)

    def UseItemToPos(self, itemDict, dim, pos, facing):
        name = LEVEL.nameAt(pos, dim)
        if itemDict["newItemName"] != "minecraft:bone_meal" or name != "minecraft:cave_vines":
            return None
        age = (LEVEL.statesAt(pos, dim) or {}).get("growing_plant_age", 0)
        below = LEVEL.nameAt((pos[0], pos[1] - 1, pos[2]), dim)
        LEVEL.put(pos, VINES[1] if below in VINES else VINES[2], dim, growing_plant_age=age)
        return dict(itemDict, count=0)


_base = ENGINE.compFactory
_blockInfo, _item, _game = _base.CreateBlockInfo, _base.CreateItem, _base.CreateGame
_base.CreateBlockInfo = lambda target: _Acting(_blockInfo(target), target)
_base.CreateItem = lambda target: _Item(_item(target), target)
_base.CreateGame = lambda target: _Game(_game(target))
_base.CreatePos = lambda target: type("Pos", (object,), {"GetFootPos": staticmethod(lambda: FOOT)})()
_base.CreateDimension = lambda target: type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: 0)})()
ENGINE.serverApi = _ServerApi()
ENGINE.DestroyEntity = lambda entityId: LEVEL.destroyed.append(entityId)
PLAYER.ResetPlayerUsedCD = lambda playerId: None

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")
RichSoil = fdtest.load("Server.RichSoil")
SelfTest = fdtest.load("Server.Debug.McdkRichSoilTest")


def _fresh(creative=True):
    """creative：开发世界里玩家是创造模式（2026-12-09 实机就是在创造模式下跑的）。"""
    LEVEL.__init__()
    SelfTest._run.clear()                                             # 前一个用例断言失败、没走到 collect 时留下的
    LEVEL.maxDurability["minecraft:iron_hoe"] = 250
    LEVEL.hands["p1"] = {"newItemName": "minecraft:stick", "newAuxValue": 0, "count": 1}
    LEVEL.fill("minecraft:grass_block", (18, 63, 18), (34, 63, 24))
    if creative:
        LEVEL.creative.add("p1")
    _Acting.itemUseOn = True
    return LEVEL


def testTheSelfTestPassesWhenEverythingWorks():
    level = _fresh()
    start = SelfTest.mcdk_test_rich_soil_start()
    assert start["ok"], start["checks"]
    assert start["hoe"]["open"]["durability"] == 99, "锄的那一下在生存模式：创造模式照 JE 不扣"
    assert start["mode"] == [1, 1] and "p1" in level.creative, "量完当场切回创造模式（别留到 collect：生存模式会挨打）"
    assert start["engine"]["agrees"] and start["mushroom"]["exercised"]
    assert start["boxes"]["minecraft:white_carpet"] == [0.0, 0.0, 0.0, 1.0, 0.0625, 1.0]
    level.runTimers()                                                 # 下一刻：压住的变回沃土
    collect = SelfTest.mcdk_test_rich_soil_collect()
    assert collect["ok"] and collect["not_restored"] == [], (collect["checks"], collect["not_restored"])
    assert collect["cover"]["minecraft:stone"]["ground"] == "arris:rich_soil"
    assert level.hands["p1"]["newItemName"] == "minecraft:stick", "手里的东西放回去"
    assert level.nameAt((20, 64, 22)) == "minecraft:air" and level.nameAt((20, 63, 22)) == "minecraft:grass_block", "场地换回原样"
    assert SelfTest.mcdk_test_rich_soil_collect()["error"] == "not started"


def testFarmlandThatDriedUnderAnUncoveringBlockStillCounts():
    """没水的湿沃土耕地每次随机刻有 RichSoilRules.dryChance() 的概率变干（2026-12-09 实机：144 格、规则值 1，30 秒干了 11 格）：
    南瓜、栅栏门、地毯下面量的那几秒里变成干的沃土耕地，也还是"没被压住"。"""
    level = _fresh()
    SelfTest.mcdk_test_rich_soil_start()
    cells = SelfTest._layout((20, 64, 30))
    for name in ("cover_pumpkin", "cover_fence_gate", "cover_white_carpet"):
        level.put(cells[name], "arris:rich_soil_farmland")          # 随机刻换方块不通知邻居
    level.runTimers()
    collect = SelfTest.mcdk_test_rich_soil_collect()
    assert collect["ok"], collect["checks"]
    assert collect["cover"]["minecraft:pumpkin"]["ground"] == "arris:rich_soil_farmland"


def testAPlayerInSurvivalStaysInSurvival():
    level = _fresh(creative=False)
    start = SelfTest.mcdk_test_rich_soil_start()
    assert start["ok"] and start["mode"] == [0, 0] and "p1" not in level.creative, start["checks"]
    SelfTest.mcdk_test_rich_soil_collect()


def testWithoutTheNeighbourEventTheCoversFail():
    _fresh()
    registered = Registry._handlers["BlockNeighborChangedServerEvent"]
    Registry._handlers["BlockNeighborChangedServerEvent"] = []       # 方块 JSON 没生效：邻居事件不来
    try:
        SelfTest.mcdk_test_rich_soil_start()
        LEVEL.runTimers()
        collect = SelfTest.mcdk_test_rich_soil_collect()
    finally:
        Registry._handlers["BlockNeighborChangedServerEvent"] = registered
    assert not collect["ok"] and collect["checks"]["covers"] is False


def testAMissingItemUseEventIsNotAFailure():
    _fresh()
    _Acting.itemUseOn = False
    start = SelfTest.mcdk_test_rich_soil_start()
    assert start["ok"] and start["mushroom"]["exercised"] is False and "mushroom_compost_single" not in start["checks"]
    SelfTest.mcdk_test_rich_soil_collect()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
