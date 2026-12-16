# -*- coding: utf-8 -*-
"""McdkBaleTest - 稻草捆、稻米捆放下时的朝向（对照表 A-161）和换成新管线以后别的属性还在不在的游戏内自检（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。tests/test_bale_facing.py、test_bale_look.py 管规则、JSON
和样子，这里看引擎：
    from arrisFarmersDelightScripts.Server.Debug import McdkBaleTest as T
    return T.mcdk_test_bale_start()
    return T.mcdk_test_bale_collect()     # 约 1 秒后；太早调说 too early，什么都不动
start：第一个玩家头顶上方 12 格、往东 3 格起一排石头（隔 4 格），每块石头的六个面外侧要是空气（not_placed 是没摆上的：区块没加载好，
这时什么都不做，摆了的换回去）；玩家飞着停在这一排中间往南 3 格；手里拿着稻草捆 / 稻米捆，PlayerUseItemToPos 依次点每块石头的一个面
（稻草捆、稻米捆各点六个面：下、上、北、南、西、东），引擎自己放（会来 EntityPlaceBlockAfterServerEvent，2026-12-07 实机），
Server/Straw.OnBalePlaced 照点的面写方块态。手里原来的东西放完换回去，原来飞不飞照原样。
collect 返回：
- cells：每一下点的面、方块放在哪、读回来的方块名和方块态（GetBlockStates）；ok：稻草捆点上下是 y、南北是 z、东西是 x，稻米捆朝着点的那一面，
  arris:legacy_direction 都是 0；
- aux：GetBlockStatesFromAuxValue 把 aux 0..3 拆成方块态的样子（旧存档里的捆 aux 是 0..3，引擎读档就是这么拆的，见下面的第 2 步——
  该都是竖着 / 朝上，0..3 落进 arris:legacy_direction）和 GetBlockAuxValueFromStates 把"横着 x / 朝北"拼回 aux 的样子，只记不判；
- props：两种捆的挖掘时间（GetDestroyTotalTime，空手 / 铁锄，2026-12-09 实机旧写法是 0.75 / 0.12）和 GetBlockBasicInfo 的 solid、
  blockLightAbsorption（旧写法 True / 15）；props_ok 是这几个数和旧写法一样（铁锄的允许差 0.02）。
收尾：摆的方块和放下的捆换回原来的方块（按方块状态，SceneUndo）；not_restored 是没放回去的格子，不影响 ok（start 没摆全、还原了的那次也有）。
2026-12-10 实机（主会话，3.10.0.467018，没装前置包）：start 12 下 used 都是 True；collect ok、props_ok——稻草捆点下 / 上是 y、点北 / 南是 z、
点西 / 东是 x，稻米捆朝着点的那一面，legacy_direction 都是 0；挖掘时间两种捆都是空手 0.75、铁锄 0.12，solid True、挡光 15（和旧写法一样，
新格式里 netease:tier 管用）；aux：states_of_aux 0..3 都是竖着 / 朝上 + legacy 0..3，aux_of_turned 稻草捆 4、稻米捆 8。
引擎日志：Block tile.arris:rice_bale has 24 permutations。同一天 McdkBaleFallTest（简单难度）10 格高摔在石头上 7 点、两种捆上各 2 点：
新格式里 netease:on_before_fall_on 照样起作用。

旧存档里的捆（改之前是 netease:face_directional，存档里记着方块态 direction 0..3 和 val）读出来是什么样，要两个版本各跑一步：
1. 用改之前的版本（还是 face_directional 的那一版）进世界，execute_code 跑下面这段，记下返回的坐标，存盘（暂停菜单开合一次、等 6 秒）、停游戏：
       from arrisFarmersDelightScripts.Server.Helpers.Engine import compFactory, levelId, serverApi
       pid = serverApi.GetPlayerList()[0]
       x, y, z = [int(v // 1) for v in compFactory.CreatePos(pid).GetFootPos()]
       for k, name in enumerate(("arris:straw_bale", "arris:rice_bale")):
           for aux in range(4):
               compFactory.CreateBlockInfo(levelId).SetBlockNew((x + 2 + 2 * aux, y + 5, z + 2 * k), {"name": name, "aux": aux}, 0, 0)
       return [x, y, z]
2. 换成这一版、完整重启进同一个世界：
       return T.mcdk_test_bale_old_read(x, y, z)     # 第 1 步返回的坐标
   返回 cells：八块各自的方块名、方块态、aux；ok：都还是那种捆、都是竖着 / 朝上（arris:axis y / arris:facing up）。
   legacy 是每块读到的 arris:legacy_direction：0..3 跟着原来的朝向说明引擎是按 val（aux）拆的，全是 0 才是按方块态名字对。读完不拆，留在原地。
   2026-12-10 实机（主会话：main a24ff58 摆、存盘，换成这一版完整重启）：ok，8 块都还是那种捆、都竖着 / 朝上，
   legacy 是 [0, 1, 2, 3, 0, 1, 2, 3]，aux 读回来还是 0..3——引擎按 aux 读旧存档，arris:legacy_direction 接住了旧的 0..3，
   不能去掉（去掉的话旧的 aux 1..3 落进 arris:axis / arris:facing 的位，见 Shared/Rules/BaleFacing 的说明）。
"""
import math

