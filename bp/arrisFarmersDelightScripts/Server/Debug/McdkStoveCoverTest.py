# -*- coding: utf-8 -*-
"""McdkStoveCoverTest - 炉灶上面那格算不算盖住烤架的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。JE 的 isStoveTopCovered 看上面那格的形状碰不碰得到烤架区（对照表 B-024）；这边读引擎的 GetBlockClip
（选取框的包围盒）交给 Shared/Rules/StoveCover（Server/Stove.covered）。各种原版方块的选取框读出来是什么，这里量（2026-12-09 实机量过一遍：
摆得上的 10 种方块都回了盒子，连空气那一项共 11 项都和 JE 的判断对得上）：
在第一个玩家脚边 +z 21 那一行、+x 3 起隔一格摆点着的炉灶（下面一层石头），每座 0 号烤位放一块生牛肉，上面那格各摆一样东西：
    nothing 空气 / top_slab 上半砖 / bottom_slab 下半砖 / trapdoor_open 开着的活板门 / trapdoor_top 合着的上半活板门 / trapdoor_bottom 合着的下半活板门 /
    carpet 白地毯 / snow 一层雪 / torch 火把 / rail 铁轨 / pot 厨锅 / structure_void 结构空位 / fire 火
（半砖、活板门的状态摆上以后用 SetBlockStates 改；方块态的键名按读回来的有哪个用哪个：minecraft:vertical_half / top_slot_bit、open_bit、upside_down_bit）
两步，中间约 1.5 秒（炉灶每 0.25 秒查一次，盖住了就把东西丢出来）：
    from arrisFarmersDelightScripts.Server.Debug import McdkStoveCoverTest as T
    return T.mcdk_test_stove_cover_start()       # 摆场地，核对摆上了没有
    return T.mcdk_test_stove_cover_collect()     # 读回来，还原
collect 的返回：cases 里每一项 above（上面那格现在的方块名和状态）、clip（GetBlockClip 相对那一格的盒子，没有选取框是 []）、covered（Stove.covered 的判断）、
kept（牛肉还在不在烤位上）、expect（JE 算不算盖住）、ok（covered == expect 且 kept == not covered）。
collect 时上面那格已经不是摆上去的方块的项量不了：标成 skipped（写明"摆不上"和那一格现在是什么），ok 是 None，不算进顶上的 ok。
collect（和 start 没摆上、还原了的那次）的返回里 not_restored 是没放回去的格子（SceneUndo，不影响 ok）。
2026-12-09 实机：点着的炉灶上摆火（fire）、摆一层雪（snow），摆上去立刻就没了（collect 读回是空气），这两项每次都是 skipped。
顶上的 ok = 没跳过的每一项都 ok；skipped 列出跳过了哪几项。expect 对不上的看 clip：多半是那种方块的选取框和 JE 的形状不一样，记下来再按名字补进 StoveCover。
"""
import math
import time

from . import SceneUndo
from .. import Stove
from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity, GetBlockEntityData, GetEngineTypeStr
from ...Shared.Rules import BoardSupport

ROW_Z = 21
STOVE, STONE, AIR, BEEF = "arris:stove", "minecraft:stone", "minecraft:air", "minecraft:beef"
# (项, 上面摆的方块, 方块态 {键: 值}（按读回来的键挑第一个有的）, JE 算不算盖住)
CASES = (
    ("nothing", AIR, {}, False),
    ("top_slab", "minecraft:smooth_stone_slab", {"minecraft:vertical_half": "top", "top_slot_bit": True}, False),
    ("bottom_slab", "minecraft:smooth_stone_slab", {}, True),
    ("trapdoor_open", "minecraft:trapdoor", {"open_bit": True}, False),
    ("trapdoor_top", "minecraft:trapdoor", {"upside_down_bit": True}, False),
    ("trapdoor_bottom", "minecraft:trapdoor", {}, True),
    ("carpet", "minecraft:white_carpet", {}, True),
    ("snow", "minecraft:snow_layer", {}, True),
    ("torch", "minecraft:torch", {}, True),
    ("rail", "minecraft:rail", {}, True),
    ("pot", "arris:cooking_pot", {}, True),
    ("structure_void", "minecraft:structure_void", {}, False),
    ("fire", "minecraft:fire", {}, True),
)
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _set(pos, name, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name}, 0, dim)


def _states(pos, dim):
    return compFactory.CreateBlockState(levelId).GetBlockStates(pos, dim) or {}


