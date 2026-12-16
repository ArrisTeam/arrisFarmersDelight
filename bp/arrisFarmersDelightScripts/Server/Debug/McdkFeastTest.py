# -*- coding: utf-8 -*-
"""McdkFeastTest - 盛宴、派要下面撑着的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。JE 的 FeastBlock / PieBlock.canSurvive（canSupportRigidBlock，规则 Shared/Rules/RigidSupport）：放不下、下面没了就掉
（Server/FoodBlocks.py 的 OnTryPlaceFeast / OnFoodBlockNeighborChanged，Server/ItemToBlock.py 放派之前问 standsOn；对照表 B-202、B-231）。
在第一个玩家脚边 +z 13 那一行、+x 3 起隔一格摆（原来的方块记着，collect 放回去）：
    feast       石头上一份整份的烤鸡                    break：石头换成空气      期望：烤鸡没了，掉出它的战利品（整份的物品）
    ham         石头上吃了两份的蜂蜜火腿（stage2）      break：石头换成空气      期望：火腿没了，掉一个碗、一根骨头（战利品表 honey_glazed_ham.json；
                                                                                       JE 的 honey_glazed_ham_block 不是整份时掉碗 + 骨头）
    pie         石头上一个苹果派                        break：石头换成空气      期望：派没了，什么都不掉（战利品表是空的）
    carpet      石头上一个苹果派，石头下面再一块石头    break：石头换成白地毯    期望：派没了（地毯盖不住外圈）
    control     石头上一个苹果派                        break：石头换成泥土      期望：派还在
    place_side  一块石头，它西边那格下面是空气          break：手拿整份烤鸡 PlayerUseItemToPos 点石头的西面    期望：西边那格还是空气（放不下）
    place_top   一块石头                                break：手拿整份烤鸡点石头的上面                        期望：上面那格是烤鸡
    pie_side    同 place_side                           break：手拿苹果派物品点石头的西面                      期望：西边那格还是空气
三步，中间各等约 1 秒（一个函数里不能等）：
    from arrisFarmersDelightScripts.Server.Debug import McdkFeastTest as T
    return T.mcdk_test_feast_support_start()     # 摆场地，核对摆上了没有（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）
    return T.mcdk_test_feast_support_break()     # 换掉下面那格、两次放置；返回 used（PlayerUseItemToPos 的返回）
    return T.mcdk_test_feast_support_collect()   # 读每一格、附近新掉的东西（名字 x 数量），还原场地和手上的东西
collect 的返回：cases 里每一项 cell（那一格现在的方块名）、drops、expect、ok；顶上的 ok = 每一项都 ok（掉落只核 ham 的碗和骨头、pie 什么都不掉）；
not_restored：没放回去的格子（SceneUndo，不影响 ok）。start 摆不上时也还原，返回里同样有 not_restored。
2026-12-09 实机：除了 ham（那时期望只写了碗）都过了；ham 掉的是 1 根骨头 + 1 个碗，和 JE 的战利品表一样，期望照它改了。
place_side / pie_side 两项那次 PlayerUseItemToPos 回 False、西边那格还是空气（同一次 place_top 回 True、放上去了）。
2026-12-17 第五轮实机：ham 照样掉骨头 + 碗，碗落在 +z 隔壁那一格（火腿那格往 +z 1.34 格），可搜掉落物的终点是坐标、终点那一格不在里面，
碗没数到、也没收走，ham 报不 ok。之后照 McdkPistonTest._items 终点每个方向加 1，_near 在 z 方向认这一排前后各一格（那边没有别的项）。

寻路当障碍（JE 的 FeastBlock / PieBlock / BasketBlock isPathfindable 假，方块 JSON 写 netease:pathable false；对照表 B-216、B-243）
只把引擎认下的值读回来，生物真的绕不绕没量：
    return T.mcdk_test_feast_pathable()          # 一步：GetBlockBasicInfo(方块名) 的 pathable，ok = 37 个盛宴 / 派方块和两种篮子都读回 False
2026-12-09 实机：37 个盛宴 / 派方块读回都是 False（两种篮子是之后加的，还没读过）。
"""
import math
import time

from . import SceneUndo
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType, DestroyEntity, GetCarriedItem, GetEngineTypeStr, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Data.Food import pieList, platePackagedFoodDict

