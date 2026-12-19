# -*- coding: utf-8 -*-
"""dropkit - 假引擎里的掉落物一律当场合堆；玩家挖掉一块方块那一串事件和掉落（不是测试本身，跑器只收 test_*.py；合堆照下界乐事的 tests/nddrops.py）

合堆：造掉落物（方块、生物掉的，脚本 CreateEngineItemEntity 造的）之前，先找这一点各轴半格以内的掉落物：名字、aux、附带的数据一样、加起来不超过
一叠的，就把个数加到它上面、不造新的，返回的是它的 ID（Strata 反编译 Spawner::spawnItem 188D75710；2026-12-19 第十九轮实机，脚本造的：先后造两块木板是同一个 ID、
数量 2，aux 1 和 aux 0 的楼梯并不到一起，一叠 1 个的厨锅并不到一起）。fakeengine 造掉落物都经 merge。
引擎挖方块掉的实机当场不并（第二十轮：地上先躺着同样的 3 个，挖 60 次都是两堆分开），这里照样并：那样更难分清哪几个是刚掉的，换掉落的代码并了、没并都得对；
没并的那一种由游戏内自检看。
挖：extend(world, dispatch) 给 fakeengine 的假世界加上 world.mine(玩家, 坐标)，CreateBlockInfo(玩家).PlayerDestroyBlock 也走它。先后照引擎：
ServerPlayerTryDestroyBlockEvent（取消了就不挖）-> 方块没了、BlockRemoveServerEvent（脚本这时掉的、方块格子里的东西也是这时掉）-> 引擎替这一格掉的：创造模式、
spawnResources 置成 False 都不掉，精准采集掉方块自己一个、带着它的 aux、不查战利品表，不然照战利品表 -> DestroyBlockEvent，这一下里造过的掉落物全在 dropEntityIds 里
（脚本造的、并进了地上原有的那一叠也是）。
"""
from __future__ import print_function

import os
import random

import fdtest
import loottest

REACH = 0.5 + 0.125                     # 半格，加掉落物碰撞箱的一半
AIR, WATER = "minecraft:air", "minecraft:water"
SILK_TOUCH = 16
VANILLA_STACKS = {"minecraft:snowball": 16, "minecraft:egg": 16, "minecraft:bucket": 16, "minecraft:iron_axe": 1, "minecraft:iron_pickaxe": 1}
TOOL_DURABILITY = {"minecraft:iron_pickaxe": 250, "minecraft:shears": 238, "arris:iron_knife": 250}      # 自检拿来挖的几件会坏：满耐久照 JE
_definitions, _permutations, _stacks = {}, {}, {}


def _json(path):
    import io
    import json
    import re
    with io.open(path, encoding="utf-8-sig") as handle:
        return json.loads(re.sub(r"(?m)^\s*//.*$", "", handle.read()))


def _files(folder):
    for root, _dirs, files in os.walk(os.path.join(fdtest.BP, folder)):
        for name in sorted(files):
            if name.endswith(".json"):
                yield os.path.join(root, name)


def components(blockName):
    """本包方块 JSON 的 components（不看 permutations）；别的方块是空的。"""
    if not _definitions:
        for path in _files("netease_blocks"):
            block = _json(path)["minecraft:block"]
            _definitions[block["description"]["identifier"]] = block.get("components") or {}
            _permutations[block["description"]["identifier"]] = block.get("permutations") or ()
    return _definitions.get(blockName, {})


def stackOf(name):
    """这件东西一叠最多几个：本包的照方块、物品 JSON 的 minecraft:max_stack_size，没写的 64。"""
    if not _stacks:
        _stacks.update(VANILLA_STACKS)
        components(AIR)
        sizes = [(blockName, body) for blockName, body in _definitions.items()]
        for folder in ("netease_items_beh", "items"):
            for path in _files(folder):
                body = _json(path)["minecraft:item"]
                sizes.append((body["description"]["identifier"], body.get("components") or {}))
        for itemName, body in sizes:
            size = body.get("minecraft:max_stack_size", 64)
            _stacks[itemName] = int(size["value"] if isinstance(size, dict) else size)
    return _stacks.get(name, 64)


def normal(item):
    """引擎读掉落物给的写法：newItemName / newAuxValue / count 一定有，别的键原样。"""
    return dict(item, newItemName=item.get("newItemName") or item.get("itemName"),
                newAuxValue=int(item.get("newAuxValue", item.get("auxValue")) or 0), count=int(item.get("count") or 0))


