# -*- coding: utf-8 -*-
# runner: both
"""盛宴、派下面撑不撑得住（Shared/Rules/RigidSupport.py；Server/FoodBlocks.py 的 OnTryPlaceFeast / OnFoodBlockNeighborChanged，
Server/ItemToBlock.py 放派之前问的 FoodBlocks.standsOn；假引擎驱动）。对照表 B-202、B-231。

JE 的 FeastBlock（java:145-153）/ PieBlock（java:179-187）：canSurvive = canSupportRigidBlock(下面) = isFaceSturdy(UP, SupportType.RIGID)：
下面那格的支撑形状贴着顶面的那一片要盖住外圈 2 像素宽的一圈（原版 1.20.1 SupportType.java:25-31），比砧板（只看正中 2x2）严。
BlockItem.canPlace 先问它，不满足放不下；updateShape 在下面（facing == DOWN）变了、不满足时返回空气 -> destroyBlock(pos, true)：照战利品表掉。
引擎给碰撞盒的包围盒（GetBlockCollision，砧板那边 2026-11-18 实机量过的读数，这里照用）；会连起来的方块（栅栏、墙、玻璃板）连满四面时包围盒是整格，按名字判撑不住。
"""
from __future__ import print_function

import blockkit
import fakeengine
import fdtest
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
Rules = fdtest.load("Shared.Rules.RigidSupport")
Board = fdtest.load("Shared.Rules.BoardSupport")
Registry = fdtest.load("Server.EventRegistry")
FoodBlocks = fdtest.load("Server.FoodBlocks")
ItemToBlock = fdtest.load("Server.ItemToBlock")

POS = (7, 64, 7)
BELOW = (POS[0], POS[1] - 1, POS[2])
FULL = (0.0, 0.0, 0.0, 1.0, 1.0, 1.0)
LIQUIDS = ("minecraft:water", "minecraft:flowing_water", "minecraft:lava", "minecraft:flowing_lava")
FEAST, PIE = "arris:roast_chicken_block_stage0", "arris:apple_pie"
SET_BLOCKS = []                  # [(位置, 方块名, oldBlockHandling)]：SetBlockNew 的调用

# 实机量到的碰撞盒（砧板那边的表，相对这一格；None 是六个数全 0）；连满四面的栅栏 / 墙 / 玻璃板包围盒是整格
BOXES = {"minecraft:smooth_stone_slab": (0.0, 0.0, 0.0, 1.0, 0.5, 1.0), "t:top_slab": (0.0, 0.5, 0.0, 1.0, 1.0, 1.0),
         "minecraft:white_carpet": (0.0, 0.0, 0.0, 1.0, 0.0625, 1.0), "minecraft:farmland": (0.0, 0.0, 0.0, 1.0, 0.9375, 1.0),
         "minecraft:chest": (0.025, 0.0, 0.025, 0.975, 0.95, 0.975), "minecraft:enchanting_table": (0.0, 0.0, 0.0, 1.0, 0.75, 1.0),
         "minecraft:oak_fence": (0.0, 0.0, 0.0, 1.0, 1.5, 1.0), "minecraft:cobblestone_wall": (0.0, 0.0, 0.0, 1.0, 1.5, 1.0),
         "minecraft:glass_pane": FULL, "minecraft:iron_bars": FULL, "minecraft:anvil": (0.125, 0.0, 0.0, 0.875, 1.0, 1.0),
         "minecraft:lantern": (0.3125, 0.0, 0.3125, 0.6875, 0.5, 0.6875), "t:trapdoor_top": (0.0, 0.8175, 0.0, 1.0, 1.0, 1.0),
         "t:trapdoor_bottom": (0.0, 0.0, 0.0, 1.0, 0.1825, 1.0), "arris:cutting_board": (0.063, 0.0, 0.063, 0.938, 0.062, 0.938),
         "minecraft:soul_sand": (0.0, 0.0, 0.0, 1.0, 0.875, 1.0), "minecraft:snow_layer": (0.0, 0.0, 0.0, 1.0, 0.875, 1.0),
         "minecraft:honey_block": (0.0625, 0.0, 0.0625, 0.9375, 1.0, 0.9375), "minecraft:short_grass": None, "minecraft:torch": None,
         "minecraft:scaffolding": None, "arris:cooking_pot": (0.125, 0.0, 0.125, 0.875, 0.625, 0.875)}
