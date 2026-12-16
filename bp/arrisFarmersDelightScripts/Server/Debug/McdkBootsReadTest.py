# -*- coding: utf-8 -*-
"""McdkBootsReadTest - 读脚上那件的几种读法，空着的时候哪种不往引擎调试日志写的游戏内探针（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。
2026-12-17 第八轮实机：Server/Stove 以前每个踩炉事件都调 GetEquItemEnchant(3) 查冰霜行者，脚上没东西时引擎每调一次往调试日志
（lane 的 Debug_Log）写一行 get_item_damaged_value_by_equ armor item none（4 秒 328 行）。现在只在真要扎的那一刻读脚上那件
（Server/Stove._frostWalker：GetEntityItem(ARMOR, 3)，看物品字典的 enchantData）；这几种读法空脚时写不写日志离线定不了，在这里量：
    from arrisFarmersDelightScripts.Server.Debug import McdkBootsReadTest as T
    return T.mcdk_test_boots_read("entity_item")              # 第一个玩家的脚，连读 READS 次
    return T.mcdk_test_boots_read("entity_item", "pig")       # 在玩家东边 2 格生成一头猪读它的脚（读完删掉）
读法（kind）：
    equ_enchant   GetEquItemEnchant(3)                  原来的读法，对照：空脚每读一次该涨一行
    entity_item   GetEntityItem(ARMOR, 3)               Server/Stove 现在用的（玩家、生物都能读）
    player_item   GetPlayerItem(ARMOR, 3)               只对玩家
    player_all    GetPlayerAllItems(ARMOR)[3]           只对玩家
怎么量：每调一次之前、之后各数一次 Debug_Log 里 "get_item_damaged_value_by_equ" 的行数（或者用返回的 started / finished 在日志里圈出这一段，
时间的写法和 Debug_Log 的时间戳一样，到毫秒）：涨了 READS 行的读法空脚时写日志，没涨的安静。四种 × 玩家空脚、猪空脚（player_* 两种只量玩家）。
再给玩家穿上带冰霜行者的鞋读一次 entity_item：first 里的 enchantData 该有 (25, 等级)（Stove 就按它判，StoveBurn.bootsHaveFrostWalker）。
返回：kind、who、reads（读了几次）、first（第一次读到的原样 repr）、frostWalker（按第一次读到的判出来有没有冰霜行者）、started / finished。
"""
import time

from ..Helpers.Engine import compFactory, serverApi, System, DestroyEntity
from ...Shared.Rules import StoveBurn

READS = 50
KINDS = ("equ_enchant", "entity_item", "player_item", "player_all")
PIG = "minecraft:pig"


def _read(kind, entityId):
    """按 kind 读一次 entityId 脚上那一格。"""
    item = compFactory.CreateItem(entityId)
    if kind == "equ_enchant":
        return item.GetEquItemEnchant(StoveBurn.FOOT_SLOT)
    if kind == "entity_item":
        return item.GetEntityItem(StoveBurn.ARMOR_POS, StoveBurn.FOOT_SLOT)
    if kind == "player_item":
        return item.GetPlayerItem(StoveBurn.ARMOR_POS, StoveBurn.FOOT_SLOT)
    return (list(item.GetPlayerAllItems(StoveBurn.ARMOR_POS) or ()) + [None] * 4)[StoveBurn.FOOT_SLOT]


def _stamp():
    """现在的本地时间，写法同 Debug_Log 的时间戳：2026-12-17 06:29:54:014。"""
    now = time.time()
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)) + ":%03d" % int((now % 1) * 1000)


def _frostWalker(kind, first):
    """按第一次读到的判有没有冰霜行者：equ_enchant 读到的是附魔表，别的是物品字典。"""
    return StoveBurn.hasFrostWalker(first) if kind == "equ_enchant" else StoveBurn.bootsHaveFrostWalker(first)


def mcdk_test_boots_read(kind="entity_item", who="player", reads=READS):
    """测试函数：按 kind 连读 reads 次 who（"player" 第一个玩家 / "pig" 在玩家旁边生成的一头猪）脚上那一格。"""
    if kind not in KINDS or who not in ("player", "pig") or (who == "pig" and kind.startswith("player_")):
        return {"case": "boots_read", "ok": False, "error": "kind 是 %s 之一，who 是 player / pig（player_* 只对玩家）" % "、".join(KINDS)}
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "boots_read", "ok": False, "error": "no player"}
    target, spawned = players[0], None
    if who == "pig":
        x, y, z = compFactory.CreatePos(players[0]).GetFootPos()
        dim = compFactory.CreateDimension(players[0]).GetEntityDimensionId()
        spawned = System.CreateEngineEntityByTypeStr(PIG, (x + 2.0, y, z), (0.0, 0.0), dim)
        if not spawned:
            return {"case": "boots_read", "ok": False, "error": "猪没生成"}
        target = spawned
    started, first = _stamp(), None
    for k in range(reads):
        got = _read(kind, target)
        if k == 0:
            first = got
    finished = _stamp()
    if spawned:
        DestroyEntity(spawned)
    return {"case": "boots_read", "ok": True, "kind": kind, "who": who, "reads": reads, "first": repr(first)[:300],
            "frostWalker": _frostWalker(kind, first), "started": started, "finished": finished}
