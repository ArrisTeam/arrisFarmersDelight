# -*- coding: utf-8 -*-
# runner: both
"""炉灶点火 / 灭火换方块的游戏内自检（Server/Debug/McdkStoveFireTest：start 放炉灶摆东西、记引擎事件的先后并换方块，collect 核对、还原）离线整条跑一遍：
不是测换方块本身（那在 test_stove_fire.py），是保证自检代码没有拼写错误、记录的先后是对的、核对认得出东西丢了。
引擎事件的先后用 stovefirekit 的几种假引擎摆出来：同步 / 晚到 / 没有，方块实体当场在 / 晚建 / 一直不建。"""
from __future__ import print_function

import copy

import stovefirekit as F
import stovekit as K
from stovekit import fake

import prereq  # noqa: F401 - 前置包不在这个仓库里：旁边没有它就跳过（tests/prereq.py）
import dgtest
import linkkit

SELFTEST = F.potfake.load("Server.Debug.McdkStoveFireTest")
POS = (25, 64, 25)                           # 玩家 a 在 (10.5, 64, 8.5)：+x 15 / +z 17 之前取整是 (10, 64, 8) -> (25, 64, 25)
LIT, UNLIT = F.LIT, F.UNLIT


def _tick(blockName, seconds=0.3):
    """自检放的那座炉灶（不在 stovekit 的 STOVE 位置）的方块实体 tick 走一遍真分发。"""
    fake.world.time += seconds
    args = {"dimension": 0, "posX": POS[0], "posY": POS[1], "posZ": POS[2], "blockName": blockName}
    F.EventRegistry.dispatch("ServerBlockEntityTickEvent", args, blockName)


def _run(events="sync", entity="now", toUnlit=True, tick=True, viaApi=False):
    F.setup(events="sync", entity="now", swapMode={"events": events, "entity": entity}, look=False)     # 自检自己摆炉灶时引擎是好的，换方块时才是要试的先后
    F.StoveSwap._swaps.clear()
    started = SELFTEST.mcdk_test_stove_swap_start(toUnlit, viaApi)
    F.flush()
    if tick and started.get("ok"):
        for _ in range(3):
            _tick(UNLIT if toUnlit else LIT)
    return started, SELFTEST.mcdk_test_stove_swap_collect()


def _order(log):
    """log 里的事件分成 swap 返回之前（同步到的）和之后（晚到的）两截。"""
    index = log.index(("swap_returned",))
    return log[:index], log[index + 1:]


def testTheSelfTestRunsStartToCollectAndAllChecksPassWhenTheEngineIsKind():
    started, collected = _run("sync", "now")
    assert started["ok"] is True and started["from"] == LIT and started["to"] == UNLIT and started["pos"] == POS, started
    assert started["block_now"] == UNLIT and started["entity_there_right_after"] is True and started["direction_right_after"] == 2, started
    assert started["data_pending_right_after"] is False, "事件同步到、方块实体当场在：数据当场写进去了"
    assert collected["ok"] is True and all(collected["checks"].values()) and collected["block"] == UNLIT, collected
    assert collected["removal_events_claimed"] == [True], "旧方块的移除事件来了、被当成换方块挡住"
    assert fake.world.blocks[(0, POS)] == "minecraft:air" and F.groundItems() == [], "还原干净，没有东西掉到地上"


def testTheCellComesBackByBlockStates():
    """自检摆炉灶的那一格原来是置了 update_bit 的橡木树叶（undokit.Watch 在自检记下之前换上）：collect 按方块状态放回（SceneUndo），
    原来一律换成空气。"""
    import undokit

    def put(pos, dim):
        fake.world.blocks[(dim, tuple(pos))] = undokit.LEAVES_NAME
        fake.states[(dim, tuple(pos))] = dict(undokit.LEAVES)

    def read(pos, dim):
        return fake.world.blocks.get((dim, tuple(pos)), "minecraft:air"), dict(fake.states.get((dim, tuple(pos))) or {})
    watch = undokit.Watch(F.potfake.load("Server.Debug.SceneUndo"), (put, read))
    try:
        started, collected = _run("sync", "now")
    finally:
        watch.close()
    assert started["ok"] and collected["not_restored"] == [], collected.get("not_restored")
    assert len(watch.cells) == 1 and not watch.wrong(), watch.wrong()


def testTheLogShowsWhetherTheEventsCameBeforeOrAfterTheSwapReturned():
    started, collected = _run("sync", "now")
    before, after = _order(started["log"])
    assert ("claims", LIT, True) in before and ("apply", True) in before and after == [], started["log"]
    started, collected = _run("late", "now")
    before, after = _order(started["log"])
    assert ("apply", True) in before and not [entry for entry in before if entry[0] == "claims"], "当场写进去了，移除事件还没来"
    assert ("claims", LIT, True) in collected["log"][len(before) + 1:], "晚到的移除事件也被挡住"
    assert collected["ok"] is True, collected


