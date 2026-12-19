# -*- coding: utf-8 -*-
"""farmengine - 种植服务端模块的假引擎（测试用的公共小工具，不是测试本身）

install() 把 Server/Helpers 里碰引擎的四个模块（Engine / Fx / Items / Player）换成假的，
之后就能离线导入 Server/Crops、CropTicks、BoneMeal、RichSoil、OrganicCompost、MushroomColony、Straw，
对着一个字典做的世界跑它们的事件处理函数。假引擎只实现这些模块用到的那几个接口，签名照 ModAPI 文档。
"""
from __future__ import print_function

import random
import sys
import types

import engineitem
import fdtest

PACKAGE = fdtest.SCRIPTS + ".Server.Helpers"
AIR = "minecraft:air"
_DEFAULT_STATES = {
    "minecraft:farmland": {"moisturized_amount": 0},
    "arris:brown_mushroom_colony": {"arris:growth": 0},
    "arris:red_mushroom_colony": {"arris:growth": 0},
    # 引擎的水一定带 liquid_depth：SetBlockNew 放 aux 0 的 minecraft:water 读回 0（水源，2026-12-10 实机）；流水 put 时另给 liquid_depth
    "minecraft:water": {"liquid_depth": 0},
}


class Level(object):
    def __init__(self):
        self.blocks = {}
        self.states = {}
        self.water = set()
        self.raining = False
        self.thundering = False
        self.time = 6000            # CreateTime().GetTime()：缺省正午
        self.timeReads = 0          # GetTime 被调了几次（亮度已经是 15 时不该读）
        self.light = {}             # (维度, x, y, z) → GetBlockLightLevel 读到的数；没写的按 15
        self.placed = []            # SetBlockNew 收到的 (坐标, 方块字典, 维度)：看 aux
        self.entities = []          # CreateEngineItemEntity 掉出来的 (itemDict, dim, pos)
        self.drops = {}             # 掉落物实体 id → GetDroppedItem 读到的物品字典：引擎掉的、地上原有的（测试放进来）
        self.sounds = []
        self.particles = []
        self.crumbs = []            # Fx.ToAllPlayerBlockCrumbs 收到的 (维度, 一阵碎屑)
        self.hands = {}
        self.creative = set()
        self.rng = random           # 假的 Player.SetCarriedDurability 掷"耐久"魔咒用它的 randint（测试里换成定的）
        self.destroyed = []
        self.setCalls = []
        self.tips = []
        self.timers = []            # AddTimer 排上的 (秒, 函数, 参数)，runTimers 跑
        self.sneaking = set()
        self.actors = {}            # 实体 id → {"identifier", "dimensionId", "pos"（脚下）, "motion", "living", "item"}：addActor 放
        self.maxDurability = {}     # 物品名 → GetItemBasicInfo 的 maxDurability（没写的是 0：不会坏）
        self.collisions = {}        # (维度, x, y, z) → GetBlockCollision 的 {"min", "max"}（世界坐标）；没写的六个数全是 0（没有碰撞盒）
        self.basic = {}             # 方块名 → GetBlockBasicInfo 给的字典（"solid"、"blockLightAbsorption"……）；没写的给空字典

    # ---- 物品：读出来照引擎的样子带全套键，写进来只记设置了的（tests/engineitem.py）----
    def readItem(self, item, getUserData=False):
        return engineitem.read(item, getUserData, self.maxDurability.get(item["newItemName"], 0)) if item else None

    def writtenItem(self, item):
        return engineitem.written(item, self.maxDurability.get(item.get("newItemName"), 0))

    # ---- 摆世界 ----
    def put(self, pos, name, dim=0, **states):
        self.blocks[(dim,) + tuple(pos)] = name
        base = dict(_DEFAULT_STATES.get(name, {}))
        base.update(states)
        if base:
            self.states[(dim,) + tuple(pos)] = base
        else:
            self.states.pop((dim,) + tuple(pos), None)
        return self

    def fill(self, name, low, high, dim=0, **states):
        for x in range(low[0], high[0] + 1):
            for y in range(low[1], high[1] + 1):
                for z in range(low[2], high[2] + 1):
                    self.put((x, y, z), name, dim, **states)
        return self

    def nameAt(self, pos, dim=0):
        return self.blocks.get((dim,) + tuple(pos), AIR)

    def statesAt(self, pos, dim=0):
        return self.states.get((dim,) + tuple(pos))

    def runTimers(self):
        timers, self.timers = self.timers, []
        for _seconds, func, params in timers:
            func(*params)

    def addActor(self, identifier, pos, dim=0, motion=(0.0, 0.0, 0.0), living=True, item=None):
        """放一个实体（pos 是脚下）；返回实体 id。living：引擎类型带不带 Mob 那一位（Helpers.Engine.IsLiving）。"""
        entityId = "e%d" % (len(self.actors) + 1)
        while entityId in self.actors:
            entityId += "x"
        self.actors[entityId] = {"identifier": identifier, "dimensionId": dim, "pos": tuple(pos), "motion": tuple(motion),
                                 "living": living, "item": item}
        return entityId

    # ---- 引擎接口 ----
    def top(self, x, z, dim):
        ys = [key[2] for key, name in self.blocks.items() if key[0] == dim and key[1] == x and key[3] == z and name != AIR]
        return max(ys) if ys else 0


