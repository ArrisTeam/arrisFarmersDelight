# -*- coding: utf-8 -*-
# runner: both
"""自检摆场景前记下、收的时候放回原来的方块（Server/Debug/SceneUndo.py；GrowthScene、CabinetScene、McdkSelfTest 用它）。

- 按方块名 + 方块状态记、按方块状态放回，不按 aux：树叶置了 update_bit 以后 GetBlockNew 读回 aux 1，按 (名字, aux) 写回去成了深色橡木树叶
  （2026-12-17 核对员在农夫暇事的 SceneUndo 上实测）。放回时 SetBlockNew 只给方块名（aux 0），状态再用 SetBlockStates 写；
- 放完读回核对：往本来就是空气的格子写空气 SetBlockNew 返回 False（实机），读回来是空气就算放回了；真没写上的列出来；
- 倒着放回（摆的先后反过来：先上面的东西，再地面）；
- 泡在水里的方块写成空气，液体层那格水冒上来，再写一遍；原来就是水的格子照样放回水。
"""
from __future__ import print_function

import fakeengine
import fdtest

world = fakeengine.install()
Undo = fdtest.load("Server.Debug.SceneUndo")
_baseBlockInfo = world._BlockInfo
WRITES = []
REFUSE = set()
WET = set()                      # 这些格子的方块泡在水里：写成空气，液体层那格水冒上来


def _blockInfo(target):
    """SetBlockNew 照实机：往空气格写空气返回 False（世界不变）；REFUSE 里的格子写不上（区块没加载、离玩家太远）；记下每次给的 aux。"""
    methods = dict(_baseBlockInfo(target))
    base = methods["SetBlockNew"]

    def setBlockNew(pos, blockDict, handling=0, dim=fakeengine.DIMENSION, *rest):
        WRITES.append((tuple(pos), blockDict["name"], blockDict.get("aux")))
        if tuple(pos) in REFUSE:
            return False
        if blockDict["name"] == Undo.AIR and world.blockName(pos[0], pos[1], pos[2], dim) == Undo.AIR:
            return False
        if blockDict["name"] == Undo.AIR and tuple(pos) in WET:
            WET.discard(tuple(pos))
            return base(pos, {"name": "minecraft:water", "aux": 0}, handling, dim, *rest)
        return base(pos, blockDict, handling, dim, *rest)

    methods["SetBlockNew"] = setBlockNew
    return methods


world._BlockInfo = _blockInfo
LEAVES = {"persistent_bit": False, "update_bit": True}


def _reset():
    world.blocks.clear()
    del WRITES[:]
    REFUSE.clear()
    WET.clear()


def testTheWaterLeftByABlockThatStoodInWaterIsTakenAwayToo():
    _reset()
    world.setBlock(6, 64, 5, "minecraft:water")
    saved = [((5, 64, 5), Undo.snapshot((5, 64, 5), 0)), ((6, 64, 5), Undo.snapshot((6, 64, 5), 0))]
    for x in (5, 6):
        world.setBlock(x, 64, 5, "arris:rice_stage0")
        WET.add((x, 64, 5))
    assert Undo.restore(saved, 0) == []
    assert world.blockName(5, 64, 5) == Undo.AIR and world.blockName(6, 64, 5) == "minecraft:water"


def testLeavesWithTheUpdateBitComeBackByTheirStatesNotByTheAuxTheyReadAs():
    _reset()
    world.setBlock(1, 64, 1, "minecraft:oak_leaves", states=dict(LEAVES), aux=1)     # 实机读回的 aux 1：按它写回去是另一种树叶
    saved = [((1, 64, 1), Undo.snapshot((1, 64, 1), 0))]
    assert saved[0][1] == {"name": "minecraft:oak_leaves", "states": LEAVES, "aux": 1}
    world.setBlock(1, 64, 1, "minecraft:stone")
    assert Undo.restore(saved, 0) == []
    assert world.blockName(1, 64, 1) == "minecraft:oak_leaves" and world.blocks[(0, 1, 64, 1)]["states"] == LEAVES
    assert WRITES == [((1, 64, 1), "minecraft:oak_leaves", 0)], "放回只给方块名（aux 0），状态另写"


def testWritingAirIntoAirIsNotAFailureButAWriteThatDidNotLandIs():
    _reset()
    world.setBlock(2, 63, 2, "minecraft:dirt")
    saved = [((2, 64, 2), Undo.snapshot((2, 64, 2), 0)), ((2, 63, 2), Undo.snapshot((2, 63, 2), 0))]   # 上面一格原来是空气
    world.setBlock(2, 63, 2, "minecraft:stone")
    REFUSE.add((2, 63, 2))
    failed = Undo.restore(saved, 0)
    assert failed == [[[2, 63, 2], "minecraft:dirt", "minecraft:stone"]], failed
    assert WRITES[0] == ((2, 63, 2), "minecraft:dirt", 0) and WRITES[1][:2] == ((2, 64, 2), Undo.AIR), "倒着放：先地面那条（后记的）"
    REFUSE.clear()
    assert Undo.restore(saved, 0) == [] and world.blockName(2, 63, 2) == "minecraft:dirt", "空气写进空气（返回 False）不算没放回"


def testABlockWithoutStatesIsJustPutBack():
    _reset()
    saved = [((3, 64, 3), Undo.snapshot((3, 64, 3), 0))]
    assert saved[0][1] == {"name": Undo.AIR, "states": {}, "aux": 0}
    world.setBlock(3, 64, 3, "arris:cooking_pot", states={"arris:support": "none"})
    assert Undo.restore(saved, 0) == [] and world.blockName(3, 64, 3) == Undo.AIR
    assert Undo.matches((3, 64, 3), {"name": Undo.AIR, "states": {}}, 0) and not Undo.matches((3, 64, 3), {"name": "minecraft:stone"}, 0)


def testInOrderPutsBackInTheGivenOrder():
    """inOrder：照 saved 的先后放（调用方排好了，比如从上往下）；不给是倒着放。"""
    _reset()
    saved = [((4, 63, 4), Undo.snapshot((4, 63, 4), 0)), ((4, 64, 4), Undo.snapshot((4, 64, 4), 0))]
    world.setBlock(4, 63, 4, "minecraft:stone")
    world.setBlock(4, 64, 4, "minecraft:stone")
    assert Undo.restore(saved, 0, inOrder=True) == [] and [write[0] for write in WRITES] == [(4, 63, 4), (4, 64, 4)]
    world.setBlock(4, 63, 4, "minecraft:stone")
    world.setBlock(4, 64, 4, "minecraft:stone")
    del WRITES[:]
    assert Undo.restore(saved, 0) == [] and [write[0] for write in WRITES] == [(4, 64, 4), (4, 63, 4)]


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