def testTheDataWaitsWhenTheNewBlockEntityIsLateAndTheEventOrTheTickWritesIt():
    for events in ("sync", "late"):
        started, collected = _run(events, "later")
        assert started["entity_there_right_after"] is (events == "sync") and collected["ok"] is True, (events, started, collected)
        assert started["data_pending_right_after"] is (events == "late"), (events, started)
    started, collected = _run("silent", "now")
    assert started["data_pending_right_after"] is False and collected["ok"] is True and ("claims", LIT, True) not in collected["log"]


def testTheReverseDirectionLightsAnUnlitStove():
    started, collected = _run("sync", "now", toUnlit=False)
    assert started["from"] == UNLIT and started["to"] == LIT and started["block_now"] == LIT, started
    assert collected["ok"] is True and collected["block"] == LIT and collected["removal_events_claimed"] == [True], collected


def testTheSelfTestCanSwapThroughTheExtensionApiToo():
    """viaApi：经新联动接口 ext.devices.replaceStove 换（游戏里 Server/DeviceApi 交进门面的就是 DeviceStove.replace），回答记在 api_answer；
    没走接口的 api_answer 是 None。几种事件先后照样核得过。"""
    Devices = K.fdtest.load("Api.ExtensionApi.Devices")
    Devices.provide(replaceStove=F.potfake.load("Server.DeviceStove").replace)
    try:
        for events, entity in (("sync", "now"), ("late", "later")):
            for toUnlit in (True, False):
                started, collected = _run(events, entity, toUnlit=toUnlit, viaApi=True)
                where = (events, entity, toUnlit)
                assert started["ok"] is True and started["api_answer"] == {"ok": True, "error": None}, (where, started)
                assert collected["ok"] is True and collected["block"] == (UNLIT if toUnlit else LIT), (where, collected)
        assert _run("sync", "now")[0]["api_answer"] is None
    finally:
        Devices.withdraw()


def testTheCollectSaysNotOkWhenTheFoodIsLost():
    """新方块实体一直不来：数据只能等着（再过 5 秒丢在地上），collect 不能说 ok。"""
    started, collected = _run("silent", "never", tick=False)
    assert started["ok"] is True and started["entity_there_right_after"] is False and started["data_pending_right_after"] is True, started
    assert collected["ok"] is False and collected["checks"]["items_all_there_and_in_place"] is False, collected


def testTheHandLaidFlagIsKeptWhileTheStationIsOn():
    started, collected = _run("sync", "now")
    assert collected["stove_station_on"] is True and collected["checks"]["hand_laid_flag_as_expected"] is True, collected
    assert collected["by_hand"][2] == 1 and collected["by_hand"][0] == 0, collected


def testWithTheStationOffTheHandLaidPieceIsHandedBackToFarmersDelight():
    """没装前置包（或配置把炉灶站点关了）：HandsOnOptions.stove() 为假，换方块把 handGrill 带过去了，之后炉灶的那一步 tick
    照 HoD 的 StoveCooking.tick（!HandsOnConfig.stove()）把手放的交回 FD 原样烤（HandGrill.handOver）：byHand[2] 清成 0、2 号的 cookTimer 是正数。
    2026-12-10 主会话实机：不带前置包的游戏里原来的"标记还在"每次都是假，是这一步，不是换方块丢了东西。"""
    for toUnlit in (True, False):
        with linkkit.Modes(linkkit.Mode.STANDALONE):
            started, collected = _run("sync", "now", toUnlit=toUnlit)
        assert collected["stove_station_on"] is False and collected["ok"] is True, (toUnlit, collected)
        assert collected["checks"]["hand_laid_flag_as_expected"] is True and collected["by_hand"][2] == 0, (toUnlit, collected)
        assert collected["slot_2_cook_timer"] > 0, (toUnlit, collected)
    with linkkit.Modes(linkkit.Mode.STANDALONE):
        started, collected = _run("sync", "now", tick=False)            # 还没 tick 过：标记还在，站点关着时就不对
    assert collected["checks"]["hand_laid_flag_as_expected"] is False and collected["ok"] is False, collected


def testTheHooksAreTakenOffAgainAndTheStartRefusesToRunTwice():
    originals = (F.StoveSwap.claims, F.StoveSwap.apply)
    started, collected = _run("sync", "now")
    assert (F.StoveSwap.claims, F.StoveSwap.apply) == originals, "套的记录用完还原了"
    F.setup(look=False)
    assert SELFTEST.mcdk_test_stove_swap_start()["ok"] is True
    again = SELFTEST.mcdk_test_stove_swap_start()
    assert again["ok"] is False and again["error"] == "already running"
    assert SELFTEST.mcdk_test_stove_swap_collect()["ok"] is True
    assert SELFTEST.mcdk_test_stove_swap_collect() == {"case": "stove_swap_collect", "ok": False, "error": "not started"}


if __name__ == "__main__":
    raise SystemExit(dgtest.run(globals()))
