# -*- coding: utf-8 -*-
# runner: both
"""干耕地上的作物（Server/FarmlandKeep.py + Server/Crops.py 的 OnCropNeighborChanged），对照 JE（Forge 的 FarmBlock：湿度到 0 时上面有作物就保持耕地；
被生物踩坏照样变泥土，作物跟着掉）。

假引擎照 2026-12-07 实机量到的先后：引擎先把耕地换成泥土、给上面的作物发 BlockNeighborChangedServerEvent（fromBlockName 耕地、toBlockName 泥土，
fromBlockAuxValue 是耕地原来的湿度），同一趟里随后发 FarmBlockToDirtBlockServerEvent（dimension / setBlockType / x / y / z）；指令、接口改的不发它。
setBlockType（2026-12-09 实机）：玩家踩坏 0（MAN_MADE）；生物踩坏、自然干掉都是 1（NATURE）。生物踩的分开靠两条（Shared/Rules/FarmlandTrample）：
耕地原来湿的（fromBlockAuxValue 不是 0：实机湿耕地被踩是 7 / 6）一定是踩的；干的看事件那一刻上面那一格里有没有刚落地的生物
（脚在耕地顶面、竖直速度正好 0.0；一直站着的是 -0.078）。定时器（AddTimer 0 秒）在这一趟之后才跑（farmengine 的 runTimers）。
"""
from __future__ import print_function

import fdtest
import farmengine

LEVEL = farmengine.Level()
farmengine.install(LEVEL)

Registry = fdtest.load("Server.EventRegistry")
Crops = fdtest.load("Server.Crops")
FarmlandKeep = fdtest.load("Server.FarmlandKeep")
Farming = fdtest.load("Shared.Data.Farming")

FARMLAND, DIRT, AIR = "minecraft:farmland", "minecraft:dirt", "minecraft:air"
CABBAGE, ONION, TOMATO = "arris:cabbages_stage3", "arris:onions_stage1", "arris:budding_tomatoes_stage5"
GROUND, CROP = (4, 63, -2), (4, 64, -2)
NATURE, PLAYER_TRAMPLED, API = 1, 0, 2         # setBlockType：1 自然干掉和生物踩坏、0 玩家踩坏、2 接口
ON_TOP = (4.5, 63.9375, -1.5)                  # 站在 GROUND 那一格耕地顶面上的脚（实机读到 y + 0.938）
LANDED, STANDING = (0.0, 0.0, 0.0), (0.0, -0.078, 0.0)


def _fresh(crop=CABBAGE, dim=0):
    LEVEL.__init__()
    LEVEL.put(GROUND, FARMLAND, dim, moisturized_amount=0).put(CROP, crop, dim)
    return LEVEL


def _turnToDirt(level, crop=CABBAGE, cropPos=CROP, dim=0, toName=DIRT, moisture=0):
    """引擎把作物脚下的耕地（原来的湿度 moisture）换掉，给上面的作物发邻居事件。"""
    below = (cropPos[0], cropPos[1] - 1, cropPos[2])
    level.put(below, toName, dim)
    args = {"blockName": crop, "auxValue": 0, "posX": cropPos[0], "posY": cropPos[1], "posZ": cropPos[2], "dimensionId": dim,
            "neighborPosX": below[0], "neighborPosY": below[1], "neighborPosZ": below[2],
            "fromBlockName": FARMLAND, "fromBlockAuxValue": moisture, "toBlockName": toName, "toAuxValue": 0}
    Registry.dispatch("BlockNeighborChangedServerEvent", args, crop)


def _farmEvent(pos, reason, dim=0):
    args = {"dimension": dim, "x": pos[0], "y": pos[1], "z": pos[2], "setBlockType": reason}
    Registry.dispatch("FarmBlockToDirtBlockServerEvent", args)


def _dropped(level, pos=CROP, dim=0):
    """作物那一格有没有被打掉（带掉落：SetBlockNew 空气、旧方块处理 1）。"""
    return (tuple(pos), AIR, dim, 1, True) in level.setCalls