world.collisions.update(BOXES)
HOLDS = ("minecraft:stone", "minecraft:glass", "arris:stove", "t:top_slab", "t:trapdoor_top", "minecraft:soul_sand", "minecraft:scaffolding",
         "minecraft:hopper", "minecraft:cauldron")
FALLS = ("minecraft:smooth_stone_slab", "minecraft:white_carpet", "minecraft:farmland", "minecraft:chest", "minecraft:enchanting_table",
         "minecraft:oak_fence", "minecraft:cobblestone_wall", "minecraft:glass_pane", "minecraft:iron_bars", "minecraft:anvil", "minecraft:lantern",
         "t:trapdoor_bottom", "arris:cutting_board", "minecraft:honey_block", "minecraft:short_grass", "minecraft:torch", "minecraft:oak_leaves",
         "arris:cooking_pot")


def _install():
    base = world._BlockInfo

    def _BlockInfo(target):
        methods = dict(base(target))
        setBlock = methods["SetBlockNew"]

        def recording(pos, blockDict, handling=0, *rest):
            SET_BLOCKS.append((tuple(pos), blockDict["name"], handling))
            return setBlock(pos, blockDict, handling, *rest)

        methods["SetBlockNew"] = recording
        return methods

    world._BlockInfo = _BlockInfo


_install()


def _reset():
    world.reset()
    world.timers = []
    del SET_BLOCKS[:]


def _stand(name, below, aux=0):
    """name 放在 POS，下面是 below（None 是空气）。"""
    _reset()
    world.setBlock(POS[0], POS[1], POS[2], name)
    if below is not None:
        world.setBlock(BELOW[0], BELOW[1], BELOW[2], below, aux=aux)


def _placingFeast(below, aux=0, name=FEAST):
    """引擎要把一份盛宴放在 POS（ServerEntityTryPlaceBlockEvent，匹配键 fullName）；返回事件的参数（看 cancel）。"""
    _reset()
    if below is not None:
        world.setBlock(BELOW[0], BELOW[1], BELOW[2], below, aux=aux)
    args = {"entityId": "p1", "dimensionId": 0, "x": POS[0], "y": POS[1], "z": POS[2], "fullName": name, "face": 1, "cancel": False}
    Registry.dispatch("ServerEntityTryPlaceBlockEvent", args, name)
    return args


def _neighbor(name, to, pos=BELOW, aux=0):
    """pos 那一格变成了 to（世界里已经换过去）：给 POS 上的 name 发邻居变化事件。"""
    if pos == BELOW:
        world.setBlock(pos[0], pos[1], pos[2], to, aux=aux)
    args = {"dimensionId": 0, "posX": POS[0], "posY": POS[1], "posZ": POS[2], "blockName": name, "auxValue": 0,
            "neighborPosX": pos[0], "neighborPosY": pos[1], "neighborPosZ": pos[2], "fromBlockName": "minecraft:stone", "fromBlockAuxValue": 0,
            "toBlockName": to, "toAuxValue": aux}
    Registry.dispatch("BlockNeighborChangedServerEvent", args, name)


# ---------------------------------------------------------------- 纯规则

def testTheTopOfTheBlockBelowHasToCoverTheWholeFaceNotOnlyItsMiddle():
    assert Rules.survives("t:block", 0, FULL) is True
    assert Rules.survives("t:block", 0, (0.0, 0.5, 0.0, 1.0, 1.0, 1.0)) is True, "上半砖"
    assert Rules.survives("t:block", 0, (0.0, 0.0, 0.0, 1.0, 0.9375, 1.0)) is False, "顶不到 y = 1（耕地 15/16）"
    assert Rules.survives("t:block", 0, (0.0625, 0.0, 0.0625, 0.9375, 1.0, 0.9375)) is False, "顶到了、边上空 1 像素：盖不住外圈"
    assert Rules.survives("t:block", 0, (0.4375, 0.0, 0.4375, 0.5625, 1.0, 0.5625)) is False, "正中一根柱子：砧板站得住，盛宴不行"
    assert Board.survives("t:block", 0, (0.4375, 0.0, 0.4375, 0.5625, 1.0, 0.5625)) is True
    assert Rules.survives("t:block", 0, Board.EMPTY) is False and Rules.survives("t:block", 0, (0.0, 1.0, 0.0, 1.0, 1.5, 1.0)) is False
    assert Rules.survives("t:block", 0, (0.0, 0.0, 0.0, 0.99995, 1.0, 1.0)) is True, "浮点余量"


