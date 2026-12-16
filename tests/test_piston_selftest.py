# -*- coding: utf-8 -*-
# runner: both
"""活塞的游戏内自检（Server/Debug/McdkPistonTest：start 摆两排活塞、通电，定时器放方块、断电，collect 核对、还原）离线整条跑一遍：
不是测活塞本身（那在 test_pistons_server.py），是保证自检代码没有拼写错误、核对认得出"推走了 / 原地掉了一口锅"。
假引擎是 tests/fakeengine.py 加上容器格、区域里的掉落物，活塞照 2026-12-07 实机量到的样子粗略模拟：每一步看每个朝上的活塞通没通电，
伸出前、缩回前经真的事件注册表发 PistonActionServerEvent（和 ModServer 一样不带匹配键），没被取消才挪；被取消的伸出下一步再试；
缩回时取消了只收活塞头；movable: false 的方块（煎锅、炉灶、砧板）引擎本来就不拉；厨锅、煎锅被推走时原地掉一件（改之前的复制）。
方块 JSON 写了 break_on_push 的（苹果派）被推就碎：这里放进事件的 breakBlockList（官方文档：被破坏效果的方块）、推的时候变成空气，
不掉东西（派的战利品表是空的；2026-12-09 主会话实机：那一组是活塞、活塞臂、空气，没有掉落物）。
"""
from __future__ import print_function

import blockkit
import fakeengine
import fdtest
import undokit

world = fakeengine.install()
CONTAINERS = {}                                # (维度, x, y, z) -> {格号: 物品}
AIR, REDSTONE, SLIME = "minecraft:air", "minecraft:redstone_block", "minecraft:slime"
ARMS = {"minecraft:piston": "minecraft:piston_arm_collision", "minecraft:sticky_piston": "minecraft:sticky_piston_arm_collision"}
NOT_PULLED = ("arris:skillet", "arris:stove", "arris:stove_extinguish", "arris:cutting_board")
DROPS_WHEN_MOVED = {"arris:cooking_pot": "arris:cooking_pot", "arris:skillet": "arris:skillet_item"}
BLOCK_ENTITIES = ("arris:cooking_pot", "arris:skillet")
SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
TERRAIN = (-41, 83, -24)                       # 场景里原来就有的一格土（玩家在 (0.5, 64, 0.5)：伸出那一排脚下那层是 y 83）
BREAKS = frozenset(identifier for identifier, block in blockkit.blocks().items()
                   if block["components"].get("netease:redstone_property") == {"value": "break_on_push"})


class _Data(dict):
    """像引擎的方块实体数据：缺键读出来是 None，空的也算有（引擎给的对象总是真）。"""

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
        if blockDict["name"] == AIR:
            world.blocks.pop(key, None)
            CONTAINERS.pop(key, None)
        else:
            data = _Data() if blockDict["name"] in BLOCK_ENTITIES else None
            world.blocks[key] = {"name": blockDict["name"], "aux": blockDict.get("aux", 0), "states": None, "data": data}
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
        return [eid for eid, entity in world.entities.items() if entity.get("type") == "minecraft:item" and eid not in world.destroyed
                and all(low[axis] <= entity["pos"][axis] < high[axis] for axis in range(3))]
    methods["GetEntitiesInSquareArea"] = inArea
    return methods


world._BlockInfo, world._Item, world._Game = _blockInfo, _item, _game
Registry = fdtest.load("Server.EventRegistry")
Pistons = fdtest.load("Server.Pistons")
T = fdtest.load("Server.Debug.McdkPistonTest")
CLOCK = _Clock()
T.time = CLOCK


def _name(pos):
    return world.blockName(pos[0], pos[1], pos[2], 0)


