# -*- coding: utf-8 -*-
# runner: both
"""厨锅接漏斗的游戏内自检（Server/Debug/McdkPotHopperTest：start 摆一排厨锅和漏斗、放东西，collect 核对、还原）离线整条跑一遍：
不是测引擎（漏斗认不认 hopper 字段要在游戏里看），是保证自检代码没有拼写错误、核对认得出"照 JSON 进出了"和"面的编号是反的"。
假引擎是 tests/fakeengine.py 加上容器格、方块的 aux、区域里的掉落物和经验球；漏斗照读代码得出的样子粗略模拟（tests/test_pot_hopper.py 的说明）：
每一步每个漏斗先从上面那格抽一件（是厨锅就只抽方块 JSON 的 output_slot 里的格子），再往它朝的那格放一件（是厨锅就按 input_slot：
面是锅被碰到的那个面；FACE_IS_HOPPER_FACING 为真时换成漏斗自己朝的方向，模拟"编号是反的"），过了格子这一关才发那两个事件；
厨锅每一步按锅的节拍把预览槽里的菜装碗转进成品格（PotContainer.MoveFinishedMeals）。
"""
from __future__ import print_function

import sys
import types

import blockkit
import fakeengine
import fdtest
import undokit

world = fakeengine.install()
CONTAINERS = {}                                  # (维度, x, y, z) -> {格号: 物品}
LISTENERS = {}                                   # 事件名 -> 处理函数（自检经 QuModLibs 的 ListenForEvent 挂的）
AIR, HOPPER, POT, ORB = "minecraft:air", "minecraft:hopper", "arris:cooking_pot", "minecraft:xp_orb"
FACINGS = {0: (0, -1, 0), 2: (0, 0, -1), 3: (0, 0, 1), 4: (-1, 0, 0), 5: (1, 0, 0)}     # 漏斗的 aux -> 它朝的方向
OPPOSITE = {0: 1, 1: 0, 2: 3, 3: 2, 4: 5, 5: 4}
HOPPER_FIELD = blockkit.blockDefinitions()[POT][0]["netease:block_container"]["hopper"]
INPUT = dict((entry["face"], entry["slot"]) for entry in HOPPER_FIELD["input_slot"])
OUTPUT = HOPPER_FIELD["output_slot"]
STATE = {"faceIsHopperFacing": False}

_server = types.ModuleType(fdtest.SCRIPTS + ".QuModLibs.Server")
_server.ListenForEvent = lambda event, parent, func: LISTENERS.__setitem__(event, func)
sys.modules[_server.__name__] = _server


class _Data(dict):
    """像引擎的方块实体数据：缺键读出来是 None，空的也算有。"""

    def __missing__(self, key):
        return None

    def __bool__(self):
        return True

    __nonzero__ = __bool__


class _Clock(object):
    def __init__(self):
        self.now = 1000.0

    def time(self):
        return self.now


def _blockInfo(target):
    def setBlockNew(pos, blockDict, handling=0, dim=0, *rest):
        key = (dim,) + tuple(pos)
        CONTAINERS.pop(key, None)
        if blockDict["name"] == AIR:
            world.blocks.pop(key, None)
        else:
            world.blocks[key] = {"name": blockDict["name"], "aux": blockDict.get("aux", 0), "states": None,
                                 "data": _Data() if blockDict["name"] == POT else None}
        return True
    return {"SetBlockNew": setBlockNew,
            "GetBlockNew": lambda pos, dim=0: {"name": world.blockName(pos[0], pos[1], pos[2], dim), "aux": world.blockAux(pos[0], pos[1], pos[2], dim)}}


def _item(target):
    methods = dict(fakeengine.FakeWorld._Item(world, target))

    def spawnToContainer(item, slot, pos, dim=0):
        slots = CONTAINERS.setdefault((dim,) + tuple(pos), {})
        if item and item.get("count", 0) > 0:
            slots[slot] = dict(item)
        else:
            slots.pop(slot, None)
        return True
    methods.update(SpawnItemToContainer=spawnToContainer,
                   GetContainerItem=lambda pos, slot, dim=0, getUserData=False: CONTAINERS.get((dim,) + tuple(pos), {}).get(slot))
    return methods


def _game(target):
    methods = dict(fakeengine.FakeWorld._Game(world, target))

    def inArea(entityId, low, high, dim):
        return [eid for eid, entity in world.entities.items() if eid not in world.destroyed and "pos" in entity
                and all(low[axis] <= entity["pos"][axis] < high[axis] for axis in range(3))]
    methods["GetEntitiesInSquareArea"] = inArea
    return methods


def _createEntity(kind, pos, rot, dim):
    entityId = "orb%d" % len(world.entities)
    world.entities[entityId] = {"type": kind, "pos": tuple(pos)}
    return entityId


world._BlockInfo, world._Item, world._Game = _blockInfo, _item, _game
world._Exp = lambda target: {"SetOrbExperience": lambda value: world.entities[target].__setitem__("xp", value) or True}
sys.modules[fakeengine.ENGINE_MODULE].System.CreateEngineEntityByTypeStr = _createEntity
PotContainer = fdtest.load("Server.Helpers.PotContainer")
T = fdtest.load("Server.Debug.McdkPotHopperTest")
CLOCK = _Clock()
T.time = CLOCK


def _fire(event, pos, index, item):
    args = {"itemDict": dict(item), "collectionName": "netease_container", "collectionIndex": index, "x": pos[0], "y": pos[1], "z": pos[2],
            "dimension": 0, "cancel": False}
    LISTENERS[event](args)
    return not args["cancel"]


