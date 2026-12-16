# -*- coding: utf-8 -*-
# runner: both
"""经典砧板碎片的游戏内自检（Server/Debug/McdkBoardCrumbsTest）离线跑一遍：摆的场景在假引擎里真的走到 Server/CuttingBoard 切下一件、发出那一阵，
和自检的期望（expected）一字不差、板上剩 1 个；collect 清掉板上剩下的、把场地和手上的东西放回去——期望写错了，游戏里报"没过"的是自检自己。
碎片本身（起点、个数、初速、粒子文件）在 test_board_crumbs.py。假引擎：PlayerUseItemToPos 点到砧板就照引擎那样发方块使用事件给真的
Server/CuttingBoard（同 test_classic_use_selftest），返回 False。
"""
from __future__ import print_function

import fakeengine
import fdtest
import undokit
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
BOARD, CABBAGE, KNIFE = "arris:cutting_board", "arris:cabbage", "arris:iron_knife"
TYPES = {KNIFE: "sword"}
_uses = []                                   # PlayerUseItemToPos 收到的 (格子, 手里的东西)


def _install():
    """板要问工具类型（fakeengine 的物品一律是 food）；拆砧板会建方块实体数据；附近的掉落物一律没有。"""
    baseItem, baseGame, baseBlockInfo = world._Item, world._Game, world._BlockInfo

    def _Item(target):
        methods = dict(baseItem(target))
        methods["GetItemBasicInfo"] = lambda name, aux=0: {"itemType": TYPES.get(name, "food"), "maxDurability": 0, "maxStackSize": 64}
        return methods

    def _Game(target):
        methods = dict(baseGame(target))
        methods["GetEntitiesInSquareArea"] = lambda entityId, start, end, dim=0: []
        return methods

    def _BlockInfo(target):
        methods = dict(baseBlockInfo(target))
        setBlock = methods["SetBlockNew"]

        def setBlockNew(pos, blockDict, handling=0, dim=fakeengine.DIMENSION, *rest):
            setBlock(pos, blockDict, handling, dim)
            block = world.blocks[(dim,) + tuple(pos)]
            block["aux"] = blockDict.get("aux", 0)
            if blockDict["name"] == BOARD:
                block["data"] = skilletkit.EngineData()
            return True

        def useItemToPos(pos, posType, slot, face):
            hand = world.players[target]["hand"]
            _uses.append((tuple(pos), hand["newItemName"] if hand else None))
            if world.blockName(pos[0], pos[1], pos[2]) == BOARD:
                Board.OnServerCuttingBoardBlockUse({"x": pos[0], "y": pos[1], "z": pos[2], "dimensionId": 0, "playerId": target, "cancel": False})
            return False

        methods.update(SetBlockNew=setBlockNew, PlayerUseItemToPos=useItemToPos)
        return methods

    world._Item, world._Game, world._BlockInfo = _Item, _Game, _BlockInfo


_install()
Board = fdtest.load("Server.CuttingBoard")
T = fdtest.load("Server.Debug.McdkBoardCrumbsTest")
Undo = fdtest.load("Server.Debug.SceneUndo")
ItemCrumbs = fdtest.load("Shared.Rules.ItemCrumbs")
HAND = {"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 3}


def _setUp():
    world.reset()
    T._run.clear()
    del _uses[:]
    world.addPlayer("p1", hand=dict(HAND), creative=True, pos=(0.5, 64.0, 0.5))


def testTheSelfTestCutsOneCabbageAndRecordsExactlyTheBurstItExpects():
    _setUp()
    started = T.mcdk_test_board_crumbs_start()
    assert started["ok"] and started["pos"] == (0, 64, -16), started
    pos = started["pos"]
    assert world.blockName(0, 63, -16) == "minecraft:stone" and world.blocks[(0, 0, 64, -16)]["data"]["cuttingDict"]["count"] == 2
    used = T.mcdk_test_board_crumbs_use()
    assert _uses == [(pos, KNIFE)], "拿铁刀点砧板那一格"
    assert used["ok"] and used["sent"] == [T.expected(pos, 0)] and used["left"] == 1, used
    assert [call[2] for call in world.calls if call[1] == "PlayCrumbs"] == [{"dimensionId": 0, "blockPos": pos, "itemName": CABBAGE}], \
        "记账的时候照样发给客户端"
    client = used["client"]
    assert client["particle"] == "arris:item_crumbs" and client["at"] == (0.5, 64.2, -15.5)
    assert client["variables"] == dict(ItemCrumbs.emitterVariables(ItemCrumbs.BOARD, T.FoodColors[CABBAGE]))
    world.runTimers()
    puffed = T.mcdk_test_board_crumbs_puff()
    assert puffed["ok"] and len([call for call in world.calls if call[1] == "PlayCrumbs"]) == 2, "puff 原样再发一遍"
    assert T.mcdk_test_board_crumbs_use()["error"] == "already used"


def testCollectEmptiesTheBoardBeforeTakingItAwayAndGivesTheHandBack():
    _setUp()
    T.mcdk_test_board_crumbs_start()
    T.mcdk_test_board_crumbs_use()
    world.runTimers()
    board = world.blocks[(0, 0, 64, -16)]["data"]
    collected = T.mcdk_test_board_crumbs_collect()
    assert collected["ok"] and collected["not_restored"] == [], collected
    assert board["cuttingDict"] is None, "剩下的那个卷心菜先清掉：拆板时不撒出来"
    assert world.blockName(0, 64, -16) == "minecraft:air" and world.blockName(0, 63, -16) == "minecraft:air", "场地放回原来的空气"
    assert world.players["p1"]["hand"] == HAND, "手上原来的东西放回去"
    assert T.mcdk_test_board_crumbs_collect()["error"] == "not started"


def testTheSelfTestIsStillLooseWithoutAScene():
    _setUp()
    assert T.mcdk_test_board_crumbs_use()["ok"] is False and T.mcdk_test_board_crumbs_puff()["ok"] is False
    assert T.mcdk_test_board_crumbs_collect()["error"] == "not started"


def testTheSceneIsPutBackByBlockStates():
    """场地里每一格原来是置了 update_bit 的橡木树叶（undokit.Watch 在自检记下它之前换上）：collect 以后按方块状态放回（SceneUndo），
    名字、方块状态都一样——按 (名字, aux) 放回会写成别的树叶。"""
    _setUp()
    watch = undokit.Watch(Undo, undokit.fakeWorld(world))
    try:
        assert T.mcdk_test_board_crumbs_start()["ok"]
        T.mcdk_test_board_crumbs_use()
        world.runTimers()
        assert T.mcdk_test_board_crumbs_collect()["ok"]
    finally:
        watch.close()
    assert watch.cells and not watch.wrong(), watch.wrong()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
