# -*- coding: utf-8 -*-
# runner: both
"""砧板的结算顺序（审计 2026-12-16 第 3、4、5、6、11 条的回归）：玩家右键和设备接口共用的那一步（Server/BoardStock）先结算、再表现。

- 先改板上的数据，再扣玩家手里的 / 给玩家；手里的没写成（引擎的 SetEntityItem 返回 False）就把板改回去（Helpers/Settle）：不能板上有了、手里的还在；
- 声音、碎屑、广播出错（注入异常）不影响结算：板上的、手里的、产物都已经对上，设备接口照样回 ok；
- 玩家切一件：先扣板上的、磨刀，再弹产物，最后碎屑和声音；刀没磨上（写不回手里）板也改回去、不弹产物；
- 设备接口切一件：这一刀的磨损在改板之前算好，耐久写错的在门面就挡掉（bad_args）；
- 剩 0 耐久的刀放上板、取回来耐久 0 还在，下一刀照样掉 1 点（不会变成永远用不坏的刀）。
引擎是 deviceskit（fakeengine + skilletkit）里的假的，故障注入用 deviceskit.refusingHand / failingCalls / patched。
"""
from __future__ import print_function

import sys

import fdtest
import deviceskit as K
from deviceskit import MAID, POS, devices, item, world