def _take(pos, slots):
    """从容器 pos 的 slots 里抽一件：返回物品，没有返回 None。"""
    held = CONTAINERS.get((0,) + pos, {})
    for index in slots:
        item = held.get(index)
        if item and (world.blockName(*pos) != POT or _fire("ItemPullOutCustomContainerServerEvent", pos, index, item)):
            one = dict(item, count=1)
            item["count"] -= 1
            if item["count"] <= 0:
                del held[index]
            return one
    return None


def _give(pos, item, slots):
    """往容器 pos 的 slots 里放一件：放进去返回 True。"""
    held = CONTAINERS.setdefault((0,) + pos, {})
    for index in slots:
        there = held.get(index)
        if there and (there["newItemName"] != item["newItemName"] or there["count"] >= 64):
            continue
        if world.blockName(*pos) == POT and not _fire("ItemPushInCustomContainerServerEvent", pos, index, item):
            continue
        if there:
            there["count"] += 1
        else:
            held[index] = dict(item, count=1)
        return True
    return False


def _step():
    """每个漏斗抽一件、放一件；每口锅走一下装碗转出。"""
    for key, block in sorted(world.blocks.items()):
        pos = key[1:]
        if block["name"] == POT:
            PotContainer.MoveFinishedMeals(block["data"], pos, 0)
            continue
        if block["name"] != HOPPER:
            continue
        above = (pos[0], pos[1] + 1, pos[2])
        if world.blockName(*above) in (POT, HOPPER):
            item = _take(above, OUTPUT if world.blockName(*above) == POT else range(5))
            if item and not _give(pos, item, range(5)):
                _give(above, item, range(8))
        facing = FACINGS[block["aux"]]
        target = (pos[0] + facing[0], pos[1] + facing[1], pos[2] + facing[2])
        if world.blockName(*target) != POT:
            continue
        face = block["aux"] if STATE["faceIsHopperFacing"] else OPPOSITE[block["aux"]]
        item = _take(pos, range(5))
        if item and not _give(target, item, INPUT.get(face, [])):
            _give(pos, item, range(5))


def _play(faceIsHopperFacing=False):
    world.blocks.clear()
    world.entities.clear()
    del world.destroyed[:]
    CONTAINERS.clear()
    STATE["faceIsHopperFacing"] = faceIsHopperFacing
    world.addPlayer("p1")
    started = T.mcdk_test_pot_hopper_start()
    for _ in range(3):
        _step()
    early = T.mcdk_test_pot_hopper_collect()
    for _ in range(12):
        _step()
    CLOCK.now += 7.0
    return started, early, T.mcdk_test_pot_hopper_collect()


def testTheSelfTestPassesWhenTheEngineFollowsTheJsonAsRead():
    started, early, collected = _play()
    assert started["ok"] is True and not started["not_placed"], started
    assert early["error"] == "too early"
    failed = [(rig["label"], rig["checks"], rig["slots"], rig["hoppers"]) for rig in collected["rigs"] if not rig["ok"]]
    assert collected["ok"] is True and not failed, failed
    assert collected["not_restored"] == [], collected["not_restored"][:5]
    rigs = dict((rig["label"], rig) for rig in collected["rigs"])
    assert rigs["top_food"]["face_reading"] == "container_face"
    assert rigs["top_food"]["events"]["push"] and set(rigs["top_food"]["events"]["push"]) <= set(range(6)), rigs["top_food"]["events"]
    assert rigs["bottom_pull"]["events"]["pull"] == {7: 3}, rigs["bottom_pull"]["events"]
    xp = rigs["xp_kept"]
    assert (xp["orbs"], xp["used"], xp["used_recipes"], xp["hoppers"]["below"]) == (
        0, {}, {"farmersdelight:cooking/tomato_sauce": 2}, {0: "arris:tomato_sauce x2"}), \
        "菜装碗转进成品格、被漏斗抽走：不弹经验，按配方 id 记着的份数留着（对照表 B-076；12a5c57 起煮菜按配方记）"
    assert xp["checks"]["taken_clears"] is True, "读完照玩家取走那样结算一次：2 x 0.35 折成 0 或 1 点，两个键都清空"


def testItTellsWhenTheEngineNumbersTheFaceByTheHoppersOwnFacing():
    started, early, collected = _play(faceIsHopperFacing=True)
    rigs = dict((rig["label"], rig) for rig in collected["rigs"])
    assert rigs["top_food"]["face_reading"] == "hopper_facing" and rigs["top_food"]["ok"] is False, rigs["top_food"]
    assert collected["ok"] is False


def testTheSceneIsPutBack():
    _play()
    assert not world.blocks, sorted(world.blocks)[:5]
    assert not [held for held in CONTAINERS.values() if held], "锅、漏斗里的东西清掉了"
    assert "hopper" not in T._run, "跑完不留状态，可以再跑"


def testItRefusesToRunTwiceAndCollectNeedsAStart():
    T._run.pop("hopper", None)
    assert T.mcdk_test_pot_hopper_collect()["error"] == "not started"
    world.addPlayer("p1")
    assert T.mcdk_test_pot_hopper_start()["ok"] is True
    assert T.mcdk_test_pot_hopper_start()["error"] == "already running"
    T._run.pop("hopper", None)


def testTheSceneComesBackByBlockStates():
    """场地里每一格原来是置了 update_bit 的橡木树叶（undokit.Watch 在自检记下它之前换上）：收场以后按方块状态放回（SceneUndo），
    名字、方块状态都一样——按 (名字, aux) 放回会写成别的树叶。"""
    watch = undokit.Watch(fdtest.load("Server.Debug.SceneUndo"), undokit.fakeWorld(world))
    try:
        _play()
    finally:
        watch.close()
    assert watch.cells and not watch.wrong(), watch.wrong()[:5]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
