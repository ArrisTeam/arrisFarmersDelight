# -*- coding: utf-8 -*-
"""McdkBoardCrumbsTest - 经典砧板切一件飞物品碎片的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。JE 的 CuttingBoardBlockEntity.spawnCuttingParticles（规则 Shared/Rules/ItemCrumbs，客户端 Client/Endpoints.PlayCrumbs，
粒子 arris:item_crumbs；对照表 B-171 的大小和运动）。在第一个玩家脚边 -z 16 那一格摆一块砧板（下面一块石头，上面那格清成空气；原来的方块记着，
collect 放回去），板上放 2 个卷心菜（直接写方块实体数据，同 McdkClassicUseTest）；use 拿铁刀 PlayerUseItemToPos 点它（真的走 ServerBlockUseEvent，
Server/CuttingBoard 切下一件），记下服务端发给客户端的每一阵——服务端只发维度、砧板那一格、这件东西的名字，起点、个数、初速、颜色由客户端照 ItemCrumbs 算。
四步，前三步之间各等约 1 秒（一个函数里不能等）：
    from arrisFarmersDelightScripts.Server.Debug import McdkBoardCrumbsTest as T
    return T.mcdk_test_board_crumbs_start()      # 摆场地、放卷心菜，核对摆上了没有（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）
    return T.mcdk_test_board_crumbs_use()        # 拿铁刀点砧板，记下发出去的那一阵
    return T.mcdk_test_board_crumbs_puff()       # 截图用：把 use 记下的那一阵原样再发一遍（可以反复调；碎片最多飞 2 秒）
    return T.mcdk_test_board_crumbs_collect()    # 清掉板上剩下的、还原场地和手上的东西，删掉这一格周围新掉的东西（切出来的卷心菜叶）
use 的返回：used（PlayerUseItemToPos 的返回，只记不算：2026-12-10 McdkCrumbsTest 那几格读回来都是 False，处理函数照样跑了）、sent（发出去的每一阵）、
expect、left（板上还剩几个，该是 1）、client（客户端照 ItemCrumbs 会放的起点和发射器变量，只供对照）；ok = 正好一阵、和 expect 一样、板上剩 1 个。
collect（和 start 没摆上、还原了的那次）的返回里 not_restored 是没放回去的格子（SceneUndo，不影响 ok）。
开发世界是创造模式：刀不掉耐久。写这一版时没进过游戏；新粒子要完整重启才有。
要人看的（从侧面平视、离 2 ~ 4 格）：砧板中心上方冒出 5 颗卷心菜绿的小方块，大小和盛菜 / 吃派的方块碎屑一样（半边长 0.05 ~ 0.1 格；2026-12-10 之前
借站点的细屑，只有它的十分之一），往四周散开、落在板上 / 地上停一会儿消失（0.2 ~ 2 秒）；比方块碎屑蹦得低、散得近（JE 自带的向上那一份只有十分之一，
主要是各方向标准差 1 格/秒的随机速度，有的一出来就往下落）。
"""
import math
import time

from . import SceneUndo
from .. import BoardStock
from ..Helpers import Fx
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, DestroyEntity, GetBlockEntityData, GetCarriedItem, \
    GetEngineTypeStr, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Data.FoodColors import FoodColors
from ...Shared.Rules import ItemCrumbs

ROW_Z, UP = -16, 1
BOARD, STONE, AIR = "arris:cutting_board", "minecraft:stone", "minecraft:air"
CABBAGE, KNIFE = "arris:cabbage", "arris:iron_knife"
_run = {}


