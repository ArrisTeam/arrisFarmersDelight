# -*- coding: utf-8 -*-
# runner: both
"""刀的游戏内自检（Server/Debug/McdkKnifeTest 的 mcdk_test_knife_wear / mcdk_test_knife_carve）离线整条跑一遍：不是测刀本身
（那在 test_knife_items.py / test_knife_wear.py / test_pumpkin_carving.py），是保证自检代码没有拼写错误、量完把场景收拾干净——
动过的格子换回原来的方块（连 aux）、开始前就在的掉落物不动也不算进 drops、这次新掉的删掉、手里的东西 / 游戏模式 / 朝向放回原样。
假引擎是 tests/fakeengine.py 加上：猪（打一下扣刀的伤害、刀磨 1 点）、PlayerDestoryBlock（方块变空气、掉它的东西、硬度 0 的不磨刀）、
PlayerUseItemToPos（照 Shared/Rules/PumpkinCarve 雕、掉 4 颗种子、刀磨 1 点）、区域里的掉落物：只照 2026-12-09 实机量到的结果粗略模拟。
"""
from __future__ import print_function

import sys

import fakeengine
import fdtest

world = fakeengine.install()
Engine = sys.modules[fakeengine.ENGINE_MODULE]
PumpkinCarve = fdtest.load("Shared.Rules.PumpkinCarve")
AIR, ITEM = "minecraft:air", "minecraft:item"
DAMAGE = {"arris:flint_knife": 3.0, "arris:iron_knife": 4.0, "arris:netherite_knife": 6.0}
MAX_DURABILITY = {"arris:flint_knife": 131, "arris:iron_knife": 250, "arris:netherite_knife": 2031}
BREAKS_INTO = {"minecraft:white_wool": "minecraft:white_wool", "minecraft:poppy": "minecraft:poppy", "minecraft:web": "minecraft:string"}
NO_WEAR = ("minecraft:poppy",)               # 硬度 0
STICK = {"newItemName": "minecraft:stick", "newAuxValue": 0, "count": 5}
START_ROT = (30.0, 120.0)


class NS(object):
    def __init__(self, **fields):
        self.__dict__.update(fields)


ENUM = NS(ItemPosType=NS(INVENTORY=0, CARRIED=2), AttrType=NS(HEALTH=0))


def _hand(playerId):
    return world.players[playerId]["hand"]


def _wear(playerId, points):
    hand = _hand(playerId)
    if hand and points:
        hand["durability"] -= points


def _drop(name, count, pos):
    entityId = "drop%d" % world._nextId[0]
    world._nextId[0] += 1
    world.entities[entityId] = {"type": ITEM, "pos": (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)}
    world.itemEntities[entityId] = {"newItemName": name, "newAuxValue": 0, "count": count}
    return entityId


def _item(target):
    methods = dict(fakeengine.FakeWorld._Item(world, target))

    def setEntityItem(posType, itemDict, slot):
        held = dict(itemDict) if itemDict and itemDict.get("count", 0) > 0 else None
        if held and held["newItemName"] in MAX_DURABILITY:
            held.setdefault("durability", MAX_DURABILITY[held["newItemName"]])
        world.players[target]["hand"] = held
        return True
    methods["SetEntityItem"] = setEntityItem
    return methods


def _game(target):
    methods = dict(fakeengine.FakeWorld._Game(world, target))
    methods["GetEntitiesInSquareArea"] = lambda entityId, low, high, dim: [
        eid for eid, entity in world.entities.items() if entity.get("type") == ITEM and eid not in world.destroyed
        and all(low[axis] <= entity["pos"][axis] < high[axis] for axis in range(3))]
    return methods


def _player(target):
    def attack(victim):
        world.entities[victim]["health"] -= DAMAGE[_hand(target)["newItemName"]]
        _wear(target, 1)
        return True
    return {"SetPlayerGameType": lambda mode: world.players[target].__setitem__("creative", mode == 1) or True,
            "PlayerAttackEntity": attack}


def _rot(target):
    return {"GetRot": lambda: world.entities[target].get("rot", (0.0, 0.0)),
            "SetRot": lambda rot: world.entities[target].__setitem__("rot", tuple(rot)) or True}


def _attr(target):
    def value(attrType):
        assert attrType == ENUM.AttrType.HEALTH
        return world.entities[target]["health"]
    return {"GetAttrValue": value}


