# -*- coding: utf-8 -*-
"""McdkCabinetTest - 橱柜的朝向、开着门的样子、开门 / 关门声的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。对照表 A-193、A-194、C-232：玩家放下时柜门朝着他（Server/CabinetStates.OnCabinetPlaced 照引擎给的 facing_direction
写 arris:facing），第一个人打开响开门声、换成开着门的样子（arris:open 1），最后一个人离开响关门声、换回来（Server/CabinetDoors），换样子时柜里的东西
一件不少（CabinetStates.apply：取出—改—放回；直接 SetBlockStates 会把东西倒出来）；没人开着却还开着门的，随机刻里换回关门。
场地见 Server/Debug/CabinetScene（第一个玩家脚下那一层 +z 4 ~ +z 8，七个橡木橱柜，要报开的那几个离玩家 8 格以内）。声音照客户端的样子直接调
端点背后的 CabinetDoors.report（端点包着框架注入的玩家 id，不能直接调），给 Server/Helpers/Fx 的 Call 套一层记录；第二个开着的人用一个假的
玩家 id 直接记进人头（服务端读不到假玩家的位置，端点不收）。真的打开、关上（客户端报开 / 关）和摆开着门的样子给人截图在 McdkCabinetRealTest，
旧存档读回来在 McdkCabinetOldTest。
    from arrisFarmersDelightScripts.Server.Debug import McdkCabinetTest as T
    return T.mcdk_test_cabinet_start()     # 清场地、垫石头（核对摆上了、要报开的离玩家够近），玩家面朝四个方向各放一个，/setblock 摆一个，0.5 秒后定时 SetBlockNew 摆两个
    return T.mcdk_test_cabinet_run()       # 约 1 秒后：核对七个都在；每个里放五样东西、记下 27 格；一步一步开 / 关，每步读方块态、柜里的东西、场地里的掉落物、发出去的声音；
                                           # 最后把 broken 换成开着门的、SetBlockNew(空气, 1) 带掉落地拆
    return T.mcdk_test_cabinet_collect()   # 约 1 秒后（拆的那个的掉落物落定；中间可以插 McdkCabinetRealTest 的几步）：读拆掉的那个掉了什么，记下 aux 的拼法，还原
run 的返回：placed（七个的方块名、aux、方块态；玩家放的四个 arris:facing 该是柜门朝着玩家的那一面——面朝南放的朝北、面朝北放的朝南、面朝东放的朝西、
面朝西放的朝东——command / scripted / broken 是缺省的 north；都是 arris:open 0；facing_direction 只记：玩家放的实机是 2 / 3 / 4 / 5
（旧格式 2026-12-09、新格式 2026-12-10），/setblock、SetBlockNew 摆的 2026-12-10 主会话实机是 0）、filled（每个放进去几样，该是 5）、steps（每一步：sent 发出去的放声调用（声音名、位置、音量、音调）、expect；
open 读回的 arris:open、want；changed 柜里对不上的格子、drops 场地里新出来的掉落物；ok = 声音对上（音量 0.5、音调 0.9 ~ 1.0、位置是柜门那一面的中心）、
arris:open 对、changed 和 drops 都是空的）。步骤：faces_north（柜门朝南）玩家开 -> 假玩家也开（不响、还开着）-> 玩家关（不响、还开着）-> 假玩家走（关门声、关上）；
faces_west（柜门朝东）开、关；/setblock 摆的、SetBlockNew 摆的各开、关一回（柜门在北面）；faces_south：假玩家开着时来一次随机刻（不动）、假玩家走（关上），
再直接把它换成开着门的（没人开着）、来一次随机刻（换回关门，不响）；broken 换成开着门的。
collect 的返回：broken_drops（拆掉的那个掉了什么：[物品名, 附加值, 一共几个]；该是一个 aux 0 的橡木橱柜加放进去的五样）、strays（别处新出来的掉落物，该是空的）、
aux（GetBlockStatesFromAuxValue 把 aux 0..7 拆成什么、GetBlockAuxValueFromStates 把每个朝向开 / 关拼成多少：只记，核对 aux 的拼法用）。ok = run 的每一步、拆掉的掉落都对上。
not_restored：没放回去的格子（SceneUndo，不影响 ok；start 没摆上、还原了的那次也有）。
2026-12-10 主会话实机：start / run / collect 全过；aux = open + 2 × facing 的序号（north 0、south 1、west 2、east 3）+ 8 × facing_direction
（aux_of_states north/0 16 … east/1 47，states_of_aux 0..7 是 north/0 … east/1、facing_direction 0）。
"""
import time

from .. import CabinetDoors, CabinetStates
from . import CabinetScene as Scene
from . import SceneUndo
from ..Helpers import Fx
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, GetCarriedItem, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Rules import CabinetLook, JeSounds

UP, PROBE = 1, "mcdk-cabinet-probe"            # 第二个开着的人：假的玩家 id，直接记进人头
CHEST = {"north": 2, "south": 3, "west": 4, "east": 5}       # 柜门那一面 -> 原版箱子的 facing_direction（拼 aux 时用）
_run = {}