def _item(name, count=1):
    return {"newItemName": name, "newAuxValue": 0, "count": count}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _items(area, dim):
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, area[0], area[1], dim) or []
    return set(entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item")


def expected(pos, dim):
    """use 期望发出去的那一阵（CuttingBoard._cutOne 经 BoardStock.showCut 调 Fx.ToAllPlayerCrumbs 的参数）。"""
    return {"dimensionId": dim, "blockPos": tuple(pos), "itemName": CABBAGE}


def clientSide(pos):
    """客户端收到这一阵会放什么（Client/Endpoints.PlayCrumbs 的算法）：起点和发射器变量。"""
    color = FoodColors.get(CABBAGE, ItemCrumbs.DEFAULT_COLOR)
    return {"particle": ItemCrumbs.PARTICLE, "at": ItemCrumbs.startOf(ItemCrumbs.BOARD, pos),
            "variables": dict(ItemCrumbs.emitterVariables(ItemCrumbs.BOARD, color))}


def mcdk_test_board_crumbs_start():
    """测试函数：摆砧板、放 2 个卷心菜，核对摆上了没有；约 1 秒后调 use。"""
    players = serverApi.GetPlayerList()
    if not players or "board" in _run:
        return {"case": "board_crumbs_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    pos = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)) + ROW_Z)
    area = ((pos[0] - 3, pos[1] - 2, pos[2] - 3), (pos[0] + 3, pos[1] + 3, pos[2] + 3))
    run = {"dim": dim, "player": playerId, "pos": pos, "hand": GetCarriedItem(playerId, True), "area": area, "items": _items(area, dim),
           "saved": [], "started": time.time()}
    missing = []
    for cell, name in (((pos[0], pos[1] + 1, pos[2]), AIR), ((pos[0], pos[1] - 1, pos[2]), STONE), (pos, BOARD)):
        run["saved"].append((cell, SceneUndo.snapshot(cell, dim)))
        compFactory.CreateBlockInfo(levelId).SetBlockNew(cell, {"name": name}, 0, dim)
        if _block(cell, dim)["name"] != name:
            missing.append((cell, name, _block(cell, dim)["name"]))
    data = GetBlockEntityData(dim, pos) if not missing else None
    if data:
        data["cuttingDict"] = _item(CABBAGE, 2)
    elif not missing:
        missing.append((pos, "cuttingDict", None))
    _run["board"] = run
    if missing:
        failed = _restore(_run.pop("board"))
        return {"case": "board_crumbs_start", "ok": False, "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）", "missing": missing,
                "not_restored": failed}
    return {"case": "board_crumbs_start", "ok": True, "pos": pos, "use_after_seconds": 1}


def mcdk_test_board_crumbs_use():
    """测试函数：拿铁刀点砧板，记下发出去的碎片。"""
    run = _run.get("board")
    if not run or "sent" in run:
        return {"case": "board_crumbs_use", "ok": False, "error": "not started" if not run else "already used"}
    sent = []
    real = BoardStock.ToAllPlayerCrumbs

    def record(dimensionId, blockPos, itemName):
        sent.append({"dimensionId": dimensionId, "blockPos": tuple(blockPos), "itemName": itemName})
        real(dimensionId, blockPos, itemName)
    BoardStock.ToAllPlayerCrumbs = record
    try:
        SetCarriedItem(run["player"], _item(KNIFE))
        ResetPlayerUsedCD(run["player"])
        used = compFactory.CreateBlockInfo(run["player"]).PlayerUseItemToPos(run["pos"], ItemPosType.CARRIED, 0, UP)
    finally:
        BoardStock.ToAllPlayerCrumbs = real
    run["sent"] = sent
    data = GetBlockEntityData(run["dim"], run["pos"])
    board = data["cuttingDict"] if data else None
    left = board["count"] if board else 0
    want = expected(run["pos"], run["dim"])
    return {"case": "board_crumbs_use", "ok": sent == [want] and left == 1, "used": used, "sent": sent, "expect": want, "left": left,
            "client": clientSide(run["pos"])}


def mcdk_test_board_crumbs_puff():
    """测试函数（截图用）：把 use 记下的那一阵原样再发一遍。"""
    run = _run.get("board")
    if not run or not run.get("sent"):
        return {"case": "board_crumbs_puff", "ok": False, "error": "use 还没记下东西"}
    for entry in run["sent"]:
        Fx.ToAllPlayerCrumbs(entry["dimensionId"], entry["blockPos"], entry["itemName"])
    return {"case": "board_crumbs_puff", "ok": True, "sent": len(run["sent"])}


def _restore(run):
    """清掉板上剩下的，放回原来的方块（SceneUndo）和手上的东西，删掉新掉的东西；返回没放回去的格子。"""
    dim = run["dim"]
    data = GetBlockEntityData(dim, run["pos"])
    if data and _block(run["pos"], dim)["name"] == BOARD:
        data["cuttingDict"] = None            # 板上剩下的不让拆板时撒出来
    failed = SceneUndo.restore(run["saved"], dim)
    SetCarriedItem(run["player"], run["hand"])
    for entityId in _items(run["area"], dim) - run["items"]:
        DestroyEntity(entityId)
    return failed


def mcdk_test_board_crumbs_collect():
    """测试函数：清掉板上剩下的、还原场地和手上的东西，删掉这一格周围新掉的东西。"""
    run = _run.pop("board", None)
    if not run:
        return {"case": "board_crumbs_collect", "ok": False, "error": "not started"}
    failed = _restore(run)
    return {"case": "board_crumbs_collect", "ok": True, "seconds": round(time.time() - run["started"], 1), "not_restored": failed}
