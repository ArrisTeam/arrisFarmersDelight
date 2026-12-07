# -*- coding: utf-8 -*-
# runner: both
"""方块属性的游戏内自检（Server/Debug/McdkBlockPropsTest：start 摆四排、定时器倒水 / 拆方块，collect 核对、还原）离线整条跑一遍：
不是测引擎（活塞推不推、水冲不冲是游戏里的事），是保证自检代码没有拼写错误、摆的地方不打架、核对的判法认得出"碎了 / 冲掉了 / aux 0"、
跑完场景原样放回去；另外核对 Server/Debug/BlockPropsCases 里写的形状和方块 JSON 一致（游戏里读回来的要和 JSON 比才有意义）。
假引擎是 tests/fakeengine.py 再补上这里要用的接口：方块带 aux、选取框 / 碰撞箱照方块 JSON 给、MayPlace、GetDestroyTotalTime、区域里的掉落物。
"""
from __future__ import print_function

import blockkit
import fakeengine
import fdtest
import test_block_shapes

world = fakeengine.install()
AIR, ARM, FLOW = "minecraft:air", "minecraft:piston_arm_collision", "minecraft:flowing_water"
TERRAIN = (-38, 83, 17)                        # 场景里原来就有的一格土（玩家在 (0.5, 64, 0.5)：脚下那层是 y 83）
CONTAINERS, SHAPES = {}, {}


class _Clock(object):
    def __init__(self):
        self.now = 1000.0

    def time(self):
        return self.now


def _box(pos, name, aux):
    """方块 JSON 写的选取框 / 碰撞箱（世界坐标），没有的六个数全是 0；原版方块当整格。"""
    if not name.startswith("arris:"):
        shape = ((0, 0, 0, 16, 16, 16),) * 2 if name != AIR else (None, None)
    else:
        shape = SHAPES[name] if name in SHAPES else SHAPES.setdefault(name, test_block_shapes.ours(name))
        shape = (shape[aux], None) if isinstance(shape, dict) else shape
    found = []
    for box in shape:
        box = test_block_shapes._outer(box) if isinstance(box, list) else box
        found.append({"min": [0.0] * 3, "max": [0.0] * 3} if box is None else
                     {"min": [pos[axis] + box[axis] / 16.0 for axis in range(3)], "max": [pos[axis] + box[axis + 3] / 16.0 for axis in range(3)]})
    return found


def _blockInfo(target):
    def setBlockNew(pos, blockDict, handling=0, dim=0, *rest):
        key = (dim,) + tuple(pos)
        world.blocks.pop(key, None) if blockDict["name"] == AIR else world.setBlock(pos[0], pos[1], pos[2], blockDict["name"], dim=dim,
                                                                                     aux=blockDict.get("aux", 0))
        return True

    def getBlockNew(pos, dim=0):
        return {"name": world.blockName(pos[0], pos[1], pos[2], dim), "aux": world.blockAux(pos[0], pos[1], pos[2], dim)}
    shapes = lambda pos, dim: _box(pos, world.blockName(pos[0], pos[1], pos[2], dim), world.blockAux(pos[0], pos[1], pos[2], dim))  # noqa: E731
    return {"SetBlockNew": setBlockNew, "GetBlockNew": getBlockNew, "GetBlockClip": lambda pos, dim=0: shapes(pos, dim)[0],
            "GetBlockCollision": lambda pos, dim=0, getAll=False: shapes(pos, dim)[1],
            "MayPlace": lambda name, pos, facing, dim=0: world.blockName(pos[0], pos[1], pos[2], dim) == AIR,
            "GetDestroyTotalTime": lambda block, item=None, args=None: 0.75 if item is None else 0.15}


def _item(target):
    methods = dict(fakeengine.FakeWorld._Item(world, target))

    def spawnToContainer(item, slot, pos, dim=0):
        CONTAINERS[(dim,) + tuple(pos)] = dict(item)
        return True
    methods["SpawnItemToContainer"] = spawnToContainer
    return methods


