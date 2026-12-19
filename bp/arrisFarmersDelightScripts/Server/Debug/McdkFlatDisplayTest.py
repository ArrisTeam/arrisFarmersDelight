# -*- coding: utf-8 -*-
"""McdkFlatDisplayTest - 砧板上照 JE 平躺的方块物品排成一排给人看（游戏内自检，服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。Shared/Data/FlatBlockItems 里 ShownAs 的每一件（农夫乐事的两种菌落、下游经 ext.registerFlatDisplay 登记的），加上名单里农夫乐事的砧板
自己不切的 18 种（厨锅、摆盘、附属包用的 12 种原版东西：竹子、蘑菇、菌、菌索……，6 种整盘的大菜；切得了的花和野生作物 2026-11-18 看过），各摆一块砧板、放 1 个，后面接三块对照：
虞美人（引擎画成平面图的方块物品，平躺）、生牛肉（普通物品，平躺）、橡木原木（真的方块，立着）。在第一个玩家北边 4 格起、和脚一样高，从西往东排，
一行最多 12 块，排满了往北隔一格再排；每块下面垫一块石头、上面那格清成空气；原来的方块记着，collect 放回去。
    from arrisFarmersDelightScripts.Server.Debug import McdkFlatDisplayTest as T
    return T.mcdk_test_flat_display_start()
    return T.mcdk_test_flat_display_collect()
start 的返回：boards 照摆的先后每块板的坐标、上面的物品、画成哪一件、引擎说的物品类型；wrong 该是空的——物品引擎不认识、不是方块物品（用不着登），
显示用的那件没有定义、或者它也是方块物品；missing 是没摆上的格子（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）。
要人看的（离 2 ~ 3 格从侧面平视）：除了最后那块原木，每一件都平躺在板面上，和生牛肉一样高，不浮、不陷、不立着，图就是它自己的图标，从南边看是正的
（板都朝南，没人开过站的板上东西跟着板的朝向）。
"""
import math

from . import SceneUndo
from ..Helpers.BlockItems import PublishBoard
from ..Helpers.Engine import GetBlockEntityData, GetBlockName, compFactory, levelId, serverApi
from ...Shared.Data.FlatBlockItems import FlatBlockItems, ShownAs
from ...Shared.Data.ItemMasks import ItemMasks

BOARD, STONE, AIR, NORTH, ROW = "arris:cutting_board", "minecraft:stone", "minecraft:air", 4, 12
CONTROLS = ("minecraft:poppy", "minecraft:beef", "minecraft:oak_log")
_run = {}


def _type(name):
    """引擎说的物品类型（普通物品是空串）；没有这件物品是 None。"""
    info = compFactory.CreateItem(levelId).GetItemBasicInfo(name, 0)
    return None if info is None else info.get("itemType") or ""


def _problems(name, shown):
    """这一行登记哪里不对（没有是 []）。"""
    kind, other = _type(name), "" if shown == name else _type(shown)
    found = [] if kind == "block" else ["引擎不认识这件物品" if kind is None else "不是方块物品，用不着登记"]
    return found + (["显示用的 %s 没有定义" % shown] if other is None else ["显示用的 %s 也是方块物品" % shown] if other == "block" else [])


def mcdk_test_flat_display_start():
    """测试函数：核对要平躺的每一件，各摆一块砧板排成一排。"""
    players = serverApi.GetPlayerList()
    if not players or _run:
        return {"case": "flat_display_start", "ok": False, "error": "no player" if not players else "already running"}
    foot, dim = compFactory.CreatePos(players[0]).GetFootPos(), compFactory.CreateDimension(players[0]).GetEntityDimensionId()
    listed = set(ShownAs) | set(name for name in FlatBlockItems if name not in ItemMasks)        # 农夫乐事的砧板切得了的都有图标掩码
    names = sorted(listed) + list(CONTROLS)
    west, y, north = int(math.floor(foot[0])) - min(len(names), ROW) // 2, int(math.floor(foot[1])), int(math.floor(foot[2])) - NORTH
    _run.update(dim=dim, saved=[], boards=[])
    missing, boards, wrong = [], [], []
    for index, name in enumerate(names):
        x, z, shown = west + index % ROW, north - 2 * (index // ROW), ShownAs.get(name, name)
        for cell, block in (((x, y + 1, z), AIR), ((x, y - 1, z), STONE), ((x, y, z), BOARD)):
            _run["saved"].append((cell, SceneUndo.snapshot(cell, dim)))
            compFactory.CreateBlockInfo(levelId).SetBlockNew(cell, {"name": block, "aux": 0}, 0, dim)
            if GetBlockName(cell, dim) != block:
                missing.append([list(cell), block])
        data = GetBlockEntityData(dim, (x, y, z))
        if data:
            item = {"newItemName": name, "newAuxValue": 0, "count": 1}
            data["cuttingDict"] = item
            PublishBoard(dim, (x, y, z), item)
            _run["boards"].append((x, y, z))
        boards.append({"pos": [x, y, z], "item": name, "shown": shown, "type": _type(name)})
        wrong.extend("%s：%s" % (name, problem) for problem in (_problems(name, shown) if name in listed else ()))
    return {"case": "flat_display_start", "ok": not missing and not wrong and len(_run["boards"]) == len(names), "boards": boards, "wrong": wrong, "missing": missing}


def mcdk_test_flat_display_collect():
    """测试函数：板上的先清掉（拆板时不撒出来），方块放回原来的。"""
    if not _run:
        return {"case": "flat_display_collect", "ok": False, "error": "not started"}
    dim, saved, boards = _run["dim"], _run["saved"], _run["boards"]
    _run.clear()
    for pos in boards:
        data = GetBlockEntityData(dim, pos)
        if data and GetBlockName(pos, dim) == BOARD:
            data["cuttingDict"] = None
            PublishBoard(dim, pos, None)
    failed = SceneUndo.restore(saved, dim)
    return {"case": "flat_display_collect", "ok": not failed, "not_restored": failed}
