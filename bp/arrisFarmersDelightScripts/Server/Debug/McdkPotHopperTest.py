# -*- coding: utf-8 -*-
"""McdkPotHopperTest - 厨锅接漏斗的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。方块 JSON 的 netease:block_container.hopper 照 JE（tests/test_pot_hopper.py 管 JSON 写了什么）：上面的漏斗只往食材格
0-5 放，侧面（和下面）的漏斗只往容器格 6 放（什么都收，JE 的 ItemStackHandler 不挑），下面的漏斗只抽成品格 7。这里看引擎拿这个字段做了什么。
在第一个玩家脚下往东 40、往上 20、往南 12 格起摆一排厨锅（间隔 4 格），每口锅只测一件事；锅下面是石头（下面接漏斗的那几口是漏斗，漏斗下面石头：
漏斗传热，石头不是热源，锅都不受热）。原来的方块先记下、collect 时放回去；锅、漏斗里的东西先清空再拆，场景里的掉落物、经验球删掉。
    from arrisFarmersDelightScripts.Server.Debug import McdkPotHopperTest as T
    return T.mcdk_test_pot_hopper_start()
    return T.mcdk_test_pot_hopper_collect()     # 约 6 秒后；太早调会说 too early，什么都不动
start 摆好就核对（not_placed：读回来不对的格子，区块没加载好、离玩家太远时写方块会悄悄失败）。漏斗每 0.4 秒挪一件，4 件 1.6 秒挪完。
另挂两个记数的监听（ItemPushInCustomContainerServerEvent / ItemPullOutCustomContainerServerEvent，载荷里有格号 collectionIndex）：
按锅记下每一格来了几次（反编译的 canPushInItem 先按面、格过滤，过了才发事件，记下的就是引擎认的格子）。
collect 返回每口锅 rigs[i]：slots（锅的 8 格 "名字 x 数量"）、hoppers（各个漏斗剩下的）、preview / used / used_recipes（预览槽、按成品 / 按配方 id
记着的份数）、orbs（附近的经验球）、events（push / pull 各格的次数，只记）、checks、ok；not_restored 是没放回去的格子（不影响 ok）。各口锅（JE 的预期）：
- top_food：上面朝下的漏斗里 4 个胡萝卜 → 都进 0-5 号格、漏斗空了。face_reading：落进 0-5 是 "container_face"（面的编号是容器被碰到的
  那个面，上面 = 1，JSON 照这个写的）；落进 6 号格是 "hopper_facing"（引擎给的是漏斗自己的朝向，JSON 里 0、1 两面要对调）；没进是 "blocked"。
- side_bowl：东边朝西的漏斗里 4 个碗 → 都进 6 号格。side_food：西边朝东的漏斗里 4 个胡萝卜 → 都进 6 号格（JE 侧面只认容器格、不挑东西）。
- side_food_vessel_taken：6 号格先放 2 个碗，东边漏斗里 4 个胡萝卜 → 哪儿都进不去，留在漏斗里，碗还是 2 个。
- bottom_pull：0 号格 2 个土豆、6 号格 2 个碗、7 号格 3 个番茄酱，下面一个空漏斗 → 漏斗里是 3 个番茄酱，土豆、碗原样。
- xp_kept（对照表 B-076）：预览槽里 2 份番茄酱、照煮菜按配方 id 记着 2 份（potUsedRecipes）、6 号格 2 个碗，下面一个空漏斗 → 装碗转进 7 号格、漏斗抽走，
  都不给经验（没有经验球、potUsedRecipes 还是 2 份、potUsed 空）；读完照玩家取走结算一次（takeExperience 0 或 1 点，两个键清空）。ok = 每口锅都对。
"""
import time

from . import SceneUndo
from ...QuModLibs.Server import ListenForEvent
from ..Helpers import PotContainer, PotUsed
from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity, GetBlockEntityData, GetBlockName, GetEngineTypeStr

