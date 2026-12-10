# -*- coding: utf-8 -*-
"""McdkCompostDustTest - 有机肥顶上冒菌丝的游戏内自检：数事件、截图（客户端）：测试函数，仅供 MCDK-MCP 的 execute_code（is_client 为 true）/ 开发调试调用

不会自动运行，没有 RPC 端点。JE 的 OrganicCompostBlock.animateTick（对照表 A-155）；场地由服务端的 Server/Debug/McdkCompostDustTest.start 铺
（玩家脚边 5 × 5 的有机肥）。这里另挂一个监听，只记下 BlockAnimateRandomTickEvent 里有机肥的那几条（真正放粒子的是 Client/CompostDust.py，不动它）：
    from arrisFarmersDelightScripts.Client.Debug import McdkCompostDustTest as T
    return T.mcdk_test_compost_dust_listen()     # 开始记（重复调只挂一次监听，记录清空）
    return T.mcdk_test_compost_dust_read()       # 过 20 秒左右读：一共几条、多少格来过、每格每秒几条、离玩家最远的那条多远
    return T.mcdk_test_compost_dust_puff(5)      # 截图用：玩家周围 5 格内的每块有机肥顶上照 JE 的位置各放一颗菌丝（和事件来了放的是同一颗）
看什么算过：read 的 events > 0（引擎真的为有机肥发了事件；没有就是组件没生效：方块 JSON 改了要完整重启）；每格每秒的条数只记不算。
要人看的：铺的有机肥顶上时不时冒出一颗深灰的小点，慢慢飘、1 ~ 5 秒消失（原版菌丝方块上的那种）；puff 之后每块顶上一颗。
2026-12-10 实机（3.10.0.467018，单机，没装前置包，完整重启后）：read 在 22.2 秒里记到 92 条，25 格都来过，每格每秒 0.166 条（约 6 秒一条），
最远的一条离玩家 9.2 格（主会话按 JE ClientLevel.animateTick 的抽法估：JE 在这个距离上每格每秒约 0.2 颗，同一个量级，trigger_rate 0.1 不动）；
客户端 Create("arris:mycelium", …) 返回了编号，puff 放出来的那几颗对着天看和原版 minecraft:mycelium_dust_particle 一样是深色小点。
"""
import math
import random
import time

from ...QuModLibs.Client import ListenForEvent
from ..Engine import compFactory, levelId, playerId
from ...Shared.Rules.CompostDust import DUST, dustSpot, isCompost

_state = {"listening": False, "started": None, "events": []}
_PROBE = type("CompostDustProbe", (object,), {})()     # 挂监听的对象：和 Client/CompostDust 挂在缺省对象上的同名事件分开


def _onTick(args=None):
    args = args or {}
    if _state["started"] is None or not isCompost(args.get("blockName")):
        return
    _state["events"].append((time.time(), tuple(args.get("blockPos") or ())))


def mcdk_test_compost_dust_listen():
    """测试函数：挂上监听（只挂一次），清空记录，从现在起记。"""
    if not _state["listening"]:
        _state["listening"] = True
        ListenForEvent("BlockAnimateRandomTickEvent", _PROBE, _onTick)
    _state["started"] = time.time()
    del _state["events"][:]
    return {"case": "compost_dust_listen", "ok": True}


def mcdk_test_compost_dust_read():
    """测试函数：读记下的事件，读完清空。"""
    if _state["started"] is None:
        return {"case": "compost_dust_read", "ok": False, "error": "not listening"}
    seconds = max(0.001, time.time() - _state["started"])
    events = list(_state["events"])
    del _state["events"][:]
    _state["started"] = time.time()
    cells = set(pos for _t, pos in events)
    foot = compFactory.CreatePos(playerId).GetFootPos() or (0, 0, 0)
    far = max([math.sqrt(sum((pos[i] + 0.5 - foot[i]) ** 2 for i in range(3))) for pos in cells] or [0.0])
    return {"case": "compost_dust_read", "ok": bool(events), "events": len(events), "cells": len(cells), "seconds": round(seconds, 1),
            "per_cell_per_second": round(len(events) / float(max(1, len(cells))) / seconds, 3), "farthest": round(far, 1)}


def mcdk_test_compost_dust_puff(radius=5):
    """测试函数（截图用）：玩家周围 radius 格内每块有机肥顶上放一颗菌丝。"""
    foot = compFactory.CreatePos(playerId).GetFootPos()
    if not foot:
        return {"case": "compost_dust_puff", "ok": False, "error": "no position"}
    block = compFactory.CreateBlockInfo(levelId)
    particles = compFactory.CreateParticleSystem(None)
    made = 0
    base = [int(math.floor(value)) for value in foot]
    for dx in range(-radius, radius + 1):
        for dy in (-1, 0, 1):
            for dz in range(-radius, radius + 1):
                pos = (base[0] + dx, base[1] + dy, base[2] + dz)
                found = block.GetBlock(pos)
                if found and isCompost(found[0]) and particles.Create(DUST, dustSpot(pos, random.random(), random.random())):
                    made += 1
    return {"case": "compost_dust_puff", "ok": made > 0, "made": made}
