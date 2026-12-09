# -*- coding: utf-8 -*-
"""UseClaims - 同一下右键里方块使用认领了没有：先到的方块使用记一笔，后到的物品使用来问（双端，纯规则）

引擎对一下右键先发方块使用（ServerBlockUseEvent：放东西、提示），再发物品使用（ServerItemUseOnEvent：置 ret 才拦得住手里的东西对着方块用出去；
方块使用的 cancel 拦不住，实机量过，见 Server/Skillet.py、Server/CuttingBoard.py）。JE 的方块 use 返回 SUCCESS / CONSUME 时手里的东西不再用出去，
PASS 时照常用：这一笔把方块使用那边的结果带给物品使用。按玩家记、认位置、过期作废（按住右键每刻重发的、隔了一会儿的另一下不算），问一次就清掉。
"""
WINDOW = 0.2            # 秒：和交互冷却（Server/Helpers/Player.USE_COOLDOWN）一样长，同一下的两个事件在同一刻里到


class UseClaims(object):
    def __init__(self, window=WINDOW):
        self.window = window
        self._claims = {}

    def claim(self, playerId, place, now):
        """方块使用把这一下认领了：place 是 (维度, 坐标)。"""
        self._claims[playerId] = (place, now)

    def take(self, playerId, place, now):
        """物品使用来问：同一个玩家、同一个地方、没过期才算；问了就清掉。"""
        entry = self._claims.pop(playerId, None)
        return entry is not None and entry[0] == place and now - entry[1] <= self.window

    def clear(self):
        self._claims.clear()

    def __len__(self):
        return len(self._claims)
