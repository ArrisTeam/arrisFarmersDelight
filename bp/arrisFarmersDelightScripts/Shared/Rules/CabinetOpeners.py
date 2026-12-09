# -*- coding: utf-8 -*-
"""CabinetOpeners - 橱柜的开门 / 关门声什么时候响：数开着它的人（双端，纯规则）

JE 的 CabinetBlockEntity（java:29-52，原版 1.20.1 ContainerOpenersCounter）：第一个人打开（人数 0 -> 1，incrementOpeners）响开门声，
最后一个人离开（人数回到 0，decrementOpeners）响关门声；每 5 刻重数一遍（recheckOpeners：方块的格子往外扩 5 格的盒子里、开着的界面就是这个橱柜的玩家），
离远了、换了维度、下线了的人数掉下来，到 0 也响关门声。方块没了（被拆）的不响（startOpen / stopOpen 先看 !this.remove）。
这边一个玩家同一时间只开着一个容器（界面）：按玩家记他开着哪一格（place = (维度, 坐标)），一格的人数就是记着这一格的玩家数。
open / close / drop 返回要响的声音 [(OPEN 或 CLOSE, place)]；forget 是方块没了、不响。
"""
OPEN, CLOSE = "open", "close"
RECHECK_SECONDS = 0.25          # JE 每 5 刻重数一遍
RECHECK_REACH = 5.0             # 重数时的盒子：方块那一格往外扩 5 格（AABB(pos).inflate(5.0)）
STILL_VALID = 8.0               # 打开时要在方块中心 8 格以内（原版 Container.stillValidBlockEntity：距离平方 <= 64）


class Openers(object):
    def __init__(self):
        self._at = {}            # 玩家 -> place

    def count(self, place):
        return sum(1 for there in self._at.values() if there == place)

    def openers(self):
        """[(玩家, place)]，按玩家排。"""
        return sorted(self._at.items())

    def open(self, playerId, place):
        """playerId 打开了 place 那一格：他原来开着别的就先算离开那一格；这一格从没人到有人响开门声。同一个人重复报开不算第二个人。"""
        if self._at.get(playerId) == place:
            return []
        events = self.close(playerId)
        first = self.count(place) == 0
        self._at[playerId] = place
        return events + ([(OPEN, place)] if first else [])

    def close(self, playerId):
        """playerId 关了他开着的那一格（没开着什么就什么都不做）：那一格没人了响关门声。"""
        place = self._at.pop(playerId, None)
        if place is None:
            return []
        return [(CLOSE, place)] if self.count(place) == 0 else []

    def drop(self, playerId):
        """重数时这个人不算了（离远了、换了维度、下线了）：和关上一样。"""
        return self.close(playerId)

    def forget(self, place):
        """place 那一格的方块没了：开着它的人都不算了，不响。"""
        for playerId in [playerId for playerId, there in self._at.items() if there == place]:
            del self._at[playerId]

    def clear(self):
        self._at.clear()


def inReach(playerPos, blockPos, reach=RECHECK_REACH):
    """重数时这个玩家（脚下的位置）还在不在方块那一格往外扩 reach 格的盒子里。"""
    return all(blockPos[axis] - reach <= playerPos[axis] <= blockPos[axis] + 1 + reach for axis in range(3))


def stillValid(playerPos, blockPos, distance=STILL_VALID):
    """打开时玩家（脚下的位置）离方块中心不超过 distance 格。"""
    return sum((playerPos[axis] - blockPos[axis] - 0.5) ** 2 for axis in range(3)) <= distance * distance