OFFSET, SPACING, COLLECT_AFTER = (40, 20, 12), 4, 6.0
AIR, STONE, HOPPER, POT = "minecraft:air", "minecraft:stone", "minecraft:hopper", "arris:cooking_pot"
FACING_DOWN, FACING_WEST, FACING_EAST = 0, 4, 5          # 漏斗的 aux 是它朝的方向（2026-12-07 的 t_hopper.py：aux 4 放在锅东边是朝西、对着锅）
CARROT, BOWL, POTATO, SAUCE, SAUCE_ID = "minecraft:carrot", "minecraft:bowl", "minecraft:potato", "arris:tomato_sauce", "farmersdelight:cooking/tomato_sauce"
HOPPER_SLOTS = 5
ITEM_ENTITY, ORB = "minecraft:item", "minecraft:xp_orb"
# (名字, {漏斗的位置: (相对锅的偏移, aux, 里面的东西)}, {锅的格子: (物品, 数量)}, 预览槽 (物品, 份数) 或 None)
RIGS = (
    ("top_food", {"top": ((0, 1, 0), FACING_DOWN, (CARROT, 4))}, {}, None),
    ("side_bowl", {"east": ((1, 0, 0), FACING_WEST, (BOWL, 4))}, {}, None),
    ("side_food", {"west": ((-1, 0, 0), FACING_EAST, (CARROT, 4))}, {}, None),
    ("side_food_vessel_taken", {"east": ((1, 0, 0), FACING_WEST, (CARROT, 4))}, {6: (BOWL, 2)}, None),
    ("bottom_pull", {"below": ((0, -1, 0), FACING_DOWN, None)}, {0: (POTATO, 2), 6: (BOWL, 2), 7: (SAUCE, 3)}, None),
    ("xp_kept", {"below": ((0, -1, 0), FACING_DOWN, None)}, {6: (BOWL, 2)}, (SAUCE, 2)),
)
_run = {}
_PROBE = type("PotHopperProbe", (object,), {})()      # 挂监听的对象：和别处挂在缺省对象上的同名函数分开


def _stack(name, count):
    return {"newItemName": name, "newAuxValue": 0, "count": count}


def _put(pos, name, dim, aux=0):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": aux}, 0, dim)


def _shift(pos, offset):
    return (pos[0] + offset[0], pos[1] + offset[1], pos[2] + offset[2])


def _box(base):
    x0, y, z = base
    return (x0 - 2, y - 2, z - 1), (x0 + SPACING * len(RIGS) + 1, y + 2, z + 1)


def _cells(box):
    low, high = box
    return [(x, y, z) for x in range(low[0], high[0] + 1) for y in range(low[1], high[1] + 1) for z in range(low[2], high[2] + 1)]


def _entities(box, dim, kind):
    low, high = box
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, (high[0] + 1, high[1] + 1, high[2] + 1), dim) or []
    return [entityId for entityId in found if GetEngineTypeStr(entityId) == kind]


def _slots(pos, dim, count):
    """容器 pos 的前 count 格：{格号: "名字 x 数量"}（空格不列）。"""
    itemComp, out = compFactory.CreateItem(levelId), {}
    for index in range(count):
        item = itemComp.GetContainerItem(pos, index, dim)
        if item and item.get("count"):
            out[index] = "%s x%d" % (item["newItemName"], item["count"])
    return out


def _counted(slots, name, indexes):
    """slots 里 indexes 这几格是 name 的一共几个。"""
    parts = [slots[index].split(" x") for index in indexes if index in slots]
    return sum(int(count) for item, count in parts if item == name)


def _only(slots, keep):
    """有东西的格子都在 keep 里。"""
    return all(index in keep for index in slots)


def _record(kind, args):
    rig = (_run.get("hopper") or {}).get("byPos", {}).get((args.get("dimension"), args.get("x"), args.get("y"), args.get("z")))
    if rig is None:
        return
    seen = rig["events"][kind]
    index = args.get("collectionIndex")
    seen[index] = seen.get(index, 0) + 1


def _onPush(args):
    _record("push", args)


def _onPull(args):
    _record("pull", args)


