# -*- coding: utf-8 -*-
"""McdkCabinetProbeTest - 橱柜"开着门的样子"能不能做的探针（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点，不改橱柜本身。JE 的 CabinetBlock 有人在看时 OPEN = true、换成开着门的模型（对照表 A-193）。这边的橱柜是
netease:block_chest（旧格式方块，aux = 原版箱子的 facing_direction，2 北 3 南 4 西 5 东），要照做得给它加一个自定义状态、按状态换正面的贴图，
没量过的有三件：
    1. 旧格式的箱子方块换成带自定义状态的新格式（同一个标识）以后，存档里已经摆着的读出来朝向、东西还在不在；
    2. 新格式里 netease:block_chest 还管不管用、引擎自己加的 facing_direction 能不能写进 permutations 的条件（Strata 不认这个状态，按 0 算）；
    3. 有人开着箱子界面时 SetBlockStates 改那个状态，界面会不会被关掉、里面的东西在不在。
量这三件要一个只在探针包里的方块 arrisprobe:cabinet（不进仓库），同一个标识四版，一次装一版：
    v1   照现在的橡木橱柜（旧格式、netease:block_chest、blocks.json 按面给贴图，north 是柜门）
    v2   新格式（minecraft:geometry 整块 + material_instances）、状态 arrisprobe:open，四个朝向 × 开 / 关八个 permutation 按
         q.block_state('facing_direction') 把柜门 / 开着的柜门贴在对的那一面（Strata 不认这个状态、按 0 算：只能实机看）
    v3a  v1 加状态 arrisprobe:open（1.10 文件写 properties），柜门那一面的贴图写成 16 项的数组：旧管线第 k 个排列用第 k 项
         （Strata 知识库 BLOCK_LEGACY_ENGINE 2.5）；假定 open 占第 0 位（排列下标 = open + 2 × facing_direction）
    v3b  同 v3a，假定 open 占第 3 位（排列下标 = facing_direction + 8 × open）——layout 一步读回的 aux 说明哪一版对
怎么装、怎么换版本见汇报。
摆在第一个玩家脚边 +z 7 那一行、+x 2 起隔一格四个（aux 2 / 3 / 4 / 5），下面各一块石头：
    from arrisFarmersDelightScripts.Server.Debug import McdkCabinetProbeTest as T
    return T.mcdk_test_cabinet_probe_start()           # 探针包装了没有；清场地（自定义箱子要先放空气、延后再放：官方文档），0.5 秒后定时放四个
    return T.mcdk_test_cabinet_probe_fill()            # 约 1 秒后：核对四个放上了；第 i 个的 0 号格放 i + 1 个苹果；读回（base 记下来，重启以后要用）
    return T.mcdk_test_cabinet_probe_read(x, y, z)     # 读那四个：方块名、aux、方块态、0 号格的东西（x, y, z 是 fill 给的 base；换版本重启以后也能读）
    return T.mcdk_test_cabinet_probe_open(x, y, z, i)  # 空手 PlayerUseItemToPos 点第 i 个（打开箱子界面；客户端读 clientApi.GetTopUI() 看开没开）
    return T.mcdk_test_cabinet_probe_layout(x, y, z)   # 界面都关着时：四个各设 open 1 读 aux、再设回 0 读 aux（状态占哪几位、东西在不在）
    return T.mcdk_test_cabinet_probe_toggle(x, y, z, i, opened)   # SetBlockStates 把第 i 个的 arrisprobe:open 设成 opened（0 / 1），读回方块态、aux、0 号格
    return T.mcdk_test_cabinet_probe_collect(x, y, z)  # 清空四个的格子、换回空气（场地原来是什么不记：开局就用空地）
只是量，没有 ok：返回里照实给数，看什么算过写在汇报里。
"""
import math

from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, GetCarriedItem, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD

PROBE, OPEN = "arrisprobe:cabinet", "arrisprobe:open"
ROW_Z, FIRST_X, UP = 7, 2, 1
AUXES = (2, 3, 4, 5)
AIR, STONE = "minecraft:air", "minecraft:stone"
APPLE = "minecraft:apple"
_run = {}


def _cells(base):
    return [(base[0] + index * 2, base[1], base[2]) for index in range(len(AUXES))]


def _read(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dim) or {}
    item = compFactory.CreateItem(levelId).GetContainerItem(pos, 0, dim, True) or {}
    return {"pos": pos, "name": info.get("name"), "aux": info.get("aux"), "states": dict((str(key), value) for key, value in states.items()),
            "slot0": {"name": item.get("newItemName"), "count": item.get("count")} if item else None}


def _player():
    players = serverApi.GetPlayerList()
    if not players:
        return None, None, None
    playerId = players[0]
    return playerId, compFactory.CreatePos(playerId).GetFootPos(), compFactory.CreateDimension(playerId).GetEntityDimensionId()