def testWhatTheBoxCannotTellGoesByName():
    low = (0.0, 0.0, 0.0, 1.0, 0.875, 1.0)
    assert Rules.survives(None) is True, "下面没加载：不判"
    assert Rules.survives("minecraft:air") is False and all(Rules.survives(name) is False for name in LIQUIDS)
    assert Rules.survives("minecraft:white_carpet") is True, "没查到碰撞盒：只认空气和液体"
    assert all(Rules.survives(name, 0, low) for name in ("minecraft:soul_sand", "minecraft:mud")), "Java 的支撑形状是整格"
    assert Rules.survives("minecraft:scaffolding", 0, Board.EMPTY) is True, "没有碰撞盒，Java 顶上是一整块板（空的碰撞上下文看 STABLE_SHAPE）"
    assert Rules.survives("minecraft:snow_layer", 7, low) is True and Rules.survives("minecraft:snow_layer", 6, low) is False, "八层雪才是整格"
    assert all(Rules.survives(name, 0, FULL) is False for name in ("minecraft:oak_leaves", "minecraft:azalea_leaves_flowered", "minecraft:honey_block",
                                                               "minecraft:cactus")), "树叶的支撑形状是空的；蜂蜜块、仙人掌 Java 只到 15/16"
    assert Rules.survives("minecraft:oak_stairs", 3, FULL) is False and Rules.survives("minecraft:oak_stairs", 4, FULL) is True, "楼梯：倒着放的顶面才是整块"
    for name in ("minecraft:oak_fence", "minecraft:nether_brick_fence", "arris:rope_fence", "minecraft:cobblestone_wall", "minecraft:blackstone_wall",
                 "minecraft:glass_pane", "minecraft:red_stained_glass_pane", "minecraft:iron_bars", "minecraft:chorus_plant"):
        assert Rules.survives(name, 0, FULL) is False, "连满四面时包围盒是整格，Java 的顶面只是柱子和横档：%s" % name
    assert Rules.survives("minecraft:oak_fence_gate", 0, FULL) is True, "栅栏门不连邻居，按碰撞盒（关着的门是薄的，读到的不会是整格）"


# ---------------------------------------------------------------- 盛宴：引擎放

def testAFeastCannotBePlacedWithNothingUnderItOrOnWhatDoesNotCoverTheWholeTop():
    for below in [None, "minecraft:air"] + list(LIQUIDS) + list(FALLS):
        assert _placingFeast(below)["cancel"] is True, below
    assert _placingFeast("minecraft:snow_layer", aux=3)["cancel"] is True and _placingFeast("minecraft:oak_stairs", aux=1)["cancel"] is True


def testAFeastCanBePlacedOnAWholeTop():
    for below in HOLDS:
        assert _placingFeast(below)["cancel"] is False, below
    assert _placingFeast("minecraft:snow_layer", aux=7)["cancel"] is False and _placingFeast("minecraft:oak_stairs", aux=4)["cancel"] is False
    for name in ("arris:gleaming_salad_block_stage0", "arris:rice_roll_medley_block_stage0", "arris:stuffed_pumpkin_block_stage0"):
        assert _placingFeast(None, name=name)["cancel"] is True and _placingFeast("minecraft:stone", name=name)["cancel"] is False, name


# ---------------------------------------------------------------- 放着的：下面没了就掉

def testFeastsAndPiesAreTornDownLikeMinedOnesWhenTheBlockBelowCannotCarryThem():
    """像被挖掉一样拆（oldBlockHandling 1：照战利品表掉——整份掉自己、吃过的掉碗，派的战利品表是空的，什么都不掉）。"""
    for name in (FEAST, "arris:honey_glazed_ham_block_stage2", "arris:shepherds_pie_block_leftover", PIE, "arris:pumpkin_pie"):
        for to in ("minecraft:air", "minecraft:water", "minecraft:white_carpet", "minecraft:smooth_stone_slab", "minecraft:oak_fence"):
            _stand(name, "minecraft:stone")
            _neighbor(name, to)
            assert SET_BLOCKS == [(POS, "minecraft:air", 1)], (name, to, SET_BLOCKS)
            assert world.blockName(*POS) == "minecraft:air", (name, to)


