# -*- coding: utf-8 -*-
"""McdkCropFieldTest - 摆一片作物田、随时数各阶段有几株（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。给主会话在游戏里量生长速度用（对 JE 的期望时间）：在第一个玩家西边的上空摆一片 size×size 的田，
之后随时数作物那一层每种方块各几格。同一时间只摆一片；和 McdkGrowthTest / McdkFarmlandTest 的场景不重叠（那两个在玩家头顶、南边）。
    from arrisFarmersDelightScripts.Server.Debug import McdkCropFieldTest as T
    return T.mcdk_test_field_start("arris:cabbages_stage0", 16, True)   # 作物方块（名字里带阶段）、边长、湿不湿；另有 ground、aux、height、dx
    return T.mcdk_test_field_read()                                      # 任何时候调，不动场景
    return T.mcdk_test_field_clear()                                     # 换回原来的方块
- 位置：西北角在玩家脚下往西 -dx（缺省 40）格、往上 height（缺省 24）格、往北 size // 2 格；下面垫一层石头，作物上面清空两格。
  露天、上面什么都没有：白天亮度 15，夜里引擎给 4、估回 15（Shared/Rules/RawLight），作物昼夜都长。
- 地面：ground 缺省原版耕地（湿 aux 7，干 aux 0）；给 "arris:rich_soil_farmland" 就是沃土耕地（湿用 arris:rich_soil_farmland_moist）。
  干的原版耕地上的卷心菜会经 Server/FarmlandKeep 保住（干透时引擎退成泥土、这边放回去），read 的 ground 里看得出有没有漏的。
- 作物：block 是作物那一格放的方块，本包的作物名字里就带阶段（arris:cabbages_stage0）；原版作物（minecraft:wheat 这些）的阶段给 aux（缺省 0）。
- 湿的田在行、列都是 4、13、22……的格子放水源（离边不到 4 格的最后一段再补一行一列，不放在最外圈：外圈的水会流出去），
  每一格离水源都不超过 4 格（和 JE、基岩的耕地吸水范围一样）；水源那一格不种，所以 16×16 的湿田是 252 株。干的田不放水。
- start 摆完逐格读回，有一格不对就整个收回、报 not_placed（进世界的头几秒、离玩家太远时写方块会悄悄失败，过一会儿再调）；
  对了报 crops（种了几株）、water（几格水源）、game_time（CreateTime.GetTime）、at（西北角那一格地面的坐标）。
- read 报 stages（作物那一层每种方块各几格：各级作物、被拆掉的是空气）、ground（地面那一层各几格：耕地 / 泥土……）、
  game_ticks（从 start 起过了几个游戏刻，GetTime 相减；/time set 改过时刻就不准了）、seconds（墙上时间）。
  不改规则值：要快就自己 /gamerule randomtickspeed，量完改回 1（Bedrock 实测一格每刻轮到 2.35 / 4096 × 规则值 次随机刻，见 Shared/Rules/GrowthRates）。
- clear（和 start 报 not_placed、收回了的那次）的返回里 not_restored 是没放回去的格子（GrowthScene.restore，按方块状态；不影响 ok）。
"""
import time

from ..Helpers.Engine import compFactory, levelId
from . import GrowthScene as Scene

STONE, WATER, FARMLAND = "minecraft:stone", "minecraft:water", "minecraft:farmland"
RICH, RICH_MOIST = "arris:rich_soil_farmland", "arris:rich_soil_farmland_moist"
WATER_STEP, WATER_REACH = 9, 4
_field = {}


def waterLine(size):
    """湿田的一条边上哪几格放水源：4、13、22……（不放在最外圈），最后一段离边超过 4 格时再补一格。"""
    line = sorted(set(min(index, size - 2) for index in range(WATER_REACH, size, WATER_STEP))) or [size // 2]
    if line[-1] + WATER_REACH < size - 1:
        line.append(min(size - 2, line[-1] + WATER_STEP))
    return line


def _ground(ground, wet):
    if ground in (RICH, RICH_MOIST):
        return (RICH_MOIST if wet else RICH), 0
    return ground, (7 if wet else 0)


def _gameTime():
    return compFactory.CreateTime(levelId).GetTime()


def mcdk_test_field_start(block="arris:cabbages_stage0", size=16, wet=True, ground=FARMLAND, aux=0, height=24, dx=-40):
    """测试函数：摆一片 size×size 的田（见文件头）。"""
    if _field:
        return {"case": "field_start", "ok": False, "error": "a field is already there: call mcdk_test_field_clear first"}
    playerId, foot, dim = Scene.player()
    if playerId is None:
        return {"case": "field_start", "ok": False, "error": "no player"}
    x0, y, z0 = foot[0] + dx, foot[1] + height, foot[2] - size // 2
    groundName, groundAux = _ground(ground, wet)
    water = waterLine(size) if wet else []
    plan, crops = [], []
    for i in range(size):
        for j in range(size):
            x, z = x0 + i, z0 + j
            plan += [((x, y + 3, z), Scene.AIR, 0), ((x, y + 2, z), Scene.AIR, 0), ((x, y - 1, z), STONE, 0)]
            if i in water and j in water:
                plan += [((x, y, z), WATER, 0), ((x, y + 1, z), Scene.AIR, 0)]
            else:
                plan += [((x, y, z), groundName, groundAux), ((x, y + 1, z), block, aux)]
                crops.append((x, y + 1, z))
    saved, wrong = Scene.build(plan, dim)
    if wrong:
        return {"case": "field_start", "ok": False, "error": "not_placed", "wrong": wrong[:6], "not_restored": Scene.restore(saved, dim)}
    _field.update({"saved": saved, "dim": dim, "crops": crops, "block": block, "gameTime": _gameTime(), "started": time.time()})
    return {"case": "field_start", "ok": True, "crops": len(crops), "water": len(water) ** 2, "game_time": _field["gameTime"],
            "at": [x0, y, z0]}


def mcdk_test_field_read():
    """测试函数：数作物那一层、地面那一层各是什么。"""
    if not _field:
        return {"case": "field_read", "ok": False, "error": "no field: call mcdk_test_field_start first"}
    dim, crops, now = _field["dim"], _field["crops"], _gameTime()
    return {"case": "field_read", "ok": True, "block": _field["block"], "crops": len(crops), "stages": Scene.tally(crops, dim),
            "ground": Scene.tally([(x, y - 1, z) for x, y, z in crops], dim), "game_time": now, "game_ticks": now - _field["gameTime"],
            "seconds": round(time.time() - _field["started"], 1)}


def mcdk_test_field_clear():
    """测试函数：换回原来的方块。"""
    if not _field:
        return {"case": "field_clear", "ok": False, "error": "no field"}
    failed = Scene.restore(_field["saved"], _field["dim"])
    _field.clear()
    return {"case": "field_clear", "ok": True, "not_restored": failed}
