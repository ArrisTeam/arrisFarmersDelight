# -*- coding: utf-8 -*-
"""deviceskit - 设备接口 ext.devices 服务端离线测试的共用小工具（不是测试本身，跑器只收 test_*.py）

fakeengine + skilletkit 的假引擎（不要沉浸式交互前置），再补上设备接口要问的：方块的容器格（厨锅，读写都拷贝、不要 userData 时不给）、
执行者活着没有 / 在哪个维度（GetEntityDimensionId 按实体给）、区块加载了没有（没加载的区块里方块读到的是空气、方块实体数据读不到）、
选取框（炉灶上面盖没盖住）、物品的类型和最大耐久（砧板的工具）。之后导入真的 Server/DeviceApi（导入时把实现交进门面）。
    world = deviceskit.reset()                    # 每个用例先清场：一只活着的执行者 maid 站在 (0.5, 64, 0.5)
    deviceskit.placePot() / placeBoard() / placePan() / placeStove()   # 设备摆在 POS，返回它的方块实体数据
    devices.insert("maid", POS, 0, "pot.ingredient", item=deviceskit.item("arris:tomato", 4))
故障注入（审计查出来的结算问题的回归测试用）：patched(对象, 名字, 值) 临时换掉一个名字；refusingHand() 引擎的 SetEntityItem 换不上
（返回 False、手里不变）；failingCalls(端点...) 发往这几个端点的广播抛异常（声音 OnPlaySound、碎屑 PlayCrumbs、方块上的东西 OnBlockItems）。
"""
from __future__ import print_function

import contextlib
import sys

import fakeengine
import fdtest
import skilletkit

world = skilletkit.extend(fakeengine.install())
_engine = sys.modules[fakeengine.ENGINE_MODULE]
_engine.IsLiving = lambda entityId: entityId in world.entities          # Server/Stove 导入时要它
world.containers = {}          # (维度, x, y, z) -> 9 格（厨锅的容器格）
world.unloaded = set()         # (维度, 区块 x, 区块 z)：没加载的区块
world.clips = {}               # 方块名 -> 选取框（相对这一格），没列的空气是没有、别的是整格
TYPES = {"arris:iron_knife": "sword", "arris:flint_knife": "sword", "minecraft:iron_axe": "axe", "minecraft:iron_sword": "sword",
         "minecraft:oak_log": "block", "minecraft:stone": "block", "minecraft:cobblestone": "block"}
MAX_DURABILITY = {"arris:iron_knife": 250, "arris:flint_knife": 59, "minecraft:iron_axe": 250, "minecraft:iron_sword": 250}
POS = (10, 64, 10)
MAID = "maid"


def _chunk(dim, pos):
    return (dim, int(pos[0]) // 16, int(pos[2]) // 16)


def loaded(dim, pos):
    return _chunk(dim, pos) not in world.unloaded


def unload(pos, dim=0):
    world.unloaded.add(_chunk(dim, pos))


_baseItem, _baseGame, _baseBlockInfo = world._Item, world._Game, world._BlockInfo


def _item(target):
    methods = dict(_baseItem(target))

    def getContainerItem(pos, slot, dim=0, getUserData=False):
        slots = world.containers.get((dim,) + tuple(pos))
        return world.readItem(target, slots[slot], getUserData) if slots else None

    def spawnToContainer(item, slot, pos, dim=0):
        slots = world.containers.setdefault((dim,) + tuple(pos), [None] * 9)
        slots[slot] = world.writtenItem(target, item)
        return True

    methods["GetContainerItem"], methods["SpawnItemToContainer"] = getContainerItem, spawnToContainer
    methods["GetItemBasicInfo"] = lambda name, aux=0: {"itemType": TYPES.get(name, "food"), "maxDurability": MAX_DURABILITY.get(name, 0),
                                                       "maxStackSize": world.maxStack.get(name, 64)}
    return methods


def _game(target):
    methods = dict(_baseGame(target))
    methods["IsEntityAlive"] = lambda entityId: entityId in world.entities and world.entities[entityId].get("alive", True)
    return methods


def _blockInfo(target):
    methods = dict(_baseBlockInfo(target))
    getBlock = methods["GetBlockNew"]

    def getBlockNew(pos, dim=0):
        return getBlock(pos, dim) if loaded(dim, pos) else {"name": "minecraft:air", "aux": 0}

    def getClip(pos, dim=0):
        name = world.blockName(pos[0], pos[1], pos[2], dim)
        box = world.clips.get(name, None if name == "minecraft:air" else (0.0, 0.0, 0.0, 1.0, 1.0, 1.0))
        if box is None:
            return {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0]}
        return {"min": [pos[axis] + box[axis] for axis in range(3)], "max": [pos[axis] + box[3 + axis] for axis in range(3)]}

    methods["GetBlockNew"], methods["GetBlockClip"] = getBlockNew, getClip
    return methods


world._Item, world._Game, world._BlockInfo = _item, _game, _blockInfo
world._Dimension = lambda target: {"GetEntityDimensionId": lambda: (world.entities.get(target) or {}).get("dim", 0)}
world._ChunkSource = lambda target: {"CheckChunkState": lambda dim, pos: loaded(dim, pos)}
_blockData = _engine.GetBlockEntityData
_engine.GetBlockEntityData = lambda dim, pos: _blockData(dim, pos) if loaded(dim, pos) else None
_engine.GetBlockName = lambda pos, dim: world.blockName(pos[0], pos[1], pos[2], dim) if loaded(dim, pos) else "minecraft:air"

