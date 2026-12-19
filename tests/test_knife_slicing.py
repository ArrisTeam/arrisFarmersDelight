# -*- coding: utf-8 -*-
# runner: both
"""用刀切蛋糕、拆派和蛋糕、拆南瓜（Server/KnifeSlicing.py），用假引擎驱动（tests/fakeengine.py）。

JE：右键蛋糕用刀切下一片（不吃）；用刀破坏派 / 蛋糕掉剩下口数的切片，插蜡烛的蛋糕额外 7 片；用刀破坏南瓜
（没有精准采集）掉 4 片南瓜片、不掉南瓜。右键切的那一支认方块标签 farmersdelight:drops_cake_slice（名单 ∪ 标签）。
"""
from __future__ import print_function

import fakeengine
import fdtest

world = fakeengine.install()
Registry = fdtest.load("Server.EventRegistry")
KnifeSlicing = fdtest.load("Server.KnifeSlicing")
ItemTags = fdtest.load("Shared.Rules.ItemTags")
Tags = fdtest.load("Shared.Data.Tags")

KNIFE = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1}
SNEAKING = set()
_basePlayer = world._Player


def _playerWithSneaking(target):
    methods = dict(_basePlayer(target))
    methods["isSneaking"] = lambda: target in SNEAKING
    return methods


world._Player = _playerWithSneaking
POS = (3, 64, 3)
CAKE_SLICE = "arris:cake_slice"


class BlockTagPort(object):
    """只答方块标签的反查：members = {标签: [方块名]}。"""

    def __init__(self, members):
        self.members = members

    def ready(self):
        return True

    def blocksOf(self, tag):
        return self.members.get(tag)

    def blockTagsOf(self, blockName):
        return None


def _setUp(hand=KNIFE, creative=False):
    Registry.clearAll()
    for side in ItemTags.SIDES:
        ItemTags.setPort(side, None)
    for event, match, handler in (
            ("ServerBlockUseEvent", KnifeSlicing.cutsLikeACake, KnifeSlicing.OnKnifeOnCake),
            ("ServerPlayerTryDestroyBlockEvent", KnifeSlicing.SLICEABLE, KnifeSlicing.OnTryBreakSliceable),
            ("DestroyBlockEvent", KnifeSlicing.SLICEABLE, KnifeSlicing.OnBrokeSliceable),
            ("DestroyBlockEvent", "minecraft:pumpkin", KnifeSlicing.OnBrokePumpkin)):
        Registry.registerHandler(event, match=match)(handler)
    Registry.registerHandler("ServerItemUseOnEvent", match=KnifeSlicing.cutsLikeACake, priority=60)(KnifeSlicing.OnSneakKnifeOnCake)
    SNEAKING.clear()
    world.motions.clear()
    world.players.clear()
    world.entities.clear()
    world.blocks.clear()
    world.spawned[:] = []
    world.destroyed[:] = []
    world.itemEntities.clear()
    world.modAttr.clear()
    world.timers = []
    world.addPlayer("p1", hand=dict(hand) if hand else None, creative=creative)


def _use(blockName, aux=0):
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p1", "blockName": blockName,
            "aux": aux, "cancel": False}
    Registry.dispatch("ServerBlockUseEvent", args, blockName)
    world.runTimers()
    return args


def _break(blockName, aux=0, drops=(), tryFirst=True):
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p1", "fullName": blockName,
            "auxData": aux, "cancel": False, "spawnResources": True}
    if tryFirst:
        Registry.dispatch("ServerPlayerTryDestroyBlockEvent", dict(args), blockName)
    world.blocks.pop((0,) + POS, None)         # 方块没了
    done = dict(args, dropEntityIds=list(drops))
    Registry.dispatch("DestroyBlockEvent", done, blockName)


def testKnifeOnCakeCutsASliceInsteadOfEating():
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 0})
    args = _use("minecraft:cake")
    assert args["cancel"] is True
    assert world.blocks[(0,) + POS]["states"] == {"bite_counter": 1}
    assert world.spawnedNames() == [(CAKE_SLICE, 1)]


