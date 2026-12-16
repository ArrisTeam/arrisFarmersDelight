# -*- coding: utf-8 -*-
# runner: both
"""宝箱里刀的附魔的游戏内自检（Server/Debug/McdkChestLootTest）离线跑一遍：不是测掷骰本身（那在 test_chest_loot.py），
是保证自检代码没有拼写错误、返回里的字段名和判定对得上文件头写的。

假引擎照 2026-12-07 实机量到的样子：箱子设了战利品表以后，下面放上漏斗才生成——发 OnContainerFillLoottableServerEvent（原版掷出的两样），
交回来的物品一件一件分进箱子的格子（实机见过一叠被分成好几格），漏斗再从箱子里抽走一件；物品字典带的 enchantData / modEnchantData 原样留着。
引擎按物品类型验魔咒：刀（sword 型）带挖掘类魔咒（效率、精准采集、时运）时 SpawnItemToPlayerInv 返回 False、什么也不生成，
进箱子的这种刀魔咒被丢掉（实机）。
"""
from __future__ import print_function

import sys
import types

import fdtest
import undokit

ENGINE = fdtest.SCRIPTS + ".Server.Helpers.Engine"
PLAYER = "p1"
FOOT = (20.5, 64.0, 30.5)
AIR = "minecraft:air"
DIGGING = (15, 16, 18)            # 效率、精准采集、时运：挖掘类魔咒，引擎不让剑类物品带


class World(object):
    def __init__(self):
        self.blocks = {}          # 坐标 -> {"name", "aux"}
        self.containers = {}      # 坐标 -> {格子: 物品字典}
        self.inventory = {}       # 背包格子 -> 物品字典
        self.loot = {}            # 坐标 -> 设好的战利品表
        self.dropMod = False      # 真时引擎存物品时丢掉 modEnchantData（用来看自检报不报得出来）
        self.diggingOnSwords = False   # 真时引擎放开了：刀也能带挖掘类魔咒

    def refuses(self, itemDict):
        """实机：刀（sword 型）带挖掘类魔咒，引擎不认这件物品。"""
        return not self.diggingOnSwords and itemDict["newItemName"].endswith("_knife") and any(
            entry[0] in DIGGING for entry in itemDict.get("enchantData") or ())

    def stored(self, itemDict):
        item = dict((key, [list(entry) for entry in value] if key in ("enchantData", "modEnchantData") else value)
                    for key, value in itemDict.items())
        if self.dropMod:
            item.pop("modEnchantData", None)
        if self.refuses(item):
            item["enchantData"] = [entry for entry in item["enchantData"] if entry[0] not in DIGGING]     # 进箱子的：魔咒被丢掉
        return item

    def fill(self, pos):
        """漏斗一抽：按设好的表生成（脚本追加的也在），一件一件分进格子，漏斗再抽走第一格的那一件。"""
        args = {"loottable": self.loot.pop(pos), "playerId": "-1", "dirty": False,
                "itemList": [{"newItemName": "minecraft:arrow", "newAuxValue": 0, "count": 3},
                             {"newItemName": "minecraft:soul_sand", "newAuxValue": 0, "count": 2}]}
        Registry.dispatch("OnContainerFillLoottableServerEvent", args)
        slots = self.containers.setdefault(pos, {})
        for itemDict in args["itemList"]:
            for _ in range(itemDict["count"]):
                slots[len(slots)] = dict(self.stored(itemDict), count=1)
        below = (pos[0], pos[1] - 1, pos[2])
        self.containers.setdefault(below, {})[0] = slots.pop(0)


WORLD = World()


