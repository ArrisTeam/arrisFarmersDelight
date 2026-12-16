# -*- coding: utf-8 -*-
"""McdkFarmlandTest - 干耕地上的作物（Server/FarmlandKeep）的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。场景摆在第一个玩家头顶上空 HEIGHT 格（Debug/GrowthScene：原来的方块记下、collect 时放回去；摆完逐格读回，
有一格不对就整个收回、报 not_placed，不往下做——进世界的头几秒、离玩家太远时写方块会悄悄失败，过一会儿再调）。三个自检别同时跑。
三个 collect（和报 not_placed、收回了的 start）的返回里 not_restored 是没放回去的格子（GrowthScene.restore，按方块状态；不影响 ok）。
FarmBlockToDirtBlockServerEvent 的 setBlockType（2026-12-09 实机）：0 玩家踩坏；1 自然干掉和生物踩坏都是它（Shared/Rules/FarmlandTrample）。
每一项的 events 按 setBlockType 分开数场景那块地上来的事件；above 是那一刻 FarmlandKeep.creaturesAbove 读到的上面那一格里的生物：
with_creatures（上面有生物的事件几个）、speeds（这些生物的竖直速度按值数个数，取三位）、feet（脚离耕地那一格底面多高，取三位）、
landed（FarmlandTrample.justLanded 认作刚落地的几只）。

1. 干耕地放着（对照表 A-008）：两块 8×8 的干耕地（aux 0，旁边没有水，下面垫石头），西边一块种卷心菜（arris:cabbages_stage0），
   东边一块种原版小麦做对照；规则 randomtickspeed 调成 40，约 60 秒后 collect。
       from arrisFarmersDelightScripts.Server.Debug import McdkFarmlandTest as T
       return T.mcdk_test_farmland_dry_start()
       return T.mcdk_test_farmland_dry_collect()      # 约 60 秒后
   collect 报 cabbage / wheat（作物那一层、地面那一层各是什么方块、几格）、events（卷心菜那块地）、waiting（FarmlandKeep 还记着几格，该是 0）。
   ok = 卷心菜那块 64 株都在、64 格都是耕地，小麦那块也一样（引擎本来就保它）；exercised = 卷心菜那块来过 1 的事件
   （没来过说明这 60 秒里耕地没干透，结论不算数）。collect 把规则改回 1、场景换回原来的方块。
2. 生物踩坏（JE 里踩坏照样掉、掉种子）：两块 6×6 的耕地种卷心菜，外圈一圈 WALL 格高的玻璃墙（猪走不出去），wet 一块是湿的（aux 7）、
   dry 一块是干的（aux 0），每格正上方 5 格放一只猪，约 8 秒后 collect。
       return T.mcdk_test_farmland_trample_start()
       return T.mcdk_test_farmland_trample_collect()  # 约 8 秒后
   collect 按块报 trampled（地面变成泥土的格子数）、crops_on_dirt（泥土上还站着作物的，该是 0）、crops_on_farmland、lost（耕地上作物没了的，
   该是 0）、seeds（那块地上卷心菜种子掉落物一共几个，被踩的格子各掉 1 个）、events、above。
   ok = 两块都是 crops_on_dirt 0、lost 0、seeds ≥ trampled；exercised = 两块都有被踩的格子（2026-12-09 主会话量的时候 36 只猪踩坏 9 / 10 格）。
   collect 删掉猪和那两块地上的掉落物、场景换回原来的方块。
3. 站着的生物不算踩：一块围起来的 6×6 干耕地（aux 0）种卷心菜，每格贴着耕地放一只猪（脚在 y + 0.94，不摔），规则 randomtickspeed 调成 40，
   约 30 秒后 collect。
       return T.mcdk_test_farmland_standing_start()
       return T.mcdk_test_farmland_standing_collect()  # 约 30 秒后
   collect 报 crop / ground（作物那一层、地面那一层各是什么方块、几格）、events、above（这一项在核 FarmlandTrample 的前提："站着的猪竖直速度
   从来不是 0.0"——speeds 里不该有 "0.0"，landed 该是 0）。ok = 卷心菜 36 株一株没少；exercised = 来过上面有生物的事件。
   collect 把规则改回 1、删掉猪和掉落物、场景换回原来的方块。
"""
import time

