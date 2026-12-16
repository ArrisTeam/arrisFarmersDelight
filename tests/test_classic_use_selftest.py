# -*- coding: utf-8 -*-
# runner: both
"""经典玩法右键煎锅 / 砧板的游戏内自检（Server/Debug/McdkClassicUseTest）里 board 那一项离线跑一遍：不是测砧板本身（那在 test_classic_cutting_board.py），
是保证自检摆的场景分得出"进背包"和"塞进主手"、在生存模式下点（JE 创造模式空手取回不给东西）、量完把游戏模式、快捷栏第 0 / 4 格、选中的格子放回去。
2026-12-09 主会话实机：创造模式下这一项读到"板空了、背包没多东西"判不过；生存模式那次选中的是第 0 格，5 个卷心菜进了第 0 格（第一个空格，和 JE 一样），
落在手上，老的判据 not hand 又判不过。
假引擎：玩家有 36 格背包和选中的格子；SpawnItemToPlayerInv 先叠到同种没满的格子上（JE 的 Inventory.add；引擎这一步没量过）、
叠不上放第一个空格（2026-12-09 实机：放进第一个空格）；
PlayerUseItemToPos 点到砧板就照引擎那样发方块使用事件给真的 Server/CuttingBoard（这一下走经典玩法的空手取回），点到别的什么都不做。
"""
from __future__ import print_function

import sys

import fakeengine
import fdtest
import undokit
import skilletkit
from skilletkit import ItemPos

world = fakeengine.install()
skilletkit.extend(world)
_engine = sys.modules[fakeengine.ENGINE_MODULE]
# 主手 = 选中的那一格（fakeengine 的 GetCarriedItem / SetCarriedItem 不分格子）；要在导入玩法模块之前换，它们导入时取名字
_engine.GetCarriedItem = lambda playerId, getUserData=False: world.comp("Item", playerId).GetPlayerItem(ItemPos.CARRIED, 0, getUserData)
_engine.SetCarriedItem = lambda playerId, item: world.comp("Item", playerId).SetEntityItem(ItemPos.CARRIED, item, 0)
INVENTORIES = {}                             # 玩家 -> {"slots": [36 格], "selected": 格号}
BOARD, CABBAGE, APPLE = "arris:cutting_board", "arris:cabbage", "minecraft:apple"


def _stack(name, count):
    return {"newItemName": name, "newAuxValue": 0, "count": count}


def _install():
    baseItem, basePlayer, baseGame, baseBlockInfo = world._Item, world._Player, world._Game, world._BlockInfo

    def _Item(target):
        methods = dict(baseItem(target))
        inventory = INVENTORIES.get(target)
        if inventory is None:
            return methods
        slots = inventory["slots"]

        def put(slot, item):
            slots[slot] = dict(item) if item and item.get("count", 0) > 0 else None
            return True

        def getPlayerItem(posType, slot, getUserData=False):
            stack = slots[inventory["selected"] if posType == ItemPos.CARRIED else slot]
            return dict(stack) if stack else None

        def setEntityItem(posType, item, slot):
            return put(inventory["selected"] if posType == ItemPos.CARRIED else slot, item)

        def spawnToInv(item, playerId, slot=-1):
            same = [index for index, stack in enumerate(slots) if stack and stack["newItemName"] == item["newItemName"] and stack["count"] < 64]
            free = [index for index, stack in enumerate(slots) if not stack]
            if same:
                slots[same[0]]["count"] += item["count"]
            elif free:
                put(free[0], item)
            else:
                return False
            return True

        def setAll(items):
            for (posType, slot), item in items.items():
                put(slot, item)
            return dict((key, True) for key in items)

        methods.update(GetPlayerItem=getPlayerItem, SetEntityItem=setEntityItem, SpawnItemToPlayerInv=spawnToInv,
                       GetPlayerAllItems=lambda posType, getUserData=False: [dict(stack) if stack else None for stack in slots],
                       SetInvItemNum=lambda slot, count: put(slot, dict(slots[slot], count=count) if slots[slot] else None),
                       SetPlayerAllItems=setAll, GetSelectSlotId=lambda: inventory["selected"])
        return methods

    def _Player(target):
        methods = dict(basePlayer(target))
        methods["SetPlayerGameType"] = lambda mode: world.players[target].__setitem__("creative", mode == 1) or True
        methods["ChangeSelectSlot"] = lambda slot: INVENTORIES[target].__setitem__("selected", slot) or True
        return methods

    def _Game(target):
        methods = dict(baseGame(target))
        methods["GetEntitiesInSquareArea"] = lambda entityId, start, end, dim=0: []
        return methods

    def _BlockInfo(target):
        methods = dict(baseBlockInfo(target))
        setSkillet = methods["SetBlockNew"]

        def setBlockNew(pos, blockDict, handling=0, dim=fakeengine.DIMENSION, *rest):
            setSkillet(pos, blockDict, handling, dim)
            block = world.blocks[(dim,) + tuple(pos)]
            block["aux"] = blockDict.get("aux", 0)
            if blockDict["name"] == BOARD:
                block["data"] = skilletkit.EngineData()
            return True

        def useItemToPos(pos, posType, slot, face):
            if world.blockName(pos[0], pos[1], pos[2]) == BOARD:
                Board.OnServerCuttingBoardBlockUse({"x": pos[0], "y": pos[1], "z": pos[2], "dimensionId": 0, "playerId": target, "cancel": False})
            return False                                     # 2026-12-09 实机：经典玩法这几下 PlayerUseItemToPos 都回 False

        methods.update(SetBlockNew=setBlockNew, PlayerUseItemToPos=useItemToPos)
        return methods

    world._Item, world._Player, world._Game, world._BlockInfo = _Item, _Player, _Game, _BlockInfo


