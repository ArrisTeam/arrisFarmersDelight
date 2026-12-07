# -*- coding: utf-8 -*-
"""McdkGrowthTest - 作物生长的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。

1. 夜里的亮度（Shared/Rules/RawLight、Server/FarmWorld.rawLight）：一次调用，不摆东西、不用等。
       from arrisFarmersDelightScripts.Server.Debug import McdkGrowthTest as T
       return T.mcdk_test_growth_light()
   报：time（CreateTime.GetTime，从建档起的总刻数）、time_of_day（% 24000）、raining / thundering（CreateWeather.IsRaining / IsThunder）、
   darken（照这三个按 Java 的 skyDarken 算出的变暗量）、第一个玩家头顶那一列最高的方块上面一格 cell（露天）的 reading（GetBlockLightLevel）、
   reading_plus_darken、raw（FarmWorld.rawLightAt 估回的原始亮度）。主世界里 ok = reading + darken 是 15 而且 raw 是 15
   （玩家在下界、末地时 darken 不加，ok = raw 等于 reading）。白天、傍晚（12500 / 13000 / 13500）、夜里、下雨、打雷各调一次，每次都该是 ok；
   不 ok 就是引擎的变暗量和 Java 的公式对不上（看 darken 和 15 − reading 差在哪），或者 GetTime / IsRaining / IsThunder 不是想的那样
   （GetTime 要不要 % 24000、打雷时 IsRaining 是不是也是真，都没在游戏里核过）。天气刚变的几秒里引擎的雨量是渐变的，reading 可能差一两级，等十秒再调。
"""
from ..FarmWorld import FarmWorld
from ..Helpers.Engine import compFactory, levelId, serverApi
from ...Shared.Rules import RawLight


def _player():
    players = serverApi.GetPlayerList()
    if not players:
        return None, None, None
    playerId = players[0]
    return playerId, compFactory.CreatePos(playerId).GetFootPos(), compFactory.CreateDimension(playerId).GetEntityDimensionId()


def mcdk_test_growth_light():
    """测试函数：此刻的变暗量和玩家头顶露天一格读到的亮度，见文件头第 1 条。"""
    playerId, foot, dim = _player()
    if playerId is None:
        return {"case": "growth_light", "ok": False, "error": "no player"}
    time = compFactory.CreateTime(levelId).GetTime()
    weather = compFactory.CreateWeather(levelId)
    raining, thundering = weather.IsRaining(), weather.IsThunder()
    darken = RawLight.skyDarken(time, raining, thundering)
    x, z = int(foot[0] // 1), int(foot[2] // 1)
    top = compFactory.CreateBlockInfo(levelId).GetTopBlockHeight((x, z), dim)
    if top is None:
        return {"case": "growth_light", "ok": False, "error": "column not loaded", "pos": [x, z]}
    cell = (x, top + 1, z)
    reading = compFactory.CreateBlockInfo(levelId).GetBlockLightLevel(cell, dim)
    raw = FarmWorld(dim).rawLightAt(cell)
    sky = RawLight.hasSkyLight(dim)
    ok = (reading + darken == RawLight.MAX_LIGHT and raw == RawLight.MAX_LIGHT) if sky else raw == reading
    return {"case": "growth_light", "ok": ok, "time": time, "time_of_day": time % RawLight.DAY_TICKS, "raining": raining,
            "thundering": thundering, "darken": darken, "dimension": dim, "cell": list(cell), "reading": reading,
            "reading_plus_darken": reading + darken, "raw": raw, "sky_light": sky}
