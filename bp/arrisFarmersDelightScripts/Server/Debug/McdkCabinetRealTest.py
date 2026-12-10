# -*- coding: utf-8 -*-
"""McdkCabinetRealTest - 真的打开、关上一个橱柜（客户端弹出箱子界面，Client/CabinetDoors 报开 / 关）时样子换不换；摆开着门的样子给人截图（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。都是 Server/Debug/McdkCabinetTest 的可选步骤：
在它的 run 之后、collect 之前做（用它摆好的场地和记下的 27 格；collect 还原）。
    from arrisFarmersDelightScripts.Server.Debug import McdkCabinetRealTest as R
    return R.mcdk_test_cabinet_real_open()     # 空手对 faces_west（柜门朝东）PlayerUseItemToPos：引擎替玩家右键，客户端弹出箱子界面（2026-12-10 实机，探针橱柜）
    return R.mcdk_test_cabinet_real_check()    # 约 1 秒后：人头里有这个玩家、arris:open 是 1、柜里的东西一件不少、场地里没有新的掉落物（ok）；
                                               # 客户端 clientApi.GetTopUI() 该是 netease_custom_chest_screen。然后投递 Esc 关掉界面
    return R.mcdk_test_cabinet_real_closed()   # 关掉约 1 秒后：人头里没有这个玩家、arris:open 是 0、东西都在（ok）
    return R.mcdk_test_cabinet_pose(1)         # 给人看样子：玩家放的四个、/setblock 摆的、SetBlockNew 摆的都换成开着门的（不响）；pose(0) 换回关着
pose 返回每个橱柜的位置和柜门那一面（cells、doors）：从柜门那一面的正前方平视截一张、从正上方往下截一张，和 JE 的样子比——
JE 的橱柜（orientable）：柜门那一面是 <木头>_cabinet_front（开着是 _front_open），另外三面是 side，顶面、底面是 top，顶面的图跟着柜门转
（柜门朝北时顶面贴图不转，朝东转 90°，朝南 180°，朝西 270°，都是从上往下看顺时针）。
"""
import time

from .. import CabinetDoors, CabinetStates
from . import CabinetScene as Scene
from . import McdkCabinetTest
from ..Helpers.Engine import compFactory, ItemPosType, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Rules import CabinetLook

TARGET, UP = "faces_west", 1
SHOWN = tuple(label for label, _yaw, _offset, _facing in Scene.PLACED) + (Scene.COMMAND[0], Scene.SCRIPTED[0])


def _ran():
    run = McdkCabinetTest._run.get("cabinet")
    return run if run and run.get("ran") else None


def _read(run, label):
    pos = run["cells"][label]
    places = [place for player, place in CabinetDoors.openers.openers() if player == run["player"]]
    return {"open": Scene.states(pos, run["dim"]).get(CabinetLook.OPEN), "opener": (run["dim"], pos) in places,
            "changed": Scene.changedSlots(pos, run["dim"], run["before"][label]), "drops": Scene.describe(Scene.strays(run))}


def mcdk_test_cabinet_real_open():
    """测试函数：空手替玩家右键 faces_west；约 1 秒后调 real_check。"""
    run = _ran()
    if run is None:
        return {"case": "cabinet_real_open", "ok": False, "error": "先跑 McdkCabinetTest 的 start、run"}
    SetCarriedItem(run["player"], {"newItemName": Scene.AIR, "count": 0})
    ResetPlayerUsedCD(run["player"])
    used = compFactory.CreateBlockInfo(run["player"]).PlayerUseItemToPos(run["cells"][TARGET], ItemPosType.CARRIED, 0, UP)
    SetCarriedItem(run["player"], run["hand"])
    run["real_opened"] = time.time()
    return {"case": "cabinet_real_open", "ok": used is True, "used": used, "pos": run["cells"][TARGET], "check_after_seconds": 1}


def mcdk_test_cabinet_real_check():
    """测试函数：界面开着时读。"""
    run = _ran()
    if run is None or not run.get("real_opened"):
        return {"case": "cabinet_real_check", "ok": False, "error": "先调 real_open"}
    found = _read(run, TARGET)
    return dict(found, case="cabinet_real_check", ok=found["opener"] and found["open"] == CabinetLook.OPENED and not found["changed"] and not found["drops"],
                then="投递 Esc 关掉箱子界面，约 1 秒后调 real_closed")


def mcdk_test_cabinet_real_closed():
    """测试函数：界面关掉以后读。"""
    run = _ran()
    if run is None or not run.get("real_opened"):
        return {"case": "cabinet_real_closed", "ok": False, "error": "先调 real_open"}
    found = _read(run, TARGET)
    return dict(found, case="cabinet_real_closed", ok=not found["opener"] and found["open"] == CabinetLook.CLOSED and not found["changed"]
                and not found["drops"])


def mcdk_test_cabinet_pose(opened):
    """测试函数：场地里六个橱柜都换成开着（1）/ 关着（0）门的样子，给人截图。"""
    run = _ran()
    if run is None:
        return {"case": "cabinet_pose", "ok": False, "error": "先跑 McdkCabinetTest 的 start、run"}
    done = dict((label, CabinetStates.apply(run["cells"][label], run["dim"], {CabinetLook.OPEN: 1 if opened else 0})) for label in SHOWN)
    return {"case": "cabinet_pose", "ok": True, "changed": done, "cells": dict((label, run["cells"][label]) for label in SHOWN),
            "doors": dict((label, run["placed"][label]["want"]) for label in SHOWN)}