ROW_Z = 13
AIR, STONE, DIRT, CARPET = "minecraft:air", "minecraft:stone", "minecraft:dirt", "minecraft:white_carpet"
CHICKEN, HAM, PIE, PIE_ITEM = "arris:roast_chicken_block_stage0", "arris:honey_glazed_ham_block_stage2", "arris:apple_pie", "arris:apple_pie_item"
UP, WEST = 1, 4
BASKETS = ("arris:basket", "arris:wooden_basket")   # 竹篮（JE 的 bamboo_basket）、木篮：JE 的 BasketBlock 也是 isPathfindable 假
# (项, x 偏移, 那一格摆什么, 下面那格, 下面再下一格, break 时怎么做, 期望那一格是什么, 期望的掉落 None = 不核)
CASES = (
    ("feast", 3, CHICKEN, STONE, None, ("below", AIR), AIR, None),
    ("ham", 5, HAM, STONE, None, ("below", AIR), AIR, [("minecraft:bone", 1), ("minecraft:bowl", 1)]),
    ("pie", 7, PIE, STONE, None, ("below", AIR), AIR, []),
    ("carpet", 9, PIE, STONE, STONE, ("below", CARPET), AIR, None),
    ("control", 11, PIE, STONE, None, ("below", DIRT), PIE, []),
    ("place_side", 14, STONE, None, None, ("use", CHICKEN, WEST), AIR, None),
    ("place_top", 17, AIR, STONE, None, ("use", CHICKEN, UP), CHICKEN, None),
    ("pie_side", 20, STONE, None, None, ("use", PIE_ITEM, WEST), AIR, None),
)
_run = {}


def _block(pos, dim):
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    return {"name": info.get("name"), "aux": info.get("aux") or 0}


def _set(pos, name, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name}, 0, dim)


