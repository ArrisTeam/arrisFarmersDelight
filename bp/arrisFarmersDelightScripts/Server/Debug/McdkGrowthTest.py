# -*- coding: utf-8 -*-
"""McdkGrowthTest - 作物生长的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。
    from arrisFarmersDelightScripts.Server.Debug import McdkGrowthTest as T

1. 夜里的亮度（Shared/Rules/RawLight、Server/FarmWorld.rawLight）：一次调用，不摆东西、不用等。
       return T.mcdk_test_growth_light()
   报：time（CreateTime.GetTime，从建档起的总刻数）、time_of_day（% 24000）、raining / thundering（CreateWeather.IsRaining / IsThunder）、
   darken（照这三个按 Java 的 skyDarken 算出的变暗量）、第一个玩家头顶那一列最高的方块上面一格 cell（露天）的 reading（GetBlockLightLevel）、
   reading_plus_darken、raw（FarmWorld.rawLightAt 估回的原始亮度）。主世界里 ok = reading + darken 是 15 而且 raw 是 15
   （玩家在下界、末地时 darken 不加，ok = raw 等于 reading）。白天、傍晚（12500 / 13000 / 13500）、夜里、下雨、打雷各调一次，每次都该是 ok；
   不 ok 就是引擎的变暗量和 Java 的公式对不上（看 darken 和 15 − reading 差在哪），或者 GetTime / IsRaining / IsThunder 不是想的那样
   （GetTime 要不要 % 24000、打雷时 IsRaining 是不是也是真，都没在游戏里核过）。天气刚变的几秒里引擎的雨量是渐变的，reading 可能差一两级，等十秒再调。
   别站在火把、萤石这些光源旁边调：夜里方块光比 15 − darken 亮时 reading 是方块光，reading + darken 会超过 15。

2. 种下和存活要有光（对照表 A-005、A-044、A-050；Shared/Rules/CropTick.tooDark、Server/Crops 的种子、Server/CropTicks 的随机刻）：三步，
       return T.mcdk_test_growth_dark_start()
       return T.mcdk_test_growth_dark_check()         # start 之后约 3 秒
       return T.mcdk_test_growth_dark_collect()       # check 之后约 20 秒
   白天（time_of_day 0–11000）、不下雨时调。start 在第一个玩家南边的上空（脚下往上 DARK_LIFT 格）摆一个封死的 5×5 石盒：盒里 3×3 湿耕地、上面两格空气；
   盒顶上露天放两格湿耕地（Debug/GrowthScene：原来的方块记下、collect 放回去；摆不上报 not_placed、整个收回）。盒里两株、盒顶一株卷心菜（第 3 级）。
   start 只摆、不判：引擎要过多久才把盒里的光算好没量过，所以判的事放到 check。
   check 先读盒里一格的亮度 inside_reading：盒子封死了，没有方块光也照不进天空光，该是 0。不是 0 就报 not_dark_yet、什么都不做，过几秒再调 check
   （一直不是 0 就是盒子漏光：调 collect 收掉）。是 0 才当场：
   - refused_inside / refused_outside：照引擎的样子发一次"拿卷心菜种子点盒里 / 盒顶那格空着的耕地的顶面"的 ServerItemUseOnEvent（真的处理函数都跑），
     ret 是不是真（真 = 取消这次使用，引擎不种）；
   - dark_tick_after / open_tick_after：照引擎的样子给盒里一株、盒顶那株各发一次随机刻事件（brightness 读 GetBlockLightLevel），之后那一格是什么；
   - real_inside / real_outside：真的拿种子 PlayerUseItemToPos 点那两格，[接口的返回值, 上面那一格之后是什么]。这个接口发不发 ServerItemUseOnEvent、
     置 ret 拦不拦得住引擎种下、离玩家多远够得着都没在游戏里核过：返回 False、或者盒里也种上了，照实报，不算进 ok（盒里种上了就是 ret 拦不住，要报给主会话）；
   - darken、expect_dark（盒里估出来的原始亮度 < 8：白天、不下雨时是真；夜里盒里估成 11，是假——这时盒里让种、不掉，是估法的边界，见 Shared/Rules/RawLight）。
   ok = refused_inside 等于 expect_dark、refused_outside 是假、盒里那株在 expect_dark 时被打掉（空气）不然还在、盒顶那株还在（可能长了一级）。
   check 最后把规则 randomtickspeed 调成 40。collect 看盒里另一株（只等真的随机刻）：expect_dark 时该没了；盒顶那株还在；seeds 是盒子周围
   卷心菜种子掉落物的个数（盒里被打掉的两株各掉 1 个）。ok 照这两条（seeds 只报）。collect 把规则改回 1、删掉盒子周围的掉落物、场景放回去；
   没做成 check 就调 collect 时只收场景，报 not checked。collect 的返回（start 报 not_placed、收回了的那次也是）里 not_restored 是
   没放回去的格子（GrowthScene.restore，按方块状态；不影响 ok）。

3. 摆一片作物量生长速度：在 Debug/McdkCropFieldTest（调法写在它的文件头）。
"""
import time

