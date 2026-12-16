# -*- coding: utf-8 -*-
# runner: both
"""蘑菇菌落放下以后是几龄的游戏内自检（Server/Debug/McdkColonyTest）离线跑一遍：不是测规则本身（那在 test_farm_server_glue.py、
test_farm_misc_rules.py），是保证自检代码没有拼写错误、返回里的字段名和判定对得上文件头写的。

假引擎照 3.10 实机量到的样子模拟 PlayerUseItemToPos：先发 ServerItemUseOnEvent（处理函数置 ret 就不放），
没拦下时把手里的方块物品放在点的那一面外面那一格（方块的缺省状态），再发 EntityPlaceBlockAfterServerEvent（fullName 是放下的方块）。
"""
from __future__ import print_function

import fdtest
import undokit
import farmengine

LEVEL = farmengine.Level()
ENGINE, _FX, _ITEMS, PLAYER = farmengine.install(LEVEL)
PLACEABLE = ("arris:brown_mushroom_colony", "arris:red_mushroom_colony", "minecraft:red_mushroom")
FOOT = (20.5, 64.0, 30.5)


class _Enum(object):
    class ItemPosType(object):
        CARRIED = 2


class _ServerApi(object):
    @staticmethod
    def GetPlayerList():
        return ["p1"]


def _setCarried(playerId, itemDict):
    LEVEL.hands[playerId] = dict(itemDict) if itemDict and itemDict.get("count", 0) > 0 else None
    return True


class _ActingBlockInfo(object):
    """CreateBlockInfo(玩家 id)：比 farmengine 的多一个 PlayerUseItemToPos；used 记下调了几次、发没发 ServerItemUseOnEvent。"""
    itemUseOn = True

    def __init__(self, base, playerId):
        self.base, self.playerId = base, playerId

    def __getattr__(self, name):
        return getattr(self.base, name)

    def PlayerUseItemToPos(self, pos, posType, slotPos, facing):
        assert posType == 2 and slotPos == 0 and facing == 1, (posType, slotPos, facing)
        item = LEVEL.hands.get(self.playerId)
        ground = LEVEL.nameAt(pos)
        if _ActingBlockInfo.itemUseOn:
            args = {"itemDict": dict(item), "blockName": ground, "x": pos[0], "y": pos[1], "z": pos[2], "face": facing,
                    "dimensionId": 0, "entityId": self.playerId, "ret": False}
            Registry.dispatch("ServerItemUseOnEvent", args, ground)
            if args["ret"]:
                return True
        cell = (pos[0], pos[1] + 1, pos[2])
        if item["newItemName"] in PLACEABLE and LEVEL.nameAt(cell) == farmengine.AIR:
            LEVEL.put(cell, item["newItemName"])
            Registry.dispatch("EntityPlaceBlockAfterServerEvent",
                              {"fullName": item["newItemName"], "blockName": item["newItemName"], "auxData": 0, "x": cell[0], "y": cell[1],
                               "z": cell[2], "dimensionId": 0, "entityId": self.playerId, "face": facing}, item["newItemName"])
        return True


_baseInfo = ENGINE.compFactory.CreateBlockInfo
ENGINE.compFactory.CreateBlockInfo = lambda target: _ActingBlockInfo(_baseInfo(target), target) if target == "p1" else _baseInfo(target)
ENGINE.compFactory.CreatePos = lambda target: type("Pos", (object,), {"GetFootPos": staticmethod(lambda: FOOT)})()
ENGINE.compFactory.CreateDimension = lambda target: type("Dim", (object,), {"GetEntityDimensionId": staticmethod(lambda: 0)})()
ENGINE.serverApi = _ServerApi()
ENGINE.ItemPosType = _Enum.ItemPosType
ENGINE.SetCarriedItem = _setCarried
PLAYER.ResetPlayerUsedCD = lambda playerId: None

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")                       # 玩家拿蘑菇点沃土：ServerItemUseOnEvent 的处理函数在这里
SelfTest = fdtest.load("Server.Debug.McdkColonyTest")
Undo = fdtest.load("Server.Debug.SceneUndo")
BROWN, RED = "arris:brown_mushroom_colony", "arris:red_mushroom_colony"


