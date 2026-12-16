# -*- coding: utf-8 -*-
# runner: both
"""炉灶上面那格算不算盖住的游戏内自检（Server/Debug/McdkStoveCoverTest：start 摆一排点着的炉灶、上面各摆一样东西，collect 核对、还原）离线跑一遍：
不是测判断本身（那在 test_stove_cover.py），是保证自检认得出"摆上去的东西没了、这一项量不了"。2026-12-09 主会话实机：火、一层雪摆在点着的炉灶上
立刻就没了（collect 读回是空气），这两项被判成没过，顶上的 ok 跟着假；别的 11 项都过了。
假引擎：GetBlockClip 给的是那次实机读回来的盒子（相对那一格，下面 MEASURED）；炉灶不会自己 tick，collect 之前照炉灶的规矩把盖住了的那几座的牛肉丢掉
（真的 Server/Stove.covered 判），火和雪那两格换成空气。
"""
from __future__ import print_function

import sys

import fakeengine
import fdtest
import undokit
import skilletkit

world = fakeengine.install()
skilletkit.extend(world)
sys.modules[fakeengine.ENGINE_MODULE].IsLiving = lambda entityId: False      # Server/Stove 导入时取
STATES = {"minecraft:smooth_stone_slab": {"minecraft:vertical_half": "bottom"},
          "minecraft:trapdoor": {"direction": 0, "open_bit": False, "upside_down_bit": False}}
# 2026-12-09 实机 GetBlockClip 读回来的盒子（相对那一格）
MEASURED = {"bottom_slab": (0.0, 0.0, 0.0, 1.0, 0.5, 1.0), "carpet": (0.0, 0.0, 0.0, 1.0, 0.0625, 1.0),
            "pot": (0.125, 0.0, 0.125, 0.875, 0.625, 0.875), "rail": (0.0, 0.0, 0.0, 1.0, 0.0625, 1.0),
            "structure_void": (0.0, 0.0, 0.0, 1.0, 1.0, 1.0), "top_slab": (0.0, 0.5, 0.0, 1.0, 1.0, 1.0),
            "torch": (0.40000152587890625, 0.0, 0.39999961853027344, 0.5999984741210938, 0.5999984741210938, 0.6000003814697266),
            "trapdoor_bottom": (0.0005035400390625, 0.0005035400390625, 0.000499725341796875, 0.9994964599609375, 0.18250274658203125, 0.9995002746582031),
            "trapdoor_open": (0.0005035400390625, 0.0005035400390625, 0.000499725341796875, 0.18250274658203125, 0.9994964599609375, 0.9995002746582031),
            "trapdoor_top": (0.0005035400390625, 0.8174972534179688, 0.000499725341796875, 0.9994964599609375, 0.9994964599609375, 0.9995002746582031)}
CLIPS = {}                                   # 世界里的格子 -> 相对的盒子


def _install():
    baseBlockInfo, baseGame = world._BlockInfo, world._Game

    def _BlockInfo(target):
        methods = dict(baseBlockInfo(target))

        def setBlockNew(pos, blockDict, handling=0, dim=fakeengine.DIMENSION, *rest):
            name = blockDict["name"]
            data = skilletkit.EngineData() if name == "arris:stove" else None
            world.blocks[(dim,) + tuple(pos)] = {"name": name, "aux": blockDict.get("aux", 0), "states": dict(STATES.get(name, {})), "data": data}
            return True

        def getClip(pos, dim=fakeengine.DIMENSION):
            box = CLIPS.get(tuple(pos)) if world.blockName(pos[0], pos[1], pos[2], dim) != "minecraft:air" else None
            if box is None:
                return {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0]}
            return {"min": [pos[axis] + box[axis] for axis in range(3)], "max": [pos[axis] + box[3 + axis] for axis in range(3)]}

        methods.update(SetBlockNew=setBlockNew, GetBlockClip=getClip)
        return methods

    def _Game(target):
        methods = dict(baseGame(target))
        methods["GetEntitiesInSquareArea"] = lambda entityId, start, end, dim=0: []
        return methods

    world._BlockInfo, world._Game = _BlockInfo, _Game


_install()
Stove = fdtest.load("Server.Stove")
T = fdtest.load("Server.Debug.McdkStoveCoverTest")
Undo = fdtest.load("Server.Debug.SceneUndo")


def _start(gone=("fire", "snow")):
    world.reset()
    T._run.clear()
    CLIPS.clear()
    world.addPlayer("p1", pos=(0.5, 64.0, 0.5))
    started = T.mcdk_test_stove_cover_start()
    assert started["ok"], started
    for label, stove in started["stoves"].items():
        above = (stove[0], stove[1] + 1, stove[2])
        CLIPS[above] = MEASURED.get(label)
        if label in gone:
            world.blocks.pop((0,) + above, None)               # 摆上去立刻就没了（2026-12-09 实机）
    for label, stove in started["stoves"].items():
        if Stove.covered(0, stove):                              # 炉灶每 0.25 秒查一次：盖住了就把东西丢出来
            world.blocks[(0,) + tuple(stove)]["data"]["0"] = {"itemDict": None, "cookTimer": Stove.COOK_TIMER}
    return started


def testWhatCouldNotStayOnTheStoveIsSkippedAndTheRestDecides():
    _start()
    collected = T.mcdk_test_stove_cover_collect()
    assert collected["skipped"] == ["fire", "snow"] and collected["not_restored"] == [], (collected["skipped"], collected["not_restored"])
    assert collected["ok"], dict((label, row) for label, row in collected["cases"].items() if not row["ok"])
    fire = collected["cases"]["fire"]
    assert fire["ok"] is None and "摆不上" in fire["skipped"] and "minecraft:air" in fire["skipped"]
    assert collected["cases"]["top_slab"]["ok"] and not collected["cases"]["top_slab"]["covered"]
    assert collected["cases"]["bottom_slab"]["ok"] and collected["cases"]["bottom_slab"]["covered"]
    assert all(block["name"] == "minecraft:air" for block in world.blocks.values()), "场地还原成原来的空气"


def testAPlacedBlockThatStaysIsStillJudged():
    _start(gone=("snow",))
    collected = T.mcdk_test_stove_cover_collect()
    assert collected["skipped"] == ["snow"] and collected["cases"]["fire"]["ok"] is not None, collected["cases"]["fire"]


def testTheSceneIsPutBackByBlockStates():
    """场地里每一格原来是置了 update_bit 的橡木树叶（undokit.Watch 在自检记下它之前换上）：collect 以后按方块状态放回（SceneUndo），
    名字、方块状态都一样——按 (名字, aux) 放回会写成别的树叶。"""
    watch = undokit.Watch(Undo, undokit.fakeWorld(world))
    try:
        _start()
        T.mcdk_test_stove_cover_collect()
    finally:
        watch.close()
    assert watch.cells and not watch.wrong(), watch.wrong()


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
