# -*- coding: utf-8 -*-
# runner: both
"""拿刀雕南瓜（对照表 C-056；Server/PumpkinCarving.py + Shared/Rules/PumpkinCarve.py）。

JE：刀带 SHEARS_CARVE（KnifeItem.KNIFE_ACTIONS），原版 PumpkinBlock.use 对它：点侧面朝那一面，点顶面 / 底面朝玩家（玩家朝向的反方向）；
变成朝那边的雕刻南瓜，响 PUMPKIN_CARVE 1.0 / 1.0，从那一面（中心往外 0.65、离底 0.1）弹出 4 颗南瓜种子
（初速 0.05 × 朝向 + random × 0.02、往上 0.05），工具 hurtAndBreak(1)（创造模式不磨）。潜行拿着东西右键不调方块的 use，不雕。
"""
from __future__ import print_function

import fakeengine
import fdtest

world = fakeengine.install()
_basePlayer = world._Player
world.sneaking = set()


def _player(target):
    methods = dict(_basePlayer(target))
    methods["isSneaking"] = lambda: target in world.sneaking
    return methods


def _item(target):
    methods = dict(_items(target))
    methods["GetItemBasicInfo"] = lambda name, aux=0: {"itemType": "", "maxDurability": 250 if name.endswith("_knife") else 0, "maxStackSize": 1}
    return methods


_items = world._Item
world._Player, world._Item = _player, _item

Registry = fdtest.load("Server.EventRegistry")
Carving = fdtest.load("Server.PumpkinCarving")
Rules = fdtest.load("Shared.Rules.PumpkinCarve")

POS = (4, 64, 4)
DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)


def _use(hand, face, yaw=0.0, sneaking=False, creative=False, block="minecraft:pumpkin"):
    Registry.clearAll()
    Registry.registerHandler("ServerItemUseOnEvent", match=Rules.PUMPKIN, priority=60)(Carving.OnCarvePumpkin)
    world.blocks.clear()
    world.spawned[:] = []
    world.motions.clear()
    world.sounds[:] = []
    world.soundArgs[:] = []
    world.timers[:] = []
    world.modAttr.clear()                     # 交互冷却（0.2 秒的计时器）：每次点击之间清掉
    world.players.clear()
    world.entities.clear()
    world.setBlock(POS[0], POS[1], POS[2], block)
    world.addPlayer("p1", hand=dict(hand) if hand else None, creative=creative)
    world.entities["p1"]["rot"] = (10.0, yaw)
    world.sneaking.clear()
    if sneaking:
        world.sneaking.add("p1")
    args = {"entityId": "p1", "itemDict": world.readItem("p1", hand, True), "blockName": block, "x": POS[0], "y": POS[1], "z": POS[2], "face": face,
            "dimensionId": 0, "ret": False}
    Registry.dispatch("ServerItemUseOnEvent", args, block)
    return args


def _knife(name="arris:iron_knife", durability=100):
    return {"newItemName": name, "newAuxValue": 0, "count": 1, "durability": durability}


def _block():
    return world.blocks[(0,) + POS]


def testCarvingASideFacesThatSide():
    for face, facing, step in ((NORTH, "north", (0, -1)), (SOUTH, "south", (0, 1)), (WEST, "west", (-1, 0)), (EAST, "east", (1, 0))):
        args = _use(_knife(), face)
        assert args["ret"] is True, face
        assert _block()["name"] == "minecraft:carved_pumpkin" and _block()["states"] == {"minecraft:cardinal_direction": facing}, (face, _block())
        assert world.spawnedNames() == [("minecraft:pumpkin_seeds", 4)], face
        _item, _dim, (x, y, z) = world.spawned[0]
        assert abs(x - (POS[0] + 0.5 + step[0] * 0.65)) < 1e-9 and abs(y - (POS[1] + 0.1)) < 1e-9 and abs(z - (POS[2] + 0.5 + step[1] * 0.65)) < 1e-9
        motion = list(world.motions.values())[0]
        assert motion[1] == 0.05
        for axis, way in ((0, step[0]), (2, step[1])):
            assert 0.05 * way <= motion[axis] <= 0.05 * way + 0.02, (face, motion)
        assert world.sounds == [("pumpkin.carve", (POS[0] + 0.5, POS[1] + 0.5, POS[2] + 0.5))]
        assert world.players["p1"]["hand"]["durability"] == 99, "刀磨 1 点"


def testCarvingTheTopOrBottomFacesThePlayer():
    # JE player.getDirection().getOpposite()：朝南看（yaw 0）的玩家，雕出来的脸朝北、对着他
    for yaw, facing in ((0.0, "north"), (90.0, "east"), (180.0, "south"), (-90.0, "west"), (44.0, "north"), (46.0, "east"), (-170.0, "south")):
        for face in (UP, DOWN):
            _use(_knife(), face, yaw=yaw)
            assert _block()["states"] == {"minecraft:cardinal_direction": facing}, (yaw, face, _block())


def testSneakingOtherItemsAndOtherBlocksDoNothing():
    for hand, kwargs in ((_knife(), {"sneaking": True}), ({"newItemName": "minecraft:stick", "newAuxValue": 0, "count": 1}, {}), (None, {})):
        args = _use(hand, NORTH, **kwargs)
        assert args["ret"] is False and _block()["name"] == "minecraft:pumpkin" and world.spawned == [], (hand, kwargs)
    assert Rules.PUMPKIN == "minecraft:pumpkin", "只有南瓜：雕刻南瓜、南瓜灯不再雕"


def testCreativeKeepsTheKnifeButStillCarves():
    _use(_knife(), EAST, creative=True)
    assert _block()["name"] == "minecraft:carved_pumpkin" and world.spawnedNames() == [("minecraft:pumpkin_seeds", 4)]
    assert world.players["p1"]["hand"]["durability"] == 100


def testTheLastUseBreaksTheKnife():
    _use(_knife(durability=0), EAST)
    assert world.players["p1"]["hand"] is None and [name for name, _pos in world.sounds] == ["pumpkin.carve", "random.break"]


def testAnyKnifeCarves():
    _use(_knife("arris:flint_knife"), WEST)
    assert _block()["name"] == "minecraft:carved_pumpkin"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