def _kind(item):
    return dict((key, value) for key, value in item.items() if key not in ("count", "itemName", "auxValue") and value)


def merge(piles, item, pos):
    """piles = [(实体 ID, 物品字典（normal 过的）, 坐标)]：item 生在 pos，并得进去就把个数加上、返回那一叠的 ID；并不进去是 None。"""
    for entityId, lying, where in piles:
        if _kind(lying) == _kind(item) and lying["count"] + item["count"] <= stackOf(item["newItemName"]) \
                and all(abs(where[axis] - pos[axis]) <= REACH for axis in range(3)):
            lying["count"] += item["count"]
            return entityId
    return None


def center(pos):
    """方块掉的东西出在这一格里（引擎在格子里随机偏一点，这里取正中）。"""
    return tuple(value + 0.5 for value in pos)


def roll(path, tool=None):
    """拿着 tool（物品名，空手 None）照一张战利品表掷一次：[(物品, 个数)]。每样掉几个的概率由 loottest 算。"""
    found = []
    for item, chances in sorted(loottest.evaluate(_json(os.path.join(fdtest.BP, *path.split("/"))), tool).items()):
        dice = random.random()
        for count, chance in sorted(chances.items()):
            dice -= chance
            if dice < 0:
                break
        if count:
            found.append((item, count))
    return found


def loot(blockName, aux=0, tool=None):
    """本包方块拿着 tool 照战利品表掉的：[(物品, 个数)]；没写战利品表的、原版的方块掉自己一个。按方块态换表的（菌落）只有一个方块态，它的值就是 aux。"""
    table = components(blockName).get("minecraft:loot")
    for permutation in _permutations.get(blockName, ()):
        if "minecraft:loot" in permutation["components"] and int(permutation["condition"].rsplit("==", 1)[1]) == aux:
            table = permutation["components"]["minecraft:loot"]
    path = table["table"] if isinstance(table, dict) else table
    return roll(path, tool) if path else [(blockName, 1)]


def ground(world):
    """地上一共有什么：[(物品, aux, 个数)]，几叠合起来算。"""
    found = {}
    for item in world.itemEntities.values():
        key = (item["newItemName"], item["newAuxValue"])
        found[key] = found.get(key, 0) + item["count"]
    return sorted(key + (count,) for key, count in found.items())


def extend(world, dispatch):
    """给 fakeengine 的假世界加上 mine；dispatch(事件名, 参数, 匹配键) 是真的注册表的。world.contents[(维度, x, y, z)] = [物品字典]：方块格子里装着的；
    world.wet 是泡在水里的方块在哪几格：挖掉以后那一格是水（2026-12-10 实机）。"""
    world.contents, world.wet = {}, set()
    baseBlockInfo = world._BlockInfo

    def mine(playerId, pos, dimensionId=0):
        pos, player = tuple(pos), world.players[playerId]
        block = world.blocks.get((dimensionId,) + pos) or {"name": AIR}
        name, aux, held = block["name"], block.get("aux") or 0, player["hand"] or {}
        base = {"x": pos[0], "y": pos[1], "z": pos[2], "face": 1, "fullName": name, "auxData": aux, "playerId": playerId, "dimensionId": dimensionId}
        attempt = dict(base, cancel=False, spawnResources=True)
        dispatch("ServerPlayerTryDestroyBlockEvent", attempt, name)
        if attempt["cancel"]:
            return False
        world.fallen = []
        dispatch("BlockRemoveServerEvent", {"x": pos[0], "y": pos[1], "z": pos[2], "fullName": name, "auxValue": aux, "dimension": dimensionId}, name)
        for item in world.contents.pop((dimensionId,) + pos, ()):
            world.drop(item, dimensionId, center(pos))
        world.blocks.pop((dimensionId,) + pos, None)
        if (dimensionId,) + pos in world.wet:
            world.wet.discard((dimensionId,) + pos)
            world.setBlock(pos[0], pos[1], pos[2], WATER, dim=dimensionId)
        silk = any(entry[0] == SILK_TOUCH for entry in held.get("enchantData") or ())
        own = []
        if not player["creative"]:
            if silk:
                own = [(name, aux, 1)]
            elif attempt["spawnResources"]:
                own = [(item, 0, count) for item, count in loot(name, aux, held.get("newItemName"))]
        for item, itemAux, count in own:
            world.drop({"newItemName": item, "newAuxValue": itemAux, "count": count}, dimensionId, center(pos))
        if world.toolBreaks:
            player["hand"] = None                               # 最后一下把工具挖坏了：发 DestroyBlockEvent 的时候手上已经空了
        ids, world.fallen = world.fallen, None
        dispatch("DestroyBlockEvent", dict(base, dropEntityIds=ids), name)
        return True

    def blockInfo(target):
        def dig(pos, particle=1, sendInv=False):
            return mine(target, pos)
        return dict(baseBlockInfo(target), PlayerDestroyBlock=dig, PlayerDestoryBlock=dig)        # 官方文档写的是后一个，前一个实机也在

    world.mine, world._BlockInfo, world.toolBreaks = mine, blockInfo, False
    return world


