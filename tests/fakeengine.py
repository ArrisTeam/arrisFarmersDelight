# -*- coding: utf-8 -*-
"""fakeengine - 离线测试服务端"胶水"模块的假引擎（不是测试本身，跑器只收 test_*.py）

Server/ 下的玩法模块只通过 Server/Helpers/Engine.py 拿引擎（compFactory、levelId、System……），
Helpers 里别的模块（Fx、Items、Player、Placement）也只依赖它。这里先把 Engine 换成假的，再导入真正的 Helpers 和玩法模块，
就能在没有引擎的开发机上用事件参数字典驱动它们，检查：条件判断、取消标志、消耗物品、生成的掉落物、记下的音效。

假引擎只记录调用、按测试预设返回，不模拟游戏规则；没有预设的接口一律报 AttributeError，免得悄悄放过拼错的 API 名。
只有掉落物当场合堆（tests/dropkit.py）：造在同样的一叠旁边就并进去、返回那一叠的 ID（脚本造的引擎就是这样）；spawned 照旧每造一次记一条，itemEntities 是地上真有的那几叠。
物品读出来照引擎的样子带全套键、写进去只记设置了的（tests/engineitem.py）：手里、副手、合成格、掉落物、给进背包的都是，所以测试比的还是自己写的那几个键。
用法：
    world = fakeengine.install()
    Livestock = fdtest.load("Server.Livestock")      # 之后才能导入 Server 里的玩法模块
    world.addPlayer("p1", hand={"newItemName": "arris:horse_feed", "newAuxValue": 0, "count": 3})
    Registry.dispatch("PlayerInteractServerEvent", args, "arris:horse_feed")
"""
from __future__ import print_function

import sys
import types

import dropkit
import engineitem
import fdtest

ENGINE_MODULE = fdtest.SCRIPTS + ".Server.Helpers.Engine"
LEVEL_ID = "level"
DIMENSION = 0


class _Comp(object):
    """一个实体 / 世界的组件：方法名 → 世界里的实现；没有的方法报 AttributeError。"""

    def __init__(self, methods):
        self._methods = methods

    def __getattr__(self, name):
        try:
            return self._methods[name]
        except KeyError:
            raise AttributeError("假引擎没有实现 %s（用到它的测试请在 fakeengine.py 里补上）" % name)