def _event(action, piston, cells, broken=()):
    args = {"action": action, "blockList": [list(cell) for cell in cells], "breakBlockList": [list(cell) for cell in broken], "entityList": [],
            "cancel": False,
            "dimensionId": 0, "pistonFacing": 1, "pistonMoveFacing": 1 if action == "expanding" else 0,
            "pistonX": piston[0], "pistonY": piston[1], "pistonZ": piston[2]}
    Registry.dispatch("PistonActionServerEvent", args)
    return args["cancel"]


def _move(cells, dy):
    """方块连方块实体数据、容器格一起挪 dy 格（先挪远的那头）；厨锅、煎锅原地掉一件（改之前的复制）。"""
    for pos in sorted(cells, key=lambda cell: -cell[1] * dy):
        key, dest = (0,) + tuple(pos), (0, pos[0], pos[1] + dy, pos[2])
        world.blocks[dest] = world.blocks.pop(key)
        if key in CONTAINERS:
            CONTAINERS[dest] = CONTAINERS.pop(key)
        dropped = DROPS_WHEN_MOVED.get(world.blocks[dest]["name"])
        if dropped:
            entityId = "drop%d" % len(world.entities)
            world.entities[entityId] = {"type": "minecraft:item", "pos": (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)}
            world.itemEntities[entityId] = {"newItemName": dropped, "newAuxValue": 0, "count": 1}


def _line(head):
    """推的那一列：(挪走的格子, 推碎的格子)。推碎的方块到它为止，后面的不推（JE 的 PushReaction.DESTROY 也是这样）。"""
    cells, broken, cell = [], [], head
    while _name(cell) != AIR and len(cells) < 12:
        if _name(cell) in BREAKS:
            broken.append(cell)
            break
        cells.append(cell)
        cell = (cell[0], cell[1] + 1, cell[2])
    for cell in list(cells):
        if _name(cell) == SLIME:
            cells += [side for side in ((cell[0] + 1, cell[1], cell[2]), (cell[0] - 1, cell[1], cell[2]), (cell[0], cell[1], cell[2] + 1),
                                        (cell[0], cell[1], cell[2] - 1)) if _name(side) != AIR and side not in cells]
    return cells, broken


def _tick():
    """每个朝上的活塞走一步：通电没伸出的伸出（先发事件），断电伸着的缩回。"""
    for key, block in sorted(world.blocks.items()):
        if block["name"] not in ARMS:
            continue
        piston = key[1:]
        x, y, z = piston
        powered = any(_name((x + dx, y + dy, z + dz)) == REDSTONE for dx, dy, dz in SIX)
        extended = _name((x, y + 1, z)) == ARMS[block["name"]]
        if powered and not extended:
            cells, broken = _line((x, y + 1, z))
            if not _event("expanding", piston, cells, broken):
                for cell in broken:
                    world.blocks.pop((0,) + cell)                  # 推碎：变成空气，战利品表是空的、不掉东西
                _move(cells, 1)
                world.setBlock(x, y + 1, z, ARMS[block["name"]])
        elif not powered and extended:
            far = (x, y + 2, z)
            pulled = [far] if block["name"] == "minecraft:sticky_piston" and _name(far) not in (AIR,) + NOT_PULLED else []
            cancelled = _event("retracting", piston, pulled)
            world.blocks.pop((0, x, y + 1, z))
            if pulled and not cancelled:
                _move(pulled, -1)


def _play():
    """start、活塞走几步、两个定时器、太早调一次 collect、再走几步、collect。返回 (start 的结果, 太早那次, collect 的结果)。"""
    world.blocks.clear()
    world.entities.clear()
    world.itemEntities.clear()
    del world.timers[:]
    del world.destroyed[:]
    CONTAINERS.clear()
    world.addPlayer("p1")
    world.setBlock(TERRAIN[0], TERRAIN[1], TERRAIN[2], "minecraft:dirt")
    started = T.mcdk_test_piston_start()
    for _ in range(3):
        _tick()
    for seconds, func, params in sorted(world.timers, key=lambda timer: timer[0]):
        CLOCK.now += 1.5
        func(*params)
        _tick()
    early = T.mcdk_test_piston_collect()
    _tick()
    CLOCK.now += 3.0
    return started, early, T.mcdk_test_piston_collect()


