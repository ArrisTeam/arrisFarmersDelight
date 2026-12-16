# -*- coding: utf-8 -*-
"""McdkStemTest - 沃土耕地上的南瓜茎、西瓜茎的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。茎的方块、模型、贴图是新加的，要完整重启游戏以后再量。离线测试在 tests/test_stem_*.py；这里看引擎真的怎么做。
    from arrisFarmersDelightScripts.Server.Debug import McdkStemTest as T
    return T.mcdk_test_stem_start()
    return T.mcdk_test_stem_collect()      # 约 25 秒后（start 返回 collect_after_seconds）
场地在第一个玩家脚下往南 8 格那一排（x .. x + 13，z + 8）：下面一层石头、一层湿的沃土耕地。没水的湿沃土耕地每次随机刻有 RichSoilRules.dryChance()
（约 0.18）的概率变干，规则值 200 时每格每秒约 2.3 次随机刻，几秒就干了（2026-12-09 实机）：要一直湿着的 grow 旁边放了水（见 grow）。
摆之前记下原来的方块、摆完逐格读回（读回不对报 not_placed、整个收回：进世界头几秒、离玩家太远写方块会悄悄失败，过一会儿再调）；
randomtickspeed 调成 200，collect 调回 1。各项（ok 只算标了"算进 ok"的）：
- plant：手里拿南瓜种子 / 西瓜种子，PlayerUseItemToPos 点湿的沃土耕地的顶面。这个接口不发 ItemUseOnAfterServerEvent（实机），所以那一格还是空气时
  直接调 Server/RichSoil.OnPlantOnRichFarmland（via 是 "handler"，那一格已经种上了是 "event"）。种的那一下切到生存模式、种完当场切回
  （GrowthScene.inSurvival：创造模式照 JE 不扣种子，开发世界里玩家是创造模式）。该是 0 龄的茎、种子扣 1（算进 ok）。
- mode：[start 开头的游戏模式, 种完读到的]，该一样（切回去了，算进 ok：生存模式留到 collect 会挨怪打）。
- dark：四面、顶上用石头封死的一格湿的沃土耕地，照 plant 种南瓜种子：JE 的茎不看光，该种得上（算进 ok）。
- grow：南瓜、西瓜各一株满龄的茎（arris:rich_soil_<瓜>_stem7），脚下 3×3 是湿的沃土耕地、只有北边那格是泥土；东、南、西三格放白地毯、北边空着：
  只能往北结瓜。挡的是地毯不是石头：石头压在沃土耕地上，下一刻那格就变回沃土（A-143，RichSoilRules.covers），3×3 少三格耕地；
  地毯不算压住（2026-12-09 实机：McdkRichSoilTest 的 cover）。南瓜那株往东 1 格、往南 2 格（地面那一层）放一格水源，四周、下面是石头和耕地，
  流不出去；两株脚下的耕地都在它水平 4 格以内（RichSoilRules.hydrationCells），一直是湿的。
  collect 时北边该是瓜（南瓜 / 西瓜方块）、茎是 arris:rich_soil_attached_<瓜>_stem_north（算进 ok）。moist 是脚下 8 格耕地里还湿着的格数，
  两株都该是 8（grow_wet，算进 ok：不是 8 就是水没让沃土耕地吸上水）；sides 是东、南、西三格读回的方块（只记，该还是地毯）。
  概率：脚下 8 格都是湿的沃土耕地时 CropBlock.getGrowthSpeed = 1 + 3 + 7 × 3/4 = 9.25，JE 每次随机刻 1/3，换成 Bedrock 0.43（GrowthRates.TICK_RATIO），
  四个方向挑中北边 1/4；规则值 200 时每格每秒 2.35 / 4096 × 200 × 20 ≈ 2.3 次随机刻：一株平均约 4 秒结出瓜，25 秒里结不出约 0.2%
  （两株有一株结不出约 0.4%）。耕地全干了是 1/7，25 秒里结不出约 7%。
- young：一株 0 龄的南瓜茎，collect 时读几龄（只记，不算进 ok；该比 0 大）。
- detach：一株连着瓜的南瓜茎（瓜在东边），北、南、西三格放石头（下面不是沃土耕地）。start 里把东边的南瓜 SetBlockNew 成空气（通知邻居），
  当场读一次（now：该变回满龄的茎 arris:rich_soil_pumpkin_stem7，2026-12-09 实机是当场来的），读完往东边那格放石头：四面都堵上，规则值 200 下
  它没法再结瓜（不堵的话 20 秒里又往东结了一个，2026-12-09 实机）。collect 再读（later），该还是满龄的茎（算进 ok）。
- drop：start 里八株满龄的南瓜茎带掉落打掉（SetBlockNew 空气、旧方块处理 1），数掉出来的南瓜种子（JE：每株 binomial(3, 8/15)，平均 1.6 个；
  八株一共 0..24，只记 seeds，不算进 ok），掉落物读完删掉。
collect 读完把方块换回去、删掉这一片新掉的掉落物、手里的东西放回去；not_restored 是没放回去的格子（GrowthScene.restore，按方块状态；
不算进 ok；start 报 not_placed、收回了的那次也有）。
"""
import time