class ItemComp(object):
    def GetPlayerAllItems(self, posType, getUserData=False):
        assert posType == 0
        return [WORLD.inventory.get(slot) for slot in range(36)]

    def SpawnItemToPlayerInv(self, itemDict, playerId, slotPos=-1):
        assert playerId == PLAYER and slotPos not in WORLD.inventory, slotPos
        if WORLD.refuses(itemDict):
            return False                                   # 实机：返回 False，物品没生成
        WORLD.inventory[slotPos] = WORLD.stored(itemDict)
        return True

    def GetPlayerItem(self, posType, slotPos, getUserData=False):
        assert posType == 0 and getUserData is True
        item = WORLD.inventory.get(slotPos)
        return dict(item) if item else None

    def SetInvItemNum(self, slotPos, num):
        assert num == 0
        WORLD.inventory.pop(slotPos, None)
        return True

    def GetContainerItem(self, pos, slotPos, dimensionId=0, getUserData=False):
        item = WORLD.containers.get(tuple(pos), {}).get(slotPos)
        return dict(item) if item else None

    def SpawnItemToContainer(self, itemDict, slotPos, pos, dimensionId=0):
        slots = WORLD.containers.setdefault(tuple(pos), {})
        if itemDict["newItemName"] == AIR or not itemDict["count"]:
            slots.pop(slotPos, None)
        else:
            slots[slotPos] = WORLD.stored(itemDict)
        return True


class BlockInfo(object):
    def GetBlockNew(self, pos, dimensionId=0):
        return dict(WORLD.blocks.get(tuple(pos), {"name": AIR, "aux": 0}))

    def SetBlockNew(self, pos, blockDict, oldBlockHandling=0, dimensionId=0):
        WORLD.blocks[tuple(pos)] = {"name": blockDict["name"], "aux": blockDict.get("aux", 0), "states": {}}
        above = (pos[0], pos[1] + 1, pos[2])
        if blockDict["name"] == "minecraft:hopper" and above in WORLD.loot:
            WORLD.fill(above)
        return True

    def SetChestLootTable(self, pos, dimensionId, lootTable, isIgnoreSpilt=False):
        assert WORLD.blocks[tuple(pos)]["name"] == "minecraft:chest"
        WORLD.loot[tuple(pos)] = lootTable
        return True


class BlockState(object):
    """方块状态：SetBlockNew 放下的是缺省（空），SetBlockStates 写上去（自检收场时 SceneUndo 按方块状态放回原来的）。"""

    def GetBlockStates(self, pos, dimensionId=0):
        return dict((WORLD.blocks.get(tuple(pos)) or {}).get("states") or {})

    def SetBlockStates(self, pos, states, dimensionId=0):
        WORLD.blocks[tuple(pos)]["states"] = dict(states)
        return True


class Factory(object):
    def CreateItem(self, target):
        return ItemComp()

    def CreateBlockState(self, target):
        return BlockState()

    def CreateBlockInfo(self, target):
        return BlockInfo()

    def CreatePos(self, target):
        return type("Pos", (object,), {"GetFootPos": staticmethod(lambda: FOOT)})()

    def CreateDimension(self, target):
        return type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: 0)})()


_engine = types.ModuleType(ENGINE)
_engine.compFactory = Factory()
_engine.levelId = "level"
_engine.serverApi = type("Api", (object,), {"GetPlayerList": staticmethod(lambda: [PLAYER])})()
_engine.ItemPosType = type("ItemPosType", (object,), {"INVENTORY": 0})
sys.modules[ENGINE] = _engine

Registry = fdtest.load("Server.EventRegistry")
ServerChestLoot = fdtest.load("Server.ChestLoot")
Rules = fdtest.load("Shared.Rules.ChestLoot")
Data = fdtest.load("Shared.Data.ChestLoot")
SelfTest = fdtest.load("Server.Debug.McdkChestLootTest")


def _fresh():
    WORLD.__init__()
    SelfTest._run.clear()


def testEveryKnifeComesBackWithItsEnchantments():
    _fresh()
    for slot in list(range(6)) + [35]:
        WORLD.inventory[slot] = {"newItemName": "minecraft:stone", "newAuxValue": 0, "count": 5}
    result = SelfTest.mcdk_test_chest_knives()
    assert result["ok"] is True and result["slot"] == 34 and result["slotClearedAfter"] is True, result
    assert len(result["rows"]) == len(Data.KNIFE_ENCHANTS) + 1 == 11 and all(row["same"] and row["spawned"] for row in result["rows"]), result
    assert result["rows"][-1]["got"] == (((9, 5),), (("arris:backstabbing", 3),)), "最后一把两种附魔都带"
    refused = result["engineRefuses"]
    assert result["engineRefusesAll"] is True and [row["picked"] for row in refused] == [[(15, 5)], [(16, 1)], [(18, 3)]], refused
    assert all(row["spawned"] is False and row["name"] is None for row in refused), refused
    assert sorted(WORLD.inventory) == [0, 1, 2, 3, 4, 5, 35], "只动了那一个空格，用完清掉"