def testTheSelfTestRunsStartToCollectAndEveryRigPassesWithThePistonHandler():
    started, early, collected = _play()
    assert started["ok"] is True and started["handler_registered"] is True and not started["not_placed"], started
    assert started["contents"] == {"pot": ("arris:tomato_sauce", 1), "skillet": ("minecraft:beef", 1)}, started
    assert early["error"] == "too early", "刚断电就调：什么都不动、等着再调"
    failed = [(rig["row"], rig["label"], rig["checks"], rig["cells"]) for rig in collected["rigs"] if not rig["ok"]]
    assert collected["ok"] is True and not failed and collected["contents"]["ok"] is True, (failed, collected["contents"])
    assert len(collected["rigs"]) == 18 and collected["events_total"] > 0 and collected["blocked_per_second"] > 0, collected
    pushed = dict((rig["label"], rig) for rig in collected["rigs"] if rig["row"] == "push")
    pie, crate = pushed["apple_pie"], pushed["carrot_crate"]
    assert (pie["expect"], pie["cells"], pie["drops"], pie["cancelled"]) == ("breaks", ["minecraft:piston", "minecraft:piston_arm_collision",
                                                                                         "minecraft:air"], [], 0), pie
    assert (crate["expect"], crate["cells"][2], crate["cancelled"]) == ("moves", "arris:carrot_crate", 0), crate
    pulled = dict((rig["label"], rig) for rig in collected["rigs"] if rig["row"] == "pull")
    assert pulled["cooking_pot"]["first"]["retracting"] == ["arris:cooking_pot"] and pulled["skillet"]["first"]["retracting"] == []
    slime = collected["slime"]
    assert slime["pot_in_place"] is True and slime["slime_moved"] is False and slime["cancelled"] > 0, slime
    assert slime["first"]["expanding"] == [SLIME, "arris:cooking_pot"], slime


def testTheSceneIsPutBackAndTheDropsAreGone():
    collected = _play()[2]
    assert collected["not_restored"] == [], collected["not_restored"][:5]
    assert dict((key[1:], block["name"]) for key, block in world.blocks.items()) == {TERRAIN: "minecraft:dirt"}, sorted(world.blocks)[:5]
    assert not CONTAINERS.get((0,) + TERRAIN), "锅里那份菜清掉了"
    assert T._run == {}, "跑完不留状态，可以再跑"


def testWithoutTheHandlerTheSelfTestSeesThePushAndTheDuplicates():
    entries = Registry._handlers["PistonActionServerEvent"]
    Registry._handlers["PistonActionServerEvent"] = [entry for entry in entries if entry.ident[1] != "OnPistonAction"]
    try:
        started, early, collected = _play()
    finally:
        Registry._handlers["PistonActionServerEvent"] = entries
    assert started["handler_registered"] is False and collected["ok"] is False
    rigs = dict(((rig["row"], rig["label"]), rig) for rig in collected["rigs"])
    pot = rigs[("push", "cooking_pot")]
    assert pot["cells"] == ["minecraft:piston", "minecraft:piston_arm_collision", "arris:cooking_pot"] and pot["drops"] == ["arris:cooking_pot x1"], pot
    assert rigs[("push", "skillet")]["drops"] == ["arris:skillet_item x1"] and collected["contents"]["ok"] is False
    assert rigs[("pull", "cooking_pot")]["ok"] is False and rigs[("push", "stone")]["ok"] is True


def testItRefusesToRunTwiceAndCollectNeedsAStart():
    assert T.mcdk_test_piston_collect() == {"case": "piston_collect", "ok": False, "error": "not started"}
    world.addPlayer("p1")
    assert T.mcdk_test_piston_start()["ok"] is True
    assert T.mcdk_test_piston_start()["error"] == "already running"
    T._run.clear()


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
