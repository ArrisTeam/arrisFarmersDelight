# -*- coding: utf-8 -*-
"""FarmWorld - 种植规则的世界接口与修改落地（服务端）

Shared/Rules 里的 CropTick / BoneMealRules / WildSpread 只通过 nameAt / moistureAt / growthAt / rawLightAt 读世界，
返回 FarmEdits 修改列表；这里把读接到引擎，并把修改写进世界。一个实例对应一个维度、一次事件（时刻和天气每个实例最多读一次）。
"""
from .Helpers.Engine import compFactory, levelId, System
from ..Shared.Rules import FarmEdits, RawLight

FARMLAND_MOISTURE = "moisturized_amount"
WATER = ("minecraft:water", "minecraft:flowing_water")


class FarmWorld(object):
    def __init__(self, dimensionId):
        self.dimensionId = dimensionId
        self._darken = None

    # ---- 读 ----

    def nameAt(self, pos):
        info = compFactory.CreateBlockInfo(levelId).GetBlockNew(tuple(pos), self.dimensionId)
        return info["name"] if info else FarmEdits.AIR

    def statesAt(self, pos):
        return compFactory.CreateBlockState(levelId).GetBlockStates(tuple(pos), self.dimensionId) or {}

    def moistureAt(self, pos):
        return self.statesAt(pos).get(FARMLAND_MOISTURE, 0)

    def growthAt(self, pos):
        return self.statesAt(pos).get("arris:growth", 0)

    def hasWaterAt(self, pos):
        liquid = compFactory.CreateBlockInfo(levelId).GetLiquidBlock(tuple(pos), self.dimensionId)
        return bool(liquid) and liquid["name"] in WATER

    def topHeightAt(self, x, z):
        """这一列最高的非空气方块的高度（区块没加载返回 None）。"""
        return compFactory.CreateBlockInfo(levelId).GetTopBlockHeight((x, z), self.dimensionId)

    def rainingAt(self, pos):
        """pos 头顶正在下雨：主世界在下雨，并且这一列在 pos 上方一格以内没有更高的方块挡着
        （JE 的 isRainingAt(pos.above())；不看群系，沙漠和雪原也算）。"""
        if self.dimensionId != 0 or not compFactory.CreateWeather(levelId).IsRaining():
            return False
        top = self.topHeightAt(pos[0], pos[2])
        return top is None or top <= pos[1] + 1

    def darkening(self):
        """这一刻天空光被昼夜、天气压暗了几级（Java 的 skyDarken，Shared/Rules/RawLight）：时刻和天气每个实例只读一次。"""
        if self._darken is None:
            weather = compFactory.CreateWeather(levelId)
            self._darken = RawLight.skyDarken(compFactory.CreateTime(levelId).GetTime(), weather.IsRaining(), weather.IsThunder())
        return self._darken

    def rawLight(self, light):
        """引擎给的亮度（随机刻事件的 brightness、GetBlockLightLevel 读到的）估回 JE 的原始亮度（RawLight 的文件头）。
        已经是 15、或者这个维度没有天空光时不用读时刻和天气。"""
        if light >= RawLight.MAX_LIGHT or not RawLight.hasSkyLight(self.dimensionId):
            return light
        return RawLight.rawBrightness(light, self.darkening(), self.dimensionId)

    def rawLightAt(self, pos):
        """pos 那一格 JE 的原始亮度（估的）：GetBlockLightLevel 和随机刻事件的 brightness 是同一个数（2026-12-07 实机）。"""
        return self.rawLight(compFactory.CreateBlockInfo(levelId).GetBlockLightLevel(tuple(pos), self.dimensionId))

    # ---- 写 ----

    def apply(self, edits):
        """把 FarmEdits 的修改依次写进世界（换方块不通知邻居，和作物生长一贯的写法一致；打掉的通知邻居）。都写上了返回 True。
        换方块、改状态、打掉看引擎的回答：有一条没写上（答 False：区块没加载、离玩家太远……）就停下、返回 False，后面的不再写、不再掉——
        后面的多半跟着前面的（先打掉再种回、先换方块再改它的状态、改了状态再掉东西），前面没成接着做就是白掉东西、白补种。掉落不看回答。"""
        for edit in edits:
            if not self._write(edit):
                return False
        return True

    def _write(self, edit):
        """写一条修改；引擎答没写上是 False。"""
        kind, pos = edit[0], edit[1]
        if kind == FarmEdits.BLOCK:
            return bool(compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": edit[2]}, 0, self.dimensionId, False, False))
        if kind == FarmEdits.STATES:
            states = self.statesAt(pos)
            states.update(edit[2])
            return bool(compFactory.CreateBlockState(levelId).SetBlockStates(pos, states, self.dimensionId))
        if kind == FarmEdits.DESTROY:
            # 旧方块处理 1 = 销毁：照战利品表掉东西；通知邻居（上面挂着的藤、下面撑着的稻苗跟着变）
            return bool(compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": FarmEdits.AIR}, 1, self.dimensionId))
        if kind == FarmEdits.DROP:
            dropPos = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
            System.CreateEngineItemEntity({"itemName": edit[2], "count": edit[3], "auxValue": 0}, self.dimensionId, dropPos)
        return True