Board = fdtest.load("Server.CuttingBoard")
CABBAGE, LEAF, KNIFE = "arris:cabbage", "arris:cabbage_leaf", "arris:iron_knife"
ARGS = {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p1", "cancel": False}


def _player(hand=None, creative=False):
    world.addPlayer("p1", hand=dict(hand) if hand else None, creative=creative, pos=(10.5, 64.0, 8.5))
    return world.players["p1"]


def _click():
    world.runTimers()                       # 交互冷却到点
    Board.OnServerCuttingBoardBlockUse(dict(ARGS))


def _board(data):
    stack = data["cuttingDict"]
    return (stack["newItemName"], stack["count"]) if stack else None


def _hand():
    hand = world.players["p1"]["hand"]
    return (hand["newItemName"], hand["count"]) if hand else None


def testAPlayerPlacingKeepsTheBoardWhenTheHandCannotBeWritten():
    K.reset()
    data = K.placeBoard()
    _player(item(CABBAGE, 3))
    with K.refusingHand():
        _click()
    assert _board(data) is None and data["isItemCarved"] is None, "手里的没扣成：板改回去"
    assert _hand() == (CABBAGE, 3) and world.sounds == [] and K.published("board") == [], "没放成：不响、不广播"
    _click()
    assert _board(data) == (CABBAGE, 3) and _hand() is None, "正常时照旧放上去"


def testAPlayerPlacingSettlesEvenWhenTheSoundAndTheBroadcastFail():
    K.reset()
    data = K.placeBoard()
    _player(item(CABBAGE, 3))
    with K.failingCalls("OnPlaySound", "OnBlockItems"):
        _click()
    assert _board(data) == (CABBAGE, 3) and _hand() is None, "声音、广播出错：东西照样结算（板上有了、手里扣了）"


def testTakingOffWithAnEmptyHandKeepsTheBoardWhenNothingCanBeGiven():
    K.reset()
    data = K.placeBoard(board=item(CABBAGE, 2))
    player = _player()
    player["pos"] = None                    # 读不到玩家的位置：背包放不下时也掉不出来
    base = world._Item

    def full(target):
        methods = dict(base(target))
        methods["SpawnItemToPlayerInv"] = lambda itemDict, playerId: False
        return methods
    with K.patched(world, "_Item", full):
        _click()
    assert _board(data) == (CABBAGE, 2) and world.spawned == [] and world.sounds == [], "给不出去：板上的还回去，不响"
    player["pos"] = (10.5, 64.0, 8.5)
    with K.failingCalls("OnPlaySound", "OnBlockItems"):
        _click()
    assert _board(data) is None and [(i["newItemName"], i["count"]) for i in player["given"]] == [(CABBAGE, 2)], "广播出错：东西照样给到"


def testCarvingAToolKeepsTheBoardEmptyWhenTheHandCannotBeCleared():
    K.reset()
    data = K.placeBoard()
    _player(item(KNIFE, 1, durability=100))
    world.sneaking.add("p1")
    with K.refusingHand():
        assert Board.carve("p1", POS, 0) is False
    assert _board(data) is None and data["isItemCarved"] is None and _hand() == (KNIFE, 1), "手里的刀没清掉：板上不插"
    world.runTimers()
    assert Board.carve("p1", POS, 0) is True and _board(data) == (KNIFE, 1) and data["isItemCarved"] == 1 and _hand() is None


def testAPlayerCutSettlesBeforeTheCrumbsAndTheSound():
    """第 5 条：碎屑广播出错时，原来是产物已经掉出来、板上的没扣、刀没磨；现在先扣板上的、磨刀，再弹产物，碎屑出错不打断。"""
    K.reset()
    data = K.placeBoard(board=item(CABBAGE, 2))
    _player(item(KNIFE, 1, durability=100))
    with K.failingCalls("PlayCrumbs", "OnPlaySound", "OnBlockItems"):
        _click()
    assert _board(data) == (CABBAGE, 1) and world.players["p1"]["hand"]["durability"] == 99, "板上少一件、刀磨了一点"
    assert world.spawnedNames() == [(LEAF, 2)], "产物弹出来了，只弹一次"
    _click()
    assert _board(data) is None and world.spawnedNames() == [(LEAF, 2), (LEAF, 2)]


def testAPlayerCutIsUndoneWhenTheKnifeCannotBeWornDown():
    K.reset()
    data = K.placeBoard(board=item(CABBAGE, 2))
    _player(item(KNIFE, 1, durability=100))
    with K.refusingHand():
        _click()
    assert _board(data) == (CABBAGE, 2) and world.spawned == [] and world.players["p1"]["hand"]["durability"] == 100, \
        "刀写不回手里：板改回去、不弹产物"
    assert [call for call in world.calls if call[1] == "PlayCrumbs"] == [] and world.sounds == []


def testAPlayerCutKeepsGoingWhenTheRemainingTipFails():
    K.reset()
    data = K.placeBoard(board=item(CABBAGE, 3))
    _player(item(KNIFE, 1, durability=100))

    def broken(*args):
        raise RuntimeError("注入：提示发不出去")
    K.Settle._reported.clear()
    with K.patched(Board, "ShowTip", broken):
        _click()
    assert _board(data) == (CABBAGE, 2) and world.spawnedNames() == [(LEAF, 2)]


def testTheDeviceSettlesEvenWhenTheShowFails():
    """第 3 条：设备接口的放上去 / 取下来 / 切一件，声音、碎屑、广播出错时照样回 ok，板上的和回答对得上（原来回 internal、moved 0，板上却收了）。"""
    K.reset()
    data = K.placeBoard()
    with K.failingCalls("OnPlaySound", "OnBlockItems", "PlayCrumbs"):
        put = devices.insert(MAID, POS, 0, "board.item", item=item(CABBAGE, 3), count=3)
        cut = devices.operate(MAID, POS, 0, "board.cut", item=item(KNIFE, 1, durability=10))
        took = devices.extract(MAID, POS, 0, "board.item", count=1)
    assert put["ok"] and put["moved"] == 3 and put["error"] is None, put
    assert cut["ok"] and [(i["newItemName"], i["count"]) for i in cut["items"]] == [(LEAF, 2)] and cut["toolDamage"] == 1, cut
    assert took["ok"] and took["moved"] == 1 and _board(data) == (CABBAGE, 1), took


def testAShowFailureIsPrintedOnceWithItsStack():
    K.reset()
    K.placeBoard()
    with K.failingCalls("OnBlockItems"):
        with _Capture() as out:
            devices.insert(MAID, POS, 0, "board.item", item=item(CABBAGE, 1))
            devices.insert(MAID, POS, 0, "board.item", item=item(CABBAGE, 1))
    text = out.text()
    assert text.count("[arrisFarmersDelight]") == 1 and text.count("Traceback") == 1 and u"砧板放上去的广播" in _unicode(text), text


def testTheDeviceCutWorksOutTheWearBeforeTouchingTheBoard():
    """第 6 条：耐久写错（"?"）的刀在门面就是 bad_args，板上的不少；算磨损时出错（读物品信息抛了）板上的也不少。"""
    K.reset()
    data = K.placeBoard(board=item(CABBAGE, 2))
    for tool in (item(KNIFE, 1, durability="?"), item(KNIFE, 1, durability=1.5), item(KNIFE, 1, enchantData=[(17, "3")]),
                 item(KNIFE, 1, enchantData=[17, 3]), item(KNIFE, 1, modEnchantData=[(5, 1)])):
        answer = devices.operate(MAID, POS, 0, "board.cut", item=tool)
        assert answer["error"] == "bad_args" and _board(data) == (CABBAGE, 2), (tool, answer)
    base = world._Item

    def broken(target):
        methods = dict(base(target))
        known = methods["GetItemBasicInfo"]

        def info(name, *aux):
            if aux:                                         # 带 aux 问的只有这一刀的磨损（_wear）；认工具类型只给名字
                raise RuntimeError("注入：物品信息读不到")
            return known(name)
        methods["GetItemBasicInfo"] = info
        return methods
    with K.patched(world, "_Item", broken):
        with _Capture():
            answer = devices.operate(MAID, POS, 0, "board.cut", item=item(KNIFE, 1, durability=5))
    assert answer["error"] == "internal" and _board(data) == (CABBAGE, 2) and world.calls == [], "算磨损出错：板上什么都没少"


def testAKnifeLeftWithZeroDurabilityKeepsItAndBreaksOnTheNextCut():
    """第 11 条：剩 0 耐久的刀插上板、再取下来，耐久 0 还在；拿它切一件报 toolDamage 1（降到 0 以下就碎了），原来取回来没有耐久、下一刀报 0。"""
    K.reset()
    data = K.placeBoard()
    _player(item(KNIFE, 1, durability=0))
    assert Board.carve("p1", POS, 0) is True and data["cuttingDict"]["durability"] == 0
    answer = devices.extract(MAID, POS, 0, "board.item")
    knife = answer["items"][0]
    assert knife["durability"] == 0, answer
    K.placeBoard(board=item(CABBAGE, 2))
    assert devices.operate(MAID, POS, 0, "board.cut", item=knife)["toolDamage"] == 1


def _unicode(text):
    return text.decode("utf-8") if isinstance(text, bytes) else text


class _Capture(object):
    def __init__(self):
        self.parts = []
        self.saved = None

    def write(self, text):
        self.parts.append(text if isinstance(text, str) else text.encode("utf-8"))

    def flush(self):
        pass

    def __enter__(self):
        self.saved = (sys.stdout, sys.stderr)
        sys.stdout = sys.stderr = self
        return self

    def __exit__(self, *exc):
        sys.stdout, sys.stderr = self.saved
        return False

    def text(self):
        return "".join(self.parts)


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