def _game(target):
    methods = dict(fakeengine.FakeWorld._Game(world, target))

    def inArea(entityId, low, high, dim):
        return [eid for eid, entity in world.entities.items() if entity.get("type") == "minecraft:item" and eid not in world.destroyed
                and all(low[axis] <= entity["pos"][axis] < high[axis] for axis in range(3))]
    methods["GetEntitiesInSquareArea"] = inArea
    return methods


class _Enum(object):
    class Facing(object):
        Up = 1


world._BlockInfo, world._Item, world._Game = _blockInfo, _item, _game
T = fdtest.load("Server.Debug.McdkBlockPropsTest")
Cases = fdtest.load("Server.Debug.BlockPropsCases")
CLOCK = _Clock()
T.time = CLOCK
T.serverApi = fakeengine._Comp({"GetPlayerList": lambda: sorted(world.players), "GetMinecraftEnum": lambda: _Enum})


def _drop(name, aux, pos):
    entityId = "drop%d" % len(world.entities)
    world.entities[entityId] = {"type": "minecraft:item", "pos": (pos[0] + 0.5, pos[1] + 0.2, pos[2] + 0.5)}
    world.itemEntities[entityId] = {"newItemName": name, "newAuxValue": aux, "count": 1}


def _rig(row, label):
    return [rig for rig in T._run["props"]["rigs"] if rig["row"] == row and rig["label"] == label][0]


def _play():
    """start、太早调一次 collect、定时器、照"引擎做了它该做的"摆几处结果、collect。返回 (start, 太早那次, collect)。"""
    world.blocks.clear()
    world.entities.clear()
    world.itemEntities.clear()
    del world.timers[:]
    del world.destroyed[:]
    CONTAINERS.clear()
    T._run.clear()
    world.addPlayer("p1")
    world.setBlock(TERRAIN[0], TERRAIN[1], TERRAIN[2], "minecraft:dirt")
    started = T.mcdk_test_blockprops_start()
    early = T.mcdk_test_blockprops_collect()
    CLOCK.now += 1.0
    world.runTimers()
    x, y, z = _rig("push", "cabbages_mid")["pos"]                 # 往东推、碎了、掉一个种子
    world.setBlock(x + 1, y, z, ARM)
    _drop("arris:cabbage_seeds", 0, (x + 1, y, z))
    x, y, z = _rig("push", "stone")["pos"]                        # 往西推、石头挪过去
    world.setBlock(x - 1, y, z, ARM)
    world.setBlock(x - 2, y, z, "minecraft:stone")
    x, y, z = _rig("water", "cabbages_mid")["pos"]                # 冲掉了
    world.setBlock(x, y, z, FLOW)
    for label, block in (("oak_cabinet", "arris:oak_cabinet"), ("stove_unlit", "arris:stove")):
        pos = _rig("aux", label)["pos"]
        _drop(block, 0, pos)
    _drop("minecraft:apple", 0, _rig("aux", "oak_cabinet")["pos"])
    _drop("arris:basket", 2, _rig("aux", "basket")["pos"])        # 带着朝向的 aux：算不过
    CLOCK.now += 8.0
    return started, early, T.mcdk_test_blockprops_collect()


def _by(result, row):
    return dict((rig["label"], rig) for rig in result[row])