def _place(run):
    """定时器：start 之后 0.5 秒 SetBlockNew 摆两个（不带 aux），collect 已经还原过的不摆。"""
    if not run.get("done"):
        for label in (Scene.SCRIPTED[0], Scene.BROKEN[0]):
            Scene.put(run["cells"][label], Scene.CABINET, run["dim"])


def _build(run):
    """清场地、垫石头；返回没摆上的格子。"""
    missing = []
    for pos, name in Scene.layout(run):
        run["saved"].append((pos, SceneUndo.snapshot(pos, run["dim"])))
        Scene.put(pos, name, run["dim"])
        if Scene.block(pos, run["dim"])["name"] != name:
            missing.append((pos, name, Scene.block(pos, run["dim"])["name"]))
    return missing


def mcdk_test_cabinet_start():
    """测试函数：清场地、垫石头，玩家放四个、/setblock 摆一个，0.5 秒后定时摆两个；约 1 秒后调 run。"""
    players = serverApi.GetPlayerList()
    if not players or "cabinet" in _run:
        return {"case": "cabinet_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    run = {"player": playerId, "dim": compFactory.CreateDimension(playerId).GetEntityDimensionId(), "base": Scene.base(playerId), "saved": [],
           "hand": GetCarriedItem(playerId, True), "rot": compFactory.CreateRot(playerId).GetRot(), "started": time.time(), "items_before": [], "steps": {}}
    run["cells"] = Scene.cells(run["base"])
    run["items_before"] = Scene.itemsIn(run)
    _run["cabinet"] = run
    missing, far = _build(run), Scene.tooFar(run)
    if missing or far:
        run["done"] = True
        failed = Scene.restore(_run.pop("cabinet"))
        return {"case": "cabinet_start", "ok": False, "missing": missing[:5], "too_far": far, "not_restored": failed,
                "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）" if missing else "橱柜离玩家超过 8 格，服务端不收这样的开"}
    used = {}
    for label, yaw, _offset, _facing in Scene.PLACED:
        x, y, z = run["cells"][label]
        compFactory.CreateRot(playerId).SetRot((30.0, yaw))
        SetCarriedItem(playerId, {"newItemName": Scene.CABINET, "newAuxValue": 0, "count": 1})
        ResetPlayerUsedCD(playerId)
        used[label] = compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos((x, y - 1, z), ItemPosType.CARRIED, 0, UP)
    x, y, z = run["cells"][Scene.COMMAND[0]]
    used["command"] = compFactory.CreateCommand(levelId).SetCommand("/setblock %d %d %d %s" % (x, y, z, Scene.CABINET))
    SetCarriedItem(playerId, run["hand"])
    compFactory.CreateRot(playerId).SetRot(run["rot"])
    compFactory.CreateGame(levelId).AddTimer(0.5, _place, run)
    return {"case": "cabinet_start", "ok": True, "cells": run["cells"], "used": used, "run_after_seconds": 1}


def _steps(run):
    """(步骤名, 哪个橱柜, 做什么, 期望的声音 [(声音名, 位置)], 做完 arris:open 该是几)。"""
    player, dim, cells = run["player"], run["dim"], run["cells"]
    report = lambda label: (lambda: CabinetDoors.report(player, {"open": True, "pos": list(cells[label])}))   # noqa: E731
    close = lambda: CabinetDoors.report(player, {"open": False})                                # noqa: E731
    probe = lambda label: (lambda: CabinetDoors._doors(CabinetDoors.openers.open(PROBE, (dim, cells[label]))))   # noqa: E731
    leave = lambda: CabinetDoors._doors(CabinetDoors.openers.drop(PROBE))                       # noqa: E731
    leftOpen = lambda label: (lambda: CabinetStates.apply(cells[label], dim, {CabinetLook.OPEN: CabinetLook.OPENED}))   # noqa: E731
    opened = lambda label: [(JeSounds.CABINET_OPEN, Scene.door(run, label))]                    # noqa: E731
    closed = lambda label: [(JeSounds.CABINET_CLOSE, Scene.door(run, label))]                   # noqa: E731
    rows = [("player_opens_door_south", "faces_north", report("faces_north"), opened("faces_north"), 1),
            ("probe_opens_door_south", "faces_north", probe("faces_north"), [], 1),
            ("player_closes", "faces_north", close, [], 1),
            ("probe_leaves", "faces_north", leave, closed("faces_north"), 0),
            ("player_opens_door_east", "faces_west", report("faces_west"), opened("faces_west"), 1),
            ("player_closes_door_east", "faces_west", close, closed("faces_west"), 0)]
    for label in ("command", "scripted"):
        rows += [("player_opens_" + label, label, report(label), opened(label), 1), ("player_closes_" + label, label, close, closed(label), 0)]
    return rows + [("probe_opens_faces_south", "faces_south", probe("faces_south"), opened("faces_south"), 1),
                   ("random_tick_while_open", "faces_south", lambda: Scene.tick(run, "faces_south"), [], 1),
                   ("probe_leaves_faces_south", "faces_south", leave, closed("faces_south"), 0),
                   ("left_open_with_nobody", "faces_south", leftOpen("faces_south"), [], 1),
                   ("random_tick_closes_it", "faces_south", lambda: Scene.tick(run, "faces_south"), [], 0),
                   ("broken_left_open", "broken", leftOpen("broken"), [], 1)]


