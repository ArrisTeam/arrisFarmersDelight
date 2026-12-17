# -*- coding: utf-8 -*-
"""McdkCropsTest - 新联动接口 ext.crops 的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。白天、玩家站在露天的平地上调（种卷心菜、小麦要原始亮度确定得到 8）：
    from arrisFarmersDelightScripts.Server.Debug import McdkCropsTest as T
    return T.mcdk_test_crops_start()
    return T.mcdk_test_crops_collect()     # 约 1 秒后：数掉落、换回原来的方块
场地在第一个玩家脚下往南 6 格那两排（x .. x + 15，z + 6 和 z + 9）：每格下面一层石头、一层地，上面摆作物；水的那两格四面用石头围住。
摆之前记下原来的方块、摆完逐格读回（GrowthScene.build；读回不对报 not_placed、整个收回：进世界头几秒、离玩家太远写方块会悄悄失败，过一会儿再调）。
start 里调 ext.crops，各项（都算进 ok）：
- plant_cabbage / plant_wheat / plant_rice：先 simulate（该是 True、方块不变）再真种，读回作物：卷心菜种子种在耕地上、小麦种子种在湿的沃土耕地上
  （arris:rich_soil_wheat0）、稻米种在泥土上一格的水源里（种完那一格的液体层还是水：water_kept；种之前那格水读到的方块状态记在 states，
  该是 liquid_depth 0）。
- refused：稻米种在上面是空气的耕地上、卷心菜种子种在泥土上，都该是 False、方块不变。
- refused_rice_flowing：泥土上一格写 minecraft:water、aux 3（流水；2026-12-10 实机写 flowing_water aux 3 读回 water、liquid_depth 3），
  稻米种不下（False、还是水）；states 是种之前读到的方块状态，该是 liquid_depth 3——这一项顺带在实机核对 liquid_depth 的读法。
- harvest_cabbage：熟卷心菜收了种回 arris:cabbages_stage0。
- harvest_tomato：地上那株熟番茄头顶两节藤、上面那节熟了（再上面是绳子）：先收上面那节、再收地上那株，各退回藤第 0 龄 / 番茄第 0 龄，
  绳子还在、中间那节没熟的藤没动。
- harvest_rice：熟稻穗（下面 rice_supporting 泡在水里、再下面泥土）收了，稻穗那格是空气、下面回到 arris:rice_stage3、液体层还是水。
- unripe：没熟的卷心菜 harvest 是 False、方块不变。
- boost（ext.crops.boost，能力 crop_boost：下游的土催熟农夫乐事自己的植物）：耕地上第 0 阶的卷心菜催一下，True、长到第 2–5 阶；
  原版小麦（不是农夫乐事的植物）False、方块不变。能力名 capability 也算进这一项。看画面的：卷心菜那一格冒骨粉的粒子、没有声音。
collect 数各格掉了什么（drops；算进 ok：卷心菜那格有卷心菜——照战利品表掉，番茄那格有番茄，稻穗那格有稻穗），换回原来的方块、删掉这一片的掉落物；
番茄那一列 0.2 秒后再换回一次（藤被换掉以后下一刻原地放回绳子，Crops.OnVineRemoved）。not_restored 是当场那一遍没放回去的格子
（GrowthScene.restore，按方块状态；不影响 ok；0.2 秒后那一次的不在里面）；start 报 not_placed、收回了的那次也有。
看画面的（不算进 ok）：打掉卷心菜、稻穗有没有碎屑和声音（SetBlockNew 的旧方块处理 1），种下有没有 dig.grass。
"""
from . import GrowthScene as Scene
from ..Helpers.Engine import compFactory, levelId
from ...Api.ExtensionApi.Facade import getExtensionApi

STONE, DIRT, FARMLAND, RICH_MOIST = "minecraft:stone", "minecraft:dirt", "minecraft:farmland", "arris:rich_soil_farmland_moist"
WATER, ROPE, AIR, ITEM = "minecraft:water", "arris:rope", "minecraft:air", "minecraft:item"
ROW_Z = 6
# 每格：(地, 作物那一格往上依次放的方块, 作物那一格四面围石头)
LAYOUT = {
    "plant_cabbage": (FARMLAND, (), False), "plant_wheat": (RICH_MOIST, (), False), "plant_rice": (DIRT, (WATER,), True),
    "refused_rice": (FARMLAND, (), False), "refused_cabbage": (DIRT, (), False), "harvest_cabbage": (FARMLAND, ("arris:cabbages_stage7",), False),
    "harvest_tomato": (FARMLAND, ("arris:budding_tomatoes_stage6", "arris:tomatoes_vine_stage1", "arris:tomatoes_vine_stage3", ROPE), False),
    "harvest_rice": (DIRT, (WATER,), True), "unripe": (FARMLAND, ("arris:cabbages_stage6",), False),
    "refused_rice_flowing": (DIRT, (WATER,), True),
    "boost_cabbage": (FARMLAND, ("arris:cabbages_stage0",), False), "boost_wheat": (FARMLAND, ("minecraft:wheat",), False),
}
# 作物那一格写的 aux（没写的是 0）：水的 aux 就是 liquid_depth，3 是流水
CELL_AUX = {"refused_rice_flowing": 3}
LIQUID_DEPTH = "liquid_depth"
# 第二趟摆（第一趟的水放好以后）：稻穗那一格先放泡在水里的 rice_supporting、再在上面放熟稻穗——稻穗在 cropsDict 里，下面那一格后变成
# rice_supporting 的话邻居事件会当它站不住拆掉（Crops.OnCropNeighborChanged），所以下面先放
SECOND = {"harvest_rice": ("arris:rice_supporting", "arris:rice_upper_crop_stage3")}
_run = {}