from ..EventRegistry import dispatch
from ..FarmWorld import FarmWorld
from ..Helpers.Engine import compFactory, levelId, ItemPosType, GetCarriedItem, SetCarriedItem
from ..Helpers.Player import ResetPlayerUsedCD
from ...Shared.Rules import RawLight
from ...Shared.Rules.CropTick import tooDark
from . import GrowthScene as Scene

DARK_LIFT, DARK_SOUTH = 2, 2
STONE, FARMLAND, AIR = "minecraft:stone", "minecraft:farmland", Scene.AIR
SEEDS, CROP_PREFIX = "arris:cabbage_seeds", "arris:cabbages_stage"
CROP = CROP_PREFIX + "3"
_run = {}


def mcdk_test_growth_light():
    """测试函数：此刻的变暗量和玩家头顶露天一格读到的亮度，见文件头第 1 条。"""
    playerId, foot, dim = Scene.player()
    if playerId is None:
        return {"case": "growth_light", "ok": False, "error": "no player"}
    time_ = compFactory.CreateTime(levelId).GetTime()
    weather = compFactory.CreateWeather(levelId)
    raining, thundering = weather.IsRaining(), weather.IsThunder()
    darken = RawLight.skyDarken(time_, raining, thundering)
    top = compFactory.CreateBlockInfo(levelId).GetTopBlockHeight((foot[0], foot[2]), dim)
    if top is None:
        return {"case": "growth_light", "ok": False, "error": "column not loaded", "pos": [foot[0], foot[2]]}
    cell = (foot[0], top + 1, foot[2])
    reading = compFactory.CreateBlockInfo(levelId).GetBlockLightLevel(cell, dim)
    raw = FarmWorld(dim).rawLightAt(cell)
    sky = RawLight.hasSkyLight(dim)
    ok = (reading + darken == RawLight.MAX_LIGHT and raw == RawLight.MAX_LIGHT) if sky else raw == reading
    return {"case": "growth_light", "ok": ok, "time": time_, "time_of_day": time_ % RawLight.DAY_TICKS, "raining": raining,
            "thundering": thundering, "darken": darken, "dimension": dim, "cell": list(cell), "reading": reading,
            "reading_plus_darken": reading + darken, "raw": raw, "sky_light": sky}


def _darkPlan(x0, y, z0):
    """封死的 5×5 石盒（地面在 y：盒里 3×3 湿耕地，上面两格空气，y + 3 封顶）、盒顶上露天的两格湿耕地；返回 (方块计划, 各个点)。"""
    spots = {"dark_tick": (x0 + 1, y + 1, z0 + 1), "dark_wait": (x0 + 3, y + 1, z0 + 1), "dark_plant": (x0 + 2, y, z0 + 3),
             "open_tick": (x0 + 1, y + 5, z0 + 1), "open_plant": (x0 + 3, y + 4, z0 + 3)}
    roofFarmland = ((x0 + 1, y + 4, z0 + 1), spots["open_plant"])
    crops = (spots["dark_tick"], spots["dark_wait"], spots["open_tick"])
    plan = []
    for dx in range(5):
        for dz in range(5):
            x, z = x0 + dx, z0 + dz
            inside = 0 < dx < 4 and 0 < dz < 4
            for up, name in ((-1, STONE), (0, FARMLAND if inside else STONE), (1, AIR if inside else STONE),
                             (2, AIR if inside else STONE), (3, STONE), (4, AIR), (5, AIR)):
                pos = (x, y + up, z)
                name = FARMLAND if pos in roofFarmland else (CROP if pos in crops else name)
                plan.append((pos, name, 7 if name == FARMLAND else 0))
    return plan, spots


def _seedUse(playerId, ground, dim):
    """照引擎的样子发一次"拿卷心菜种子点 ground 的顶面"的 ServerItemUseOnEvent（真的处理函数都跑），返回 ret（真 = 取消，不让种）。"""
    name = Scene.nameAt(ground, dim)
    args = {"itemDict": {"newItemName": SEEDS, "newAuxValue": 0, "count": 4}, "blockName": name, "x": ground[0], "y": ground[1],
            "z": ground[2], "face": 1, "dimensionId": dim, "entityId": playerId, "ret": False}
    dispatch("ServerItemUseOnEvent", args, name)
    return args["ret"]


def _randomTick(pos, dim):
    """照引擎的样子给 pos 那株作物发一次随机刻事件（brightness 读 GetBlockLightLevel），返回之后那一格是什么。"""
    name = Scene.nameAt(pos, dim)
    args = {"fullName": name, "blockName": name, "posX": pos[0], "posY": pos[1], "posZ": pos[2], "dimensionId": dim, "auxValue": 0,
            "brightness": compFactory.CreateBlockInfo(levelId).GetBlockLightLevel(pos, dim)}
    dispatch("BlockRandomTickServerEvent", args, name)
    return Scene.nameAt(pos, dim)