class _BlockInfo(object):
    def __init__(self, level):
        self.level = level

    def GetBlockNew(self, pos, dim):
        return {"name": self.level.nameAt(pos, dim), "aux": 0}

    def SetBlockNew(self, pos, blockDict, handling=0, dimensionId=0, isLegacy=False, updateNeighbors=True):
        self.level.setCalls.append((tuple(pos), blockDict["name"], dimensionId, handling, updateNeighbors))
        self.level.placed.append((tuple(pos), dict(blockDict), dimensionId))
        self.level.put(pos, blockDict["name"], dimensionId)
        return True

    def GetLiquidBlock(self, pos, dim):
        """level.water 里的格子（只有液体那一层），和整格放了水源方块（SetBlockNew 放的 minecraft:water）的格子。"""
        if (dim,) + tuple(pos) in self.level.water or self.level.nameAt(pos, dim) == "minecraft:water":
            return {"name": "minecraft:water"}
        return None

    def GetTopBlockHeight(self, pos, dim=0):
        return self.level.top(pos[0], pos[1], dim)

    def GetBlockLightLevel(self, pos, dim):
        return self.level.light.get((dim,) + tuple(pos), 15)

    def GetBlockCollision(self, pos, dim=0):
        return self.level.collisions.get((dim,) + tuple(pos), {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0]})

    def GetBlockBasicInfo(self, blockName):
        return dict(self.level.basic.get(blockName, {}))


class _Item(object):
    def __init__(self, level, entityId=None):
        self.level = level
        self.entityId = entityId

    def GetItemBasicInfo(self, itemName, auxValue=0, isEnchanted=False):
        return {"itemName": itemName, "maxDurability": self.level.maxDurability.get(itemName, 0)}

    def GetEntityItem(self, posType, slotPos=0, getUserData=False):
        """实体（玩家、生物）身上的东西：只做主手（ItemPosType.CARRIED），读 level.hands（和 GetCarriedItem 同一份）。"""
        return self.level.readItem(self.level.hands.get(self.entityId), getUserData) if posType == ItemPosType.CARRIED else None

    def GetDroppedItem(self, itemEntityId, getUserData=False):
        return self.level.readItem(self.level.drops.get(itemEntityId), getUserData)


class ItemPosType(object):
    """引擎的 ItemPosType（Helpers/Engine 交出去的那一个）：背包 0、副手 1、主手 2、盔甲 3。"""
    INVENTORY, OFFHAND, CARRIED, ARMOR = 0, 1, 2, 3


class _BlockState(object):
    def __init__(self, level):
        self.level = level

    def GetBlockStates(self, pos, dim):
        states = self.level.statesAt(pos, dim)
        return dict(states) if states is not None else None

    def SetBlockStates(self, pos, states, dim):
        self.level.states[(dim,) + tuple(pos)] = dict(states)
        return True


class _Weather(object):
    def __init__(self, level):
        self.level = level

    def IsRaining(self):
        return self.level.raining

    def IsThunder(self):
        return self.level.thundering


class _Time(object):
    def __init__(self, level):
        self.level = level

    def GetTime(self):
        self.level.timeReads += 1
        return self.level.time


class _Game(object):
    def __init__(self, level):
        self.level = level

    def GetPlayerGameType(self, playerId):
        return 1 if playerId in self.level.creative else 0

    def AddTimer(self, seconds, func, *params):
        self.level.timers.append((seconds, func, params))

    def GetEntitiesInSquareArea(self, entityId, startPos, endPos, dimensionId=-1):
        """区域里的实体（引擎按实体的碰撞盒和区域有没有重合算；这里粗略地看脚下那一点在不在 [startPos, endPos) 里）。"""
        return [actorId for actorId, actor in sorted(self.level.actors.items()) if actor["dimensionId"] == dimensionId
                and all(startPos[axis] <= actor["pos"][axis] < endPos[axis] for axis in range(3))]


class _Actor(object):
    def __init__(self, level, entityId):
        self.actor = level.actors.get(entityId)

    def GetFootPos(self):
        return self.actor["pos"] if self.actor else None

    def GetMotion(self):
        return self.actor["motion"] if self.actor else None