def testADriedOutFarmlandUnderACropComesBackAndTheCropStays():
    level = _fresh()
    _turnToDirt(level)
    assert level.nameAt(CROP) == CABBAGE and not level.setCalls, "邻居事件里不拆"
    assert FarmlandKeep.waiting() == 1
    _farmEvent(GROUND, NATURE)
    assert level.nameAt(GROUND) == FARMLAND and level.nameAt(CROP) == CABBAGE
    assert level.placed == [(GROUND, {"name": FARMLAND, "aux": 0}, 0)], "放回去的是干的耕地（aux 0）"
    level.runTimers()
    assert level.nameAt(CROP) == CABBAGE and not _dropped(level) and FarmlandKeep.waiting() == 0


def testAFarmlandTrampledByAPlayerStillDropsTheCrop():
    # JE 里踩坏耕地时作物跟着掉：这条路不变。玩家踩的事件是 0（2026-12-09 实机，三次都是 0）
    level = _fresh()
    _turnToDirt(level)
    _farmEvent(GROUND, PLAYER_TRAMPLED)
    assert _dropped(level) and level.nameAt(CROP) == AIR and level.nameAt(GROUND) == DIRT
    calls = len(level.setCalls)
    level.runTimers()
    assert len(level.setCalls) == calls and FarmlandKeep.waiting() == 0


def testAWetFarmlandTurningToDirtWasTrampledAndDropsTheCropAtOnce():
    # 自然干掉只发生在湿度已经是 0 的耕地上；2026-12-09 实机湿耕地被猪踩时邻居事件的 fromBlockAuxValue 是 7 / 6，随后的事件是 1
    for moisture in (7, 6, 1):
        level = _fresh()
        _turnToDirt(level, moisture=moisture)
        assert _dropped(level) and level.nameAt(CROP) == AIR, moisture
        assert FarmlandKeep.waiting() == 0 and not level.timers, moisture
        _farmEvent(GROUND, NATURE)                                 # 没有记录：不放回耕地
        assert level.nameAt(GROUND) == DIRT, moisture


def testADryFarmlandUnderACreatureThatJustLandedWasTrampled():
    # 2026-12-09 实机：猪摔在干耕地上踩坏，事件是 1，那一刻那只猪脚在耕地顶面、竖直速度正好 0.0
    level = _fresh()
    level.addActor("minecraft:pig", ON_TOP, motion=LANDED)
    _turnToDirt(level)
    assert FarmlandKeep.waiting() == 1, "干的：先等事件"
    _farmEvent(GROUND, NATURE)
    assert _dropped(level) and level.nameAt(CROP) == AIR and level.nameAt(GROUND) == DIRT
    level.runTimers()
    assert FarmlandKeep.waiting() == 0


def testADryFarmlandUnderAStandingCreatureDriedOut():
    # 一直站在耕地上的猪竖直速度是 -0.078（实机样本都是这个数）：耕地是自己干掉的，放回去、作物留着
    level = _fresh()
    level.addActor("minecraft:pig", ON_TOP, motion=STANDING)
    level.addActor("minecraft:cow", (4.5, 63.94, -1.5), motion=STANDING)
    _turnToDirt(level)
    _farmEvent(GROUND, NATURE)
    assert level.nameAt(GROUND) == FARMLAND and level.nameAt(CROP) == CABBAGE and not _dropped(level)


def testItemsOrbsAndPlayersOnTheFarmlandDoNotCountAsALanding():
    # JE 只有 LivingEntity 踩得坏耕地（Entity.canTrample）；玩家踩的事件是 0，事件是 1 时上面的玩家不是踩它的那个
    for identifier, living in (("minecraft:item", False), ("minecraft:xp_orb", False), ("minecraft:player", True)):
        level = _fresh()
        level.addActor(identifier, ON_TOP, motion=LANDED, living=living)
        _turnToDirt(level)
        _farmEvent(GROUND, NATURE)
        assert level.nameAt(GROUND) == FARMLAND and level.nameAt(CROP) == CABBAGE, identifier


def testALandingOnAnotherCellOrHighAboveDoesNotCount():
    for pos in ((5.5, 63.9375, -1.5), (4.5, 65.5, -1.5), (4.5, 63.9375, -1.5)):
        level = _fresh()
        level.addActor("minecraft:pig", pos, motion=LANDED, dim=1 if pos == ON_TOP else 0)
        _turnToDirt(level)
        _farmEvent(GROUND, NATURE)
        assert level.nameAt(GROUND) == FARMLAND and level.nameAt(CROP) == CABBAGE, pos


def testOtherReasonsDropTheCrop():
    for reason in (API, 3):
        level = _fresh()
        _turnToDirt(level)
        _farmEvent(GROUND, reason)
        assert _dropped(level) and level.nameAt(GROUND) == DIRT, reason