def selftest(world, dataOf):
    """游戏内自检（Server/Debug/McdkMinedTest）在 extend 过的假世界上跑还要的几样：摆方块带着 aux 和方块实体数据（dataOf() 给一份空的）、往方块的格子里放东西、
    按区域找掉落物、切游戏模式、飞。耐久 0 的工具挖一下就坏。"""
    base = dict((name, getattr(world, name)) for name in ("_BlockInfo", "_Item", "_Game", "_Player", "_BlockState"))
    world.flying = set()

    def blockInfo(target):
        def setBlock(pos, block, handling=0, dim=0, *rest):
            """只能待在水里的（netease:water_only）放不进空气；泡在水里的写成别的，先冒上来的是那格水，再写一遍才是要的（2026-12-19 实机）；
            箱子式方块（netease:block_chest）只收 aux 0～5，6 往上全摆不上（2026-12-20 第二十一轮实机，三种橱柜 0～11 正反各量过）。"""
            cell, name, made = (dim,) + tuple(pos), block["name"], components(block["name"])
            if "netease:block_chest" in made and (block.get("aux") or 0) > 5:
                return False
            inWater = world.blockName(pos[0], pos[1], pos[2], dim) == WATER
            if "netease:water_only" in made and not inWater:
                return False
            if cell in world.wet:
                world.wet.discard(cell)
                name, made = WATER, {}
            elif inWater and "netease:water_source" in made:
                world.wet.add(cell)
            data = dataOf() if "netease:block_entity" in made else None
            world.setBlock(pos[0], pos[1], pos[2], name, data=data, dim=dim, aux=0 if name == WATER else block.get("aux") or 0)
            world.contents.pop(cell, None)
            return True

        def dig(pos, particle=1, sendInv=False):
            world.toolBreaks = (world.players[target]["hand"] or {}).get("durability") == 0
            try:
                return world.mine(target, pos)
            finally:
                world.toolBreaks = False
        return dict(base["_BlockInfo"](target), SetBlockNew=setBlock, PlayerDestroyBlock=dig, PlayerDestoryBlock=dig)

    def item(target):
        methods = dict(base["_Item"](target))
        basicInfo = methods["GetItemBasicInfo"]

        def toContainer(itemDict, slot, pos, dim=0):
            world.contents.setdefault((dim,) + tuple(pos), []).append(dict(itemDict))
            return True

        def info(name, aux=0):
            return dict(basicInfo(name, aux) or {}, **({"maxDurability": TOOL_DURABILITY[name]} if name in TOOL_DURABILITY else {}))
        return dict(methods, SpawnItemToContainer=toContainer, GetItemBasicInfo=info)

    def game(target):
        def inArea(_entityId, low, high, dim=0):
            return [entityId for entityId, (dimension, spot) in sorted(world.itemSpots.items()) if entityId in world.itemEntities and dimension == dim
                    and all(low[axis] <= spot[axis] < high[axis] for axis in range(3))]
        return dict(base["_Game"](target), GetEntitiesInSquareArea=inArea)

    def player(target):
        def setMode(mode):
            world.players[target]["creative"] = mode == 1
            if mode != 1:
                world.flying.discard(target)
            return True
        return dict(base["_Player"](target), SetPlayerGameType=setMode)

    def fly(target):
        return {"IsPlayerFlying": lambda: target in world.flying,
                "ChangePlayerFlyState": lambda isFly, enter=True: (world.flying.add if isFly else world.flying.discard)(target) or True}

    def blockState(target):
        """只有一个方块态的方块（菌落）：aux 就是它的值。"""
        return dict(base["_BlockState"](target), GetBlockAuxValueFromStates=lambda name, states: list(states.values())[0] if len(states) == 1 else None)

    world._BlockInfo, world._Item, world._Game, world._Player, world._Fly, world._BlockState = blockInfo, item, game, player, fly, blockState
    return world