_install()
Board = fdtest.load("Server.CuttingBoard")
T = fdtest.load("Server.Debug.McdkClassicUseTest")
Undo = fdtest.load("Server.Debug.SceneUndo")


def _setUp(creative, selected):
    world.reset()
    T._run.clear()
    world.addPlayer("p1", creative=creative, pos=(0.5, 64.0, 0.5))
    slots = [None] * 36
    slots[0], slots[4], slots[7] = _stack(APPLE, 3), _stack("minecraft:bread", 2), _stack("minecraft:stick", 1)
    INVENTORIES["p1"] = {"slots": slots, "selected": selected}
    return slots


def _run():
    assert T.mcdk_test_classic_use_start()["ok"]
    used = T.mcdk_test_classic_use_use()
    world.runTimers()                                        # 交互冷却
    return used, T.mcdk_test_classic_use_collect()


def testTheBoardIsTakenBackInSurvivalIntoTheFirstFreeSlotNotTheEmptyHand():
    slots = _setUp(creative=True, selected=7)
    used, collected = _run()
    assert used["mode_at_use"] == 0 and used["board_slot"] == 4, used
    board = collected["cases"]["board"]
    assert board["ok"] and board["slots"] == [(0, 5)] and not board["hand"] and not board["left"], board
    restored = collected["restored"]
    assert collected["not_restored"] == [], collected["not_restored"]
    assert restored["mode"] == [1, 1] and restored["select"] == [7, 7], restored
    assert restored["slots"] == {0: [APPLE, APPLE], 4: ["minecraft:bread", "minecraft:bread"]}, restored
    assert slots[0] == _stack(APPLE, 3) and slots[4] == _stack("minecraft:bread", 2), "第 0 格的卷心菜清掉、原来的苹果放回去"
    assert slots[7] == _stack("minecraft:stick", 1) and world.players["p1"]["creative"], "手上的东西、创造模式都放回去"


def testCabbagesThatLandInTheHandAreNotTakenForTheInventory():
    _setUp(creative=False, selected=7)
    original = T._boardScene

    def fullBefore(playerId):
        original(playerId)
        for slot in range(4):                                # 第 0 ~ 3 格占满：第一个空格就是选中的第 4 格
            INVENTORIES[playerId]["slots"][slot] = _stack(APPLE, 64)

    T._boardScene = fullBefore
    try:
        _used, collected = _run()
    finally:
        T._boardScene = original
    board = collected["cases"]["board"]
    assert not board["ok"] and board["hand"] and board["hand"]["newItemName"] == CABBAGE, board
    assert not world.players["p1"]["creative"], "原来是生存模式：还原成生存"


def testTheSceneIsPutBackByBlockStates():
    """场地里每一格原来是置了 update_bit 的橡木树叶（undokit.Watch 在自检记下它之前换上）：collect 以后按方块状态放回（SceneUndo），
    名字、方块状态都一样——按 (名字, aux) 放回会写成别的树叶。"""
    _setUp(creative=True, selected=7)
    watch = undokit.Watch(Undo, undokit.fakeWorld(world))
    try:
        _run()
    finally:
        watch.close()
    assert watch.cells and not watch.wrong(), watch.wrong()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