def _slice():
    """切下来的那一片：(生成的位置, 初速)。"""
    (pos,) = [pos for item, _dim, pos in world.spawned if item["newItemName"] == CAKE_SLICE]
    (entityId,) = [entityId for entityId, item in world.itemEntities.items() if item["newItemName"] == CAKE_SLICE]
    return pos, world.motions.get(entityId)


def testTheCakeSliceFliesOutWestFromTheCutSide():
    """JE KnifeItem.onCakeInteraction（java:113-115）：(x + 已吃口数 × 0.1, y + 0.2, z + 0.5)，初速 (-0.05, 0, 0)；插蜡烛的蛋糕（java:96-98）写的是 x，
    当已吃 0 口（对照表 B-250）。原来在方块中心 (x + 0.5, y + 0.5, z + 0.5)、没有初速。"""
    for bites in (0, 3, 6):
        _setUp()
        world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": bites})
        _use("minecraft:cake")
        pos, motion = _slice()
        assert abs(pos[0] - (POS[0] + bites * 0.1)) < 1e-9 and pos[1:] == (POS[1] + 0.2, POS[2] + 0.5) and motion == (-0.05, 0.0, 0.0), (bites, pos, motion)
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:red_candle_cake", states={"lit": False})
    _use("minecraft:red_candle_cake")
    assert _slice() == ((POS[0], POS[1] + 0.2, POS[2] + 0.5), (-0.05, 0.0, 0.0))


def _sneakUse(blockName, aux=0, hand=KNIFE):
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "entityId": "p1", "blockName": blockName, "blockAuxValue": aux,
            "itemDict": world.readItem("p1", hand, True), "face": 1, "ret": False}
    handled = Registry.dispatch("ServerItemUseOnEvent", args, blockName)
    world.runTimers()
    return args, handled


def testSneakingWithAKnifeStillCutsTheCake():
    """JE 的 onCakeInteraction 挂在 RightClickBlock 事件上，在"潜行拿着东西不调方块的 use"之前：潜行照样切（对照表 B-251）。
    这边潜行拿着东西时引擎不发方块使用，只有物品使用：在那里切、置 ret。不潜行时那一下归方块使用，物品使用这里不再切一次。"""
    _setUp()
    SNEAKING.add("p1")
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 2})
    args, handled = _sneakUse("minecraft:cake", aux=2)
    assert args["ret"] is True and handled is True and world.blocks[(0,) + POS]["states"] == {"bite_counter": 3}
    assert world.spawnedNames() == [(CAKE_SLICE, 1)]
    _setUp()
    SNEAKING.add("p1")
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:red_candle_cake", states={"lit": False})
    _sneakUse("minecraft:red_candle_cake")
    assert world.blockName(*POS) == "minecraft:cake" and sorted(world.spawnedNames()) == sorted([("minecraft:red_candle", 1), (CAKE_SLICE, 1)])
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 2})
    args, handled = _sneakUse("minecraft:cake", aux=2)
    assert args["ret"] is False and not handled and world.spawned == [], "不潜行：切在方块使用里"
    _setUp(hand={"newItemName": "minecraft:wheat", "newAuxValue": 0, "count": 1})
    SNEAKING.add("p1")
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 2})
    args, handled = _sneakUse("minecraft:cake", aux=2, hand={"newItemName": "minecraft:wheat", "newAuxValue": 0, "count": 1})
    assert args["ret"] is False and not handled and world.spawned == [], "潜行但手里不是刀：不管"


def testTheCakeSliceSoundIsWoolBreakingAtPointEightInTheMiddleOfTheBlock():
    """JE KnifeItem.onCakeInteraction（java:100、117）：level.playSound(null, pos, BLOCK_FOOD_SLICE, 0.8, 0.8)：原版羊毛的破坏声（基岩版 dig.cloth），
    方块中心。原来放的是砧板的刀声（定义自带 1.5 倍）、不给音量音调、在方块的角上。插蜡烛的蛋糕也一样。"""
    for blockName in ("minecraft:cake", "minecraft:red_candle_cake"):
        _setUp()
        world.soundArgs[:] = []
        world.setBlock(POS[0], POS[1], POS[2], blockName, states={"bite_counter": 0})
        _use(blockName)
        call, = world.soundArgs
        assert (call["soundName"], call["pos"], call["volume"], call["pitch"]) == ("dig.cloth", (3.5, 64.5, 3.5), 0.8, 0.8), (blockName, call)