from .. import FarmlandKeep
from ..EventRegistry import registerHandler
from ..Helpers.Engine import System, DestroyEntity
from ...Shared.Rules import FarmlandTrample
from . import GrowthScene as Scene

HEIGHT = 24
FARMLAND, DIRT = Scene.FARMLAND, "minecraft:dirt"
CABBAGE_SEED, CABBAGE, WHEAT, SEEDS, PIG = "arris:cabbages_stage0", "arris:cabbages_stage", "minecraft:wheat", "arris:cabbage_seeds", "minecraft:pig"
DRY_SIZE, PATCH, PIG_DROP, WALL, STAND_FOOT, FAST = 8, 6, 5, 8, 0.94, 40
_run = {}
_events = {"boxes": {}, "dim": None, "notes": {}}


@registerHandler("FarmBlockToDirtBlockServerEvent", priority=100)
def _noteFarmEvents(args):
    # 只记：场景各块地上来了几次、原因是什么、那一刻上面那一格里的生物（排在 FarmlandKeep.OnFarmlandToDirt 前面，不认领）
    if args.get("dimension") != _events["dim"]:
        return
    pos = (args.get("x"), args.get("y"), args.get("z"))
    for label, box in _events["boxes"].items():
        if all(box[0][axis] <= pos[axis] <= box[1][axis] for axis in range(3)):
            note = _events["notes"].setdefault(label, {"events": {}, "with_creatures": 0, "speeds": {}, "feet": {}, "landed": 0})
            _count(note["events"], str(args.get("setBlockType")))
            creatures = FarmlandKeep.creaturesAbove(args.get("dimension"), pos)
            note["with_creatures"] += 1 if creatures else 0
            for foot, speed in creatures:
                _count(note["speeds"], str(round(speed, 3)))
                _count(note["feet"], str(round(foot, 3)))
                note["landed"] += 1 if FarmlandTrample.justLanded(foot, speed) else 0


def _count(table, key):
    table[key] = table.get(key, 0) + 1


def _walled(x0, y, z0, groundAux):
    """一块 PATCH×PATCH 的耕地种卷心菜，外圈 WALL 格高的玻璃墙（猪走不出去）。"""
    return Scene.walledPatch(x0, y, z0, PATCH, CABBAGE_SEED, groundAux, WALL)


def _box(x0, y, z0, size):
    return (x0, y, z0), (x0 + size - 1, y, z0 + size - 1)


def _pigs(x0, y, z0, height, dim):
    """每格正上方 height 处放一只猪（height 从耕地那一格的底面算）；返回放成了的猪。"""
    spawned = [System.CreateEngineEntityByTypeStr(PIG, (x0 + dx + 0.5, y + height, z0 + dz + 0.5), (0.0, 0.0), dim)
               for dx in range(PATCH) for dz in range(PATCH)]
    return [pig for pig in spawned if pig]


def _layers(x0, y, z0, size, dim):
    crops = [(x0 + dx, y + 1, z0 + dz) for dx in range(size) for dz in range(size)]
    return {"crop": Scene.tally(crops, dim), "ground": Scene.tally([(x, y, z) for x, _y, z in crops], dim)}


def _begin(case, plan, boxes, dim, extra):
    """摆场景、核对；摆不上返回错误（已经收回），摆上了记下这一次、开始记事件，返回 None。"""
    if _run:
        return {"case": case, "ok": False, "error": "already running: %s" % sorted(_run)}
    saved, wrong = Scene.build(plan, dim)
    if wrong:
        return {"case": case, "ok": False, "error": "not_placed", "wrong": wrong[:6], "not_restored": Scene.restore(saved, dim)}
    _events["boxes"], _events["dim"], _events["notes"] = boxes, dim, {}
    _run[case] = dict(extra, saved=saved, dim=dim, started=time.time())
    return None


def _end(case):
    run = _run.pop(case, None)
    if run:
        _events["boxes"] = {}
    return run, dict(_events["notes"])


def _eventsOf(notes, label):
    return dict(notes.get(label, {}).get("events", {}))


def _above(notes, label):
    note = notes.get(label, {})
    return dict((key, note[key]) for key in ("with_creatures", "speeds", "feet", "landed") if key in note)


