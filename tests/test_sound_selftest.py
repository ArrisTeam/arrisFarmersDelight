# -*- coding: utf-8 -*-
# runner: both
"""声音批的游戏内自检（Server/Debug/McdkSoundTest）离线跑一遍：不是测声音本身（那在各处的离线测试里），是保证自检代码没有拼写错误、
套在 Fx.Call 上的记录装得上也撤得掉、场地摆得上也换得回去、判定和文件头写的对得上、橱柜照官方文档分两步放（先空气、延后再放，放好了下一步才去点）、
还原时换方块掉出来的东西也删掉。真的触发（PlayerUseItemToPos、StoveFire 的入口、SetBlockNew 放煎锅）要在游戏里跑：这里把触发换成"照 JE 的数放一声"，
看判定认不认；再换成数不对的，看判定拦不拦。
"""
from __future__ import print_function

import sys

import fakeengine
import fdtest
import undokit
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)                                             # ItemPosType 这些导入时取的东西
sys.modules[fakeengine.ENGINE_MODULE].IsLiving = lambda entityId: False      # Server/Stove 导入时取
_baseGame, _baseEffect = world._Game, world._Effect
removed = []


def _game(target):
    methods = dict(_baseGame(target))
    methods["GetEntitiesInSquareArea"] = lambda entityId, start, end, dim=0: []
    return methods


def _effect(target):
    methods = dict(_baseEffect(target))
    methods["RemoveEffectFromEntity"] = lambda name: removed.append((target, name)) or True
    return methods


world._Game, world._Effect = _game, _effect
Fx = fdtest.load("Server.Helpers.Fx")
Mix = fdtest.load("Shared.Rules.SoundMix")
T = fdtest.load("Server.Debug.McdkSoundTest")
Undo = fdtest.load("Server.Debug.SceneUndo")
APPLE = {"newItemName": "minecraft:apple", "newAuxValue": 0, "count": 3}


def _setUp():
    world.reset()
    world.blocks.clear()
    world.players.clear()
    world.entities.clear()
    del removed[:]
    world.addPlayer("p1", hand=dict(APPLE), pos=(10.5, 64.0, 20.5))      # 橱柜那一格在 (13, 64, 29)：原来摆着草丛
    world.setBlock(13, 63, 29, "minecraft:grass_block")
    world.setBlock(13, 64, 29, "minecraft:tall_grass")


def _playing(scale=1.0):
    """顶替 _trigger：在这一格的中心照期望的数（音调取范围的下限）经 Fx 放一声；scale 不是 1 时音量故意放错。期望是 JE 听到的，
    交给 Fx 的是 JE 调用给的：除掉 JE 采样自带的那一份（SoundMix.JAVA_SAMPLES；只有挂灯放置声的音调 1.1）。"""
    def trigger(playerId, case, pos, dim):
        for name, volume, pitch in case[5]:
            javaVolume, javaPitch = Mix.JAVA_SAMPLES.get(name, (1.0, 1.0))
            heard = pitch[0] if isinstance(pitch, tuple) else pitch
            Fx.ToAllPlayerPlaySound(dim, T._center(pos), name, volume * scale / javaVolume, heard / javaPitch)
        return True
    return trigger


def _run(trigger):
    """start -> （橱柜的定时器）-> trigger -> collect；返回 (start 的, collect 的, trigger 之后记录装上了没有, collect 之后撤掉了没有)。"""
    original, call = T._trigger, Fx.Call
    T._trigger = trigger
    try:
        started = T.mcdk_test_sound_start()
        world.runTimers()
        T.mcdk_test_sound_trigger()
        recording = Fx.Call is not call
        collected = T.mcdk_test_sound_collect()
    finally:
        T._trigger = original
    return started, collected, recording, Fx.Call is call


def testWhatJavaWouldPlayPassesAndEverythingIsPutBack():
    _setUp()
    started, collected, recording, restored = _run(_playing())
    assert started["ok"] and collected["ok"] and collected["not_restored"] == [], (started, collected)
    assert recording and restored, "start 套上记录、collect 撤掉"
    assert sorted(collected["cases"]) == sorted(case[0] for case in T.CASES) and collected["elsewhere"] == []
    gate = collected["cases"]["gate"]
    assert [heard[0] for heard in gate["heard"]] == ["leashknot.break", "leashknot.place"]
    skillet = collected["cases"]["skillet"]["heard"][0]
    assert skillet[0] == "block.lantern.place" and abs(skillet[2] - 0.88) < 1e-6, "听到的 = 交给引擎的 0.8 × 原版挂灯放置声自带的 1.1（JE 也是 0.8 × 1.1）"
    assert world.blockName(13, 63, 29) == "minecraft:grass_block" and world.blockName(13, 64, 29) == "minecraft:tall_grass", "场地换回去了"
    assert world.players["p1"]["hand"] == APPLE and ("p1", "speed") in removed