def testLastSliceRemovesTheCake():
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 6})
    _use("minecraft:cake")
    assert world.blockName(*POS) == "minecraft:air" and world.spawnedNames() == [(CAKE_SLICE, 1)]


def testCakeBitesFallBackToTheAuxValue():
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states=None)
    _use("minecraft:cake", aux=6)
    assert world.blockName(*POS) == "minecraft:air"


def testWithoutAKnifeTheCakeIsLeftToTheGame():
    for hand in (None, {"newItemName": "minecraft:wheat", "newAuxValue": 0, "count": 1}):
        _setUp(hand=hand)
        world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 0})
        args = _use("minecraft:cake")
        assert args["cancel"] is False and world.spawned == []
        assert world.blocks[(0,) + POS]["states"] == {"bite_counter": 0}


def testKnifeOnCandleCakeLeavesACakeWithOneBiteAndDropsTheCandle():
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:red_candle_cake", states={"lit": False})
    _use("minecraft:red_candle_cake")
    assert world.blockName(*POS) == "minecraft:cake"
    assert world.blocks[(0,) + POS]["states"] == {"bite_counter": 1}
    assert sorted(world.spawnedNames()) == sorted([("minecraft:red_candle", 1), (CAKE_SLICE, 1)])


def testATaggedBlockIsCutLikeACandleCake():
    """JE（KnifeItem.onCakeInteraction）：拿刀右键 farmersdelight:drops_cake_slice 里的方块，换成少一片的蛋糕、掉一片蛋糕。
    别的模组的方块登记进这个标签也照切（这边没有它的蜡烛可掉）；没登记的不管，右键事件也不取消。"""
    modded = "mymod:berry_candle_cake"
    for tagged in (False, True):
        _setUp()
        if tagged:
            ItemTags.setPort("server", BlockTagPort({Tags.DROPS_CAKE_SLICE: [modded]}))
        world.setBlock(POS[0], POS[1], POS[2], modded, states={"mymod:lit": False})
        args = _use(modded)
        assert args["cancel"] is tagged, tagged
        if tagged:
            assert world.blockName(*POS) == "minecraft:cake" and world.blocks[(0,) + POS]["states"] == {"bite_counter": 1}
            assert world.spawnedNames() == [(CAKE_SLICE, 1)]
        else:
            assert world.blockName(*POS) == modded and world.spawned == []
    assert KnifeSlicing.cutsLikeACake("minecraft:cake") and KnifeSlicing.cutsLikeACake("minecraft:lime_candle_cake")
    assert not KnifeSlicing.cutsLikeACake(None) and not KnifeSlicing.cutsLikeACake("minecraft:stone")
    ItemTags.setPort("server", None)


def testHoldingTheClickDoesNotCutTwiceWithinTheCooldown():
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 0})
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p1", "blockName": "minecraft:cake",
            "aux": 0, "cancel": False}
    Registry.dispatch("ServerBlockUseEvent", dict(args), "minecraft:cake")
    second = dict(args)
    Registry.dispatch("ServerBlockUseEvent", second, "minecraft:cake")
    assert second["cancel"] is True, "冷却内的重复事件也要取消，免得原版吃了蛋糕"
    assert len(world.spawned) == 1 and world.blocks[(0,) + POS]["states"] == {"bite_counter": 1}


def testBreakingACakeWithAKnifeDropsTheRemainingSlices():
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 2})
    _break("minecraft:cake")
    assert world.spawnedNames() == [(CAKE_SLICE, 5)]


def testBreakingACandleCakeDropsSevenSlices():
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:candle_cake", states={"lit": False})
    _break("minecraft:candle_cake")
    assert world.spawnedNames() == [(CAKE_SLICE, 7)]


