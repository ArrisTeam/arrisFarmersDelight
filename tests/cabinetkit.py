# -*- coding: utf-8 -*-
"""cabinetkit - 橱柜测试用的假引擎补丁（测试用的公共小工具，不是测试本身）

fakeengine.install() 没有容器；这里按实例补上（不改 fakeengine.py）：
- 每个格子一个 27 格的容器（GetContainerItem 给的是副本，和引擎一样每次一个新字典；SpawnItemToContainer 放 minecraft:air / 0 个是清空）；
- 照 2026-12-10 的实机：改新格式 netease:block_chest 的方块态（SetBlockStates）时柜里有东西，当场全倒成掉落物（记进 world.spawned）、容器空了；
- world.refuse 里的 (维度, x, y, z, 格) 放东西进去返回 False（实机没碰到过，测"放不回去"那一支）。
cabinet(world, pos, ...) 摆一个本包的新格式橱柜：方块态是 facing_direction + arris:facing + arris:open（GetBlockStates 读得到）。
"""
from __future__ import print_function

import copy
import sys

import fakeengine

SLOTS = 27


def _key(dim, pos):
    return (dim,) + tuple(pos)


def extend(world):
    world.containers = {}         # (维度, x, y, z) -> [27 格]
    world.refuse = set()          # (维度, x, y, z, 格)：往这一格放东西返回 False
    world.stateWrites = []        # [(位置, 写进去的方块态)]：SetBlockStates 的调用
    baseItem, baseState = world._Item, world._BlockState

    def box(pos, dim):
        return world.containers.setdefault(_key(dim, pos), [None] * SLOTS)

    def _Item(target):
        methods = dict(baseItem(target))

        def getItem(pos, slot, dim, getUserData=False):
            item = box(pos, dim)[slot]
            return copy.deepcopy(item) if item else None

        def spawn(itemDict, slot, pos, dim):
            empty = not itemDict or itemDict.get("newItemName") == "minecraft:air" or not itemDict.get("count")
            if not empty and _key(dim, pos) + (slot,) in world.refuse:
                return False
            box(pos, dim)[slot] = None if empty else copy.deepcopy(itemDict)
            return True

        methods.update(GetContainerItem=getItem, SpawnItemToContainer=spawn, GetContainerSize=lambda pos, dim: SLOTS)
        return methods

    def _BlockState(target):
        methods = dict(baseState(target))
        setStates = methods["SetBlockStates"]

        def dumpingSet(pos, states, dim=fakeengine.DIMENSION):
            key = _key(dim, pos)
            world.stateWrites.append((tuple(pos), dict(states)))
            for item in [item for item in world.containers.get(key, ()) if item]:       # 和引擎一样成了掉落物实体（记进 world.spawned）
                sys.modules[fakeengine.ENGINE_MODULE].System.CreateEngineItemEntity(copy.deepcopy(item), dim, (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5))
            if key in world.containers:
                world.containers[key] = [None] * SLOTS
            return setStates(pos, states, dim)

        methods["SetBlockStates"] = dumpingSet
        return methods

    world._Item, world._BlockState = _Item, _BlockState
    return world


def cabinet(world, pos, name="arris:oak_cabinet", facing="north", opened=0, chest=2, dim=fakeengine.DIMENSION):
    """摆一个本包的新格式橱柜（方块态：引擎给的 facing_direction + 本包的 arris:facing / arris:open），容器空着。"""
    world.setBlock(pos[0], pos[1], pos[2], name, states={"facing_direction": chest, "arris:facing": facing, "arris:open": opened}, dim=dim)
    world.containers[_key(dim, pos)] = [None] * SLOTS


def oldCabinet(world, pos, name, aux, dim=fakeengine.DIMENSION):
    """摆一个旧格式的箱子式橱柜（下游加进 cabinetList 的那种）：方块态只有引擎给的 facing_direction，aux 就是它。"""
    world.setBlock(pos[0], pos[1], pos[2], name, states={"facing_direction": aux}, dim=dim, aux=aux)
    world.containers[_key(dim, pos)] = [None] * SLOTS


def fill(world, pos, items, dim=fakeengine.DIMENSION):
    """往橱柜里放东西：{格: 物品字典}。"""
    for slot, item in items.items():
        world.containers[_key(dim, pos)][slot] = copy.deepcopy(item)


def slots(world, pos, dim=fakeengine.DIMENSION):
    return copy.deepcopy(world.containers.get(_key(dim, pos)))


# 几样带附魔 / 耐久 / 名字 / 子物品的东西（照 2026-12-10 实机量的那几样的样子）
SWORD = {"newItemName": "minecraft:diamond_sword", "newAuxValue": 0, "count": 1, "enchantData": [(9, 3)], "durability": 1000,
         "userData": {"display": {"Name": {"__type__": 8, "__value__": "探针剑"}}}}
APPLES = {"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 64}
POTION = {"newItemName": "minecraft:potion", "newAuxValue": 4, "count": 1}
SHULKER = {"newItemName": "minecraft:undyed_shulker_box", "newAuxValue": 0, "count": 1,
           "userData": {"Items": [{"Count": {"__type__": 1, "__value__": 5}, "Name": {"__type__": 8, "__value__": "minecraft:diamond"}}]}}
GOODS = {0: APPLES, 1: SWORD, 13: SHULKER, 26: POTION}
