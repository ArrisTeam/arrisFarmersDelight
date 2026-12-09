# -*- coding: utf-8 -*-
# runner: both
"""放在地上的食物（Server/FoodBlocks.py）：盘装大菜盛菜、派切块吃（手里拿刀则切下一片）；用假引擎驱动（tests/fakeengine.py）。

JE 的 FeastBlock：每份盛一次，要对应的容器（碗）；盛完最后一份，有空盘的菜（hasLeftovers）留下空盘、再点一下收走，
没有空盘的菜（南瓜盅）整道消失 —— 最后一份照样盛给玩家。
JE 的 PieBlock：手里拿刀右键派切下一片掉出来（不吃、不耗刀），否则吃一口（Player.canEat(false)：创造模式或饥饿值没满，
否则什么也不发生）；4 口吃完派就没了。
"""
from __future__ import print_function

import fakeengine
import fdtest

world = fakeengine.install()
Registry = fdtest.load("Server.EventRegistry")
FoodBlocks = fdtest.load("Server.FoodBlocks")

BOWL = {"newItemName": "minecraft:bowl", "newAuxValue": 0, "count": 4}
KNIFE = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1}
POS = (1, 64, 1)


def _setUp(hand=BOWL, blockName="arris:stuffed_pumpkin_block_stage0"):
    Registry.clearAll()
    Registry.registerHandler("ServerBlockUseEvent", match=FoodBlocks.platePackagedFoodDict)(FoodBlocks.OnServePlatedFood)
    Registry.registerHandler("ServerBlockUseEvent", match=FoodBlocks.pieList)(FoodBlocks.OnEatPie)
    del world.calls[:]
    world.spawned[:] = []
    world.sounds[:] = []
    world.players.clear()
    world.entities.clear()
    world.modAttr.clear()
    world.timers = []
    world.addPlayer("p1", hand=dict(hand) if hand else None)
    world.setBlock(POS[0], POS[1], POS[2], blockName)


def _click(blockName=None):
    blockName = blockName or world.blockName(*POS)
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p1", "blockName": blockName, "aux": 0}
    Registry.dispatch("ServerBlockUseEvent", args, blockName)
    world.runTimers()          # 过了交互冷却，下一次点击才算新的一次


def _given():
    return [(item["itemName"], item["count"]) for item in world.players["p1"]["given"]]


def testStuffedPumpkinGivesAllFourPortionsThenVanishes():
    _setUp()
    seen = []
    for _ in range(4):
        _click()
        seen.append(world.blockName(*POS))
    assert seen == ["arris:stuffed_pumpkin_block_stage1", "arris:stuffed_pumpkin_block_stage2",
                    "arris:stuffed_pumpkin_block_stage3", "minecraft:air"], seen
    assert _given() == [("arris:stuffed_pumpkin", 1)] * 4
    assert world.players["p1"]["hand"] is None, "4 个碗用了 4 个"


def testNeedsABowlAndTheBlockStaysPut():
    _setUp(hand=None, blockName="arris:stuffed_pumpkin_block_stage3")
    _click()
    assert world.blockName(*POS) == "arris:stuffed_pumpkin_block_stage3"
    assert _given() == []
    assert (("p1", "ShowTip", "你需要一个碗以食用它。")) in world.calls


def testCreativeKeepsTheBowl():
    _setUp(blockName="arris:stuffed_pumpkin_block_stage3")
    world.players["p1"]["creative"] = True
    _click()
    assert world.blockName(*POS) == "minecraft:air" and _given() == [("arris:stuffed_pumpkin", 1)]
    assert world.players["p1"]["hand"]["count"] == 4


def testLeftoverPlateIsClearedWithoutAServing():
    _setUp(hand=None, blockName="arris:roast_chicken_block_leftover")
    _click()
    assert world.blockName(*POS) == "minecraft:air" and _given() == []


def testRoastChickenLeavesAPlateAfterTheLastServing():
    _setUp(blockName="arris:roast_chicken_block_stage3")
    _click()
    assert world.blockName(*POS) == "arris:roast_chicken_block_leftover"
    assert _given() == [("arris:roast_chicken", 1)]


def testRiceRollMedleyNeedsNoBowl():
    _setUp(hand=None, blockName="arris:rice_roll_medley_block_stage0")
    _click()
    assert world.blockName(*POS) == "arris:rice_roll_medley_block_stage1" and _given() == [("arris:kelp_roll_slice", 1)]


def _pie(hand, blockName="arris:apple_pie", eaten=0.0):
    _setUp(hand=hand, blockName=blockName)
    world.setBlock(POS[0], POS[1], POS[2], blockName, data={"blockStatus": eaten})


def _molang():
    return [data["molang"] for target, endpoint, data in world.calls if endpoint == "SetEntityBlockMolang"]