def _blockInfo(target):
    def setBlockNew(pos, blockDict, handling=0, dim=0, *rest):
        key = (dim,) + tuple(pos)
        if blockDict["name"] == AIR:
            world.blocks.pop(key, None)
        else:
            world.blocks[key] = {"name": blockDict["name"], "aux": blockDict.get("aux", 0), "states": None, "data": None}
        return True

    def destroy(pos, particle=0, sendInv=False):
        name = world.blocks.pop((0,) + tuple(pos))["name"]
        _drop(BREAKS_INTO[name], 1, pos)
        _wear(target, 0 if name in NO_WEAR else 1)
        return True

    def use(pos, posType, slot, face):
        assert world.blockName(pos[0], pos[1], pos[2]) == PumpkinCarve.PUMPKIN
        facing = PumpkinCarve.carvedFacing(face, world.entities[target]["rot"][1])
        world.blocks[(0,) + tuple(pos)] = {"name": PumpkinCarve.CARVED, "aux": 0, "states": {PumpkinCarve.FACING_STATE: facing}, "data": None}
        _drop(PumpkinCarve.SEEDS, PumpkinCarve.SEED_COUNT, pos)
        _wear(target, 1)
        return True
    return {"SetBlockNew": setBlockNew, "PlayerDestoryBlock": destroy, "PlayerUseItemToPos": use,
            "GetBlockNew": lambda pos, dim=0: {"name": world.blockName(pos[0], pos[1], pos[2], dim), "aux": world.blockAux(pos[0], pos[1], pos[2], dim)}}


def _spawn(typeStr, pos, rot, dim):
    entityId = "mob%d" % world._nextId[0]
    world._nextId[0] += 1
    world.entities[entityId] = {"type": typeStr, "health": 10.0, "pos": tuple(pos)}
    return entityId


world._Item, world._Game, world._Player, world._Rot, world._Attr, world._BlockInfo = _item, _game, _player, _rot, _attr, _blockInfo
Engine.serverApi = fakeengine._Comp({"GetPlayerList": lambda: sorted(world.players), "GetMinecraftEnum": lambda: ENUM,
                                     "GetSystem": lambda namespace, name: NS(CreateEngineEntityByTypeStr=_spawn)})
T = fdtest.load("Server.Debug.McdkKnifeTest")

# 场景里原来就有的东西：玩家脚下 (10, 64, 20)；wear 动 (11, 63|64, 16|20)，carve 动 (13, 64, 16..24)。(方块名, 方块状态)：自检按方块状态
# 放回（Server/Debug/SceneUndo），不按 aux——树叶这种读回的 aux 写回去会变成别的方块
BEFORE = {(11, 63, 16): ("minecraft:dirt", {}), (11, 64, 16): ("minecraft:tallgrass", {"tall_grass_type": "fern"}),
          (11, 63, 20): ("minecraft:stone", {"stone_type": "diorite"}), (13, 64, 18): ("minecraft:snow_layer", {"height": 1, "covered_bit": False}),
          (13, 63, 18): ("minecraft:stone", {})}
OLD_DROPS = {"wear": (11.5, 64.2, 17.5), "carve": (14.5, 64.5, 19.5)}        # 开始前就躺在自检范围里的苹果


def _setup(case):
    world.blocks.clear()
    world.entities.clear()
    world.itemEntities.clear()
    del world.destroyed[:]
    world.addPlayer("p1", hand=dict(STICK), creative=False, pos=(10.5, 64.0, 20.5))
    world.entities["p1"]["rot"] = START_ROT
    for (x, y, z), (name, states) in BEFORE.items():
        world.setBlock(x, y, z, name, states=dict(states) or None, aux=7)        # aux 随便写一个对不上的：放回不看它
    world.entities["apple"] = {"type": ITEM, "pos": OLD_DROPS[case]}
    world.itemEntities["apple"] = {"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 1}


def _leftAsFound():
    blocks = dict((key[1:], (block["name"], block["states"] or {})) for key, block in world.blocks.items())
    assert blocks == BEFORE, sorted((pos, blocks.get(pos), BEFORE.get(pos)) for pos in set(blocks) | set(BEFORE) if blocks.get(pos) != BEFORE.get(pos))
    assert "apple" not in world.destroyed, "开始前就在的掉落物不能删"
    left = [eid for eid, entity in world.entities.items() if entity.get("type") == ITEM and eid not in world.destroyed]
    assert left == ["apple"], "这次掉出来的都要删掉：%r" % left
    player = world.players["p1"]
    assert player["hand"] == STICK and player["creative"] is False and world.entities["p1"]["rot"] == START_ROT, (player, world.entities["p1"])


def testTheWearSelfTestMeasuresAndPutsEverythingBack():
    _setup("wear")
    result = T.mcdk_test_knife_wear()
    assert result["ok"] is True, result["rows"]
    for row in result["rows"]:
        assert ("minecraft:apple", 1) not in row["wool"]["drops"] + row["poppy"]["drops"] + row["web"]["drops"], "开始前的苹果算进了 drops"
    assert result["clean"] is True and result["not_restored"] == result["cleanup"]["not_restored"] == [] and result["cleanup"]["swept"] == 0, result["cleanup"]
    assert result["cleanup"]["mode"] == [0, 0] and result["cleanup"]["held"] == ["minecraft:stick", "minecraft:stick"], result["cleanup"]
    assert [entityId for entityId in world.destroyed if entityId.startswith("mob")], "刷的猪当场删掉"
    _leftAsFound()


def testTheCarveSelfTestMeasuresAndPutsEverythingBack():
    _setup("carve")
    result = T.mcdk_test_knife_carve()
    assert result["ok"] is True and all(row["via"] == "event" for row in result["rows"]), result["rows"]
    assert result["clean"] is True and result["not_restored"] == result["cleanup"]["not_restored"] == [], result["cleanup"]
    _leftAsFound()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