def testTheyStayWhenTheBlockBelowStillCarriesThemOrAnotherNeighbourChanged():
    for to in ("minecraft:stone", "arris:stove", "t:top_slab", "minecraft:soul_sand"):
        _stand(PIE, "minecraft:dirt")
        _neighbor(PIE, to)
        assert SET_BLOCKS == [] and world.blockName(*POS) == PIE, to
    for side in ((POS[0] + 1, POS[1], POS[2]), (POS[0], POS[1] + 1, POS[2]), (POS[0], POS[1] - 2, POS[2])):
        _stand(FEAST, "minecraft:dirt")
        _neighbor(FEAST, "minecraft:air", side)
        assert SET_BLOCKS == [], "只有正下面那一格变了才拆：%r" % (side,)


def testOnlyFoodBlocksListenThisWay():
    assert FoodBlocks._standing(FEAST) and FoodBlocks._standing(PIE) and FoodBlocks._standing("arris:rice_roll_medley_block_leftover")
    assert not FoodBlocks._standing("arris:cutting_board") and not FoodBlocks._standing("minecraft:cake")


# ---------------------------------------------------------------- 派：脚本放（Server/ItemToBlock）

def _placePie(below, face=1):
    """拿苹果派的物品点 CLICKED（石头）的 face 面；派落在 face 外侧那一格，它下面是 below（None 是空气）。返回落点。"""
    _reset()
    clicked = (POS[0], POS[1] - 1, POS[2])
    world.setBlock(clicked[0], clicked[1], clicked[2], "minecraft:stone")
    spot = {1: POS, 4: (clicked[0] - 1, clicked[1], clicked[2])}[face]
    if face != 1 and below is not None:
        world.setBlock(spot[0], spot[1] - 1, spot[2], below)
    world.addPlayer("p1", hand={"newItemName": "arris:apple_pie_item", "newAuxValue": 0, "count": 2})
    args = {"entityId": "p1", "x": clicked[0], "y": clicked[1], "z": clicked[2], "face": face, "dimensionId": 0, "blockName": "minecraft:stone",
            "itemDict": world.readItem("p1", world.players["p1"]["hand"], True), "ret": False}
    ItemToBlock.GetBlockEntityData = lambda dimensionId, pos: None
    ItemToBlock.OnPlaceItemAsBlock(args)
    return spot


def testAPieIsPlacedOnTopOfAWholeBlockButNotAgainstTheSideOfAWallOverNothing():
    spot = _placePie("minecraft:stone")
    assert world.blockName(*spot) == PIE and world.players["p1"]["hand"]["count"] == 1
    spot = _placePie(None, face=4)
    assert world.blockName(*spot) == "minecraft:air" and world.players["p1"]["hand"]["count"] == 2, "点墙的侧面、外面那格下面是空的：放不下，手里不少"
    spot = _placePie("minecraft:white_carpet", face=4)
    assert world.blockName(*spot) == "minecraft:air" and world.players["p1"]["hand"]["count"] == 2, "下面是地毯：放不下"
    spot = _placePie("minecraft:dirt", face=4)
    assert world.blockName(*spot) == PIE, "侧面那格下面是整块：放得下"


# ---------------------------------------------------------------- 方块 JSON：邻居事件要组件才来

def _foodBlocks():
    names = []
    for javaName in blockkit.PIES + blockkit.FEASTS:
        names += blockkit.oursOf(javaName)
    return names


def testEveryFeastAndPieBlockAsksForItsNeighbourEvents():
    """BlockNeighborChangedServerEvent 只发给写了 netease:neighborchanged_sendto_script 的自定义方块（官方文档）。"""
    names, blocks = _foodBlocks(), blockkit.blocks()
    assert len(names) == 37 and all(name in blocks for name in names), "四种派、六种盛宴各级加空盘（南瓜盅没有空盘、饭卷拼盘 8 份）：%r" % names
    missing = [name for name in names if blocks[name]["components"].get("netease:neighborchanged_sendto_script") != {"value": True}]
    assert not missing, missing
    assert set(names) == set(name for name in blocks if FoodBlocks._standing(name)), "要撑着的方块 = 两张活表里的 = JE 的六种盛宴和四种派"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
