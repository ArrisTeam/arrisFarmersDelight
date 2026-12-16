# -*- coding: utf-8 -*-
"""McdkRopeTest - 爬绳子的速度（对照表 A-209）、绳子横向连着什么（A-206）的游戏内自检（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。tests/test_rope_climb.py、test_rope_block.py 管规则和 JSON，
这里看引擎：
    from arrisFarmersDelightScripts.Server.Debug import McdkRopeTest as T
    return T.mcdk_test_rope_climb_start("fall")     # "jump" / "fall" / "sneak"
    return T.mcdk_test_rope_climb_collect()         # 约 3 秒后；太早调说 too early，什么都不动
    return T.mcdk_test_rope_connect()               # 一步：摆、读、拆
climb_start：第一个玩家头顶上方 20 格、往东往南各 4 格摆一根 8 格高的绳子（下面一块石头、上面一块石头封顶、四面玻璃围着），not_placed 是没摆上的
（区块没加载好就是它，这时什么都不做）；收掉飞行（游戏模式不动），把玩家放进绳子里：jump 放在底下、fall 放在顶上、sneak 放在中间；
jump 由脚本替客户端写"按着跳"（和 Client/Input 报的同一个记号 isJump），fall、sneak 不写——sneak 要投递按住 Shift：先按住 Shift，再调 start，
collect 之后再松开；fall 不能按着任何键。之后每 0.05 秒记一次脚的高度和服务端读到的速度，记 2.5 秒。
climb_collect 返回：speed 是记录里第 0.3 秒起、到碰到顶 / 底之前那一段的平均竖直速度（格 / 秒），expected 是 JE 的
（jump 2.352：每刻往上 (0.2 - 0.08) × 0.98 格；fall -3.0；sneak 0）；ok：jump / fall 差在 25% 以内，sneak 的绝对值不到 0.3；
samples 是前 50 次记录的 (秒, 脚的高度, 服务端读到的竖直速度)，sneaking / jump_flag 是 start 时读到的潜行和"按着跳"。
收尾：清掉"按着跳"，玩家放回原处，飞行照原来，摆的方块换回原来的。
connect：同一个位置摆一根绳子，北面铁栏杆、南面玻璃板、西面圆石墙、东面石头（JE 里绳子只连前三个，点侧面放下的那一刻才连实心面），
再摆一根只挨着石头的作对照；读两根绳子的选取框（GetBlockClip，换成这一格里的像素）。ok：第一根 (0, 0, 0, 9, 16, 16)（往北、南、西伸臂），
对照那根 (7, 0, 7, 9, 16, 9)（只有中间那根柱子）。读完换回原来的方块。
climb_collect、connect（和两边没摆全、换回了的那次）的返回里 not_restored 是没放回去的格子（SceneUndo，不影响 ok）。
2026-12-10 实机（主会话，3.10.0.467018，没装前置包）：connect 过（两根读回来就是上面两个盒子）；climb 三项都过——fall -2.958 格 / 秒、
jump +2.332、sneak（投递按住 Shift）0.0。
"""
import math
import time

from . import SceneUndo
from ..Helpers.Engine import compFactory, levelId, serverApi
from ...Shared.Rules import RopeClimb

ROPE = "arris:rope"
HEIGHT, ABOVE, OFFSET = 8, 20, 4
SAMPLE_STEP, SAMPLE_SECONDS, SETTLE = 0.05, 2.5, 0.3
START_HEIGHT = {"jump": 0, "fall": 6, "sneak": 4}
_run = {}


def _name(pos, dim):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") or "minecraft:air"


def _put(pos, name, dim):
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": 0}, 0, dim)


def _build(cells, dim):
    """cells = [(pos, name)]：记下原来的方块再摆；返回 (原来的, 没摆上的)。"""
    original = [(pos, SceneUndo.snapshot(pos, dim)) for pos, _wanted in cells]
    for pos, name in cells:
        _put(pos, name, dim)
    return original, [(pos, name) for pos, name in cells if _name(pos, dim) != name]


def _restore(original, dim):
    return SceneUndo.restore(original, dim, inOrder=True)


def _base(playerId):
    home = compFactory.CreatePos(playerId).GetFootPos()
    x, y, z = int(math.floor(home[0])), int(math.floor(home[1])), int(math.floor(home[2]))
    return tuple(home), (x + OFFSET, y + ABOVE, z + OFFSET), compFactory.CreateDimension(playerId).GetEntityDimensionId()