class FakeWorld(object):
    def __init__(self):
        self.entities = {}      # id -> {"type", "tamed", "health", "maxHealth", "fire", "owner", "effects"}
        self.players = {}       # id -> {"hand", "creative", "pos", "hunger", "given"}
        self.blocks = {}        # (dim, x, y, z) -> {"name", "states", "data"}
        self.collisions = {}    # 方块名 -> 碰撞盒（相对这一格的 (minX, minY, minZ, maxX, maxY, maxZ)，None 是没有碰撞盒）；没列的：空气 / 液体没有，别的是整格
        self.itemEntities = {}  # id -> itemDict（newItemName / newAuxValue / count 一定有）
        self.itemSpots = {}     # 掉落物 id -> (维度, 坐标)；没有的（测试直接写进 itemEntities 的）不参加合堆
        self.fallen = None      # 正在挖一块时是列表：这一下里造过的掉落物 id（DestroyBlockEvent 的 dropEntityIds，dropkit 用）
        self.spawned = []       # [(itemDict, dim, pos)]
        self.spawnedIds = []    # spawned 里每一次造出来的返回的是哪一个 id（并进了身边那一叠的是那一叠的）
        self.motions = {}       # 掉落物实体 id -> SetMotion 给的初速（每刻几格；id 是 CreateEngineItemEntity 返回的 item1000、item1001……）
        self.destroyed = []     # 被 DestroyEntity 删掉的实体 id
        self.sounds = []        # [(声音名, 位置)]
        self.soundArgs = []     # [Call("*", "OnPlaySound", ...) 的完整载荷]，和 sounds 一一对应：要看音量 / 音调时读它
        self.calls = []         # [(目标, 端点, 参数)]
        self.timers = []        # [(秒, 函数, 参数)]
        self.modAttr = {}
        self.listened = []      # AddBlockItemListenForUseEvent 的方块名
        self.components = {}    # 实体 id -> {组件名: JSON 串}
        self.tags = {"arris:iron_knife": ["arris:knife"]}
        self.handReads = []     # GetEntityItem 读过谁的主手：[(实体 id, 要没要 userData)]
        self.uiSlots = {}       # 玩家 id -> {合成格槽位: itemDict}（GetPlayerUIItem / SetPlayerUIItem）
        self.uiOpen = True      # False 时 SetPlayerUIItem 返回 False（界面已经关了）
        self.maxStack = {"minecraft:bucket": 16}
        self.auxStates = {}     # 方块名 -> read(aux)：GetBlockStatesFromAuxValue 给什么（没预设的方块给 None，官方文档"异常时为 None"）
        self._nextId = [1000]

    # ---- 预设 ----
    def addEntity(self, entityId, entityType, **fields):
        entity = {"type": entityType, "tamed": False, "health": 10.0, "maxHealth": 20.0, "fire": False, "owner": None,
                  "effects": [], "saturation": 5.0}
        entity.update(fields)
        self.entities[entityId] = entity
        return entity

    def addPlayer(self, playerId, hand=None, creative=False, pos=(0.5, 64.0, 0.5)):
        self.players[playerId] = {"hand": hand, "creative": creative, "pos": pos, "hunger": 10, "given": []}
        self.entities[playerId] = {"type": "minecraft:player", "tamed": False, "health": 20.0, "maxHealth": 20.0,
                                   "fire": False, "owner": None, "effects": [], "saturation": 5.0}
        return self.players[playerId]

    def setBlock(self, x, y, z, name, states=None, data=None, dim=DIMENSION, aux=0):
        self.blocks[(dim, x, y, z)] = {"name": name, "states": states, "data": data, "aux": aux}

    def blockName(self, x, y, z, dim=DIMENSION):
        return self.blocks.get((dim, x, y, z), {"name": "minecraft:air"})["name"]

    def blockAux(self, x, y, z, dim=DIMENSION):
        """方块的 aux（只有朝向状态的方块就是 direction 状态 0 南 1 西 2 北 3 东）；没给的是 0。"""
        return self.blocks.get((dim, x, y, z), {}).get("aux", 0)

    def drop(self, itemDict, dim, pos):
        """造一个掉落物：照引擎并进身边同样的那一叠、返回它的 id，并不进去就是新的一叠。"""
        item = dropkit.normal(engineitem.written(itemDict, self.fullOf(LEVEL_ID, itemDict)))
        piles = [(entityId, self.itemEntities[entityId], where) for entityId, (dimension, where) in sorted(self.itemSpots.items())
                 if dimension == dim and entityId in self.itemEntities]
        entityId = dropkit.merge(piles, item, pos)
        if entityId is None:
            entityId = "item%d" % self._nextId[0]
            self._nextId[0] += 1
            self.itemEntities[entityId], self.itemSpots[entityId] = item, (dim, tuple(pos))
        if self.fallen is not None:
            self.fallen.append(entityId)
        return entityId

    def removeDrop(self, entityId):
        self.itemEntities.pop(entityId, None)
        self.itemSpots.pop(entityId, None)

    def fullOf(self, target, item):
        """这样东西的满耐久（不会坏的 0）：问这个假世界的 GetItemBasicInfo（测试按名字补过的也算）。"""
        name = (item or {}).get("newItemName")
        return (self._Item(target)["GetItemBasicInfo"](name, item.get("newAuxValue") or 0) or {}).get("maxDurability") or 0 if name else 0

    def readItem(self, target, item, getUserData=False):
        return engineitem.read(item, getUserData, self.fullOf(target, item))

    def writtenItem(self, target, item):
        return engineitem.written(item, self.fullOf(target, item)) if item and item.get("count", 0) > 0 else None

    def runTimers(self):
        timers, self.timers = self.timers, []
        for seconds, func, params in timers:
            func(*params)

    def spawnedNames(self):
        return [(itemDict.get("newItemName") or itemDict.get("itemName"), itemDict["count"]) for itemDict, dim, pos in self.spawned]

    # ---- 假组件 ----
    def comp(self, kind, target):
        return _Comp(getattr(self, "_" + kind)(target))

    def _EngineType(self, target):
        return {"GetEngineTypeStr": lambda: (self.entities.get(target) or {}).get("type")}

    def _Item(self, target):
        def getPlayerItem(posType, slot, getUserData=False):
            return self.readItem(target, self.players[target]["hand"], getUserData)

        def getEntityItem(posType, slot, getUserData=False):
            """随便哪个实体的主手（官方文档：左右手及装备可以替代 GetPlayerItem）：玩家的，或者 addEntity(..., hand=物品字典) 给的；没有是 None。"""
            assert posType == _ItemPosType.CARRIED, "假引擎只有主手"
            self.handReads.append((target, getUserData))
            return self.readItem(target, (self.players.get(target) or self.entities.get(target) or {}).get("hand"), getUserData)

        def setEntityItem(posType, itemDict, slot):
            self.players[target]["hand"] = self.writtenItem(target, itemDict)
            return True

        def spawnToInv(itemDict, playerId):
            self.players[playerId]["given"].append(self.writtenItem(target, itemDict))
            return True

        def getUiItem(playerId, slot, getUserData=False, isNeteaseUI=False):
            return self.readItem(target, self.uiSlots.get(playerId, {}).get(slot), getUserData)

        def setUiItem(playerId, slot, itemDict, needBack=True, isNeteaseUI=False):
            if not self.uiOpen:
                return False
            slots = self.uiSlots.setdefault(playerId, {})
            if itemDict and itemDict.get("count", 0) > 0:
                name = itemDict.get("newItemName") or itemDict.get("itemName")
                slots[slot] = {"newItemName": name, "newAuxValue": 0, "count": itemDict["count"]}
            else:
                slots.pop(slot, None)
            return True

        def getCustomName(itemDict):
            """官方接口 GetCustomName：铁砧改的名字。假的照 userData 的 display.Name 读（netease:initial_user_data 的写法）；没有给空串（引擎给什么没量过）。"""
            name = (((itemDict or {}).get("userData") or {}).get("display") or {}).get("Name")
            return (name.get("__value__") if isinstance(name, dict) else name) or ""

        def setCustomName(itemDict, name):
            """官方接口 SetCustomName：改物品字典本身（文档的例子改完直接拿去生成物品）。"""
            itemDict["userData"] = dict(itemDict.get("userData") or {}, display={"Name": {"__type__": 8, "__value__": name}})
            return True

        return {"GetPlayerItem": getPlayerItem, "GetEntityItem": getEntityItem, "SetEntityItem": setEntityItem, "SpawnItemToPlayerInv": spawnToInv,
                "GetPlayerUIItem": getUiItem, "SetPlayerUIItem": setUiItem,
                "GetCustomName": getCustomName, "SetCustomName": setCustomName,
                "GetItemTags": lambda name: self.tags.get(name, []),
                "GetDroppedItem": lambda entityId, getUserData=False: self.readItem(target, self.itemEntities.get(entityId), getUserData),
                "GetItemBasicInfo": lambda name, aux=0: {"itemType": "food", "maxDurability": 0,
                                                         "maxStackSize": self.maxStack.get(name, 64)}}

    def _Loot(self, target):
        """引擎掷一张战利品表：手里当作没有工具，各个池出各的、不并到一起。组件要拿玩家 ID 建，拿 levelId 建的总是回空（2026-12-18 实机）。"""
        def getLootItems(path, entityId="-1", killerId="-1", luck=0.0, getUserData=False):
            rolled = dropkit.roll(path) if target in self.players else []
            return [{"newItemName": item, "newAuxValue": 0, "count": 1} for item, count in rolled for _one in range(count)]
        return {"GetLootItems": getLootItems}

    def _Game(self, target):
        return {"GetPlayerGameType": lambda playerId: 1 if self.players[playerId]["creative"] else 0,
                "AddTimer": lambda seconds, func, *params: self.timers.append((seconds, func, params)),
                "GetGameRulesInfoServer": lambda: {"option_info": {}}}

    def _ActorMotion(self, target):
        return {"SetMotion": lambda motion: self.motions.__setitem__(target, tuple(motion)) or True}

    def _ModAttr(self, target):
        return {"GetAttr": lambda key: self.modAttr.get((target, key)),
                "SetAttr": lambda key, value: self.modAttr.__setitem__((target, key), value)}

    def _Effect(self, target):
        def add(name, duration, amplifier, showParticles=True):
            self.entities[target]["effects"].append((name, duration, amplifier))
            return True
        return {"AddEffectToEntity": add}

    def _Attr(self, target):
        def resetToMax(attrType):
            self.entities[target]["health"] = self.entities[target]["maxHealth"]
            return True
        def getAttr(attrType):
            assert attrType == 5, "假引擎只实现了 AttrType.SATURATION"
            return self.entities[target]["saturation"]

        def setAttr(attrType, value, setDefault=1):
            assert attrType == 5, "假引擎只实现了 AttrType.SATURATION"
            self.entities[target]["saturation"] = value
            return True
        return {"IsEntityOnFire": lambda: self.entities[target]["fire"], "ResetToMaxValue": resetToMax,
                "GetAttrValue": getAttr, "SetAttrValue": setAttr}

    def _EntityDefinitions(self, target):
        return {"IsTamed": lambda: self.entities[target]["tamed"], "IsBaby": lambda: self.entities[target].get("baby", False)}

    def _ActorOwner(self, target):
        return {"GetEntityOwner": lambda: self.entities[target]["owner"]}

    def _EntityEvent(self, target):
        return {"AddActorComponent": lambda name, value: self.components.setdefault(target, {}).__setitem__(name, value) or True}

    def _Pos(self, target):
        def footPos():
            if target in self.itemSpots:
                return self.itemSpots[target][1]
            return self.players[target]["pos"] if target in self.players else self.entities[target].get("pos", (5.5, 64.0, 5.5))
        return {"GetFootPos": footPos}

    def _Rot(self, target):
        return {"GetRot": lambda: (self.entities.get(target) or {}).get("rot", (0.0, 0.0))}

    def _Dimension(self, target):
        return {"GetEntityDimensionId": lambda: self.itemSpots[target][0] if target in self.itemSpots else DIMENSION}

    def _Player(self, target):
        def setHunger(value):
            self.players[target]["hunger"] = value
            return True
        return {"GetPlayerHunger": lambda: self.players[target]["hunger"], "SetPlayerHunger": setHunger}

    def _BlockInfo(self, target):
        def setBlockNew(pos, blockDict, handling=0, dim=DIMENSION, *rest):
            self.blocks[(dim,) + tuple(pos)] = {"name": blockDict["name"], "states": None, "data": None}
            return True
        def getCollision(pos, dim=DIMENSION, getAll=False):
            """实机（3.10）：这一格碰撞盒的包围盒，世界坐标；没有碰撞盒的六个数全是 0。"""
            name = self.blockName(pos[0], pos[1], pos[2], dim)
            hollow = name == "minecraft:air" or name.split(":")[-1] in ("water", "flowing_water", "lava", "flowing_lava")
            box = self.collisions.get(name, None if hollow else (0.0, 0.0, 0.0, 1.0, 1.0, 1.0))
            if box is None:
                return {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0]}
            return {"min": [pos[axis] + box[axis] for axis in range(3)], "max": [pos[axis] + box[3 + axis] for axis in range(3)]}
        return {"SetBlockNew": setBlockNew, "GetBlockCollision": getCollision,
                "GetBlockNew": lambda pos, dim=DIMENSION: {"name": self.blockName(pos[0], pos[1], pos[2], dim),
                                                           "aux": self.blockAux(pos[0], pos[1], pos[2], dim)}}

    def _BlockState(self, target):
        def getStates(pos, dim=DIMENSION):
            block = self.blocks.get((dim,) + tuple(pos))
            return dict(block["states"]) if block and block["states"] is not None else None

        def setStates(pos, states, dim=DIMENSION):
            self.blocks[(dim,) + tuple(pos)]["states"] = dict(states)
            return True

        def statesOfAux(blockName, aux):
            read = self.auxStates.get(blockName)
            return read(aux) if read is not None else None
        return {"GetBlockStates": getStates, "SetBlockStates": setStates, "GetBlockStatesFromAuxValue": statesOfAux}

    def _BlockEntityData(self, target):
        return {"GetBlockEntityData": lambda dim, pos: (self.blocks.get((dim,) + tuple(pos)) or {}).get("data")}

    def _BlockUseEventWhiteList(self, target):
        return {"AddBlockItemListenForUseEvent": lambda name: self.listened.append(name) or True}