from . import GrowthScene as Scene
from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity, GetEngineTypeStr
from ..Helpers.Player import ResetPlayerUsedCD
from .. import RichSoil
from ...Shared.Rules import Stems

MOIST, STONE, DIRT, AIR = "arris:rich_soil_farmland_moist", "minecraft:stone", "minecraft:dirt", "minecraft:air"
CARPET, WATER = "minecraft:white_carpet", "minecraft:water"
PUMPKIN, MELON = "arris:rich_soil_pumpkin_stem", "arris:rich_soil_melon_stem"
SEEDS = {"pumpkin": "minecraft:pumpkin_seeds", "melon": "minecraft:melon_seeds"}
FRUITS = {"pumpkin": "minecraft:pumpkin", "melon": "minecraft:melon_block"}
FAST, UP, ROW_Z, DROPS, WAIT = 200, 1, 8, 8, 25
_run = {}


def _enum():
    return serverApi.GetMinecraftEnum()


def _held(playerId):
    return compFactory.CreateItem(playerId).GetPlayerItem(_enum().ItemPosType.CARRIED, 0, True) or {}


def _hold(playerId, item):
    compFactory.CreateItem(playerId).SetEntityItem(_enum().ItemPosType.CARRIED, item, 0)


def _cells(foot):
    x, y, z = foot
    z += ROW_Z
    cells = {"plant_pumpkin": (x, y, z), "plant_melon": (x + 1, y, z), "dark": (x + 3, y, z), "grow_pumpkin": (x + 6, y, z),
             "grow_melon": (x + 9, y, z), "young": (x + 12, y, z), "detach": (x + 12, y, z + 3)}
    for index in range(DROPS):
        cells["drop%d" % index] = (x + index, y, z + 6)
    return cells


def _plan(cells):
    """[(坐标, 方块, aux)]：每格下面石头、地面湿的沃土耕地、上面清空两格（作物那一格另放）。"""
    plan = []
    for name, (x, y, z) in sorted(cells.items()):
        plan += [((x, y + 2, z), AIR, 0), ((x, y + 1, z), AIR, 0), ((x, y - 1, z), STONE, 0), ((x, y, z), MOIST, 0)]
    for name in ("grow_pumpkin", "grow_melon"):
        x, y, z = cells[name]
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if dx or dz:
                    plan += [((x + dx, y - 1, z + dz), STONE, 0), ((x + dx, y, z + dz), MOIST, 0)]
        plan += [((x + 1, y + 1, z), CARPET, 0), ((x, y + 1, z + 1), CARPET, 0), ((x - 1, y + 1, z), CARPET, 0),
                 ((x, y, z - 1), DIRT, 0), ((x, y + 1, z - 1), AIR, 0), ((x, y + 1, z), (PUMPKIN if name.endswith("pumpkin") else MELON) + "7", 0)]
    plan += _waterPlan(_water(cells))
    x, y, z = cells["dark"]
    plan += [((x + dx, y + 1, z + dz), STONE, 0) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))] + [((x, y + 2, z), STONE, 0)]
    x, y, z = cells["young"]
    plan += [((x, y + 1, z), PUMPKIN + "0", 0)]
    x, y, z = cells["detach"]
    plan += [((x + 1, y - 1, z), STONE, 0), ((x + 1, y, z), DIRT, 0), ((x + 1, y + 1, z), FRUITS["pumpkin"], 0),
             ((x, y + 1, z - 1), STONE, 0), ((x, y + 1, z + 1), STONE, 0), ((x - 1, y + 1, z), STONE, 0),
             ((x, y + 1, z), Stems.STEMS[PUMPKIN][1] + "east", 0)]
    for index in range(DROPS):
        x, y, z = cells["drop%d" % index]
        plan += [((x, y + 1, z), PUMPKIN + "7", 0)]
    return _lastWins(plan)