def mcdk_test_cabinet_probe_start():
    """测试函数：清场地，0.5 秒后定时放四个探针橱柜（aux 2..5）。"""
    playerId, foot, dim = _player()
    if playerId is None:
        return {"case": "cabinet_probe_start", "ok": False, "error": "no player"}
    if not compFactory.CreateBlockInfo(levelId).GetBlockBasicInfo(PROBE):
        return {"case": "cabinet_probe_start", "ok": False, "error": "探针包没装：没有 %s" % PROBE}
    base = (int(math.floor(foot[0])) + FIRST_X, int(math.floor(foot[1])), int(math.floor(foot[2])) + ROW_Z)
    info = compFactory.CreateBlockInfo(levelId)
    for pos in _cells(base):
        info.SetBlockNew(pos, {"name": AIR}, 0, dim)
        info.SetBlockNew((pos[0], pos[1] - 1, pos[2]), {"name": STONE}, 0, dim)

    def place():
        for pos, aux in zip(_cells(base), AUXES):
            compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": PROBE, "aux": aux}, 0, dim)
    compFactory.CreateGame(levelId).AddTimer(0.5, place)
    _run["probe"] = {"base": base, "dim": dim, "player": playerId}
    return {"case": "cabinet_probe_start", "ok": True, "base": base, "fill_after_seconds": 1}


def mcdk_test_cabinet_probe_fill():
    """测试函数：核对四个放上了，往 0 号格放苹果（第 i 个放 i + 1 个），读回。"""
    run = _run.get("probe")
    if not run:
        return {"case": "cabinet_probe_fill", "ok": False, "error": "not started"}
    filled = []
    for index, pos in enumerate(_cells(run["base"])):
        filled.append(compFactory.CreateItem(levelId).SpawnItemToContainer({"newItemName": APPLE, "newAuxValue": 0, "count": index + 1}, 0, pos, run["dim"]))
    cells = [_read(pos, run["dim"]) for pos in _cells(run["base"])]
    placed = all(cell["name"] == PROBE for cell in cells)
    return {"case": "cabinet_probe_fill", "ok": placed, "base": run["base"], "filled": filled, "cells": cells,
            "expect_aux": list(AUXES)}


def mcdk_test_cabinet_probe_read(x, y, z):
    """测试函数：读 base = (x, y, z) 起的四个探针橱柜（换版本、重启以后用 fill 给的 base）。"""
    _playerId, _foot, dim = _player()
    base = (int(x), int(y), int(z))
    return {"case": "cabinet_probe_read", "ok": True, "base": base, "cells": [_read(pos, dim) for pos in _cells(base)],
            "expect_aux": list(AUXES), "expect_apples": [index + 1 for index in range(len(AUXES))]}


def mcdk_test_cabinet_probe_open(x, y, z, index):
    """测试函数：空手 PlayerUseItemToPos 点第 index 个探针橱柜的顶面（R 波实机：这样能打开 block_chest 的界面）。"""
    playerId, _foot, _dim = _player()
    if playerId is None:
        return {"case": "cabinet_probe_open", "ok": False, "error": "no player"}
    pos = _cells((int(x), int(y), int(z)))[int(index)]
    hand = GetCarriedItem(playerId, True)
    SetCarriedItem(playerId, {"newItemName": AIR, "count": 0})
    ResetPlayerUsedCD(playerId)
    used = compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(pos, ItemPosType.CARRIED, 0, UP)
    SetCarriedItem(playerId, hand or {"newItemName": AIR, "count": 0})
    return {"case": "cabinet_probe_open", "ok": True, "pos": pos, "used": used}


def mcdk_test_cabinet_probe_layout(x, y, z):
    """测试函数：四个各 SetBlockStates open 1 → 读 → open 0 → 读。返回每个的 (关着的 aux, 开着的 aux)、两次设的返回、0 号格还在不在。"""
    _playerId, _foot, dim = _player()
    stateComp = compFactory.CreateBlockState(levelId)
    found = []
    for pos in _cells((int(x), int(y), int(z))):
        before = _read(pos, dim)
        steps = []
        for value in (1, 0):
            states = stateComp.GetBlockStates(pos, dim) or {}
            states[OPEN] = value
            steps.append({"open": value, "set": stateComp.SetBlockStates(pos, states, dim), "read": _read(pos, dim)})
        found.append({"before": before, "steps": steps})
    return {"case": "cabinet_probe_layout", "ok": True, "cells": found}


def mcdk_test_cabinet_probe_toggle(x, y, z, index, opened):
    """测试函数：SetBlockStates 把第 index 个的 arrisprobe:open 设成 opened（0 / 1），读回。界面开着的时候调：客户端再读 GetTopUI。"""
    _playerId, _foot, dim = _player()
    pos = _cells((int(x), int(y), int(z)))[int(index)]
    stateComp = compFactory.CreateBlockState(levelId)
    before = _read(pos, dim)
    states = stateComp.GetBlockStates(pos, dim) or {}
    states[OPEN] = int(opened)
    done = stateComp.SetBlockStates(pos, states, dim)
    return {"case": "cabinet_probe_toggle", "ok": True, "set": done, "before": before, "after": _read(pos, dim)}


def mcdk_test_cabinet_probe_collect(x, y, z):
    """测试函数：清空四个的格子，换回空气。"""
    _playerId, _foot, dim = _player()
    itemComp, info = compFactory.CreateItem(levelId), compFactory.CreateBlockInfo(levelId)
    for pos in _cells((int(x), int(y), int(z))):
        itemComp.SpawnItemToContainer({"newItemName": AIR, "count": 0}, 0, pos, dim)
        info.SetBlockNew(pos, {"name": AIR}, 0, dim)
    _run.pop("probe", None)
    return {"case": "cabinet_probe_collect", "ok": True}