class _Factory(object):
    def __init__(self, world):
        self._world = world

    def __getattr__(self, name):
        if not name.startswith("Create"):
            raise AttributeError(name)
        kind = name[len("Create"):]
        if not hasattr(self._world, "_" + kind):
            raise AttributeError("假引擎没有实现 %s（用到它的测试请在 fakeengine.py 里补上）" % name)
        return lambda target=None: self._world.comp(kind, target)


class _System(object):
    def __init__(self, world):
        self._world = world

    def CreateEngineItemEntity(self, itemDict, dimensionId, pos):
        self._world.spawned.append((engineitem.written(itemDict, self._world.fullOf(LEVEL_ID, itemDict)), dimensionId, tuple(pos)))
        self._world.spawnedIds.append(self._world.drop(itemDict, dimensionId, tuple(pos)))
        return self._world.spawnedIds[-1]


class _ItemPosType(object):
    """引擎的 ItemPosType（Helpers/Engine 从 GetMinecraftEnum() 取，值照官方枚举）。"""
    INVENTORY, OFFHAND, CARRIED, ARMOR = 0, 1, 2, 3


def install():
    """换上假的 Server/Helpers/Engine，返回 FakeWorld。必须在导入 Server 下的任何玩法模块之前调用。"""
    world = FakeWorld()
    module = types.ModuleType(ENGINE_MODULE)
    module.compFactory = _Factory(world)
    module.levelId = LEVEL_ID
    module.System = _System(world)
    module.Call = lambda target, endpoint, data=None: world.calls.append((target, endpoint, data))

    def destroyEntity(entityId):
        world.destroyed.append(entityId)
        world.removeDrop(entityId)
        return True

    module.DestroyEntity = destroyEntity
    module.GetBlockEntityData = lambda dim, pos: (world.blocks.get((dim,) + tuple(pos)) or {}).get("data")
    module.GetBlockName = lambda pos, dim: world.blockName(pos[0], pos[1], pos[2], dim)
    module.GetBlockAux = lambda pos, dim: world.blockAux(pos[0], pos[1], pos[2], dim)
    module.GetEngineTypeStr = lambda entityId: "minecraft:item" if entityId in world.itemEntities else (world.entities.get(entityId) or {}).get("type")
    module.GetCarriedItem = lambda playerId, getUserData=False: world.comp("Item", playerId).GetPlayerItem(0, 0, getUserData)
    module.NOBODY = (None, "", "-1")
    module.SetCarriedItem = lambda playerId, itemDict: world.comp("Item", playerId).SetEntityItem(0, itemDict, 0)
    module.ShowTip = lambda playerId, tip, *values: world.calls.append((playerId, "ShowTip", fdtest.tipText(tip, values)))
    module.serverApi = _Comp({"GetPlayerList": lambda: sorted(world.players)})
    module.ItemPosType = _ItemPosType
    sys.modules[ENGINE_MODULE] = module
    # 声音广播走 Call("*", "OnPlaySound", ...)：把它翻成 sounds 清单，测试读起来直接
    realCall = module.Call

    def call(target, endpoint, data=None):
        if endpoint == "OnPlaySound":
            world.sounds.append((data["soundName"], data["pos"]))
            world.soundArgs.append(data)
        else:
            realCall(target, endpoint, data)

    module.Call = call
    return world