def testTheSelfTestRunsStartToCollectAndReadsTheOutcomes():
    started, early, collected = _play()
    assert started["ok"] is True and not started["not_placed"], started
    assert early["error"] == "too early", "定时器还没动：什么都不动、等着再调"
    assert [len(collected[row]) for row in ("push", "water", "shapes", "aux")] == [len(Cases.PUSH), len(Cases.WATER_RIGS), len(Cases.SHAPES),
                                                                                  len(Cases.AUX)]
    push, water, aux = _by(collected, "push"), _by(collected, "water"), _by(collected, "aux")
    assert push["cabbages_mid"]["ok"] is True and push["cabbages_mid"]["side"] == "east", push["cabbages_mid"]
    assert push["cabbages_mid"]["drops"] == ["arris:cabbage_seeds/0 x1"], push["cabbages_mid"]
    assert push["stone"]["ok"] is True and push["stone"]["side"] == "west", push["stone"]
    assert push["apple_pie"]["ok"] is False and push["apple_pie"]["side"] is None, "活塞没伸出来就不算过"
    assert water["cabbages_mid"]["ok"] is True and water["cabbages_mid"]["now"] == FLOW
    assert water["rice"]["ok"] is True and water["vanilla_wheat"]["ok"] is False, "该在的在、该冲掉的没冲掉"
    assert aux["oak_cabinet"]["ok"] is True and aux["oak_cabinet"]["filled"] is True and aux["oak_cabinet"]["apple_dropped"] is True, aux["oak_cabinet"]
    assert aux["stove_unlit"]["ok"] is True, "熄着的炉灶掉的是点着的炉灶"
    assert aux["basket"]["ok"] is False and aux["stove"]["ok"] is False, "aux 不是 0、一个都没掉都不算过"
    assert collected["ok"] is False
    assert sorted(collected["may_place"]) == sorted(block for block, ground in Cases.PROBES)
    assert all(sorted(answer) == ["in_air", "in_water"] for answer in collected["may_place"].values()), collected["may_place"]
    assert collected["may_place"]["arris:canvas_rug"] == {"in_air": True, "in_water": False}, "假引擎：格子里是空气才放得下"
    assert sorted(collected["dig_seconds"]) == sorted(block for block, tool in Cases.DIG)


def testTheExpectedShapesAreWhatTheBlockJsonSays():
    # 假引擎照方块 JSON 给盒子：每个写了预期的都该对上（对不上就是 BlockPropsCases 和 JSON / tests/test_block_shapes 不一致）
    collected = _play()[2]
    wrong = [(rig["label"], rig["clip"], rig["collision"], rig["expected"]) for rig in collected["shapes"] if rig.get("ok") is False]
    assert not wrong, wrong
    gates = [rig for rig in collected["shapes"] if rig["label"].startswith("gate_")]
    assert len(gates) == 4 and all("ok" not in rig and rig["clip"] == (0, 0, 7, 16, 14, 9) for rig in gates), gates


def testTheSceneIsPutBackAndTheDropsAreGone():
    _play()
    assert dict((key[1:], block["name"]) for key, block in world.blocks.items()) == {TERRAIN: "minecraft:dirt"}, sorted(world.blocks)[:5]
    alive = [eid for eid, entity in world.entities.items() if entity.get("type") == "minecraft:item" and eid not in world.destroyed]
    assert not alive, alive
    assert T._run == {}, "跑完不留状态，可以再跑"


def testTheRowsDoNotOverlap():
    rigs, boxes = T._layout(T.OFFSET)                              # 玩家在原点
    cells = {}
    for rig in rigs:
        x, y, z = rig["pos"]
        taken = [(x + dx, y, z) for dx in ((-2, -1, 0, 1, 2) if rig["row"] == "push" else (0, 1) if rig["row"] == "water" else (0,))]
        for cell in taken:
            assert cell not in cells, (rig["row"], rig["label"], cells.get(cell))
            cells[cell] = (rig["row"], rig["label"])
    inside = lambda cell: any(all(low[axis] <= cell[axis] <= high[axis] for axis in range(3)) for low, high in boxes)  # noqa: E731
    assert len(boxes) == 5 and all(inside(cell) for cell in cells), "每个摆东西的格子都在记下来、要还原的范围里"
    assert max(abs(x) for x, y, z in cells) < 80, "离玩家 5 个区块以内（远了 SetBlockNew 会悄悄失败）"


def testEveryCaseIsAPackBlockOrVanilla():
    ours = set(blockkit.blocks())
    for row in (Cases.PUSH, Cases.WATER_RIGS, Cases.SHAPES, Cases.AUX):
        for case in row:
            assert case[1] in ours or case[1].startswith("minecraft:"), case


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
