# -*- coding: utf-8 -*-
"""undokit - 离线跑游戏内自检时核对"场地照原样放回、按方块状态"（测试用的公共小工具，不是测试本身）

自检摆场景前用 Server/Debug/SceneUndo.snapshot 记下每一格原来的方块（方块名 + 方块状态）。Watch 套在 SceneUndo.snapshot 上：
某一格第一次被记之前，先把它换成置了 update_bit 的橡木树叶（实机读回 aux 1、按 (名字, aux) 写回去会变成深色橡木树叶的那种，
2026-12-17 核对员实测），记下这些格子；collect 之后 wrong() 列出没变回这片树叶（名字或方块状态不对）的格子。
    watch = undokit.Watch(SceneUndo, undokit.fakeWorld(world))      # fakeengine 的世界；farmengine 的用 undokit.farmLevel(LEVEL)
    try:
        ... start / collect ...
    finally:
        watch.close()
    assert watch.cells and not watch.wrong(), watch.wrong()
"""
LEAVES_NAME = "minecraft:oak_leaves"
LEAVES = {"persistent_bit": False, "update_bit": True}
LEAVES_AUX = 1


def fakeWorld(world):
    """fakeengine 的 FakeWorld：(放树叶, 读 (名字, 方块状态))。"""
    def put(pos, dim):
        world.setBlock(pos[0], pos[1], pos[2], LEAVES_NAME, states=dict(LEAVES), dim=dim, aux=LEAVES_AUX)

    def read(pos, dim):
        block = world.blocks.get((dim,) + tuple(pos)) or {}
        return block.get("name") or "minecraft:air", dict(block.get("states") or {})
    return put, read


def farmLevel(level):
    """farmengine 的 Level：(放树叶, 读 (名字, 方块状态))。"""
    def put(pos, dim):
        level.put(pos, LEAVES_NAME, dim, **LEAVES)

    def read(pos, dim):
        return level.nameAt(pos, dim), dict(level.statesAt(pos, dim) or {})
    return put, read


class Watch(object):
    """套在 SceneUndo.snapshot 上：每一格第一次被记之前换成那片树叶；close 摘掉。"""

    def __init__(self, undo, world):
        self.undo, (self.put, self.read) = undo, world
        self.cells = []
        self.real = undo.snapshot
        undo.snapshot = self._snapshot

    def _snapshot(self, pos, dim):
        key = (dim, tuple(pos))
        if key not in self.cells:
            self.cells.append(key)
            self.put(tuple(pos), dim)
        return self.real(pos, dim)

    def close(self):
        self.undo.snapshot = self.real

    def wrong(self):
        """没变回那片树叶的格子：[(维度, 坐标, 读到的 (名字, 方块状态))]。"""
        found = []
        for dim, pos in self.cells:
            now = self.read(pos, dim)
            if now != (LEAVES_NAME, LEAVES):
                found.append((dim, pos, now))
        return found
