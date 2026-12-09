# -*- coding: utf-8 -*-
# runner: both
"""橱柜开 / 关报给服务端（客户端 Client/CabinetDoors.py；对照表 A-194、C-232）：箱子界面开、关的客户端事件（ClientChestOpenEvent / ClientChestCloseEvent，
2026-12-09 实机对橱柜、篮子都来，载荷 playerId、x、y、z、fullName、dimensionId）是橱柜（名单 ∪ farmersdelight:cabinets）就报开和坐标、关的时候报关；
篮子、原版箱子不报（JE 的篮子没有开 / 关声）。服务端怎么数人头、放声音见 tests/test_cabinet_doors.py。"""
from __future__ import print_function

import prereq  # noqa: F401 - 前置包不在这个仓库里：旁边没有它就跳过（tests/prereq.py）
import dgtest  # noqa: F401 - 把 diegesisBp 放进 sys.path（boardclient 要它）
import boardclient  # noqa: F401 - 假的 QuModLibs.Client 和客户端引擎
import fdtest

Doors = fdtest.load("Client.CabinetDoors")


def _run(events):
    """依次来几个事件 ("open", 方块名, 坐标) / ("close",)；返回报给服务端的调用。"""
    calls = []
    original = Doors.Call
    Doors.Call = lambda name, data=None: calls.append((name, data))
    Doors._opened["cabinet"] = False
    try:
        for event in events:
            if event[0] == "open":
                x, y, z = event[2]
                Doors.OnCabinetOpened({"playerId": "-1", "x": x, "y": y, "z": z, "fullName": event[1], "dimensionId": 0})
            else:
                Doors.OnCabinetClosed({})
    finally:
        Doors.Call = original
    return calls


def testOpeningAndClosingACabinetIsReportedWithItsPositionOnlyOnOpen():
    calls = _run([("open", "arris:oak_cabinet", (3, 64, -7)), ("close",)])
    assert calls == [("CabinetDoorReport", {"open": True, "pos": [3, 64, -7]}), ("CabinetDoorReport", {"open": False})]
    assert all(type(number) is int for number in calls[0][1]["pos"]), "坐标是一列整数（引擎载荷的规矩：列表里一种类型，没有元组）"


def testBasketsAndChestsAreNotReportedAndTheirCloseIsNotEither():
    assert _run([("open", "arris:basket", (1, 64, 1)), ("close",), ("open", "minecraft:chest", (1, 64, 1)), ("close",)]) == []
    calls = _run([("open", "arris:warped_cabinet", (0, 70, 0)), ("open", "minecraft:barrel", (2, 70, 0)), ("close",)])
    assert calls == [("CabinetDoorReport", {"open": True, "pos": [0, 70, 0]})], "开了别的箱子类界面：之后的关和橱柜无关"


def testACloseWithoutAnOpenIsNotReported():
    assert _run([("close",)]) == []


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