def testBreakingAPieDropsOneSlicePerRemainingServing():
    for bites, left in ((None, 4), (0.0, 4), (1.0, 3), (3.0, 1)):
        _setUp()
        world.setBlock(POS[0], POS[1], POS[2], "arris:apple_pie", data={"blockStatus": bites})
        _break("arris:apple_pie")
        assert world.spawnedNames() == [("arris:apple_pie_slice", left)], (bites, world.spawnedNames())


def testEachPieDropsItsOwnSlice():
    for pie, sliceItem in (("arris:chocolate_pie", "arris:chocolate_pie_slice"),
                           ("arris:sweet_berry_cheesecake", "arris:sweet_berry_cheesecake_slice"),
                           ("arris:pumpkin_pie", "arris:pumpkin_pie_slice")):
        _setUp()
        world.setBlock(POS[0], POS[1], POS[2], pie, data={"blockStatus": 2.0})
        _break(pie)
        assert world.spawnedNames() == [(sliceItem, 2)]


def testNothingDropsWithoutAKnifeOrInCreativeOrWhenTheBreakNeverFinished():
    _setUp(hand=None)
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 0})
    _break("minecraft:cake")
    _setUp(creative=True)
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 0})
    _break("minecraft:cake")
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 0})
    _break("minecraft:cake", tryFirst=False)          # 没有"即将破坏"的单子：不补
    assert world.spawned == []


def testAbandonedBreakLeavesNoSlicesAndItsTicketIsNotReusedByAnotherPlayer():
    _setUp()
    world.setBlock(POS[0], POS[1], POS[2], "minecraft:cake", states={"bite_counter": 0})
    Registry.dispatch("ServerPlayerTryDestroyBlockEvent", {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0,
                                                           "playerId": "p1", "fullName": "minecraft:cake", "auxData": 0},
                      "minecraft:cake")
    world.addPlayer("p2", hand=None)
    Registry.dispatch("DestroyBlockEvent", {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p2",
                                            "fullName": "minecraft:cake", "dropEntityIds": []}, "minecraft:cake")
    assert world.spawned == []


def _pumpkinDrop():
    world.itemEntities["drop1"] = {"newItemName": "minecraft:pumpkin", "newAuxValue": 0, "count": 1}
    return ["drop1"]


def testKnifeBreaksAPumpkinIntoFourSlices():
    _setUp()
    _break("minecraft:pumpkin", drops=_pumpkinDrop(), tryFirst=False)
    assert world.destroyed == ["drop1"]
    assert world.spawnedNames() == [("arris:pumpkin_slice", 4)]


def testSilkTouchKnifeKeepsThePumpkin():
    _setUp(hand=dict(KNIFE, enchantData=[(16, 1)]))
    _break("minecraft:pumpkin", drops=_pumpkinDrop(), tryFirst=False)
    assert world.destroyed == [] and world.spawned == []


def testNoSlicesWithoutAKnifeInCreativeOrWithoutAPumpkinDrop():
    _setUp(hand={"newItemName": "minecraft:iron_axe", "newAuxValue": 0, "count": 1})
    _break("minecraft:pumpkin", drops=_pumpkinDrop(), tryFirst=False)
    _setUp(creative=True)
    _break("minecraft:pumpkin", drops=_pumpkinDrop(), tryFirst=False)
    _setUp()
    _break("minecraft:pumpkin", drops=[], tryFirst=False)
    assert world.spawned == [] and world.destroyed == []


def testOtherDropsAreLeftAlone():
    _setUp()
    world.itemEntities["other"] = {"newItemName": "minecraft:stick", "newAuxValue": 0, "count": 1}
    _break("minecraft:pumpkin", drops=["other"], tryFirst=False)
    assert world.destroyed == [] and world.spawned == []


def testVanillaCakesAreWhitelistedForUseEvents():
    names = set(world.listened)
    assert "minecraft:cake:*" in names and "minecraft:candle_cake:*" in names and "minecraft:black_candle_cake:*" in names
    assert len([n for n in names if n.endswith("candle_cake:*")]) == 17


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