def _column(origin):
    x, y, z = origin
    cells = [((x, y - 1, z), "minecraft:stone"), ((x, y + HEIGHT, z), "minecraft:stone")]
    for k in range(HEIGHT):
        cells.append(((x, y + k, z), ROPE))
        cells += [((x + dx, y + k, z + dz), "minecraft:glass") for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    return cells


def _sample():
    run = _run.get("climb")
    if run is None or run["stopped"]:
        return
    playerId = run["player"]
    foot = compFactory.CreatePos(playerId).GetFootPos()
    motion = compFactory.CreateActorMotion(playerId).GetMotion()
    run["samples"].append((round(time.time() - run["started"], 3), round(foot[1], 4) if foot else None,
                           round(motion[1], 4) if motion else None))
    if time.time() - run["started"] >= SAMPLE_SECONDS:
        run["stopped"] = True
        compFactory.CreateGame(levelId).CancelTimer(run["timer"])


def mcdk_test_rope_climb_start(mode="fall"):
    if mode not in START_HEIGHT:
        return {"case": "rope_climb_start", "ok": False, "error": "mode 只能是 %s" % "、".join(sorted(START_HEIGHT))}
    playerId = serverApi.GetPlayerList()[0]
    home, origin, dim = _base(playerId)
    original, notPlaced = _build(_column(origin), dim)
    if notPlaced:
        return {"case": "rope_climb_start", "ok": False, "not_placed": notPlaced[:5], "not_restored": _restore(original, dim)}
    flying = compFactory.CreateFly(playerId).IsPlayerFlying() is True
    compFactory.CreateFly(playerId).ChangePlayerFlyState(False)
    x, y, z = origin
    compFactory.CreateActorMotion(playerId).SetPlayerMotion((0.0, 0.0, 0.0))
    compFactory.CreatePos(playerId).SetFootPos((x + 0.5, y + START_HEIGHT[mode], z + 0.5))
    extra = compFactory.CreateExtraData(playerId)
    if mode == "jump":
        extra.SetExtraData("isJump", True)
    run = {"player": playerId, "dim": dim, "home": home, "origin": origin, "original": original, "mode": mode, "flying": flying,
           "samples": [], "started": time.time(), "stopped": False,
           "sneaking": compFactory.CreatePlayer(playerId).isSneaking() is True, "jump_flag": extra.GetExtraData("isJump") is True}
    _run["climb"] = run
    run["timer"] = compFactory.CreateGame(levelId).AddRepeatedTimer(SAMPLE_STEP, _sample)
    return {"case": "rope_climb_start", "ok": True, "mode": mode, "origin": origin, "collect_after": SAMPLE_SECONDS + 0.5,
            "sneaking": run["sneaking"]}


def _speed(samples, low, high):
    """第 SETTLE 秒起、脚还在绳子里离顶 / 底超过半格的那一段的平均竖直速度（格 / 秒）。"""
    inside = [(t, y) for t, y, _v in samples if t >= SETTLE and y is not None and low + 0.5 < y < high - 0.5]
    if len(inside) < 2 or inside[-1][0] <= inside[0][0]:
        return None
    return round((inside[-1][1] - inside[0][1]) / (inside[-1][0] - inside[0][0]), 3)


def mcdk_test_rope_climb_collect():
    run = _run.get("climb")
    if run is None:
        return {"case": "rope_climb", "ok": False, "error": "先调 mcdk_test_rope_climb_start"}
    if not run["stopped"]:
        return {"case": "rope_climb", "ok": False, "error": "too early", "samples": len(run["samples"])}
    _run.pop("climb")
    playerId, dim, (x, y, z) = run["player"], run["dim"], run["origin"]
    compFactory.CreateExtraData(playerId).SetExtraData("isJump", False)
    compFactory.CreatePos(playerId).SetFootPos(run["home"])
    if run["flying"]:
        compFactory.CreateFly(playerId).ChangePlayerFlyState(True)
    failed = _restore(run["original"], dim)
    speed = _speed(run["samples"], y, y + HEIGHT - 1.8 if run["mode"] == "jump" else y + HEIGHT)
    expected = RopeClimb.expectedSpeed(run["mode"])
    if speed is None:
        ok = run["mode"] == "sneak" and len(run["samples"]) > 10
        speed = 0.0 if ok else None
    else:
        ok = abs(speed) < 0.3 if run["mode"] == "sneak" else abs(speed - expected) <= 0.25 * abs(expected)
    return {"case": "rope_climb", "mode": run["mode"], "ok": bool(ok), "speed": speed, "expected": round(expected, 3),
            "sneaking": run["sneaking"], "jump_flag": run["jump_flag"], "samples": run["samples"][:50], "not_restored": failed}


def _pixels(box, pos):
    if not box or any(box["max"][axis] <= box["min"][axis] for axis in range(3)):
        return None
    return tuple(int(round((value - pos[axis % 3]) * 16)) for axis, value in enumerate(list(box["min"]) + list(box["max"])))


def mcdk_test_rope_connect():
    playerId = serverApi.GetPlayerList()[0]
    _home, (x, y, z), dim = _base(playerId)
    rope, lone = (x, y, z), (x + 4, y, z)
    cells = [(rope, ROPE), ((x, y, z - 1), "minecraft:iron_bars"), ((x, y, z + 1), "minecraft:glass_pane"),
             ((x - 1, y, z), "minecraft:cobblestone_wall"), ((x + 1, y, z), "minecraft:stone"),
             (lone, ROPE), ((x + 5, y, z), "minecraft:stone")]
    original, notPlaced = _build(cells, dim)
    if notPlaced:
        return {"case": "rope_connect", "ok": False, "not_placed": notPlaced, "not_restored": _restore(original, dim)}
    info = compFactory.CreateBlockInfo(levelId)
    found = {"rope": _pixels(info.GetBlockClip(rope, dim), rope), "lone": _pixels(info.GetBlockClip(lone, dim), lone)}
    failed = _restore(original, dim)
    expected = {"rope": (0, 0, 0, 9, 16, 16), "lone": (7, 0, 7, 9, 16, 9)}
    return {"case": "rope_connect", "ok": found == expected, "clip": found, "expected": expected, "not_restored": failed}