def _cells(foot):
    """各格作物那一格的坐标：两排，隔一格摆一格（水的格子四面围的石头不碰到邻格）。"""
    x, y, z = foot
    first = ("plant_cabbage", "plant_wheat", "plant_rice", "refused_rice", "refused_cabbage", "harvest_cabbage")
    second = ("harvest_tomato", "harvest_rice", "unripe", "refused_rice_flowing", "boost_cabbage", "boost_wheat")
    cells = dict((name, (x + 2 * index, y, z + ROW_Z)) for index, name in enumerate(first))
    cells.update((name, (x + 3 * index, y, z + ROW_Z + 3)) for index, name in enumerate(second))
    return cells


def _plan(cells):
    """(第一趟, 第二趟) 的摆法：GrowthScene.build 逐条读回核对，同一格在一趟里只写一次。"""
    plan = []
    for name, (x, y, z) in sorted(cells.items()):
        ground, stack, walled = LAYOUT[name]
        plan += [((x, y - 2, z), STONE, 0), ((x, y - 1, z), ground, 0)]
        if walled:
            plan += [((x + dx, y, z + dz), STONE, 0) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        column = list(stack) + [AIR] * (4 - len(stack))
        plan += [((x, y + up, z), block, CELL_AUX.get(name, 0) if up == 0 else 0) for up, block in enumerate(column)]
    second = []
    for name, stack in sorted(SECOND.items()):
        x, y, z = cells[name]
        second += [((x, y + up, z), block, 0) for up, block in enumerate(stack)]
    return plan, second


def _water(pos, dim):
    liquid = compFactory.CreateBlockInfo(levelId).GetLiquidBlock(tuple(pos), dim)
    return bool(liquid) and liquid.get("name") == WATER


def _states(pos, dim):
    """那一格 GetBlockStates 读到的（读不到是空字典）：水的 liquid_depth 在这里。"""
    return compFactory.CreateBlockState(levelId).GetBlockStates(tuple(pos), dim) or {}


def _above(pos, up=1):
    return (pos[0], pos[1] + up, pos[2])


def _plantCase(crops, seed, pos, dim, crop):
    simulated = crops.plant(seed, pos, dim, simulate=True)
    untouched = Scene.nameAt(pos, dim)
    planted = crops.plant(seed, pos, dim)
    now = Scene.nameAt(pos, dim)
    return {"ok": simulated is True and untouched in (AIR, WATER) and planted is True and now == crop,
            "simulated": simulated, "planted": planted, "block": now}


def _cases(crops, cells, dim):
    """start 里的各项：调接口、读回方块。"""
    result = {}
    result["plant_cabbage"] = _plantCase(crops, "arris:cabbage_seeds", cells["plant_cabbage"], dim, "arris:cabbages_stage0")
    result["plant_wheat"] = _plantCase(crops, "minecraft:wheat_seeds", cells["plant_wheat"], dim, "arris:rich_soil_wheat0")
    states = _states(cells["plant_rice"], dim)
    rice = _plantCase(crops, "arris:rice", cells["plant_rice"], dim, "arris:rice_stage0")
    rice["water_kept"] = _water(cells["plant_rice"], dim)
    rice["states"] = states
    rice["ok"] = rice["ok"] and rice["water_kept"] and states.get(LIQUID_DEPTH) == 0
    result["plant_rice"] = rice
    flowing = cells["refused_rice_flowing"]
    states = _states(flowing, dim)
    answer = crops.plant("arris:rice", flowing, dim)
    result["refused_rice_flowing"] = {"ok": answer is False and Scene.nameAt(flowing, dim) == WATER and states.get(LIQUID_DEPTH) == 3,
                                      "answer": answer, "states": states}
    refused = [crops.plant("arris:rice", cells["refused_rice"], dim), crops.plant("arris:cabbage_seeds", cells["refused_cabbage"], dim)]
    blocks = [Scene.nameAt(cells["refused_rice"], dim), Scene.nameAt(cells["refused_cabbage"], dim)]
    result["refused"] = {"ok": refused == [False, False] and blocks == [AIR, AIR], "answers": refused, "blocks": blocks}
    cabbage = cells["harvest_cabbage"]
    result["harvest_cabbage"] = {"answer": crops.harvest(cabbage, dim), "block": Scene.nameAt(cabbage, dim)}
    result["harvest_cabbage"]["ok"] = result["harvest_cabbage"] == {"answer": True, "block": "arris:cabbages_stage0"}
    tomato = cells["harvest_tomato"]
    answers = [crops.harvest(_above(tomato, 2), dim), crops.harvest(tomato, dim)]
    column = [Scene.nameAt(_above(tomato, up), dim) for up in range(4)]
    result["harvest_tomato"] = {"ok": answers == [True, True] and column == ["arris:budding_tomatoes_stage3", "arris:tomatoes_vine_stage1",
                                                                            "arris:tomatoes_vine_stage0", ROPE], "answers": answers, "column": column}
    rice = cells["harvest_rice"]
    answer = crops.harvest(_above(rice), dim)
    column = [Scene.nameAt(rice, dim), Scene.nameAt(_above(rice), dim)]
    result["harvest_rice"] = {"ok": answer is True and column == ["arris:rice_stage3", AIR] and _water(rice, dim),
                              "answer": answer, "column": column, "water_kept": _water(rice, dim)}
    unripe = cells["unripe"]
    answer = crops.harvest(unripe, dim)
    result["unripe"] = {"ok": answer is False and Scene.nameAt(unripe, dim) == "arris:cabbages_stage6", "answer": answer}
    result["boost"] = _boostCase(crops, cells, dim)
    return result


def _boostCase(crops, cells, dim):
    """ext.crops.boost：第 0 阶的卷心菜催一下长到第 2–5 阶（骨粉的规矩 +2–5），原版小麦不是农夫乐事的植物、不动。"""
    answers = [crops.boost(cells["boost_cabbage"], dim), crops.boost(cells["boost_wheat"], dim)]
    blocks = [Scene.nameAt(cells["boost_cabbage"], dim), Scene.nameAt(cells["boost_wheat"], dim)]
    capability = getExtensionApi("server").hasCapability("crop_boost")
    grown = blocks[0] in ["arris:cabbages_stage%d" % stage for stage in range(2, 6)]
    return {"ok": capability and answers == [True, False] and grown and blocks[1] == "minecraft:wheat", "answers": answers, "blocks": blocks,
            "capability": capability}


def mcdk_test_crops_start():
    """测试函数：摆场地、调 ext.crops 种和收、读回方块。约 1 秒后调 mcdk_test_crops_collect。"""
    playerId, foot, dim = Scene.player()
    if playerId is None:
        return {"case": "crops_start", "ok": False, "error": "no_player"}
    crops = getExtensionApi("server").crops
    previous = mcdk_test_crops_collect()["not_restored"] if _run else []     # 上一次没收的先收；它没放回去的格子算进这次的 not_restored
    cells = _cells(foot)
    first, second = _plan(cells)
    saved, wrong = Scene.build(first, dim)
    if not wrong:
        more, wrong = Scene.build(second, dim)
        saved += more                                            # 换回去是倒着放的：第二趟先换回水 / 空气
    if wrong:
        return {"case": "crops_start", "ok": False, "error": "not_placed", "wrong": wrong, "not_restored": previous + Scene.restore(saved, dim)}
    result = _cases(crops, cells, dim)
    _run.update(saved=saved, dim=dim, cells=cells)
    return {"case": "crops_start", "ok": all(case["ok"] for case in result.values()), "cases": result,
            "capability": getExtensionApi("server").hasCapability("crop_farming"), "collect_after_seconds": 1, "not_restored": previous}


def mcdk_test_crops_collect():
    """测试函数：数各格的掉落、换回原来的方块、删掉这一片的掉落物。"""
    if not _run:
        return {"case": "crops_collect", "ok": False, "error": "not_started"}
    dim, cells = _run["dim"], _run["cells"]
    drops = {}
    for name in ("harvest_cabbage", "harvest_tomato", "harvest_rice"):
        x, y, z = cells[name]
        drops[name] = Scene.dropsIn((x - 1, y - 1, z - 1), (x + 1, y + 3, z + 1), dim)
    ok = drops["harvest_cabbage"].get("arris:cabbage", 0) >= 1 and drops["harvest_tomato"].get("arris:tomato", 0) >= 1 \
        and drops["harvest_rice"].get("arris:rice_panicle", 0) >= 1
    failed = Scene.restore(_run["saved"], dim)
    # 番茄藤被换掉以后下一刻在原地放回绳子（Crops.OnVineRemoved，JE 的绳子常驻）：那一列等它放完再换回一次
    tomato = cells["harvest_tomato"]
    column = [entry for entry in _run["saved"] if (entry[0][0], entry[0][2]) == (tomato[0], tomato[2]) and entry[0][1] > tomato[1]]
    compFactory.CreateGame(levelId).AddTimer(0.2, Scene.restore, column, dim)
    xs = [pos[0] for pos in cells.values()]
    zs = [pos[2] for pos in cells.values()]
    y = list(cells.values())[0][1]
    removed = Scene.removeEntities((min(xs) - 2, y - 3, min(zs) - 2), (max(xs) + 2, y + 5, max(zs) + 2), dim, ITEM)
    _run.clear()
    return {"case": "crops_collect", "ok": ok, "drops": drops, "removed_items": removed, "not_restored": failed}
