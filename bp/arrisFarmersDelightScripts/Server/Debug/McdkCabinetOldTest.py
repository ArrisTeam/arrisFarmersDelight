# -*- coding: utf-8 -*-
"""McdkCabinetOldTest - 改成新格式之前摆下的橱柜（旧格式 1.10，aux 就是 facing_direction 2..5）换成新格式以后读出来什么样（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。用户定的（2026-12-10）：旧存档里摆着的橱柜朝向乱了不管；
这里看的是东西还在不在、读成开着门的会不会被随机刻换回来。要两个版本各跑一步：
1. 用改之前的版本（main 2defadc，橱柜还是旧格式）进世界，execute_code 跑下面这段，记下返回的坐标；等 1 秒（定时器摆好、放进苹果），
   存盘（暂停菜单开合一次、等 6 秒）、停游戏：
       from arrisFarmersDelightScripts.Server.Helpers.Engine import compFactory, levelId, serverApi
       pid = serverApi.GetPlayerList()[0]
       x, y, z = [int(v // 1) for v in compFactory.CreatePos(pid).GetFootPos()]
       info, items = compFactory.CreateBlockInfo(levelId), compFactory.CreateItem(levelId)
       cells = [(x + 2 + 2 * k, y + 5, z + 3) for k in range(4)]
       for cell in cells:
           info.SetBlockNew((cell[0], cell[1] - 1, cell[2]), {"name": "minecraft:stone", "aux": 0}, 0, 0)
           info.SetBlockNew(cell, {"name": "minecraft:air", "aux": 0}, 0, 0)
       def put(cells=cells, info=info, items=items):
           for k, cell in enumerate(cells):
               info.SetBlockNew(cell, {"name": "arris:oak_cabinet", "aux": 2 + k}, 0, 0)
               items.SpawnItemToContainer({"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 10 + k}, k, cell, 0)
       compFactory.CreateGame(levelId).AddTimer(0.5, put)
       return [x, y, z]
2. 换成这一版、完整重启进同一个世界：
       from arrisFarmersDelightScripts.Server.Debug import McdkCabinetOldTest as T
       return T.mcdk_test_cabinet_old_read(x, y, z)     # 第 1 步返回的坐标
   返回 cells：四个橱柜（旧的 aux 2 / 3 / 4 / 5，柜门原来朝北 / 南 / 西 / 东）各自的方块名、aux、方块态、第 k 格的苹果数（该是 10 + k）；
   ok：都还是橡木橱柜、苹果都在。朝向、开没开着只记不判（2026-12-10 主会话实机：旧的 2 / 3 / 4 / 5 读成 arris:facing south / south / west / west、
   arris:open 0 / 1 / 0 / 1、facing_direction 0，和"方块态按名字降序从低位排进 aux、引擎给的 facing_direction 排在最上面"推的一样）。
   然后对每个调一次随机刻的处理（Server/CabinetDoors.OnCabinetRandomTick）：读成开着门的换回关门；after_tick 再读一遍，
   ok_after_tick：都关着、苹果都在。读完不拆，留在原地。2026-12-10 主会话实机（2defadc 里摆、换 cab-a 的 6d46b75 完整重启读）：ok、ok_after_tick
   都是真，苹果 10 / 11 / 12 / 13 都在。
"""
from .. import CabinetDoors
from . import CabinetScene as Scene
from ..Helpers.Engine import compFactory, levelId, serverApi
from ...Shared.Rules import CabinetLook


def _cells(x, y, z):
    return [(x + 2 + 2 * k, y + 5, z + 3) for k in range(4)]


def _read(cells, dim):
    itemComp = compFactory.CreateItem(levelId)
    found = []
    for k, cell in enumerate(cells):
        apples = itemComp.GetContainerItem(cell, k, dim, True) or {}
        found.append(dict(Scene.block(cell, dim), pos=cell, old_aux=2 + k, states=Scene.states(cell, dim),
                          apples=apples.get("count") if apples.get("newItemName") == "minecraft:apple" else None))
    return found


def mcdk_test_cabinet_old_read(x, y, z):
    """第 2 步：读改之前摆下的四个橱柜（见文件开头），再各来一次随机刻。"""
    playerId = serverApi.GetPlayerList()[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    cells = _cells(x, y, z)
    before = _read(cells, dim)
    for cell in cells:
        CabinetDoors.OnCabinetRandomTick({"posX": cell[0], "posY": cell[1], "posZ": cell[2], "dimensionId": dim, "fullName": Scene.CABINET})
    after = _read(cells, dim)
    kept = lambda rows: all(row["name"] == Scene.CABINET and row["apples"] == 10 + k for k, row in enumerate(rows))   # noqa: E731
    return {"case": "cabinet_old_read", "ok": kept(before), "cells": before, "after_tick": after,
            "ok_after_tick": kept(after) and all(row["states"].get(CabinetLook.OPEN) == CabinetLook.CLOSED for row in after)}