def _clearUp(run, corners, y, dim):
    """删掉这一次放的猪和这几块地（corners：每块的西北角 (x0, z0)）上的掉落物；返回删了几个掉落物。"""
    for pig in run.get("pigs", ()):
        DestroyEntity(pig)
    return sum(Scene.removeEntities((x0 - 1, y, z0 - 1), (x0 + PATCH, y + 2 + PIG_DROP, z0 + PATCH), dim, Scene.ITEM_ENTITY)
               for x0, z0 in corners)


def mcdk_test_farmland_dry_start():
    """测试函数：两块干耕地（卷心菜、小麦），规则调成 40；约 60 秒后调 collect。见文件头第 1 条。"""
    playerId, foot, dim = Scene.player()
    if playerId is None:
        return {"case": "farmland_dry_start", "ok": False, "error": "no player"}
    x, y, z = foot[0], foot[1] + HEIGHT, foot[2]
    cabbage, wheat = (x + 2, z - 4), (x + 12, z - 4)
    plan = Scene.farmPatch(cabbage[0], y, cabbage[1], DRY_SIZE, CABBAGE_SEED, 0, 2) + Scene.farmPatch(wheat[0], y, wheat[1], DRY_SIZE, WHEAT, 0, 2)
    failed = _begin("dry", plan, {"cabbage": _box(cabbage[0], y, cabbage[1], DRY_SIZE)}, dim, {"cabbage": cabbage, "wheat": wheat, "y": y})
    if failed:
        return failed
    return {"case": "farmland_dry_start", "ok": True, "tick_speed_set": Scene.setTickSpeed(FAST), "collect_after_seconds": 60,
            "cabbage_at": [cabbage[0], y, cabbage[1]], "wheat_at": [wheat[0], y, wheat[1]]}


def mcdk_test_farmland_dry_collect():
    """测试函数：数两块地、规则改回 1、收场景。"""
    run, notes = _end("dry")
    if not run:
        return {"case": "farmland_dry_collect", "ok": False, "error": "not started"}
    dim, y, full, events = run["dim"], run["y"], DRY_SIZE * DRY_SIZE, _eventsOf(notes, "cabbage")
    cabbage = _layers(run["cabbage"][0], y, run["cabbage"][1], DRY_SIZE, dim)
    wheat = _layers(run["wheat"][0], y, run["wheat"][1], DRY_SIZE, dim)
    cabbages = sum(n for name, n in cabbage["crop"].items() if name and name.startswith(CABBAGE))
    result = {"case": "farmland_dry_collect", "cabbage": cabbage, "wheat": wheat, "events": events, "waiting": FarmlandKeep.waiting(),
              "seconds": round(time.time() - run["started"], 1), "tick_speed_reset": Scene.setTickSpeed(1),
              "ok": cabbages == full and cabbage["ground"].get(FARMLAND) == full
              and wheat["crop"].get(WHEAT) == full and wheat["ground"].get(FARMLAND) == full,
              "exercised": events.get("1", 0) > 0}
    result["not_restored"] = Scene.restore(run["saved"], dim)
    return result


def mcdk_test_farmland_trample_start():
    """测试函数：两块围起来的耕地（湿的、干的）种卷心菜，每格上面 5 格放一只猪；约 8 秒后调 collect。见文件头第 2 条。"""
    playerId, foot, dim = Scene.player()
    if playerId is None:
        return {"case": "farmland_trample_start", "ok": False, "error": "no player"}
    x0, y, z0 = foot[0] + 2, foot[1] + HEIGHT, foot[2] + 6
    patches = {"wet": (x0, z0, 7), "dry": (x0 + PATCH + 4, z0, 0)}
    plan = _walled(x0, y, z0, 7) + _walled(x0 + PATCH + 4, y, z0, 0)
    boxes = dict((label, _box(px, y, pz, PATCH)) for label, (px, pz, _aux) in patches.items())
    failed = _begin("trample", plan, boxes, dim, {"patches": patches, "y": y})
    if failed:
        return failed
    pigs = _pigs(x0, y, z0, 1 + PIG_DROP, dim) + _pigs(x0 + PATCH + 4, y, z0, 1 + PIG_DROP, dim)
    _run["trample"]["pigs"] = pigs
    return {"case": "farmland_trample_start", "ok": True, "pigs": len(pigs), "collect_after_seconds": 8,
            "patches_at": dict((label, [px, y, pz]) for label, (px, pz, _aux) in patches.items())}