def testEatingAPieFeedsThePlayerAndTakesABite():
    _pie(None)
    _click()
    assert world.blocks[(0,) + POS]["data"]["blockStatus"] == 1.0
    assert world.players["p1"]["hunger"] == 13
    assert abs(world.entities["p1"]["saturation"] - 6.8) < 1e-9, "营养 3 × 修饰 0.3 × 2 = 1.8 点饱和度"
    assert world.entities["p1"]["effects"] == [("speed", 30, 0)], "JE 的派片是速度 I（等级值 0）30 秒"
    assert _molang() == [1.0]


def testEatingABiteSoundsLikeJavaInTheMiddleOfTheBlock():
    """JE PieBlock.consumeBite（java:148）：level.playSound(null, pos, GENERIC_EAT, 0.8, 0.8)，BlockPos 在方块中心放。
    原来不给音量音调（1.0 / 1.0）、在方块的角上。"""
    _pie(None)
    world.soundArgs[:] = []
    _click()
    call, = world.soundArgs
    assert (call["soundName"], call["pos"], call["volume"], call["pitch"]) == ("random.eat", (1.5, 64.5, 1.5), 0.8, 0.8), call


def testEatingAPieNeverOverfillsHungerOrSaturation():
    _pie(None)
    world.players["p1"]["hunger"] = 19
    world.entities["p1"]["saturation"] = 19.0
    _click()
    assert world.players["p1"]["hunger"] == 20 and world.entities["p1"]["saturation"] == 20