class _Player(object):
    def __init__(self, level, playerId):
        self.level, self.playerId = level, playerId

    def isSneaking(self):
        return self.playerId in self.level.sneaking

    def SetPlayerGameType(self, gameType):
        """1 是创造，别的（0 生存、2 冒险）都不是：_Game.GetPlayerGameType 和假的 Player.IsCreative 都看 level.creative。"""
        if gameType == 1:
            self.level.creative.add(self.playerId)
        else:
            self.level.creative.discard(self.playerId)
        return True


class _CompFactory(object):
    def __init__(self, level):
        self.level = level

    def CreateBlockInfo(self, levelId):
        return _BlockInfo(self.level)

    def CreateBlockState(self, levelId):
        return _BlockState(self.level)

    def CreateWeather(self, levelId):
        return _Weather(self.level)

    def CreateTime(self, levelId):
        return _Time(self.level)

    def CreateGame(self, levelId):
        return _Game(self.level)

    def CreatePlayer(self, playerId):
        return _Player(self.level, playerId)

    def CreatePos(self, entityId):
        return _Actor(self.level, entityId)

    def CreateActorMotion(self, entityId):
        return _Actor(self.level, entityId)

    def CreateItem(self, entityId):
        return _Item(self.level, entityId)


def install(level):
    """把假的 Helpers 模块放进 sys.modules（要在导入 Server 模块之前调）；返回各假模块。"""
    for key in [k for k in sys.modules if k.startswith(fdtest.SCRIPTS + ".Server.")]:
        del sys.modules[key]
    factory = _CompFactory(level)

    engine = types.ModuleType(PACKAGE + ".Engine")
    engine.compFactory = factory
    engine.levelId = "level"
    engine.ItemPosType = ItemPosType

    class System(object):
        @staticmethod
        def CreateEngineItemEntity(itemDict, dimensionId, pos):
            level.entities.append((level.writtenItem(itemDict), dimensionId, tuple(pos)))
            return "entity%d" % len(level.entities)

    engine.System = System
    engine.GetBlockName = lambda pos, dim: level.nameAt(pos, dim)
    engine.GetCarriedItem = lambda playerId, getUserData=False: level.readItem(level.hands.get(playerId), getUserData)

    def setCarried(playerId, itemDict):
        if itemDict:
            level.hands[playerId] = level.writtenItem(itemDict)
        else:
            level.hands.pop(playerId, None)
        return True

    engine.SetCarriedItem = setCarried
    engine.ShowTip = lambda playerId, tip, *values: level.tips.append((playerId, fdtest.tipText(tip, values)))
    engine.DestroyEntity = lambda entityId: level.destroyed.append(entityId)
    engine.IsLiving = lambda entityId: bool((level.actors.get(entityId) or {}).get("living"))
    engine.GetEngineTypeStr = lambda entityId: (level.actors.get(entityId) or {}).get("identifier")

    fx = types.ModuleType(PACKAGE + ".Fx")
    fx.ToAllPlayerPlaySound = lambda dim, pos, name, volume=None, pitch=None: level.sounds.append((dim, tuple(pos), name))
    fx.ToAllPlayerGrowthParticle = lambda pos: level.particles.append(tuple(pos))
    fx.ToAllPlayerBlockCrumbs = lambda dim, burst: level.crumbs.append((dim, burst))

    items = types.ModuleType(PACKAGE + ".Items")
    items.GetItemType = lambda itemDict: "hoe" if itemDict and itemDict["newItemName"].endswith("_hoe") else "item"
    items.IsKnife = lambda name: name.endswith("_knife")

    player = types.ModuleType(PACKAGE + ".Player")
    player.IsCreative = lambda playerId: playerId in level.creative
    player.SetPlayerUsedCD = lambda playerId: False

    def setNotCreate(playerId, itemDict):
        if playerId not in level.creative:
            itemDict["count"] -= 1

    player.SetNotCreateItem = setNotCreate
    knifeWear = fdtest.load("Shared.Rules.KnifeWear")

    def carriedDurability(playerId, itemDict, dimensionId, pos):
        """照真的 Helpers/Player.SetCarriedDurability：Shared/Rules/KnifeWear.hurt 扣一点（最大耐久问 GetItemBasicInfo），扣了整件写回手里，
        碎了清空手、在 pos 响 random.break。"""
        info = factory.CreateItem(engine.levelId).GetItemBasicInfo(itemDict["newItemName"], itemDict.get("newAuxValue") or 0)
        outcome, left = knifeWear.hurt(itemDict.get("durability"), info.get("maxDurability"), knifeWear.unbreakingOf(itemDict),
                                       playerId in level.creative, level.rng.randint)
        if outcome == knifeWear.WEAR:
            itemDict["durability"] = left
            setCarried(playerId, itemDict)
        elif outcome == knifeWear.BREAK:
            setCarried(playerId, None)
            level.sounds.append((dimensionId, tuple(pos), "random.break"))

    player.SetCarriedDurability = carriedDurability

    for module in (engine, fx, items, player):
        sys.modules[module.__name__] = module
    return engine, fx, items, player
