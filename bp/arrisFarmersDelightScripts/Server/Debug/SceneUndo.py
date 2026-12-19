# -*- coding: utf-8 -*-
"""SceneUndo - 自检摆场景前记下格子原来的方块、收的时候照原样放回（服务端，只给 Debug 用）

记方块名和方块状态（GetBlockStates），按方块状态还原，不按 aux：树叶被邻格变动置了 update_bit 以后 GetBlockNew 读回 aux 1，按 (名字, aux)
写回去成了深色橡木树叶（2026-12-17 核对员在农夫暇事的 SceneUndo 上实测）——aux 拼方块状态的规矩读、写两头对不上的方块都会这样。
还原：先 SetBlockNew 放方块名（aux 0），方块状态和放下来的不一样再 SetBlockStates 写回；放完读回核对方块名和方块状态，对上了就算放回了。
不看 SetBlockNew 的返回值：往本来就是空气的格子写空气它返回 False，那不是没放回。aux 也记着，只给人看。
泡在水里的方块（种下的稻米、含水的厨锅）写成别的：只换掉方块，液体层那格水冒上来成了水源，再写一遍才是要的（2026-12-19 实机：McdkCropsTest
种稻米那格留了水，把旁边的草冲掉了）。
"""
from ..Helpers.Engine import compFactory, levelId

AIR = "minecraft:air"
WATER = ("minecraft:water", "minecraft:flowing_water")


def snapshot(pos, dim):
    """这一格现在的样子：{"name": 方块名, "states": 方块状态（没有是 {}）, "aux": aux（只给人看，还原不用它）}。"""
    pos = tuple(pos)
    info = compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dim) or {}
    return {"name": info.get("name") or AIR, "states": dict(states), "aux": info.get("aux") or 0}


def matches(pos, block, dim):
    """pos 现在是不是 block（snapshot 记下的）：方块名一样，记下的方块状态（有的话）也一样。"""
    now = snapshot(pos, dim)
    return now["name"] == block["name"] and (not block.get("states") or now["states"] == block["states"])


def place(pos, block, dim):
    """把 snapshot 记下的 block 放回 pos：先放方块名，方块状态和放下来的不一样再写回。返回读回来对不对。"""
    pos = tuple(pos)
    info = compFactory.CreateBlockInfo(levelId)
    info.SetBlockNew(pos, {"name": block["name"], "aux": 0}, 0, dim)
    if block["name"] not in WATER and (info.GetBlockNew(pos, dim) or {}).get("name") in WATER:
        info.SetBlockNew(pos, {"name": block["name"], "aux": 0}, 0, dim)
    wanted = block.get("states") or {}
    stateComp = compFactory.CreateBlockState(levelId)
    if wanted and (stateComp.GetBlockStates(pos, dim) or {}) != wanted:
        stateComp.SetBlockStates(pos, dict(wanted), dim)
    return matches(pos, block, dim)


def restore(saved, dim, inOrder=False):
    """saved：[(坐标, snapshot 记下的), ...]，按摆的先后。倒着放回（先上面的东西、再地面）；inOrder 为真时照 saved 的先后放（调用方自己排好了，
    比如从上往下）。返回没放回去的 [[坐标, 要的方块名, 读到的方块名]]。"""
    failed = []
    for pos, block in (saved if inOrder else reversed(saved)):
        if not place(pos, block, dim):
            failed.append([list(pos), block["name"], snapshot(pos, dim)["name"]])
    return failed