def _trampleReport(x0, y, z0, dim):
    trampled = onDirt = onFarmland = lost = 0
    for dx in range(PATCH):
        for dz in range(PATCH):
            ground, crop = Scene.nameAt((x0 + dx, y, z0 + dz), dim), Scene.nameAt((x0 + dx, y + 1, z0 + dz), dim)
            hasCrop = bool(crop) and crop.startswith(CABBAGE)
            trampled += 1 if ground == DIRT else 0
            onDirt += 1 if ground == DIRT and hasCrop else 0
            onFarmland += 1 if ground == FARMLAND and hasCrop else 0
            lost += 1 if ground == FARMLAND and not hasCrop else 0
    drops = Scene.dropsIn((x0 - 1, y, z0 - 1), (x0 + PATCH, y + 2 + PIG_DROP, z0 + PATCH), dim)
    return {"trampled": trampled, "crops_on_dirt": onDirt, "crops_on_farmland": onFarmland, "lost": lost, "seeds": drops.get(SEEDS, 0),
            "drops": drops}


def mcdk_test_farmland_trample_collect():
    """测试函数：两块地各数踩坏的格子、泥土上的作物、没了的作物、掉的种子；删猪、删掉落物、收场景。"""
    run, notes = _end("trample")
    if not run:
        return {"case": "farmland_trample_collect", "ok": False, "error": "not started"}
    dim, y, patches = run["dim"], run["y"], {}
    for label, (x0, z0, _aux) in run["patches"].items():
        report = _trampleReport(x0, y, z0, dim)
        report.update(events=_eventsOf(notes, label), above=_above(notes, label))
        report["ok"] = report["crops_on_dirt"] == 0 and report["lost"] == 0 and report["seeds"] >= report["trampled"]
        patches[label] = report
    removed = _clearUp(run, [(x0, z0) for x0, z0, _aux in run["patches"].values()], y, dim)
    result = {"case": "farmland_trample_collect", "patches": patches, "waiting": FarmlandKeep.waiting(), "items_removed": removed,
              "seconds": round(time.time() - run["started"], 1), "ok": all(report["ok"] for report in patches.values()),
              "exercised": all(report["trampled"] > 0 for report in patches.values())}
    result["not_restored"] = Scene.restore(run["saved"], dim)
    return result


def mcdk_test_farmland_standing_start():
    """测试函数：一块围起来的干耕地种卷心菜，每格贴着耕地放一只猪，规则调成 40；约 30 秒后调 collect。见文件头第 3 条。"""
    playerId, foot, dim = Scene.player()
    if playerId is None:
        return {"case": "farmland_standing_start", "ok": False, "error": "no player"}
    x0, y, z0 = foot[0] + 2, foot[1] + HEIGHT, foot[2] + 6
    failed = _begin("standing", _walled(x0, y, z0, 0), {"standing": _box(x0, y, z0, PATCH)}, dim, {"origin": (x0, z0), "y": y})
    if failed:
        return failed
    _run["standing"]["pigs"] = _pigs(x0, y, z0, STAND_FOOT, dim)
    return {"case": "farmland_standing_start", "ok": True, "pigs": len(_run["standing"]["pigs"]), "tick_speed_set": Scene.setTickSpeed(FAST),
            "collect_after_seconds": 30, "patch_at": [x0, y, z0]}


def mcdk_test_farmland_standing_collect():
    """测试函数：数作物和地面、报事件和上面生物的速度；规则改回 1、删猪、删掉落物、收场景。"""
    run, notes = _end("standing")
    if not run:
        return {"case": "farmland_standing_collect", "ok": False, "error": "not started"}
    dim, y, (x0, z0) = run["dim"], run["y"], run["origin"]
    layers, above = _layers(x0, y, z0, PATCH, dim), _above(notes, "standing")
    cabbages = sum(n for name, n in layers["crop"].items() if name and name.startswith(CABBAGE))
    result = {"case": "farmland_standing_collect", "crop": layers["crop"], "ground": layers["ground"], "events": _eventsOf(notes, "standing"),
              "above": above, "waiting": FarmlandKeep.waiting(), "seconds": round(time.time() - run["started"], 1),
              "tick_speed_reset": Scene.setTickSpeed(1), "items_removed": _clearUp(run, [(x0, z0)], y, dim),
              "ok": cabbages == PATCH * PATCH, "exercised": above.get("with_creatures", 0) > 0}
    result["not_restored"] = Scene.restore(run["saved"], dim)
    return result