def _shape(pos, dim, wanted):
    """摆上以后改方块态：wanted 里的键读回来有的才改。返回改了哪些。"""
    states = _states(pos, dim)
    changed = dict((key, value) for key, value in wanted.items() if key in states)
    if changed:
        states.update(changed)
        compFactory.CreateBlockState(levelId).SetBlockStates(pos, states, dim)
    return changed


def _items(row, dim):
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, row[0], row[1], dim) or []
    return set(entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item")


def mcdk_test_stove_cover_start():
    """测试函数：摆一排炉灶、上面各摆一样东西，核对摆上了没有；约 1.5 秒后调 collect。"""
    players = serverApi.GetPlayerList()
    if not players or "cover" in _run:
        return {"case": "stove_cover_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(math.floor(x)) + 3, int(math.floor(y)), int(math.floor(z)) + ROW_Z)
    row = ((base[0] - 1, base[1] - 2, base[2] - 2), (base[0] + 2 * len(CASES), base[1] + 3, base[2] + 2))
    run = {"dim": dim, "row": row, "items": _items(row, dim), "stoves": {}, "saved": [], "shaped": {}, "started": time.time()}
    missing = []
    for index, case in enumerate(CASES):
        stove = (base[0] + 2 * index, base[1], base[2])
        run["stoves"][case[0]] = stove
        for pos, name in (((stove[0], stove[1] - 1, stove[2]), STONE), (stove, STOVE), ((stove[0], stove[1] + 1, stove[2]), case[1])):
            run["saved"].append((pos, SceneUndo.snapshot(pos, dim)))
            _set(pos, name, dim)
            if _block(pos, dim)["name"] != name:
                missing.append((case[0], pos, name, _block(pos, dim)["name"]))
        data = GetBlockEntityData(dim, stove)
        if data:
            Stove.InitStoveData(data)
            data["0"] = {"itemDict": {"newItemName": BEEF, "newAuxValue": 0, "count": 1}, "cookTimer": Stove.COOK_TIMER}
        else:
            missing.append((case[0], stove, "block entity", None))
        run["shaped"][case[0]] = _shape((stove[0], stove[1] + 1, stove[2]), dim, case[2])
    _run["cover"] = run
    if missing:
        failed = _restore(_run.pop("cover"))
        return {"case": "stove_cover_start", "ok": False, "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）", "missing": missing,
                "not_restored": failed}
    return {"case": "stove_cover_start", "ok": True, "stoves": run["stoves"], "shaped": run["shaped"], "collect_after_seconds": 1.5}


def _restore(run):
    """放回原来的方块（SceneUndo），删掉这一排新掉的东西；返回没放回去的格子。"""
    dim = run["dim"]
    failed = SceneUndo.restore(run["saved"], dim)
    for entityId in _items(run["row"], dim) - run["items"]:
        DestroyEntity(entityId)
    return failed


def mcdk_test_stove_cover_collect():
    """测试函数：读每座炉灶上面那格的选取框、Stove.covered 的判断、牛肉还在不在，还原场地。"""
    run = _run.pop("cover", None)
    if not run:
        return {"case": "stove_cover_collect", "ok": False, "error": "not started"}
    dim, cases = run["dim"], {}
    for case in CASES:
        stove = run["stoves"][case[0]]
        above = (stove[0], stove[1] + 1, stove[2])
        box = BoardSupport.boxOf(compFactory.CreateBlockInfo(levelId).GetBlockClip(above, dim), above)
        data = GetBlockEntityData(dim, stove)
        kept = bool(data and data["0"] and data["0"].get("itemDict"))
        covered = Stove.covered(dim, stove)
        row = {"above": dict(_block(above, dim), states=_states(above, dim)), "clip": list(box) if box is not None else None,
               "shaped": run["shaped"][case[0]], "covered": covered, "kept": kept, "expect": case[3],
               "ok": covered == case[3] and kept == (not covered)}
        if row["above"]["name"] != case[1]:
            row.update(ok=None, skipped="摆不上：collect 时上面那格是 %s，不是摆上去的 %s" % (row["above"]["name"], case[1]))
        cases[case[0]] = row
    judged = [row["ok"] for row in cases.values() if "skipped" not in row]
    result = {"case": "stove_cover_collect", "ok": bool(judged) and all(judged), "cases": cases,
              "skipped": sorted(label for label, row in cases.items() if "skipped" in row), "seconds": round(time.time() - run["started"], 1)}
    result["not_restored"] = _restore(run)
    return result