def testDirtFromACommandDropsTheCropOnTheNextTick():
    # 指令、接口把耕地改成泥土不发 FarmBlockToDirtBlockServerEvent：这一趟里不拆，下一刻（0 秒的定时器）拆
    level = _fresh()
    _turnToDirt(level)
    assert level.nameAt(CROP) == CABBAGE and len(level.timers) == 1 and level.timers[0][0] == 0.0
    level.runTimers()
    assert _dropped(level) and level.nameAt(CROP) == AIR and FarmlandKeep.waiting() == 0


def testTheRecordLivesOnlyUntilTheNextTick():
    level = _fresh()
    _turnToDirt(level)
    level.runTimers()
    calls = len(level.setCalls)
    _farmEvent(GROUND, NATURE)                                  # 晚来的事件：记录已经没了，什么都不做
    assert len(level.setCalls) == calls and level.nameAt(GROUND) == DIRT


def testTheTimerLeavesTheCellAloneWhenItChangedMeanwhile():
    level = _fresh()
    _turnToDirt(level)
    level.put(GROUND, FARMLAND)                                    # 别的东西已经把耕地放回去了
    level.runTimers()
    assert not _dropped(level) and level.nameAt(CROP) == CABBAGE
    level = _fresh()
    _turnToDirt(level)
    level.put(CROP, "minecraft:stone")                             # 作物那一格已经换成了别的方块：不拆它
    level.runTimers()
    assert not _dropped(level) and level.nameAt(CROP) == "minecraft:stone"


def testAFarmEventWithoutARecordIsIgnored():
    # 原版小麦下面的耕地被踩坏：没有记录，不动
    level = _fresh(crop="minecraft:wheat")
    level.put(GROUND, DIRT)
    _farmEvent(GROUND, PLAYER_TRAMPLED)
    _farmEvent(GROUND, NATURE)
    assert not level.setCalls and level.nameAt(GROUND) == DIRT


def testEveryCropOnFarmlandWaits():
    # 卷心菜、洋葱、番茄苗 / 地上的番茄、下游登记的作物都在原版耕地上种
    Farming.cropsDict["test:corn0"] = ""
    try:
        for crop in (CABBAGE, ONION, TOMATO, "arris:budding_tomatoes_stage1", "test:corn0"):
            level = _fresh(crop)
            _turnToDirt(level, crop)
            assert level.nameAt(CROP) == crop, crop
            _farmEvent(GROUND, NATURE)
            level.runTimers()
            assert level.nameAt(GROUND) == FARMLAND and level.nameAt(CROP) == crop, crop
    finally:
        del Farming.cropsDict["test:corn0"]


def testOtherGroundChangesStillDropAtOnce():
    for toName in (AIR, "minecraft:stone", "minecraft:sand"):
        level = _fresh()
        _turnToDirt(level, toName=toName)
        assert _dropped(level) and level.nameAt(CROP) == AIR, toName
        assert FarmlandKeep.waiting() == 0 and not level.timers, toName


def testRiceOnDirtIsUntouched():
    # 稻苗本来就站得住泥土（JE 的 #minecraft:dirt）：不用等
    level = _fresh(crop="arris:rice_stage2")
    _turnToDirt(level, crop="arris:rice_stage2")
    assert level.nameAt(CROP) == "arris:rice_stage2" and not level.timers and FarmlandKeep.waiting() == 0


def testCropsInTwoCellsAndTwoDimensionsAreKeptApart():
    level = _fresh()
    other = (5, 64, -2)
    level.put((5, 63, -2), FARMLAND).put(other, ONION)
    level.put(GROUND, FARMLAND, 1).put(CROP, CABBAGE, 1)
    _turnToDirt(level)
    _turnToDirt(level, ONION, other)
    _turnToDirt(level, dim=1)
    assert FarmlandKeep.waiting() == 3
    _farmEvent(GROUND, NATURE)
    _farmEvent((5, 63, -2), PLAYER_TRAMPLED)
    level.runTimers()                                              # 维度 1 那一格没等来事件：下一刻拆
    assert level.nameAt(GROUND) == FARMLAND and level.nameAt(CROP) == CABBAGE
    assert _dropped(level, other) and _dropped(level, CROP, 1)
    assert FarmlandKeep.waiting() == 0


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