def _build(run, dim):
    """记下原来的方块、清场、铺石头、摆锅和漏斗、放东西；返回读回来不对的格子。"""
    info, itemComp, wrong = compFactory.CreateBlockInfo(levelId), compFactory.CreateItem(levelId), []
    for pos in _cells(run["box"]):
        run["original"].append((pos, SceneUndo.snapshot(pos, dim)))
        _put(pos, STONE if pos[1] == run["box"][0][1] else AIR, dim)
    for kind in (ITEM_ENTITY, ORB):
        for entityId in _entities(run["box"], dim, kind):
            DestroyEntity(entityId)
    for rig in run["rigs"]:
        pot = rig["pos"]
        if "below" not in rig["hoppers"]:
            _put(_shift(pot, (0, -1, 0)), STONE, dim)
        _put(pot, POT, dim)
        for where, (offset, aux, _content) in rig["hoppers"].items():
            _put(_shift(pot, offset), HOPPER, dim, aux)
        wrong += [pot] if GetBlockName(pot, dim) != POT else []
        wrong += [_shift(pot, spec[0]) for spec in rig["hoppers"].values() if GetBlockName(_shift(pot, spec[0]), dim) != HOPPER]
    for rig in run["rigs"]:
        pot = rig["pos"]
        for index, (name, count) in rig["slots"].items():
            itemComp.SpawnItemToContainer(_stack(name, count), index, pot, dim)
        data = GetBlockEntityData(dim, pot)
        if rig["preview"] and data:
            PotContainer.setPreview(data, _stack(*rig["preview"]))
            PotContainer.addUsed(data, rig["preview"][0], rig["preview"][1], PotUsed.RecipeIds.cookingIds(PotUsed.CookingPotRecipeList).index(SAUCE_ID))
        elif rig["preview"]:
            wrong.append(pot)
        for where, (offset, aux, content) in rig["hoppers"].items():
            if content:
                itemComp.SpawnItemToContainer(_stack(*content), 0, _shift(pot, offset), dim)
    return wrong