def _realUse(playerId, ground, dim):
    """真的拿种子点 ground 的顶面（PlayerUseItemToPos）：返回 [接口的返回值, 上面那一格之后是什么]；手上的东西换回去。"""
    hand = GetCarriedItem(playerId, True)
    SetCarriedItem(playerId, {"newItemName": SEEDS, "newAuxValue": 0, "count": 4})
    ResetPlayerUsedCD(playerId)
    used = compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(ground, ItemPosType.CARRIED, 0, 1)
    SetCarriedItem(playerId, hand or {"newItemName": AIR, "count": 0})
    return [used, Scene.nameAt((ground[0], ground[1] + 1, ground[2]), dim)]


def mcdk_test_growth_dark_start():
    """测试函数：只摆石盒（摆不上整个收回）；约 3 秒后调 check。见文件头第 2 条。"""
    playerId, foot, dim = Scene.player()
    if playerId is None or "dark" in _run:
        return {"case": "growth_dark_start", "ok": False, "error": "no player" if playerId is None else "already running"}
    x0, y, z0 = foot[0] - 2, foot[1] + DARK_LIFT + 1, foot[2] + DARK_SOUTH
    plan, spots = _darkPlan(x0, y, z0)
    saved, wrong = Scene.build(plan, dim)
    if wrong:
        return {"case": "growth_dark_start", "ok": False, "error": "not_placed", "wrong": wrong[:6], "not_restored": Scene.restore(saved, dim)}
    _run["dark"] = {"saved": saved, "dim": dim, "spots": spots, "playerId": playerId, "dark": None, "started": None,
                    "box": ((x0, y - 1, z0), (x0 + 4, y + 5, z0 + 4))}
    return {"case": "growth_dark_start", "ok": True, "box_at": [x0, y - 1, z0], "check_after_seconds": 3}


def mcdk_test_growth_dark_check():
    """测试函数：盒里的光算好了（读到 0）才当场判种 / 随机刻、真点两下种子、规则调成 40；约 20 秒后调 collect。见文件头第 2 条。"""
    run = _run.get("dark")
    if not run or run["dark"] is not None:
        return {"case": "growth_dark_check", "ok": False, "error": "already checked" if run else "not started"}
    dim, spots, playerId = run["dim"], run["spots"], run["playerId"]
    reading = compFactory.CreateBlockInfo(levelId).GetBlockLightLevel(spots["dark_tick"], dim)
    if reading != 0:
        return {"case": "growth_dark_check", "ok": False, "error": "not_dark_yet", "inside_reading": reading}
    world = FarmWorld(dim)
    dark = tooDark(CROP_PREFIX, 3, world.rawLight(reading))
    seen = {"refused_inside": _seedUse(playerId, spots["dark_plant"], dim), "refused_outside": _seedUse(playerId, spots["open_plant"], dim),
            "dark_tick_after": _randomTick(spots["dark_tick"], dim), "open_tick_after": _randomTick(spots["open_tick"], dim),
            "real_inside": _realUse(playerId, spots["dark_plant"], dim), "real_outside": _realUse(playerId, spots["open_plant"], dim)}
    run.update(dark=dark, started=time.time())
    checks = {"refused_inside": seen["refused_inside"] is dark, "allowed_outside": seen["refused_outside"] is False,
              "dark_tick": (seen["dark_tick_after"] == AIR) is dark, "open_tick": (seen["open_tick_after"] or "").startswith(CROP_PREFIX)}
    return {"case": "growth_dark_check", "ok": all(checks.values()), "checks": checks, "seen": seen, "inside_reading": reading,
            "darken": world.darkening(), "expect_dark": dark, "tick_speed_set": Scene.setTickSpeed(40), "collect_after_seconds": 20}


def mcdk_test_growth_dark_collect():
    """测试函数：看只等真随机刻的那一株、规则改回 1、删掉落物、场景放回去（没做成 check 时只收场景）。"""
    run = _run.pop("dark", None)
    if not run:
        return {"case": "growth_dark_collect", "ok": False, "error": "not started"}
    dim, spots, (low, high) = run["dim"], run["spots"], run["box"]
    if run["dark"] is None:
        return {"case": "growth_dark_collect", "ok": False, "error": "not checked", "restored": True, "not_restored": Scene.restore(run["saved"], dim)}
    waitAfter, openAfter = Scene.nameAt(spots["dark_wait"], dim), Scene.nameAt(spots["open_tick"], dim)
    drops = Scene.dropsIn(low, high, dim)
    checks = {"dark_wait": (waitAfter == AIR) is run["dark"], "open_tick": (openAfter or "").startswith(CROP_PREFIX)}
    result = {"case": "growth_dark_collect", "ok": all(checks.values()), "checks": checks, "dark_wait_after": waitAfter,
              "open_tick_after": openAfter, "expect_dark": run["dark"], "seeds": drops.get(SEEDS, 0), "drops": drops,
              "seconds": round(time.time() - run["started"], 1), "tick_speed_reset": Scene.setTickSpeed(1),
              "items_removed": Scene.removeEntities(low, high, dim, Scene.ITEM_ENTITY)}
    result["not_restored"] = Scene.restore(run["saved"], dim)
    return result
