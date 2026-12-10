# -*- coding: utf-8 -*-
"""McdkSkilletTipTest - 手持煎锅潜行右键时提示不提示（对照表 B-141）的游戏内自检（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。tests/test_skillet_hand.py 管规则，这里看真的右键：
JE 潜行对着空气右键照样走 SkilletItem.use()（另一只手没有能煎的东西就提示"用另一只手拿着原料！"），潜行对着方块右键是放煎锅、不提示。
要投递按键，分四步：
    from arrisFarmersDelightScripts.Server.Debug import McdkSkilletTipTest as T
    return T.mcdk_test_skillet_tip_start()
    # 投递：按住 Shift，朝天看（准星下面没有方块），右键点一下（按下、松开），松开 Shift；等 1 秒
    return T.mcdk_test_skillet_tip_mark("air")
    # 投递：按住 Shift，看着脚边的地面（准星下面是方块），右键点一下，松开 Shift；等 1 秒（这一下会在那儿放下一口煎锅）
    return T.mcdk_test_skillet_tip_mark("block")
    return T.mcdk_test_skillet_tip_collect()
start：主手换成一把煎锅、副手清空（原来的记着），玩家脚边东边一格摆一个营火当热源（原来的方块记着；没摆上返回 ok False，什么都不留），
把 SkilletHand 发提示的那个函数换成"记下来再照发"，记下脚边 5 格内已有的煎锅方块。
mark(名字)：把上一次 mark 之后记下的提示（语言文件的键）归到这个名字下。
collect 返回 tips：{名字: [键]}；ok：air 里有 item.farmersdelight.skillet.how_to_cook，block 里一句都没有；placed：这一轮新放下的煎锅方块。
收尾：提示函数换回去，主手 / 副手照原样，营火那一格换回原来的方块，这一轮新放下的煎锅不掉东西地拆掉（照创造模式拆）。
2026-12-10 实机（主会话投递的按键，3.10.0.467018，没装前置包）：ok——朝天潜行右键，air 里有 item.farmersdelight.skillet.how_to_cook；
看着脚边地面潜行右键，block 里一句都没有，那一下在地上放下了一口煎锅（placed 一格）。客户端报"按着"和引擎发"点到方块"谁先到、隔多久没量
（SkilletHand 两种先后都照顾到；这一轮 air、block 两次都对）。
"""
import math
import time

from .. import SkilletHand, SkilletItem
from ..Helpers.Engine import compFactory, levelId, serverApi, ItemPosType

SKILLET_ITEM, SKILLET_BLOCK, CAMPFIRE, AIR = "arris:skillet_item", "arris:skillet", "minecraft:campfire", "minecraft:air"
HOW_TO_COOK = "item.farmersdelight.skillet.how_to_cook"
NEAR = 5
_run = {}


def _name(pos, dim):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") or AIR


def _skillets(center, dim):
    x, y, z = center
    return set((x + dx, y + dy, z + dz) for dx in range(-NEAR, NEAR + 1) for dy in range(-2, 3) for dz in range(-NEAR, NEAR + 1)
               if _name((x + dx, y + dy, z + dz), dim) == SKILLET_BLOCK)


def mcdk_test_skillet_tip_start():
    playerId = serverApi.GetPlayerList()[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    foot = compFactory.CreatePos(playerId).GetFootPos()
    cell = (int(math.floor(foot[0])), int(math.floor(foot[1])), int(math.floor(foot[2])))
    fire = (cell[0] + 1, cell[1], cell[2])
    before = _name(fire, dim)
    compFactory.CreateBlockInfo(levelId).SetBlockNew(fire, {"name": CAMPFIRE, "aux": 0}, 0, dim)
    if _name(fire, dim) != CAMPFIRE:
        compFactory.CreateBlockInfo(levelId).SetBlockNew(fire, {"name": before, "aux": 0}, 0, dim)
        return {"case": "skillet_tip_start", "ok": False, "not_placed": [fire]}
    item = compFactory.CreateItem(playerId)
    hands = (item.GetPlayerItem(ItemPosType.CARRIED, 0, True), item.GetPlayerItem(ItemPosType.OFFHAND, 0, True))
    item.SetEntityItem(ItemPosType.CARRIED, {"newItemName": SKILLET_ITEM, "newAuxValue": 0, "count": 1}, 0)
    item.SetEntityItem(ItemPosType.OFFHAND, None, 0)
    real, seen = SkilletHand.ShowTip, []

    def recording(target, tip, *values):
        seen.append(tip[0])
        return real(target, tip, *values)

    SkilletHand.ShowTip = recording
    _run["tip"] = {"player": playerId, "dim": dim, "fire": fire, "before": before, "hands": hands, "real": real, "seen": seen,
                   "marked": 0, "tips": {}, "cell": cell, "skillets": _skillets(cell, dim)}
    return {"case": "skillet_tip_start", "ok": True, "campfire": fire}


def mcdk_test_skillet_tip_mark(label):
    run = _run.get("tip")
    if run is None:
        return {"case": "skillet_tip_mark", "ok": False, "error": "先调 mcdk_test_skillet_tip_start"}
    run["tips"][label] = run["seen"][run["marked"]:]
    run["marked"] = len(run["seen"])
    return {"case": "skillet_tip_mark", "ok": True, "label": label, "tips": run["tips"][label]}


def mcdk_test_skillet_tip_collect():
    run = _run.pop("tip", None)
    if run is None:
        return {"case": "skillet_tip", "ok": False, "error": "先调 mcdk_test_skillet_tip_start"}
    playerId, dim = run["player"], run["dim"]
    SkilletHand.ShowTip = run["real"]
    item = compFactory.CreateItem(playerId)
    item.SetEntityItem(ItemPosType.CARRIED, run["hands"][0], 0)
    item.SetEntityItem(ItemPosType.OFFHAND, run["hands"][1], 0)
    compFactory.CreateBlockInfo(levelId).SetBlockNew(run["fire"], {"name": run["before"], "aux": 0}, 0, dim)
    placed = sorted(_skillets(run["cell"], dim) - run["skillets"])
    for pos in placed:
        SkilletItem._creativeBreaks.put((dim,) + tuple(pos), time.time())
        compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": AIR, "aux": 0}, 0, dim)
    tips = run["tips"]
    ok = HOW_TO_COOK in tips.get("air", []) and "block" in tips and not tips["block"]
    return {"case": "skillet_tip", "ok": ok, "tips": tips, "placed": placed}