def mcdk_test_pot_hopper_start():
    """测试函数：摆一排厨锅和漏斗、放东西。约 6 秒后调 collect。"""
    players = serverApi.GetPlayerList()
    if not players or "hopper" in _run:
        return {"case": "pot_hopper_start", "ok": False, "error": "no player" if not players else "already running"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    if not -64 <= y <= 280:
        return {"case": "pot_hopper_start", "ok": False, "error": "玩家的高度读出来是 %r（区块还没加载好？）" % (y,)}
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    base = (int(x) + OFFSET[0], int(y) + OFFSET[1], int(z) + OFFSET[2])
    rigs = [{"label": label, "pos": (base[0] + SPACING * index, base[1], base[2]), "hoppers": hoppers, "slots": slots, "preview": preview,
             "events": {"push": {}, "pull": {}}} for index, (label, hoppers, slots, preview) in enumerate(RIGS)]
    run = {"dim": dim, "base": base, "box": _box(base), "rigs": rigs, "original": [], "started": time.time(),
           "byPos": dict(((dim,) + rig["pos"], rig) for rig in rigs)}
    if not _run.get("listened"):
        _run["listened"] = True
        ListenForEvent("ItemPushInCustomContainerServerEvent", _PROBE, _onPush)      # QuModLibs 按（挂靠的对象, 函数名）挂监听
        ListenForEvent("ItemPullOutCustomContainerServerEvent", _PROBE, _onPull)
    _run["hopper"] = run
    wrong = _build(run, dim)
    return {"case": "pot_hopper_start", "ok": not wrong, "base": base, "dim": dim, "not_placed": wrong, "collect_after_seconds": COLLECT_AFTER}


def _faceReading(slots):
    """上面那个漏斗的胡萝卜落在哪：照 JSON 写的面编号（0-5）、上下颠倒（6 号格）、没进去、别的。"""
    ingredients, vessel = _counted(slots, CARROT, range(6)), _counted(slots, CARROT, (6,))
    if ingredients and not vessel:
        return "container_face"
    if vessel and not ingredients:
        return "hopper_facing"
    return "blocked" if not ingredients and not vessel else "mixed"


def _verdict(rig, dim):
    pot, label = rig["pos"], rig["label"]
    slots = _slots(pot, dim, 8)
    hoppers = dict((where, _slots(_shift(pot, spec[0]), dim, HOPPER_SLOTS)) for where, spec in rig["hoppers"].items())
    data = GetBlockEntityData(dim, pot)
    preview = PotContainer.preview(data) if data else None
    used, usedRecipes = [dict(data[key] or {}) if data else None for key in (PotContainer.USED_KEY, PotUsed.USED_RECIPES_KEY)]
    low = _shift(pot, (-1, -1, -1))
    orbs = len(_entities((low, _shift(pot, (1, 2, 1))), dim, ORB))
    left = dict((where, sum(int(text.split(" x")[1]) for text in held.values())) for where, held in hoppers.items())
    checks = {}
    if label == "top_food":
        checks = {"ingredients": _counted(slots, CARROT, range(6)) == 4, "only_ingredients": _only(slots, range(6)), "hopper_empty": left["top"] == 0}
    elif label == "side_bowl":
        checks = {"vessel": _counted(slots, BOWL, (6,)) == 4, "only_vessel": _only(slots, (6,)), "hopper_empty": left["east"] == 0}
    elif label == "side_food":
        checks = {"vessel": _counted(slots, CARROT, (6,)) == 4, "only_vessel": _only(slots, (6,)), "hopper_empty": left["west"] == 0}
    elif label == "side_food_vessel_taken":
        checks = {"bowls_kept": _counted(slots, BOWL, (6,)) == 2, "only_vessel": _only(slots, (6,)), "carrots_stay": left["east"] == 4}
    elif label == "bottom_pull":
        checks = {"pulled": hoppers["below"].get(0) == "%s x3" % SAUCE and 7 not in slots, "potato_kept": slots.get(0) == "%s x2" % POTATO,
                  "bowls_kept": slots.get(6) == "%s x2" % BOWL}
    elif label == "xp_kept":
        checks = {"pulled": hoppers["below"].get(0) == "%s x2" % SAUCE and not slots and not preview, "no_orbs": orbs == 0, "used_kept": used == {} and usedRecipes == {SAUCE_ID: 2},
                  "taken_clears": bool(data) and PotContainer.takeExperience(data) in (0, 1) and (data[PotContainer.USED_KEY], data[PotUsed.USED_RECIPES_KEY]) == (None, None)}
    result = {"label": label, "pos": pot, "slots": slots, "hoppers": hoppers, "preview": preview, "used": used, "used_recipes": usedRecipes,
              "orbs": orbs, "events": rig["events"], "checks": checks, "ok": bool(checks) and all(checks.values())}
    if label == "top_food":
        result["face_reading"] = _faceReading(slots)
    return result


def _restore(run, dim):
    """清掉锅（8 格、预览槽、记着的份数：不然拆的时候掉出来、弹经验）和漏斗里的东西，原方块从上往下放回去，删掉掉落物和经验球。"""
    itemComp = compFactory.CreateItem(levelId)
    for rig in run["rigs"]:
        pot = rig["pos"]
        for index in range(8):
            itemComp.SpawnItemToContainer({}, index, pot, dim)
        for spec in rig["hoppers"].values():
            for index in range(HOPPER_SLOTS):
                itemComp.SpawnItemToContainer({}, index, _shift(pot, spec[0]), dim)
        data = GetBlockEntityData(dim, pot)
        if data:
            PotContainer.setPreview(data, None)
            PotContainer.forgetExperience(data)
    failed = SceneUndo.restore(sorted(run["original"], key=lambda entry: -entry[0][1]), dim, inOrder=True)       # 从上往下
    for kind in (ITEM_ENTITY, ORB):
        for entityId in _entities(run["box"], dim, kind):
            DestroyEntity(entityId)
    return failed


def mcdk_test_pot_hopper_collect():
    """测试函数：读每口锅、各个漏斗、预览槽、经验球、事件次数，然后把场景还原。"""
    run = _run.get("hopper")
    if run is None:
        return {"case": "pot_hopper_collect", "ok": False, "error": "not started"}
    now = time.time()
    if now - run["started"] < COLLECT_AFTER:
        return {"case": "pot_hopper_collect", "ok": False, "error": "too early", "seconds": round(now - run["started"], 1)}
    del _run["hopper"]
    dim = run["dim"]
    rigs = [_verdict(rig, dim) for rig in run["rigs"]]
    failed = _restore(run, dim)
    return {"case": "pot_hopper_collect", "ok": all(rig["ok"] for rig in rigs), "rigs": rigs, "seconds": round(now - run["started"], 1), "not_restored": failed}