from . import SceneUndo
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType
from ...Shared.Rules import BaleFacing

ABOVE, EAST, GAP, NEAR = 12, 3, 4, 3
STONE, AIR = "minecraft:stone", "minecraft:air"
_OFFSETS = ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))     # 网易 Facing 枚举的面
_STRAW_AXIS = ("y", "y", "z", "z", "x", "x")
_run = {}


def _name(pos, dim):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") or AIR


def _put(pos, name, dim):
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": 0}, 0, dim)


def _cases(origin):
    """[(方块, 点的面, 石头的位置, 捆放下的位置)]"""
    x0, y, z = origin
    found = []
    for block in BaleFacing.BALES:
        for face, (dx, dy, dz) in enumerate(_OFFSETS):
            stone = (x0 + GAP * len(found), y, z)
            found.append((block, face, stone, (stone[0] + dx, stone[1] + dy, stone[2] + dz)))
    return found


def _expected(block, face):
    if block == BaleFacing.STRAW_BALE:
        return {BaleFacing.AXIS: _STRAW_AXIS[face], BaleFacing.LEGACY_DIRECTION: 0}
    return {BaleFacing.FACING: BaleFacing.FACE_NAMES[face], BaleFacing.LEGACY_DIRECTION: 0}


def mcdk_test_bale_start():
    playerId = serverApi.GetPlayerList()[0]
    home = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    cases = _cases((int(math.floor(home[0])) + EAST, int(math.floor(home[1])) + ABOVE, int(math.floor(home[2]))))
    cells = [cell for _block, _face, stone, _cell in cases for cell in [stone] + [(stone[0] + dx, stone[1] + dy, stone[2] + dz)
                                                                                    for dx, dy, dz in _OFFSETS]]
    original = [(pos, SceneUndo.snapshot(pos, dim)) for pos in cells]
    for pos in cells:
        _put(pos, AIR, dim)
    for _block, _face, stone, _cell in cases:
        _put(stone, STONE, dim)
    notPlaced = [stone for _block, _face, stone, _cell in cases if _name(stone, dim) != STONE]
    notPlaced += [pos for pos in cells if pos not in [case[2] for case in cases] and _name(pos, dim) != AIR]
    if notPlaced:
        return {"case": "bale_start", "ok": False, "not_placed": notPlaced[:5], "not_restored": SceneUndo.restore(original, dim, inOrder=True)}
    flying = compFactory.CreateFly(playerId).IsPlayerFlying() is True
    compFactory.CreateFly(playerId).ChangePlayerFlyState(True)
    middle = cases[len(cases) // 2][2]
    compFactory.CreatePos(playerId).SetFootPos((middle[0] + 0.5, middle[1] + 1, middle[2] + NEAR + 0.5))
    item = compFactory.CreateItem(playerId)
    carried = item.GetPlayerItem(ItemPosType.CARRIED, 0, True)
    used = []
    for block, face, stone, _cell in cases:
        item.SetEntityItem(ItemPosType.CARRIED, {"newItemName": block, "newAuxValue": 0, "count": 1}, 0)
        used.append(compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(stone, ItemPosType.CARRIED, 0, face))
    item.SetEntityItem(ItemPosType.CARRIED, carried, 0)
    compFactory.CreateFly(playerId).ChangePlayerFlyState(flying)
    _run["bale"] = {"dim": dim, "cases": cases, "original": original, "used": used}
    compFactory.CreateGame(levelId).AddTimer(0.5, _ready)
    return {"case": "bale_start", "ok": True, "used": used, "collect_after": 1.0}


def _ready():
    run = _run.get("bale")
    if run is not None:
        run["ready"] = True


def _auxFacts():
    stateComp = compFactory.CreateBlockState(levelId)
    found = {}
    for block in BaleFacing.BALES:
        found[block] = {"states_of_aux": dict((aux, stateComp.GetBlockStatesFromAuxValue(block, aux)) for aux in range(4))}
        turned = {BaleFacing.AXIS: "x"} if block == BaleFacing.STRAW_BALE else {BaleFacing.FACING: "north"}
        turned[BaleFacing.LEGACY_DIRECTION] = 0
        found[block]["aux_of_turned"] = stateComp.GetBlockAuxValueFromStates(block, turned)
    return found


def _props():
    info = compFactory.CreateBlockInfo(levelId)
    found, ok = {}, True
    for block in BaleFacing.BALES:
        basic = info.GetBlockBasicInfo(block) or {}
        row = {"bare": info.GetDestroyTotalTime(block, None, None), "iron_hoe": info.GetDestroyTotalTime(block, "minecraft:iron_hoe", None),
               "solid": basic.get("solid"), "light": basic.get("blockLightAbsorption")}
        found[block] = row
        ok = ok and row["bare"] is not None and abs(row["bare"] - 0.75) < 0.02 and row["iron_hoe"] is not None \
            and abs(row["iron_hoe"] - 0.12) < 0.02 and row["solid"] is True and row["light"] == 15
    return found, ok


def mcdk_test_bale_collect():
    run = _run.get("bale")
    if run is None:
        return {"case": "bale", "ok": False, "error": "先调 mcdk_test_bale_start"}
    if not run.get("ready"):
        return {"case": "bale", "ok": False, "error": "too early"}
    _run.pop("bale")
    dim, cells, ok = run["dim"], [], True
    stateComp = compFactory.CreateBlockState(levelId)
    for block, face, _stone, cell in run["cases"]:
        name, states = _name(cell, dim), stateComp.GetBlockStates(cell, dim) or {}
        expected = _expected(block, face)
        good = name == block and all(states.get(key) == value for key, value in expected.items())
        cells.append({"block": block, "face": face, "cell": cell, "name": name, "states": states, "ok": good})
        ok = ok and good
    props, propsOk = _props()
    aux = _auxFacts()
    failed = SceneUndo.restore(run["original"], dim, inOrder=True)
    return {"case": "bale", "ok": ok, "cells": cells, "props": props, "props_ok": propsOk, "aux": aux, "not_restored": failed}


def mcdk_test_bale_old_read(x, y, z):
    """第 2 步：读改之前放下的八块捆（见文件开头）。"""
    playerId = serverApi.GetPlayerList()[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    stateComp, cells, ok = compFactory.CreateBlockState(levelId), [], True
    for k, block in enumerate(BaleFacing.BALES):
        for aux in range(4):
            pos = (x + 2 + 2 * aux, y + 5, z + 2 * k)
            info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
            states = stateComp.GetBlockStates(pos, dim) or {}
            upright = states.get(BaleFacing.AXIS) == "y" if block == BaleFacing.STRAW_BALE else states.get(BaleFacing.FACING) == "up"
            good = info.get("name") == block and upright
            cells.append({"pos": pos, "old_aux": aux, "name": info.get("name"), "aux": info.get("aux"), "states": states, "ok": good})
            ok = ok and good
    return {"case": "bale_old_read", "ok": ok, "cells": cells, "legacy": [cell["states"].get(BaleFacing.LEGACY_DIRECTION) for cell in cells]}
