# -*- coding: utf-8 -*-
"""McdkCrumbsTest - 盛菜、吃派、切派、收菌落飞方块碎屑的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。JE 的 sendParticles(BLOCK, …)（规则 Shared/Rules/BlockCrumbs，客户端 Client/Endpoints.PlayBlockCrumbs，粒子 arris:block_crumbs；
对照表 B-209、B-235、B-238、A-114）。在第一个玩家脚边 -z 11 那一行、+x 0 起隔一格摆（每格下面一块石头，菌落下面是菌丝；原来的方块记着，collect 放回去）：
    serve          整份的烤鸡（arris:roast_chicken_block_stage0）   手拿碗点它      期望：盛一份，方块中心飞 3 颗 roast_chicken 色的碎屑
    pie_eat        苹果派                                           手拿木棍点它    期望：吃一块，(0.5, 0.3, 0.5) 飞 3 颗 apple_pie_top 色的
    pie_cut        巧克力派                                         手拿铁刀点它    期望：切下一块，同一处飞 3 颗 chocolate_pie_top 色的
    colony_shears  满龄的棕色菌落（growth 7）                       手拿剪刀点它    期望：剪一个，方块中心飞 3 颗 brown_mushroom_colony_stage3 色的
    colony_knife   满龄的红色菌落（growth 7）                       手拿铁刀点它    期望：全割下，方块中心飞 10 颗 red_mushroom_colony_stage3 色的、散得开一倍
四步，前三步之间各等约 1 秒（一个函数里不能等）：
    from arrisFarmersDelightScripts.Server.Debug import McdkCrumbsTest as T
    return T.mcdk_test_crumbs_start()      # 摆场地，核对摆上了没有（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）
    return T.mcdk_test_crumbs_use()        # 拿东西 PlayerUseItemToPos 点每一格（真的走 ServerBlockUseEvent），记下发给客户端的每一阵碎屑
    return T.mcdk_test_crumbs_puff()       # 截图用：把 use 记下的那几阵原样再发一遍（可以反复调；碎屑最多飞 2 秒）
    return T.mcdk_test_crumbs_collect()    # 还原场地、手上的东西，删掉这一行新掉的东西
use 的返回：cases 里每一项 used（PlayerUseItemToPos 的返回，只记不算）、bursts（发出去的每一阵：at、count、spread、color）、expect、ok；顶上的 ok = 每一项正好一阵、和期望一样。
collect（和 start 没摆上、还原了的那次）的返回里 not_restored 是没放回去的格子（SceneUndo，不影响 ok）。
2026-12-10 实机（3.10.0.467018，单机，没装前置包，完整重启后）：use ok，五格各正好一阵，起点、个数、散布、颜色都和期望一样；五格的 used 都是 False
（PlayerUseItemToPos 返回 False，处理函数照样跑了、碎屑照样发了）；客户端 CreateParticleSystem(None).Create("arris:block_crumbs", …) 返回了编号；
截图里看得到染色的小方块往上蹦、再落下（红菌落那一阵是红的）。
开发世界是创造模式：碗、刀、剪刀都不扣，吃派不看饥饿值。要人看的：每一格冒出几颗小方块碎屑、颜色像那块方块（烤鸡的焦黄、苹果派的浅棕、
巧克力派的深棕、棕菌落的灰棕、红菌落的红），往上带着往四周蹦一下再落下、在地上停一会儿消失（JE 的 TerrainParticle：0.2 ~ 2 秒）；割菌落那一阵最多、最散。
"""
import math
import time

from . import SceneUndo
from .. import FoodBlocks, MushroomColony
from ..Helpers import Fx
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, DestroyEntity, GetCarriedItem, GetEngineTypeStr, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Data.CrumbColors import CrumbColors
from ...Shared.Rules import BlockCrumbs, ColonyRules