def testAWrongVolumeOrNothingSentFails():
    _setUp()
    started, collected, _recording, _restored = _run(_playing(scale=0.5))
    assert not collected["ok"] and not any(case["ok"] for case in collected["cases"].values() if case["expect"]), collected
    assert collected["cases"]["cabinet"]["expect"] == [], "右键橱柜本身不响（开门 / 关门声按人头放，Server/CabinetDoors）：期望空的那一项怎么都算对"
    _setUp()
    started, collected, _recording, _restored = _run(lambda playerId, case, pos, dim: None)
    assert not collected["ok"] and all(case["sent"] == [] for case in collected["cases"].values())


def testAnItemDroppedWhileTheBlocksArePutBackIsRemovedToo():
    """换回原来的方块时，煎锅那一格的 BlockRemoveServerEvent 会掉一把新煎锅（Server/Skillet.OnSkilletRemove -> SkilletItem.dropStored，
    这一口是 SetBlockNew 放的、没存过那件煎锅）：先换方块、再删这一排上新掉的东西，不然那把煎锅留在地上。"""
    _setUp()
    baseInfo, baseGame = world._BlockInfo, world._Game

    def blockInfo(target):
        methods = dict(baseInfo(target))
        setBlockNew = methods["SetBlockNew"]

        def replacing(pos, blockDict, handling=0, dim=0, *rest):
            if world.blockName(pos[0], pos[1], pos[2], dim) == "arris:skillet" and blockDict["name"] != "arris:skillet":
                world.addEntity("drop%d" % len(world.entities), "minecraft:item")
            return setBlockNew(pos, blockDict, handling, dim, *rest)
        methods["SetBlockNew"] = replacing
        return methods

    def game(target):
        methods = dict(baseGame(target))
        methods["GetEntitiesInSquareArea"] = lambda entityId, start, end, dim=0: sorted(
            entityId for entityId, entity in world.entities.items() if entity["type"] == "minecraft:item")
        return methods

    def placing(playerId, case, pos, dim):
        if case[4][0] == "place":
            T._set(pos, case[4][1], dim)
        return _playing()(playerId, case, pos, dim)

    world._BlockInfo, world._Game = blockInfo, game
    try:
        _started, collected, _recording, _restored = _run(placing)
    finally:
        world._BlockInfo, world._Game = baseInfo, baseGame
    drops = sorted(entityId for entityId, entity in world.entities.items() if entity["type"] == "minecraft:item")
    assert collected["ok"] and drops and all(entityId in world.destroyed for entityId in drops), (drops, world.destroyed)


def testTheCabinetIsPlacedAfterTheAirAndUsedOnlyInALaterStep():
    """官方文档：自定义箱子（netease:block_chest）用 SetBlockNew 放要先放空气、延后再放；PlayerUseItemToPos 去开刚放下的箱子，客户端还没有这个方块，
    服务端和客户端会不同步（之后别的容器、背包都打不开了）。所以 start 只把橱柜那一格清成空气、定时放橱柜，trigger 那一步才去点它；
    定时器还没走、橱柜还没摆上时 trigger 不触发任何东西。"""
    _setUp()
    triggered = []
    original = T._trigger
    T._trigger = lambda playerId, case, pos, dim: triggered.append(case[0])
    try:
        started = T.mcdk_test_sound_start()
        cabinet = T._run["sound"]["cells"]["cabinet"]
        assert started["ok"] and world.blockName(*cabinet) == "minecraft:air" and world.timers, started
        early = T.mcdk_test_sound_trigger()
        assert early["ok"] is False and early["missing"] and triggered == [], early
        world.runTimers()
        assert world.blockName(*cabinet) == "arris:oak_cabinet"
        later = T.mcdk_test_sound_trigger()
        assert sorted(triggered) == sorted(case[0] for case in T.CASES) and "cases" in later
        again = T.mcdk_test_sound_trigger()
        assert again["ok"] is False and len(triggered) == len(T.CASES), "只触发一次"
    finally:
        T._trigger = original
        T.mcdk_test_sound_collect()
    assert world.blockName(*cabinet) == "minecraft:tall_grass", "还原"


def testAMissingSceneIsReportedAndNothingIsTriggered():
    """进世界头几秒、离玩家太远时 SetBlockNew 悄悄失败（实机）：start 报出没摆上的格子，不触发、不留记录。"""
    _setUp()
    original = world._BlockInfo

    def failing(target):
        methods = dict(original(target))
        methods["SetBlockNew"] = lambda *args: False
        return methods

    world._BlockInfo = failing
    try:
        result = T.mcdk_test_sound_start()
    finally:
        world._BlockInfo = original
    assert result["ok"] is False and result["missing"] and "sound" not in T._run and result["not_restored"] == [], result


def testTheSceneIsPutBackByBlockStates():
    """场地里每一格原来是置了 update_bit 的橡木树叶（undokit.Watch 在自检记下它之前换上）：collect 以后按方块状态放回（SceneUndo），
    名字、方块状态都一样——按 (名字, aux) 放回会写成别的树叶。"""
    _setUp()
    watch = undokit.Watch(Undo, undokit.fakeWorld(world))
    try:
        _run(_playing())
    finally:
        watch.close()
    assert watch.cells and not watch.wrong(), watch.wrong()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