def testIfTheEngineStartsTakingDiggingEnchantmentsOnSwordsTheSelfTestSaysSo():
    # 引擎哪天放开了：引擎不认的那一段不过，提醒把效率、精准采集加回池里（时运照旧不加：JE 的刀明确不许）
    _fresh()
    WORLD.diggingOnSwords = True
    result = SelfTest.mcdk_test_chest_knives()
    assert result["ok"] is False and result["engineRefusesAll"] is False, result
    assert all(row["same"] for row in result["rows"]) and all(row["spawned"] for row in result["engineRefuses"]), result
    assert result["slotClearedAfter"] is True and not WORLD.inventory, "发出来了也清掉"


def testAnEngineThatDropsModEnchantDataIsCaught():
    _fresh()
    WORLD.dropMod = True
    result = SelfTest.mcdk_test_chest_knives()
    failed = [row["picked"] for row in result["rows"] if not row["same"]]
    assert result["ok"] is False and failed == [[("arris:backstabbing", 3)], [(9, 5), ("arris:backstabbing", 3)]], failed


def testAFullInventoryIsLeftAlone():
    _fresh()
    for slot in range(36):
        WORLD.inventory[slot] = {"newItemName": "minecraft:stone", "newAuxValue": 0, "count": 1}
    result = SelfTest.mcdk_test_chest_knives()
    assert result["ok"] is False and result["error"] and len(WORLD.inventory) == 36


def testTheFillPathFindsEveryAppendedThingAndTheKnifeEnchantments():
    _fresh()
    started = SelfTest.mcdk_test_chest_fill_start()
    assert started["ok"] is True and started["lootTableSet"] is True, started
    assert ServerChestLoot.rollTable is SelfTest._rollForTheTest, "start 到 collect 之间掷骰换成自检那一层"
    collected = SelfTest.mcdk_test_chest_fill_collect()
    assert collected["ok"] is True and all(collected["checks"].values()) and collected["not_restored"] == [], collected
    assert any(name.endswith("_knife") and enchants[1] for name, _count, enchants in collected["handed"]), collected["handed"]
    assert ServerChestLoot.rollTable is Rules.rollTable, "rollTable 还原了"
    chest = (int(FOOT[0]) + SelfTest.CHEST_OFFSET[0], int(FOOT[1]), int(FOOT[2]) + SelfTest.CHEST_OFFSET[1])
    for pos in (chest, (chest[0], chest[1] - 1, chest[2])):
        assert WORLD.blocks[pos]["name"] == AIR and not WORLD.containers.get(pos), pos
    assert SelfTest.mcdk_test_chest_fill_collect()["error"] == "not started"


def testALostKnifeEnchantmentInTheChestIsCaught():
    _fresh()
    WORLD.dropMod = True
    SelfTest.mcdk_test_chest_fill_start()
    collected = SelfTest.mcdk_test_chest_fill_collect()
    assert collected["ok"] is False and collected["checks"]["knife_enchants_kept"] is False, collected
    assert collected["checks"]["every_appended_item_arrived"] is True and collected["checks"]["vanilla_items_kept"] is True, collected


def testTheChestAndTheHopperCellsComeBackByBlockStates():
    """那两格原来是置了 update_bit 的橡木树叶（undokit.Watch 在自检记下之前换上）：collect 以后按方块状态放回（SceneUndo）。"""
    _fresh()

    def put(pos, dim):
        WORLD.blocks[tuple(pos)] = {"name": undokit.LEAVES_NAME, "aux": undokit.LEAVES_AUX, "states": dict(undokit.LEAVES)}

    def read(pos, dim):
        block = WORLD.blocks.get(tuple(pos)) or {}
        return block.get("name", AIR), dict(block.get("states") or {})
    watch = undokit.Watch(fdtest.load("Server.Debug.SceneUndo"), (put, read))
    try:
        SelfTest.mcdk_test_chest_fill_start()
        SelfTest.mcdk_test_chest_fill_collect()
    finally:
        watch.close()
    assert len(watch.cells) == 2 and not watch.wrong(), watch.wrong()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
