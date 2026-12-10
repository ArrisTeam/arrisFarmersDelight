# -*- coding: utf-8 -*-
"""McdkCabinetRealTest - 真的打开、关上一个橱柜（客户端弹出箱子界面，Client/CabinetDoors 报开 / 关）时样子换不换；摆开着门的样子给人截图（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。都是 Server/Debug/McdkCabinetTest 的可选步骤：
在它的 run 之后、collect 之前做（用它摆好的场地和记下的 27 格；collect 还原）。
    from arrisFarmersDelightScripts.Server.Debug import McdkCabinetRealTest as R
    return R.mcdk_test_cabinet_real_open()     # 先把玩家放到 faces_west 柜门正前方（柜门那一面外 2.5 格、对着柜门中心、俯 25°，飞着），再空手 PlayerUseItemToPos：
                                               # 引擎替玩家右键，客户端弹出箱子界面。点完不挪走玩家（界面靠玩家在附近才开着）
    return R.mcdk_test_cabinet_real_check()    # 约 1 秒后：人头里有这个玩家、arris:open 是 1、柜里的东西一件不少、场地里没有新的掉落物（ok）；
                                               # 客户端 clientApi.GetTopUI() 该是 netease_custom_chest_screen。然后投递 Esc 关掉界面
    return R.mcdk_test_cabinet_real_closed()   # 关掉约 1 秒后：人头里没有这个玩家、arris:open 是 0、东西都在（ok）；读完把玩家放回原处（原来的朝向、飞不飞）
    return R.mcdk_test_cabinet_pose(1)         # 给人看样子：玩家放的四个、/setblock 摆的、SetBlockNew 摆的都换成开着门的（不响）；pose(0) 换回关着
为什么要先挪玩家：2026-12-10 主会话实机，玩家站在家里、朝西看，faces_west 在他身后约 5 格，real_open 的 used 是 True，可客户端 GetTopUI() 还是
hud_screen、人头里没人——界面没弹；把玩家挪到柜门正前方（朝西、俯 25°）再调就弹出来了（netease_custom_chest_screen），real_check、real_closed 都过。
同一天的探针也一样：站在柜门前面 2.5 格、看着它，PlayerUseItemToPos 才弹界面。没调 real_closed 就 collect 的，collect 照样把玩家放回原处。
pose 返回每个橱柜的位置和柜门那一面（cells、doors）：从柜门那一面的正前方平视截一张、从正上方往下截一张，和 JE 的样子比——
JE 的橱柜（orientable）：柜门那一面是 <木头>_cabinet_front（开着是 _front_open），另外三面是 side，顶面、底面是 top，顶面的图跟着柜门转
（柜门朝北时顶面贴图不转，朝东转 90°，朝南 180°，朝西 270°，都是从上往下看顺时针）。摆成开着门的、人头里没人：随机刻一两分钟里就会把它们换回关门
（2026-12-10 主会话截图时撞见过：东面那个橡木的已经关上了；就是"没人开着却开着门 → 随机刻换回"那一条），摆完要马上截。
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
STAND_OFF, PITCH = 2.5, 25.0                   # 站在柜门那一面外几格、往下俯多少度
OUTWARD = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}       # 柜门那一面朝外的方向 (x, z)
LOOK_YAW = {"north": 0.0, "south": 180.0, "west": -90.0, "east": 90.0}              # 看着柜门的 yaw（0 朝南、90 朝西、180 朝北、-90 朝东）


def _ran():
    run = McdkCabinetTest._run.get("cabinet")
    return run if run and run.get("ran") else None


def _front(run, label):
    """label 那一口柜门正前方：(脚下的位置, (俯角, yaw))，柜门朝哪照它的 arris:facing；读不懂是 None。"""
    pos = run["cells"][label]
    facing = Scene.states(pos, run["dim"]).get(CabinetLook.FACING)
    if facing not in OUTWARD:
        return None
    (dx, dz), door = OUTWARD[facing], Scene.DOORS[facing]
    return (pos[0] + door[0] + dx * STAND_OFF, pos[1], pos[2] + door[2] + dz * STAND_OFF), (PITCH, LOOK_YAW[facing])


def _read(run, label):
    pos = run["cells"][label]
    places = [place for player, place in CabinetDoors.openers.openers() if player == run["player"]]
    return {"open": Scene.states(pos, run["dim"]).get(CabinetLook.OPEN), "opener": (run["dim"], pos) in places,
            "changed": Scene.changedSlots(pos, run["dim"], run["before"][label]), "drops": Scene.describe(Scene.strays(run))}


def mcdk_test_cabinet_real_open():
    """测试函数：玩家站到 faces_west 柜门正前方，空手替他右键；约 1 秒后调 real_check。"""
    run = _ran()
    if run is None:
        return {"case": "cabinet_real_open", "ok": False, "error": "先跑 McdkCabinetTest 的 start、run"}
    front, player = _front(run, TARGET), run["player"]
    if front is None:
        return {"case": "cabinet_real_open", "ok": False, "error": "读不到 %s 的 arris:facing" % TARGET}
    if "real_from" not in run:
        run["real_from"] = {"foot": compFactory.CreatePos(player).GetFootPos(), "rot": compFactory.CreateRot(player).GetRot(),
                            "flying": compFactory.CreateFly(player).IsPlayerFlying() is True}
    compFactory.CreateFly(player).ChangePlayerFlyState(True)              # 柜门前面没垫地面：飞着，别掉下去
    compFactory.CreatePos(player).SetFootPos(front[0])
    compFactory.CreateRot(player).SetRot(front[1])
    SetCarriedItem(player, {"newItemName": Scene.AIR, "count": 0})
    ResetPlayerUsedCD(player)
    used = compFactory.CreateBlockInfo(player).PlayerUseItemToPos(run["cells"][TARGET], ItemPosType.CARRIED, 0, UP)
    SetCarriedItem(player, run["hand"])
    run["real_opened"] = time.time()
    return {"case": "cabinet_real_open", "ok": used is True, "used": used, "pos": run["cells"][TARGET], "stood": front[0], "rot": front[1],
            "check_after_seconds": 1}


def mcdk_test_cabinet_real_check():
    """测试函数：界面开着时读。"""
    run = _ran()
    if run is None or not run.get("real_opened"):
        return {"case": "cabinet_real_check", "ok": False, "error": "先调 real_open"}
    found = _read(run, TARGET)
    return dict(found, case="cabinet_real_check", ok=found["opener"] and found["open"] == CabinetLook.OPENED and not found["changed"] and not found["drops"],
                then="投递 Esc 关掉箱子界面，约 1 秒后调 real_closed")


def mcdk_test_cabinet_real_closed():
    """测试函数：界面关掉以后读，读完把玩家放回原处。"""
    run = _ran()
    if run is None or not run.get("real_opened"):
        return {"case": "cabinet_real_closed", "ok": False, "error": "先调 real_open"}
    found = _read(run, TARGET)
    Scene.putBack(run)
    return dict(found, case="cabinet_real_closed", ok=not found["opener"] and found["open"] == CabinetLook.CLOSED and not found["changed"]
                and not found["drops"])


def mcdk_test_cabinet_pose(opened):
    """测试函数：场地里六个橱柜都换成开着（1）/ 关着（0）门的样子，给人截图（开着的随机刻一两分钟里会被换回关门，摆完马上截）。"""
    run = _ran()
    if run is None:
        return {"case": "cabinet_pose", "ok": False, "error": "先跑 McdkCabinetTest 的 start、run"}
    done = dict((label, CabinetStates.apply(run["cells"][label], run["dim"], {CabinetLook.OPEN: 1 if opened else 0})) for label in SHOWN)
    return {"case": "cabinet_pose", "ok": True, "changed": done, "cells": dict((label, run["cells"][label]) for label in SHOWN),
            "doors": dict((label, run["placed"][label]["want"]) for label in SHOWN)}