def _water(cells):
    """水源那一格：南瓜那株往东 1 格、往南 2 格，地面那一层。两株茎脚下 3×3（x - 1 .. x + 4、z - 1 .. z + 1）都在它水平 4 格以内。"""
    x, y, z = cells["grow_pumpkin"]
    return (x + 1, y, z + 2)


def _waterPlan(water):
    """水源的东、西、南、下面垫石头（北边是南瓜那株脚下 3×3 的东南角耕地），水流不出去；水排在它们后面——收回是倒着放的，水最先换回去。"""
    x, y, z = water
    return [((x - 1, y, z), STONE, 0), ((x + 1, y, z), STONE, 0), ((x, y, z + 1), STONE, 0), ((x, y - 1, z), STONE, 0), (water, WATER, 0)]


def _growGround(ground):
    """那株茎脚下 3×3 里的耕地：北边那格是泥土，不算，8 格。"""
    x, y, z = ground
    return [(x + dx, y, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if (dx, dz) != (0, -1)]


def _lastWins(plan):
    """同一格写了几次的只留最后一次、排在最后一次出现的地方（作物放在地面之后）：Scene.build 逐条读回核对，重复的格子前面那条会对不上。"""
    last = dict((entry[0], index) for index, entry in enumerate(plan))
    return [entry for index, entry in enumerate(plan) if last[entry[0]] == index]


def _above(pos, height=1):
    return (pos[0], pos[1] + height, pos[2])


def _sow(playerId, ground, dim):
    """拿着种子点顶面；PlayerUseItemToPos 不发 ItemUseOnAfterServerEvent（实机），那一格还是空气就直接调处理函数。返回 via。"""
    compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(ground, _enum().ItemPosType.CARRIED, 0, UP)
    if Scene.nameAt(_above(ground), dim) != AIR:
        return "event"
    ResetPlayerUsedCD(playerId)
    RichSoil.OnPlantOnRichFarmland({"itemDict": _held(playerId), "blockName": MOIST, "x": ground[0], "y": ground[1], "z": ground[2],
                                    "face": UP, "dimensionId": dim, "entityId": playerId})
    return "handler"


def _plant(playerId, fruit, ground, dim):
    _hold(playerId, {"newItemName": SEEDS[fruit], "newAuxValue": 0, "count": 4})
    ResetPlayerUsedCD(playerId)
    via = Scene.inSurvival(playerId, _sow, playerId, ground, dim)
    return {"seen": Scene.nameAt(_above(ground), dim), "count": _held(playerId).get("count"), "via": via}


def _items(low, high, dim):
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, dim) or []
    return [entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item"]


def _seedsDropped(low, high, dim, known):
    seeds = 0
    for entityId in _items(low, high, dim):
        if entityId in known:
            continue
        item = compFactory.CreateItem(levelId).GetDroppedItem(entityId, False) or {}
        if item.get("newItemName") == SEEDS["pumpkin"]:
            seeds += item.get("count") or 0
        DestroyEntity(entityId)
    return seeds


def mcdk_test_stem_start():
    """测试函数：摆场地、种、拆、打掉；规则值调成 200；约 25 秒后调 collect。"""
    if "run" in _run:
        return {"case": "stem_start", "ok": False, "error": "already running"}
    playerId, foot, dim = Scene.player()
    if playerId is None:
        return {"case": "stem_start", "ok": False, "error": "no player"}
    cells = _cells(foot)
    low = tuple(min(pos[axis] for pos in cells.values()) - 2 for axis in range(3))
    high = tuple(max(pos[axis] for pos in cells.values()) + 3 for axis in range(3))
    known = set(_items(low, high, dim))
    saved, wrong = Scene.build(_plan(cells), dim)
    if wrong:
        return {"case": "stem_start", "ok": False, "error": "not_placed", "wrong": wrong[:6], "not_restored": Scene.restore(saved, dim)}
    held, mode = _held(playerId) or None, Scene.gameMode(playerId)
    plant = dict((fruit, _plant(playerId, fruit, cells["plant_" + fruit], dim)) for fruit in ("pumpkin", "melon"))
    dark = _plant(playerId, "pumpkin", cells["dark"], dim)
    mode = [mode, Scene.gameMode(playerId)]
    _hold(playerId, held)
    detach = _above(cells["detach"])
    east = (detach[0] + 1, detach[1], detach[2])
    Scene.put(east, AIR, dim)
    now = Scene.nameAt(detach, dim)
    Scene.put(east, STONE, dim)                              # 四面都堵上：规则值 200 下它不会再往空出来的东边结瓜
    for index in range(DROPS):
        compFactory.CreateBlockInfo(levelId).SetBlockNew(_above(cells["drop%d" % index]), {"name": AIR}, 1, dim)
    seeds = _seedsDropped(low, high, dim, known)
    checks = {"plant_pumpkin": plant["pumpkin"]["seen"] == PUMPKIN + "0" and plant["pumpkin"]["count"] == 3,
              "plant_melon": plant["melon"]["seen"] == MELON + "0" and plant["melon"]["count"] == 3,
              "dark_plants": dark["seen"] == PUMPKIN + "0", "mode_back": mode[0] == mode[1]}
    _run["run"] = {"cells": cells, "dim": dim, "saved": saved, "box": (low, high), "known": known, "started": time.time(),
                   "start": {"plant": plant, "dark": dark, "mode": mode, "detach_now": now, "drop_seeds": seeds, "checks": checks}}
    return {"case": "stem_start", "ok": all(checks.values()), "checks": checks, "plant": plant, "dark": dark, "mode": mode, "detach_now": now,
            "drop_seeds": seeds, "tick_speed_set": Scene.setTickSpeed(FAST), "collect_after_seconds": WAIT}


def mcdk_test_stem_collect():
    """测试函数：读结出来的瓜、变回去的茎、长了几龄；规则值调回 1，换回原来的方块。"""
    run = _run.pop("run", None)
    if not run:
        return {"case": "stem_collect", "ok": False, "error": "not started"}
    cells, dim = run["cells"], run["dim"]
    reset = Scene.setTickSpeed(1)
    grow = {}
    for fruit in ("pumpkin", "melon"):
        x, y, z = stem = _above(cells["grow_" + fruit])
        grow[fruit] = {"stem": Scene.nameAt(stem, dim), "north": Scene.nameAt((x, y, z - 1), dim),
                       "moist": sum(1 for pos in _growGround(cells["grow_" + fruit]) if Scene.nameAt(pos, dim) == MOIST),
                       "sides": [Scene.nameAt(pos, dim) for pos in ((x + 1, y, z), (x, y, z + 1), (x - 1, y, z))]}
    young = Scene.nameAt(_above(cells["young"]), dim)
    later = Scene.nameAt(_above(cells["detach"]), dim)
    checks = dict(run["start"]["checks"])
    for fruit, prefix in (("pumpkin", PUMPKIN), ("melon", MELON)):
        checks["grow_" + fruit] = grow[fruit]["stem"] == Stems.STEMS[prefix][1] + "north" and grow[fruit]["north"] == FRUITS[fruit]
    checks.update({"grow_wet": all(grow[fruit]["moist"] == len(_growGround(cells["grow_" + fruit])) for fruit in grow),
                   "detach_later": later == PUMPKIN + "7"})
    result = {"case": "stem_collect", "ok": all(checks.values()), "checks": checks, "grow": grow, "young": young, "detach_later": later,
              "start": run["start"], "seconds": round(time.time() - run["started"], 1), "tick_speed_reset": reset}
    for fruit in ("pumpkin", "melon"):                       # 结出来的瓜不在记下的格子里，先拆
        stem = _above(cells["grow_" + fruit])
        Scene.put((stem[0], stem[1], stem[2] - 1), AIR, dim)
    result["not_restored"] = Scene.restore(run["saved"], dim)
    low, high = run["box"]
    swept = [entityId for entityId in _items(low, high, dim) if entityId not in run["known"]]
    for entityId in swept:
        DestroyEntity(entityId)
    result["swept"] = len(swept)
    return result