def testAFullPlayerCannotEatAPieAndTheAttemptDoesNotTakeTheClickCooldown():
    _pie(None)
    world.players["p1"]["hunger"] = 20
    args = {"x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0, "playerId": "p1", "blockName": "arris:apple_pie", "aux": 0}
    Registry.dispatch("ServerBlockUseEvent", args, "arris:apple_pie")
    assert world.timers == [], "吃不了的一下不占交互冷却（也不挥手），放行给手里的东西"
    assert world.blocks[(0,) + POS]["data"]["blockStatus"] == 0.0 and world.entities["p1"]["effects"] == []
    assert world.sounds == [] and _molang() == [] and world.players["p1"]["hunger"] == 20


def testKnifeSlicingIgnoresHungerAndCreativeAlwaysEats():
    _pie(KNIFE)
    world.players["p1"]["hunger"] = 20
    _click()
    assert world.blocks[(0,) + POS]["data"]["blockStatus"] == 1.0 and world.spawnedNames() == [("arris:apple_pie_slice", 1)]
    _pie(None)
    world.players["p1"]["hunger"] = 20
    world.players["p1"]["creative"] = True
    _click()
    assert world.blocks[(0,) + POS]["data"]["blockStatus"] == 1.0 and world.entities["p1"]["effects"] == [("speed", 30, 0)]


def testTheCutSliceFliesOutTowardsThePlayer():
    """JE PieBlock.cutSlice（java:167-169）：(x + 0.5, y + 0.3, z + 0.5)，初速朝玩家那边 0.15（玩家面朝方向的反方向）、向上 0.05（对照表 B-238）；原来没有初速。"""
    for yaw, motion in ((0.0, (0.0, 0.05, -0.15)), (90.0, (0.15, 0.05, 0.0)), (180.0, (0.0, 0.05, 0.15)), (-90.0, (-0.15, 0.05, 0.0))):
        _pie(KNIFE)
        world.motions.clear()
        world.itemEntities.clear()
        world.entities["p1"]["rot"] = (10.0, yaw)
        _click()
        (_item, _dim, pos), = world.spawned
        (entityId,) = list(world.itemEntities)
        assert pos == (POS[0] + 0.5, POS[1] + 0.3, POS[2] + 0.5) and world.motions[entityId] == motion, (yaw, world.motions)


def testThePieIsGoneAfterTheFourthBite():
    _pie(None, eaten=3.0)
    _click()
    assert world.blockName(*POS) == "minecraft:air"


def testKnifeCutsASliceOffThePieWithoutEatingIt():
    _pie(KNIFE)
    _click()
    assert world.blocks[(0,) + POS]["data"]["blockStatus"] == 1.0
    assert world.spawnedNames() == [("arris:apple_pie_slice", 1)]
    assert world.players["p1"]["hunger"] == 10 and world.entities["p1"]["effects"] == []
    assert _molang() == [1.0]
    assert world.players["p1"]["hand"]["count"] == 1, "切片不耗刀（耐久也不动）"


def testTheKnifeSliceSoundIsWoolBreakingAtPointEightInTheMiddleOfTheBlock():
    """JE PieBlock.cutSlice（java:170）：level.playSound(null, pos, BLOCK_FOOD_SLICE, 0.8, 0.8)，FD 的 block.food.slice 就是原版羊毛的破坏声
    （基岩版 dig.cloth，采样同是 dig/cloth1-4），BlockPos 在方块中心放。原来放的是砧板的刀声、不给音量音调、在方块的角上。"""
    _pie(KNIFE)
    world.soundArgs[:] = []
    _click()
    call, = world.soundArgs
    assert (call["soundName"], call["pos"], call["volume"], call["pitch"]) == ("dig.cloth", (1.5, 64.5, 1.5), 0.8, 0.8), call


def testCuttingTheLastSliceRemovesThePie():
    _pie(KNIFE, blockName="arris:sweet_berry_cheesecake", eaten=3.0)
    _click()
    assert world.blockName(*POS) == "minecraft:air"
    assert world.spawnedNames() == [("arris:sweet_berry_cheesecake_slice", 1)]


def testThePumpkinPieIsEatenAndCutLikeTheOtherPies():
    # JE 1.3 的南瓜派方块也是 PieBlock：吃一口是一片 pumpkin_pie_slice（营养 3、饱和度 0.3、速度 I 30 秒），拿刀切下的也是它
    _pie(None, blockName="arris:pumpkin_pie")
    _click()
    assert world.blocks[(0,) + POS]["data"]["blockStatus"] == 1.0 and world.players["p1"]["hunger"] == 13
    assert world.entities["p1"]["effects"] == [("speed", 30, 0)]
    _pie(KNIFE, blockName="arris:pumpkin_pie", eaten=3.0)
    _click()
    assert world.blockName(*POS) == "minecraft:air" and world.spawnedNames() == [("arris:pumpkin_pie_slice", 1)]


def _crumbs():
    return [data for target, endpoint, data in world.calls if endpoint == "PlayBlockCrumbs" and target == "*"]


def _crumbsAre(burst, at, count, texture):
    """一阵碎屑（Shared/Rules/BlockCrumbs）：起点、个数、散布 0.1、颜色是 JE 那块方块粒子贴图的颜色（Shared/Data/CrumbColors）。"""
    colors = fdtest.load("Shared.Data.CrumbColors").CrumbColors
    return burst == {"at": at, "count": count, "spread": 0.1, "color": colors[texture], "dimensionId": 0}


def testServingAPortionThrowsThreeCrumbsOfTheFeastFromTheBlockCentre():
    """JE FeastBlock.takeServing（java:129-131）：sendParticles(BLOCK(state), x + 0.5, y + 0.5, z + 0.5, 3, 0.1, 0.1, 0.1, 0.001)，state 是盛之前那一级
    （对照表 B-209）。原来没有碎屑。"""
    _setUp(blockName="arris:roast_chicken_block_stage1")
    _click()
    burst, = _crumbs()
    assert _crumbsAre(burst, (1.5, 64.5, 1.5), 3, "roast_chicken"), burst
    _setUp(blockName="arris:stuffed_pumpkin_block_stage3")         # 最后一份：方块没了也照样飞（JE 先 destroyBlock 再 sendParticles）
    _click()
    burst, = _crumbs()
    assert world.blockName(*POS) == "minecraft:air" and _crumbsAre(burst, (1.5, 64.5, 1.5), 3, "stuffed_pumpkin_bottom"), burst


def testTheRiceRollMedleyAndTheEmptyPlateThrowNoCrumbs():
    """JE：RiceRollMedleyBlock 传 hasServingParticles 假；空盘（servings == 0）是 destroyBlock，不走 sendParticles。没碗盛不了的也不飞。"""
    for hand, blockName in ((None, "arris:rice_roll_medley_block_stage0"), (None, "arris:roast_chicken_block_leftover"),
                            (None, "arris:shepherds_pie_block_stage0")):
        _setUp(hand=hand, blockName=blockName)
        _click()
        assert _crumbs() == [], blockName


def testEatingABiteThrowsThreeCrumbsOfThePie():
    """JE PieBlock.consumeBite（java:149-151）：(x + 0.5, y + 0.3, z + 0.5)，3 颗，散 0.1（对照表 B-235）。原来没有碎屑。"""
    _pie(None, blockName="arris:chocolate_pie")
    _click()
    burst, = _crumbs()
    assert _crumbsAre(burst, (1.5, 64.3, 1.5), 3, "chocolate_pie_top"), burst


def testCuttingASliceThrowsThreeCrumbsOfThePie():
    """JE PieBlock.cutSlice（java:171-173）：同一个地方、3 颗、散 0.1（对照表 B-238）；最后一块切完方块没了也照样飞。原来没有碎屑。"""
    _pie(KNIFE, blockName="arris:apple_pie", eaten=3.0)
    _click()
    burst, = _crumbs()
    assert world.blockName(*POS) == "minecraft:air" and _crumbsAre(burst, (1.5, 64.3, 1.5), 3, "apple_pie_top"), burst


def testAFullPlayerThrowsNoCrumbs():
    _pie(None)
    world.players["p1"]["hunger"] = 20
    _click()
    assert _crumbs() == []


def testAPieWithoutASliceItemIsStillEatenWithAKnife():
    # 下游追加的派（pieList 里有、切片表里没有）：拿刀也只能吃
    FoodBlocks.pieList.append("test:custom_pie")
    try:
        _pie(KNIFE, blockName="test:custom_pie")
        Registry.registerHandler("ServerBlockUseEvent", match=FoodBlocks.pieList)(FoodBlocks.OnEatPie)
        _click()
        assert world.spawned == [] and world.players["p1"]["hunger"] == 13
    finally:
        FoodBlocks.pieList.remove("test:custom_pie")


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
