# -*- coding: utf-8 -*-
"""McdkFarmlandTest - 干耕地上的作物（Server/FarmlandKeep）的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。场景摆在第一个玩家头顶上空 HEIGHT 格（Debug/GrowthScene：原来的方块记下、collect 时放回去；摆完逐格读回，
有一格不对就整个收回、报 not_placed，不往下做——进世界的头几秒、离玩家太远时写方块会悄悄失败，过一会儿再调）。两个自检别同时跑。

1. 干耕地放着（对照表 A-008）：两块 8×8 的干耕地（aux 0，旁边没有水，下面垫石头），西边一块种卷心菜（arris:cabbages_stage0），
   东边一块种原版小麦做对照；规则 randomtickspeed 调成 40，约 60 秒后 collect。
       from arrisFarmersDelightScripts.Server.Debug import McdkFarmlandTest as T
       return T.mcdk_test_farmland_dry_start()
       return T.mcdk_test_farmland_dry_collect()      # 约 60 秒后
   collect 报 cabbage / wheat（作物那一层、地面那一层各是什么方块、几格）、events（这段时间卷心菜那块地上来的 FarmBlockToDirtBlockServerEvent，
   按 setBlockType 分开数：1 自然干掉、0 生物踩坏）、waiting（FarmlandKeep 还记着几格，该是 0）。
   ok = 卷心菜那块 64 株都在、64 格都是耕地，小麦那块也一样（引擎本来就保它）；exercised = 卷心菜那块来过自然干掉的事件
   （没来过说明这 60 秒里耕地没干透，结论不算数）。collect 把规则改回 1、场景换回原来的方块。
2. 生物踩坏（JE 里踩坏照样掉、掉种子）：一块 6×6 的湿耕地（aux 7，几秒里干不了）种卷心菜，每格正上方 5 格放一只猪，约 6 秒后 collect。
       return T.mcdk_test_farmland_trample_start()
       return T.mcdk_test_farmland_trample_collect()  # 约 6 秒后
   collect 报 trampled（地面变成泥土的格子数）、crops_on_dirt（泥土上还站着作物的格子，该是 0）、crops_on_farmland、seeds（那片地上卷心菜种子
   掉落物一共几个，被踩的格子各掉 1 个）、events。ok = crops_on_dirt 是 0 而且 seeds ≥ trampled；exercised = trampled > 0（主会话量的时候 36 只猪踩坏 11 格）。
   collect 删掉这几只猪和那片地上的掉落物、场景换回原来的方块。
"""
import time

from .. import FarmlandKeep
from ..EventRegistry import registerHandler
from ..Helpers.Engine import System, DestroyEntity
from . import GrowthScene as Scene

HEIGHT = 24
STONE, FARMLAND, DIRT, AIR = "minecraft:stone", "minecraft:farmland", "minecraft:dirt", Scene.AIR
CABBAGE_SEED, CABBAGE, WHEAT, SEEDS = "arris:cabbages_stage0", "arris:cabbages_stage", "minecraft:wheat", "arris:cabbage_seeds"
DRY_SIZE, TRAMPLE_SIZE, PIG_DROP = 8, 6, 5
_run = {}
_events = {"box": None, "dim": None, "counts": {}}


@registerHandler("FarmBlockToDirtBlockServerEvent", priority=100)
def _countFarmEvents(args):
    # 只数：场景那一片上来了几次、原因是什么（排在 FarmlandKeep.OnFarmlandToDirt 前面，不认领）
    box = _events["box"]
    if box is None or args.get("dimension") != _events["dim"]:
        return
    pos = (args.get("x"), args.get("y"), args.get("z"))
    if all(box[0][axis] <= pos[axis] <= box[1][axis] for axis in range(3)):
        key = str(args.get("setBlockType"))
        _events["counts"][key] = _events["counts"].get(key, 0) + 1


def _patch(x0, y, z0, size, crop, groundAux, clear):
    """一块 size×size 的地：下面一层石头、一层耕地、一层作物，作物上面再清空 clear 格。"""
    plan = []
    for dx in range(size):
        for dz in range(size):
            x, z = x0 + dx, z0 + dz
            plan += [((x, y + 1 + up, z), AIR, 0) for up in range(clear, 0, -1)]
            plan += [((x, y - 1, z), STONE, 0), ((x, y, z), FARMLAND, groundAux), ((x, y + 1, z), crop, 0)]
    return plan


def _layers(x0, y, z0, size, dim):
    crops = [(x0 + dx, y + 1, z0 + dz) for dx in range(size) for dz in range(size)]
    return {"crop": Scene.tally(crops, dim), "ground": Scene.tally([(x, y, z) for x, _y, z in crops], dim)}


def _begin(case, plan, box, dim, extra):
    """摆场景、核对；摆不上返回错误（已经收回），摆上了记下这一次、开始数事件，返回 None。"""
    if _run:
        return {"case": case, "ok": False, "error": "already running: %s" % sorted(_run)}
    saved, wrong = Scene.build(plan, dim)
    if wrong:
        Scene.restore(saved, dim)
        return {"case": case, "ok": False, "error": "not_placed", "wrong": wrong[:6]}
    _events["box"], _events["dim"], _events["counts"] = box, dim, {}
    _run[case] = dict(extra, saved=saved, dim=dim, started=time.time())
    return None


def _end(case):
    run = _run.pop(case, None)
    if run:
        _events["box"] = None
    return run, dict(_events["counts"])