def _items(row, dim):
    """row 两头那两格之间的掉落物，两头那两格也算：GetEntitiesInSquareArea 的终点是坐标，每个方向加 1 才含终点那一格（照 McdkPistonTest._items）。"""
    low, high = row
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, (high[0] + 1, high[1] + 1, high[2] + 1), dim) or []
    return set(entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item")


def _target(case, pos):
    """这一项看哪一格：放置的两项是点的那一面外侧那一格，别的是摆的那一格。"""
    how = case[5]
    if how[0] == "use" and how[2] == WEST:
        return (pos[0] - 1, pos[1], pos[2])
    return pos


def _cells(case, pos):
    """这一项要动的格子和要摆的方块（从下往上）：下面再下一格、下面那格、那一格；放在侧面的两项，西边那格和它下面清成空气。"""
    x, y, z = pos
    cells = [((x, y - 2, z), case[4] or AIR), ((x, y - 1, z), case[3] or AIR), (pos, case[2])]
    if case[5][0] == "use" and case[5][2] == WEST:
        cells += [((x - 1, y - 1, z), AIR), ((x - 1, y, z), AIR)]
    if case[5][0] == "use" and case[5][2] == UP:
        cells = [((x, y - 2, z), STONE), ((x, y - 1, z), case[3]), ((x, y, z), AIR)]
    return cells


def mcdk_test_feast_support_start():
    """测试函数：摆一排格子，核对摆上了没有；约 1 秒后调 break。"""
    players = serverApi.GetPlayerList()
    if not players or "feast" in _run:
        return {"case": "feast_support_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(math.floor(x)), int(math.floor(y)), int(math.floor(z)) + ROW_Z)
    row = ((base[0], base[1] - 3, base[2] - 1), (base[0] + 22, base[1] + 3, base[2] + 1))
    run = {"dim": dim, "player": playerId, "hand": GetCarriedItem(playerId, True), "row": row, "items": _items(row, dim),
           "positions": {}, "saved": [], "started": time.time()}
    missing = []
    for case in CASES:
        pos = (base[0] + case[1], base[1], base[2])
        run["positions"][case[0]] = pos
        for cell, name in _cells(case, pos):
            run["saved"].append((cell, SceneUndo.snapshot(cell, dim)))
            _set(cell, name, dim)
            if _block(cell, dim)["name"] != name:
                missing.append((case[0], cell, name, _block(cell, dim)["name"]))
    _run["feast"] = run
    if missing:
        failed = _restore(_run.pop("feast"))
        return {"case": "feast_support_start", "ok": False, "error": "场景没摆上（进世界头几秒、离玩家太远时 SetBlockNew 会悄悄失败）", "missing": missing,
                "not_restored": failed}
    return {"case": "feast_support_start", "ok": True, "positions": run["positions"], "break_after_seconds": 1}


def mcdk_test_feast_support_break():
    """测试函数：换掉下面那格、拿东西点那几面；约 1 秒后调 collect。"""
    run = _run.get("feast")
    if not run or run.get("broken"):
        return {"case": "feast_support_break", "ok": False, "error": "not started" if not run else "already broken"}
    run["broken"] = True
    used = {}
    for case in CASES:
        pos, how = run["positions"][case[0]], case[5]
        if how[0] == "below":
            used[case[0]] = _set((pos[0], pos[1] - 1, pos[2]), how[1], run["dim"])
        else:
            SetCarriedItem(run["player"], {"newItemName": how[1], "newAuxValue": 0, "count": 1})
            ResetPlayerUsedCD(run["player"])
            clicked = pos if how[2] == WEST else (pos[0], pos[1] - 1, pos[2])
            used[case[0]] = compFactory.CreateBlockInfo(run["player"]).PlayerUseItemToPos(clicked, ItemPosType.CARRIED, 0, how[2])
    run["used"] = used
    return {"case": "feast_support_break", "ok": True, "used": used, "collect_after_seconds": 1}


def _drops(entityIds):
    counted = {}
    for entityId in entityIds:
        item = compFactory.CreateItem(levelId).GetDroppedItem(entityId) or {}
        key = item.get("newItemName") or item.get("itemName")
        counted[key] = counted.get(key, 0) + (item.get("count") or 0)
    return counted


def _near(entityIds, pos):
    """落在这一项附近的掉落物：x 方向到两边隔壁那一格的一半（相邻两项隔 2 格，各管一半），z 方向是这一排前后各一格（和 _items 搜的一样宽）。"""
    found = []
    for entityId in entityIds:
        at = compFactory.CreatePos(entityId).GetPos()
        if at and abs(at[0] - pos[0] - 0.5) <= 1.0 and abs(at[2] - pos[2] - 0.5) <= 1.5:
            found.append(entityId)
    return found


def _restore(run):
    """放回原来的方块（方块名 + 方块状态）和手上的东西，收掉这一排新掉的东西；返回没放回去的格子。"""
    dim = run["dim"]
    failed = SceneUndo.restore(run["saved"], dim)
    SetCarriedItem(run["player"], run["hand"])
    for entityId in _items(run["row"], dim) - run["items"]:
        DestroyEntity(entityId)
    return failed


def mcdk_test_feast_support_collect():
    """测试函数：读每一格、附近新掉的东西，还原场地和手上的东西。"""
    run = _run.pop("feast", None)
    if not run:
        return {"case": "feast_support_collect", "ok": False, "error": "not started"}
    fresh, cases = _items(run["row"], run["dim"]) - run["items"], {}
    for case in CASES:
        pos = run["positions"][case[0]]
        target = _target(case, pos)
        drops = _drops(_near(fresh, target))
        cell = _block(target, run["dim"])["name"]
        dropsOk = case[7] is None or sorted(drops.items()) == sorted(case[7])
        cases[case[0]] = {"cell": cell, "drops": drops, "expect": case[6], "expect_drops": case[7], "ok": cell == case[6] and dropsOk}
    result = {"case": "feast_support_collect", "ok": all(case["ok"] for case in cases.values()), "cases": cases,
              "used": run.get("used"), "seconds": round(time.time() - run["started"], 1)}
    result["not_restored"] = _restore(run)                 # 按方块状态放回（SceneUndo）；没放回去的格子列在这里，不影响 ok
    return result


def mcdk_test_feast_pathable():
    """测试函数：六种盛宴各级、空盘、四种派和两种篮子，引擎读回来的 pathable（官方文档：方块基本信息字典里只有写了 netease:pathable 的方块有这个数据）。"""
    food = sorted(set(list(platePackagedFoodDict) + list(pieList)))
    names = food + list(BASKETS)
    info = compFactory.CreateBlockInfo(levelId)
    read = dict((name, (info.GetBlockBasicInfo(name) or {}).get("pathable")) for name in names)
    return {"case": "feast_pathable", "ok": len(food) == 37 and all(value is False for value in read.values()), "pathable": read}