DeviceApi = fdtest.load("Server.DeviceApi")
BlockItems = fdtest.load("Server.Helpers.BlockItems")
Fx = fdtest.load("Server.Helpers.Fx")
Settle = fdtest.load("Server.Helpers.Settle")
Facade = fdtest.load("Api.ExtensionApi.Facade")
Calls = fdtest.load("Api.ExtensionApi.DeviceCalls")
HandCooking = fdtest.load("Server.HandCooking")
HandFrying = fdtest.load("Server.HandFrying")
HandGrill = fdtest.load("Server.HandGrill")
PotContainer = fdtest.load("Server.Helpers.PotContainer")


class _Caller(object):
    """ext.devices，交来放进设备的东西照引擎读出来的样子（女仆这样的模组从自己背包里读了就交过来，带着全套键）：insert 的 item 名字写对了的先补全。"""

    def __init__(self, real):
        self._real = real

    def __getattr__(self, name):
        return getattr(self._real, name)

    def insert(self, actorId, blockPos, dimensionId, action, item=None, *args, **kwargs):
        if isinstance(item, dict) and isinstance(item.get("newItemName"), str):
            item = world.readItem(MAID, item, True)
        return self._real.insert(actorId, blockPos, dimensionId, action, item, *args, **kwargs)


devices = _Caller(Facade.getExtensionApi("server").devices)


def item(name, count=1, aux=0, **extra):
    found = {"newItemName": name, "newAuxValue": aux, "count": count}
    found.update(extra)
    return found


def reset(maidPos=(10.5, 64.0, 8.5), dim=0):
    """清场：假世界、几个模块里按方块记的东西；一只活着的执行者 maid 站在 maidPos（离 POS 两格）。"""
    world.reset()
    world.containers.clear()
    world.unloaded.clear()
    world.clips.clear()
    world.maxStack = {"minecraft:bucket": 16}
    for module in (HandCooking, HandFrying, HandGrill):
        module._hands.clear()
    world.addEntity(MAID, "touhou:maid", pos=maidPos, dim=dim)
    return world


def _place(name, data, pos, dim, below):
    world.setBlock(pos[0], pos[1], pos[2], name, data=data, dim=dim)
    if below is not None:
        world.setBlock(pos[0], pos[1] - 1, pos[2], below[0], states=below[1], dim=dim)
    return data


def placePot(pos=POS, dim=0, below=("minecraft:magma", None), **fields):
    """一口厨锅（容器格九格空着）；下面缺省是岩浆块（热）。fields 写进方块实体数据（heatEnable、timer……）。"""
    data = skilletkit.EngineData(dict({"previewItemSlot": [{}], "timer": 10.0}, **fields))
    world.containers[(dim,) + tuple(pos)] = [None] * 9
    return _place("arris:cooking_pot", data, pos, dim, below)


def placeBoard(pos=POS, dim=0, board=None, **fields):
    data = skilletkit.EngineData(**fields)
    if board is not None:
        data["cuttingDict"] = dict(board)
    return _place("arris:cutting_board", data, pos, dim, ("minecraft:stone", None))


def placePan(pos=POS, dim=0, pan=None, below=("minecraft:magma", None), **fields):
    data = skilletkit.EngineData(dict({"heatEnable": True, "cookTimer": 7.0}, **fields))
    if pan is not None:
        data["cookingDict"] = dict(pan)
    return _place("arris:skillet", data, pos, dim, below)


def placeStove(pos=POS, dim=0, name="arris:stove", slots=None):
    """一个炉灶（六个烤位按 Stove.InitStoveData 的样子；slots 给 {烤位: (物品, 计时)} 摆上东西）。"""
    data = skilletkit.EngineData()
    for index in range(6):
        data[str(index)] = {"itemDict": None, "cookTimer": 30}
    for index, (stack, timer) in (slots or {}).items():
        data[str(index)] = {"itemDict": dict(stack), "cookTimer": timer}
    return _place(name, data, pos, dim, ("minecraft:stone", None))


def cells(pos=POS, dim=0):
    """厨锅九个容器格的 (物品名, 数量) 或 None。"""
    return [(slot["newItemName"], slot["count"]) if slot else None for slot in world.containers[(dim,) + tuple(pos)]]


def published(kind=None):
    """方块上东西变了的广播（OnBlockItems）的载荷。"""
    return [call[2] for call in world.calls if call[1] == "OnBlockItems" and (kind is None or call[2]["kind"] == kind)]


def tips():
    return [call for call in world.calls if call[1] == "ShowTip"]


@contextlib.contextmanager
def patched(owner, name, value):
    """临时把 owner.name 换成 value（故障注入），出来时换回去。"""
    saved = getattr(owner, name)
    setattr(owner, name, value)
    try:
        yield
    finally:
        setattr(owner, name, saved)


@contextlib.contextmanager
def refusingHand():
    """引擎的 SetEntityItem 换不上：返回 False、手里不变（马铠、狼铠就这样，2026-12-10 实机）。"""
    base = world._Item

    def _Item(target):
        methods = dict(base(target))
        methods["SetEntityItem"] = lambda posType, itemDict, slot: False
        return methods
    with patched(world, "_Item", _Item):
        yield


@contextlib.contextmanager
def failingCalls(*endpoints):
    """发往这几个端点的广播抛异常（Fx 的声音、碎屑，BlockItems 的方块上的东西）；Settle 打过的日志清掉，这一次照样打。"""
    Settle._reported.clear()

    def wrap(real):
        def call(target, endpoint, data=None):
            if endpoint in endpoints:
                raise RuntimeError("注入：%s 发不出去" % endpoint)
            return real(target, endpoint, data)
        return call
    with patched(Fx, "Call", wrap(Fx.Call)):
        with patched(BlockItems, "Call", wrap(BlockItems.Call)):
            yield


class EveryStep(object):
    """煎锅、炉灶的节拍器换成每次都走一步（不等真实时间）。"""

    def due(self, key, now):
        return True

    def forget(self, key):
        pass