def mcdk_test_farmland_dry_start():
    """测试函数：两块干耕地（卷心菜、小麦），规则调成 40；约 60 秒后调 collect。见文件头第 1 条。"""
    playerId, foot, dim = Scene.player()
    if playerId is None:
        return {"case": "farmland_dry_start", "ok": False, "error": "no player"}
    x, y, z = foot[0], foot[1] + HEIGHT, foot[2]
    cabbage, wheat = (x + 2, z - 4), (x + 12, z - 4)
    plan = _patch(cabbage[0], y, cabbage[1], DRY_SIZE, CABBAGE_SEED, 0, 2) + _patch(wheat[0], y, wheat[1], DRY_SIZE, WHEAT, 0, 2)
    box = ((cabbage[0], y, cabbage[1]), (cabbage[0] + DRY_SIZE - 1, y, cabbage[1] + DRY_SIZE - 1))
    failed = _begin("dry", plan, box, dim, {"cabbage": cabbage, "wheat": wheat, "y": y})
    if failed:
        return failed
    return {"case": "farmland_dry_start", "ok": True, "tick_speed_set": Scene.setTickSpeed(40), "collect_after_seconds": 60,
            "cabbage_at": [cabbage[0], y, cabbage[1]], "wheat_at": [wheat[0], y, wheat[1]]}


def mcdk_test_farmland_dry_collect():
    """测试函数：数两块地、规则改回 1、收场景。"""
    run, events = _end("dry")
    if not run:
        return {"case": "farmland_dry_collect", "ok": False, "error": "not started"}
    dim, y, full = run["dim"], run["y"], DRY_SIZE * DRY_SIZE
    cabbage = _layers(run["cabbage"][0], y, run["cabbage"][1], DRY_SIZE, dim)
    wheat = _layers(run["wheat"][0], y, run["wheat"][1], DRY_SIZE, dim)
    cabbages = sum(n for name, n in cabbage["crop"].items() if name and name.startswith(CABBAGE))
    result = {"case": "farmland_dry_collect", "cabbage": cabbage, "wheat": wheat, "events": events, "waiting": FarmlandKeep.waiting(),
              "seconds": round(time.time() - run["started"], 1), "tick_speed_reset": Scene.setTickSpeed(1),
              "ok": cabbages == full and cabbage["ground"].get(FARMLAND) == full
              and wheat["crop"].get(WHEAT) == full and wheat["ground"].get(FARMLAND) == full,
              "exercised": events.get("1", 0) > 0}
    Scene.restore(run["saved"], dim)
    return result


def mcdk_test_farmland_trample_start():
    """测试函数：一块湿耕地种卷心菜，每格上面 5 格放一只猪；约 6 秒后调 collect。见文件头第 2 条。"""
    playerId, foot, dim = Scene.player()
    if playerId is None:
        return {"case": "farmland_trample_start", "ok": False, "error": "no player"}
    x0, y, z0 = foot[0] + 2, foot[1] + HEIGHT, foot[2] + 6
    plan = _patch(x0, y, z0, TRAMPLE_SIZE, CABBAGE_SEED, 7, PIG_DROP + 2)
    box = ((x0, y, z0), (x0 + TRAMPLE_SIZE - 1, y, z0 + TRAMPLE_SIZE - 1))
    failed = _begin("trample", plan, box, dim, {"origin": (x0, z0), "y": y})
    if failed:
        return failed
    pigs = [System.CreateEngineEntityByTypeStr("minecraft:pig", (x0 + dx + 0.5, y + 1 + PIG_DROP, z0 + dz + 0.5), (0.0, 0.0), dim)
            for dx in range(TRAMPLE_SIZE) for dz in range(TRAMPLE_SIZE)]
    _run["trample"]["pigs"] = [pig for pig in pigs if pig]
    return {"case": "farmland_trample_start", "ok": True, "pigs": len(_run["trample"]["pigs"]), "collect_after_seconds": 6,
            "patch_at": [x0, y, z0]}


def mcdk_test_farmland_trample_collect():
    """测试函数：数踩坏的格子、泥土上的作物、掉的种子；删猪、删掉落物、收场景。"""
    run, events = _end("trample")
    if not run:
        return {"case": "farmland_trample_collect", "ok": False, "error": "not started"}
    dim, y, (x0, z0) = run["dim"], run["y"], run["origin"]
    trampled = onDirt = onFarmland = 0
    for dx in range(TRAMPLE_SIZE):
        for dz in range(TRAMPLE_SIZE):
            ground, crop = Scene.nameAt((x0 + dx, y, z0 + dz), dim), Scene.nameAt((x0 + dx, y + 1, z0 + dz), dim)
            hasCrop = bool(crop) and crop.startswith(CABBAGE)
            trampled += 1 if ground == DIRT else 0
            onDirt += 1 if ground == DIRT and hasCrop else 0
            onFarmland += 1 if ground == FARMLAND and hasCrop else 0
    low, high = (x0 - 1, y, z0 - 1), (x0 + TRAMPLE_SIZE, y + 2 + PIG_DROP, z0 + TRAMPLE_SIZE)
    drops = Scene.dropsIn(low, high, dim)
    for pig in run.get("pigs", ()):
        DestroyEntity(pig)
    seeds = drops.get(SEEDS, 0)
    result = {"case": "farmland_trample_collect", "trampled": trampled, "crops_on_dirt": onDirt, "crops_on_farmland": onFarmland,
              "seeds": seeds, "drops": drops, "events": events, "waiting": FarmlandKeep.waiting(),
              "items_removed": Scene.removeEntities(low, high, dim, Scene.ITEM_ENTITY), "seconds": round(time.time() - run["started"], 1),
              "ok": onDirt == 0 and seeds >= trampled, "exercised": trampled > 0}
    Scene.restore(run["saved"], dim)
    return result