def _check(run, label, action, expect, want, sent):
    del sent[:]
    action()
    got = [(call["soundName"], tuple(call["pos"]), call.get("volume"), call.get("pitch")) for call in sent]
    heard = len(got) == len(expect) and all(g[0] == e[0] and g[1] == tuple(e[1]) and g[2] == JeSounds.CABINET_VOLUME and 0.9 <= g[3] <= 1.0
                                             for g, e in zip(got, expect))
    states = Scene.states(run["cells"][label], run["dim"])
    changed = dict((name, Scene.changedSlots(run["cells"][name], run["dim"], run["before"][name])) for name in Scene.LABELS)
    changed = dict((name, rows) for name, rows in changed.items() if rows)
    drops = Scene.describe(Scene.itemsIn(run))
    return {"sent": got, "expect": expect, "open": states.get(CabinetLook.OPEN), "want": want, "changed": changed, "drops": drops,
            "ok": heard and states.get(CabinetLook.OPEN) == want and not changed and not drops}


def mcdk_test_cabinet_run():
    """测试函数：核对、放东西，一步一步开 / 关，最后把 broken 换成开着门的、带掉落地拆掉；约 1 秒后调 collect（中间可以插 McdkCabinetRealTest 的几步）。"""
    run = _run.get("cabinet")
    if not run or run.get("ran"):
        return {"case": "cabinet_run", "ok": False, "error": "not started" if not run else "already ran"}
    absent = [label for label in Scene.LABELS if Scene.block(run["cells"][label], run["dim"])["name"] != Scene.CABINET]
    if absent:
        return {"case": "cabinet_run", "ok": False, "error": "橱柜还没摆全：等一下再调 run，或者 collect 还原", "absent": absent}
    far = Scene.tooFar(run)
    if far:
        return {"case": "cabinet_run", "ok": False, "error": "玩家走开了：要报开的橱柜离他超过 8 格", "too_far": far}
    run["ran"], run["placed"] = True, Scene.placed(run)
    filled, sent = Scene.fill(run), []
    original = Scene.record(sent)
    try:
        for name, label, action, expect, want in _steps(run):
            run["steps"][name] = _check(run, label, action, expect, want, sent)
    finally:
        Fx.Call = original
    run["broke"], run["ran_at"] = Scene.put(run["cells"]["broken"], Scene.AIR, run["dim"], 0, 1), time.time()
    run["ok"] = all(row["ok"] for row in run["placed"].values()) and all(row["ok"] for row in run["steps"].values()) \
        and all(count == len(Scene.goods(run["player"])) for count in filled.values())
    return {"case": "cabinet_run", "ok": run["ok"], "placed": run["placed"], "filled": filled, "steps": run["steps"], "broke": run["broke"],
            "openers_left": CabinetDoors.openers.openers(), "collect_after_seconds": 1}


def _auxFacts():
    stateComp = compFactory.CreateBlockState(levelId)
    ofStates = dict(("%s/%d" % (facing, opened), stateComp.GetBlockAuxValueFromStates(Scene.CABINET, {
        CabinetLook.CHEST_FACING: CHEST[facing], CabinetLook.FACING: facing, CabinetLook.OPEN: opened}))
        for facing in CabinetLook.FACINGS for opened in CabinetLook.OPENS)
    return {"states_of_aux": dict((aux, stateComp.GetBlockStatesFromAuxValue(Scene.CABINET, aux)) for aux in range(8)), "aux_of_states": ofStates}


def mcdk_test_cabinet_collect():
    """测试函数：读拆掉的那个掉了什么、别处有没有掉东西，记下 aux 的拼法，还原场地。"""
    run = _run.get("cabinet")
    if not run:
        return {"case": "cabinet_collect", "ok": False, "error": "not started"}
    if run.get("ran") and time.time() - run["ran_at"] < 1.0:
        return {"case": "cabinet_collect", "ok": False, "error": "too early", "seconds": round(time.time() - run["ran_at"], 1)}
    run["done"] = True
    _run.pop("cabinet")
    result = {"case": "cabinet_collect", "ok": False, "aux": _auxFacts(), "seconds": round(time.time() - run["started"], 1)}
    if run.get("ran"):
        inBroken = Scene.itemsIn(run, *Scene.BROKEN_AREA)
        want = sorted([[Scene.CABINET, 0, 1]] + [[item["newItemName"], item["newAuxValue"], item["count"]] for item in Scene.goods(run["player"]).values()])
        result.update(broken_drops=Scene.describe(inBroken), strays=Scene.describe(Scene.strays(run)))
        result["ok"] = run["ok"] and result["broken_drops"] == want and not result["strays"]
    CabinetDoors.openers.clear()
    result["not_restored"] = Scene.restore(run)                  # 按方块状态放回（SceneUndo）；没放回去的格子列在这里，不影响 ok
    return result