def _fresh():
    LEVEL.__init__()
    LEVEL.hands["p1"] = {"newItemName": "minecraft:stick", "newAuxValue": 0, "count": 5}
    SelfTest._run.clear()
    _ActingBlockInfo.itemUseOn = True


def _cell(case):
    dx, dz = dict(SelfTest.CELLS)[case]
    return (int(FOOT[0]) + dx, int(FOOT[1]), int(FOOT[2]) + dz)


def testPlacedItemsAreFullGrownAndScriptPlacedOnesAreAgeZero():
    _fresh()
    started = SelfTest.mcdk_test_colony_start()
    assert started["ok"] is True and started["exercised"] is True, started
    assert started["seen"] == {"item_brown": {"name": BROWN, "growth": 7}, "item_red": {"name": RED, "growth": 7},
                               "place_colony": {"name": BROWN, "growth": 2}, "mushroom_on_rich_soil": {"name": RED, "growth": 2}}, started
    assert started["used"] == {"item_brown": True, "item_red": True, "mushroom_on_rich_soil": True}
    assert LEVEL.hands["p1"]["newItemName"] == "minecraft:stick", "手上的东西还原了"
    assert LEVEL.nameAt((_cell("item_brown")[0], 63, _cell("item_brown")[2])) == "minecraft:mycelium"
    assert LEVEL.nameAt((_cell("mushroom_on_rich_soil")[0], 63, _cell("mushroom_on_rich_soil")[2])) == "arris:rich_soil"
    collected = SelfTest.mcdk_test_colony_collect()
    assert collected["ok"] is True and collected["seen"] == started["seen"], collected
    for case, _offset in SelfTest.CELLS:
        cell = _cell(case)
        assert LEVEL.nameAt(cell) == farmengine.AIR and LEVEL.nameAt((cell[0], cell[1] - 1, cell[2])) == farmengine.AIR, case
    assert SelfTest.mcdk_test_colony_collect()["error"] == "not started"


def testAColonyLeftAtTheDefaultStateFails():
    # 放置事件里没改成满龄（改之前的样子）：自检要报出来
    _fresh()
    event = "EntityPlaceBlockAfterServerEvent"
    saved = Registry._handlers[event]
    Registry._handlers[event] = [entry for entry in saved if entry.ident[1] != "OnMushroomColonyPlaced"]
    try:
        started = SelfTest.mcdk_test_colony_start()
    finally:
        Registry._handlers[event] = saved
    assert started["ok"] is False and started["checks"]["item_brown_full_grown"] is False, started
    assert started["seen"]["item_red"] == {"name": RED, "growth": 0} and started["checks"]["place_colony_age_zero"] is True, started
    SelfTest.mcdk_test_colony_collect()


def testWhenTheEngineSkipsServerItemUseOnTheMushroomCaseIsOnlyReported():
    _fresh()
    _ActingBlockInfo.itemUseOn = False
    started = SelfTest.mcdk_test_colony_start()
    assert started["exercised"] is False and started["seen"]["mushroom_on_rich_soil"]["name"] == "minecraft:red_mushroom", started
    assert started["ok"] is True, "放下的是原版红蘑菇：这一项不算失败"
    SelfTest.mcdk_test_colony_collect()


def testTwoStartsInARowAreRefused():
    _fresh()
    SelfTest.mcdk_test_colony_start()
    assert SelfTest.mcdk_test_colony_start()["error"] == "already running"
    SelfTest.mcdk_test_colony_collect()


def testTheSceneIsPutBackByBlockStates():
    """场地里每一格原来是置了 update_bit 的橡木树叶（undokit.Watch 在自检记下它之前换上）：collect 以后按方块状态放回（SceneUndo），
    名字、方块状态都一样——按 (名字, aux) 放回会写成别的树叶。"""
    _fresh()
    watch = undokit.Watch(Undo, undokit.farmLevel(LEVEL))
    try:
        assert SelfTest.mcdk_test_colony_start()["ok"] is True
        collected = SelfTest.mcdk_test_colony_collect()
    finally:
        watch.close()
    assert collected["not_restored"] == [], collected["not_restored"]
    assert watch.cells and not watch.wrong(), watch.wrong()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