ROW_Z = -11
AIR, STONE, MYCELIUM = "minecraft:air", "minecraft:stone", "minecraft:mycelium"
UP = 1
FULL_COLONY = {ColonyRules.GROWTH_STATE: ColonyRules.PLACED_GROWTH}
# (项, x 偏移, 那一格摆什么, 下面那格, 手里拿什么, 期望的那一阵（BlockCrumbs 的 kind）, 期望的贴图, 摆好以后设的方块态)
CASES = (
    ("serve", 0, "arris:roast_chicken_block_stage0", STONE, "minecraft:bowl", BlockCrumbs.SERVE, "roast_chicken", None),
    ("pie_eat", 2, "arris:apple_pie", STONE, "minecraft:stick", BlockCrumbs.PIE, "apple_pie_top", None),
    ("pie_cut", 4, "arris:chocolate_pie", STONE, "arris:iron_knife", BlockCrumbs.PIE, "chocolate_pie_top", None),
    ("colony_shears", 6, "arris:brown_mushroom_colony", MYCELIUM, "minecraft:shears", BlockCrumbs.COLONY_SHEARS,
     "brown_mushroom_colony_stage3", FULL_COLONY),
    ("colony_knife", 8, "arris:red_mushroom_colony", MYCELIUM, "arris:iron_knife", BlockCrumbs.COLONY_KNIFE,
     "red_mushroom_colony_stage3", FULL_COLONY),
)
SENDERS = (FoodBlocks, MushroomColony)          # 发碎屑的模块：use 的时候把它们手里的 ToAllPlayerBlockCrumbs 换成记账的
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _items(row, dim):
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, row[0], row[1], dim) or []
    return set(entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item")


def _place(cell, name, dim):
    compFactory.CreateBlockInfo(levelId).SetBlockNew(cell, {"name": name}, 0, dim)
    return _block(cell, dim)["name"] == name


def expected(case, pos, dim):
    """这一项期望发出去的那一阵（和 Server 发的同一个算法，坐标是这一格的）。"""
    burst = BlockCrumbs.burst(case[5], pos, case[6], CrumbColors)
    burst["dimensionId"] = dim
    return burst


def mcdk_test_crumbs_start():
    """测试函数：摆一排格子，核对摆上了没有；约 1 秒后调 use。"""
    players = serverApi.GetPlayerList()
    if not players or "crumbs" in _run:
        return {"case": "crumbs_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)) + ROW_Z)
    row = ((base[0] - 1, base[1] - 2, base[2] - 2), (base[0] + 10, base[1] + 3, base[2] + 2))
    run = {"dim": dim, "player": playerId, "hand": GetCarriedItem(playerId, True), "row": row, "items": _items(row, dim),
           "positions": {}, "saved": [], "started": time.time()}
    missing = []
    for case in CASES:
        pos = (base[0] + case[1], base[1], base[2])
        run["positions"][case[0]] = pos
        for cell, name in (((pos[0], pos[1] - 1, pos[2]), case[3]), (pos, case[2])):
            run["saved"].append((cell, SceneUndo.snapshot(cell, dim)))
            if not _place(cell, name, dim):
                missing.append((case[0], cell, name, _block(cell, dim)["name"]))
        if case[7]:
            states = compFactory.CreateBlockState(levelId)
            states.SetBlockStates(pos, case[7], dim)
            got = states.GetBlockStates(pos, dim) or {}
            if any(got.get(key) != value for key, value in case[7].items()):
                missing.append((case[0], pos, case[7], got))
    _run["crumbs"] = run
    if missing:
        failed = _restore(_run.pop("crumbs"))
        return {"case": "crumbs_start", "ok": False, "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）", "missing": missing,
                "not_restored": failed}
    return {"case": "crumbs_start", "ok": True, "positions": run["positions"], "use_after_seconds": 1}


def _recorder(sink):
    def record(dimensionId, burst):
        sink.append({"dimensionId": dimensionId, "burst": burst})
        Fx.ToAllPlayerBlockCrumbs(dimensionId, burst)
    return record


def mcdk_test_crumbs_use():
    """测试函数：拿东西点每一格，记下发出去的碎屑。"""
    run = _run.get("crumbs")
    if not run or "cases" in run:
        return {"case": "crumbs_use", "ok": False, "error": "not started" if not run else "already used"}
    run["cases"], run["sent"] = {}, []
    for case in CASES:
        pos, sink = run["positions"][case[0]], []
        real = [(module, module.ToAllPlayerBlockCrumbs) for module in SENDERS]
        for module, _send in real:
            module.ToAllPlayerBlockCrumbs = _recorder(sink)
        try:
            SetCarriedItem(run["player"], {"newItemName": case[4], "newAuxValue": 0, "count": 1})
            ResetPlayerUsedCD(run["player"])
            used = compFactory.CreateBlockInfo(run["player"]).PlayerUseItemToPos(pos, ItemPosType.CARRIED, 0, UP)
        finally:
            for module, send in real:
                module.ToAllPlayerBlockCrumbs = send
        bursts = [dict(entry["burst"] or {}, dimensionId=entry["dimensionId"]) for entry in sink]
        want = expected(case, pos, run["dim"])
        run["cases"][case[0]] = {"used": used, "bursts": bursts, "expect": want, "ok": bursts == [want]}
        run["sent"] += sink
    return {"case": "crumbs_use", "ok": all(case["ok"] for case in run["cases"].values()), "cases": run["cases"]}


def mcdk_test_crumbs_puff():
    """测试函数（截图用）：把 use 记下的每一阵原样再发一遍。"""
    run = _run.get("crumbs")
    if not run or not run.get("sent"):
        return {"case": "crumbs_puff", "ok": False, "error": "use 还没记下东西"}
    for entry in run["sent"]:
        Fx.ToAllPlayerBlockCrumbs(entry["dimensionId"], entry["burst"])
    return {"case": "crumbs_puff", "ok": True, "sent": len(run["sent"])}


def _restore(run):
    """放回原来的方块（SceneUndo）和手上的东西，删掉这一行新掉的东西；返回没放回去的格子。"""
    dim = run["dim"]
    failed = SceneUndo.restore(run["saved"], dim)
    SetCarriedItem(run["player"], run["hand"])
    for entityId in _items(run["row"], dim) - run["items"]:
        DestroyEntity(entityId)
    return failed


def mcdk_test_crumbs_collect():
    """测试函数：还原场地、手上的东西，删掉这一行新掉的东西。"""
    run = _run.pop("crumbs", None)
    if not run:
        return {"case": "crumbs_collect", "ok": False, "error": "not started"}
    failed = _restore(run)
    return {"case": "crumbs_collect", "ok": True, "seconds": round(time.time() - run["started"], 1), "not_restored": failed}
