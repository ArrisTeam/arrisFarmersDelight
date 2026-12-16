# -*- coding: utf-8 -*-
"""McdkRichSoilTest - 沃土 / 沃土耕地几处小的游戏内自检：锄沃土、上面压了东西、下面的洞穴藤蔓、蘑菇放在有机肥上（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。沃土耕地的方块 JSON 加了 netease:neighborchanged_sendto_script，
要完整重启游戏以后再量。规则和接线的离线测试在 tests/test_rich_soil_rules.py、test_rich_soil_glue.py；这里看引擎真的怎么做。
    from arrisFarmersDelightScripts.Server.Debug import McdkRichSoilTest as T
    return T.mcdk_test_rich_soil_start()
    return T.mcdk_test_rich_soil_collect()     # 约 3 秒后（start 返回 collect_after_seconds）
场地在第一个玩家脚下往北 8 格那一排（x .. x + 12，z - 8），每格一块地面、上面清空 3 格；洞穴藤蔓挂在那一排上空 7 格的沃土下面。
摆之前记下原来的方块，摆完逐格读回（读回不对报 not_placed、整个收回：进世界头几秒、离玩家太远写方块会悄悄失败，过一会儿再调）；
collect 读完把方块、手里的东西换回去，删掉这一片新掉的掉落物。返回里各项（ok 只算标了"算进 ok"的）：
- hoe：锄沃土。ItemUseOnAfterServerEvent 脚本发不出来（PlayerUseItemToPos 不发它），直接调 Server/RichSoil.OnHoeRichSoil（via 是 "handler"），
  每次手里换成一把耐久 100 的铁锄。调处理函数那一下切到生存模式、调完当场切回（GrowthScene.inSurvival：创造模式照 JE 不扣耐久，开发世界里玩家是
  创造模式）。open（上面是空气）该变沃土耕地、耐久剩 99；covered（上面是玻璃）该还是沃土、耐久还是 100。算进 ok。
- mode：[start 开头的游戏模式, start 量完读到的]，该一样（切回去了，算进 ok：生存模式留到 collect 会挨怪打）。
- cover：湿的沃土耕地上 SetBlockNew 放（通知邻居）石头、橡木栅栏、南瓜、橡木栅栏门、白地毯；collect 时石头、栅栏下面该是沃土，别的还是沃土耕地
  （干、湿都算：没水，量的那几秒里可能正好变干；算进 ok）。expected 是认的那几个方块名。
  boxes 记下这几样 GetBlockCollision 读回的盒子（格内坐标），对 Shared/Rules/RichSoilRules.covers 的算法用；start 当场读一次 now（该都还是沃土耕地：
  判定在下一刻，算进 ok）。都没变的话多半是邻居事件没来（JSON 没生效：没完整重启）。
- vines：沃土下面挂一节洞穴藤蔓（growing_plant_age 5）、另一块下面挂两节（3、4），直接调 Server/RichSoil._boostHanging：一节的该变结了果的头、
  两节的上面那节该变结了果的身，长度不变（算进 ok）。engine 是对照：同样挂好的藤蔓用引擎自己的骨粉（CreateGame.UseItemToPos）各催一次，
  读回引擎换成的方块名——和上面一样就说明头 / 身没认反（agrees，不算进 ok：接口用骨粉失败时是 None）。
- mushroom：PlayerUseItemToPos 拿红蘑菇点有机肥（0 阶段）、沃土、上面压着玻璃的有机肥的顶面：有机肥上该是红菌落 growth 0、沃土上 growth 2、
  压着玻璃的不放也不扣（玻璃还在）。PlayerUseItemToPos 要是没发 ServerItemUseOnEvent，前两格是空气或者原版红蘑菇：exercised 是 False，不算失败。
  collect 再读一遍（有机肥上的还是 growth 0：不长）。
- not_restored：collect（和报 not_placed、收回了的 start）没放回去的格子（GrowthScene.restore，按方块状态；不算进 ok）。
"""
import time

from . import GrowthScene as Scene
from ..FarmWorld import FarmWorld
from ..Helpers.Engine import compFactory, levelId, serverApi, DestroyEntity, GetEngineTypeStr
from ..Helpers.Player import ResetPlayerUsedCD
from .. import RichSoil
from ...Shared.Rules import BoardSupport, ColonyRules, RichSoilRules

RICH, FARMLAND, MOIST = "arris:rich_soil", "arris:rich_soil_farmland", "arris:rich_soil_farmland_moist"
COMPOST, GLASS, AIR = "arris:organic_compost_stage0", "minecraft:glass", "minecraft:air"
HOE, HOE_DURABILITY = "minecraft:iron_hoe", 100
RED_COLONY = "arris:red_mushroom_colony"
# 压在沃土耕地上的东西 -> 下面该是哪几样（JE：实心的变回沃土；南瓜、栅栏门不算；地毯不实心）。没压住的干、湿都算：没水的湿沃土耕地每次随机刻
# 有 RichSoilRules.dryChance()（约 0.18）的概率变干（2026-12-09 实机：144 格、规则值 1，30 秒干了 11 格），量的那几秒里可能正好轮到
TURNED, KEPT = (RICH,), (FARMLAND, MOIST)
COVERS = (("minecraft:stone", TURNED), ("minecraft:oak_fence", TURNED), ("minecraft:pumpkin", KEPT), ("minecraft:fence_gate", KEPT),
          ("minecraft:white_carpet", KEPT))
UP, ROW_Z, VINE_HEIGHT = 1, -8, 7
_run = {}


def _enum():
    return serverApi.GetMinecraftEnum()


def _held(playerId):
    return compFactory.CreateItem(playerId).GetPlayerItem(_enum().ItemPosType.CARRIED, 0, True) or {}


def _hold(playerId, item):
    compFactory.CreateItem(playerId).SetEntityItem(_enum().ItemPosType.CARRIED, item, 0)


def _layout(foot):
    """各格的坐标：{名字: 地面那一格}（藤蔓是挂藤蔓的那块沃土）。"""
    x, y, z = foot
    cells = {"hoe_open": (x, y, z + ROW_Z), "hoe_covered": (x + 1, y, z + ROW_Z)}
    for index, (cover, _expected) in enumerate(COVERS):
        cells["cover_" + cover.split(":")[1]] = (x + 2 + index, y, z + ROW_Z)
    cells.update({"mushroom_compost": (x + 8, y, z + ROW_Z), "mushroom_rich": (x + 9, y, z + ROW_Z),
                  "mushroom_blocked": (x + 10, y, z + ROW_Z)})
    for index, name in enumerate(("vine_one", "vine_two", "engine_one", "engine_two")):
        cells[name] = (x + index * 2, y + VINE_HEIGHT, z + ROW_Z - 2)
    return cells


def _plan(cells):
    plan = []
    for name, ground in sorted(cells.items()):
        groundName = MOIST if name.startswith("cover_") else (COMPOST if name in ("mushroom_compost", "mushroom_blocked") else RICH)
        covered = name in ("hoe_covered", "mushroom_blocked")
        plan += [((ground[0], ground[1] + up, ground[2]), GLASS if covered and up == 1 else AIR, 0) for up in (3, 2, 1)]
        plan.append((ground, groundName, 0))
        if name.startswith("vine") or name.startswith("engine"):
            plan += [((ground[0], ground[1] - 1, ground[2]), "minecraft:cave_vines", 0)]
            if name.endswith("_two"):
                plan += [((ground[0], ground[1] - 2, ground[2]), "minecraft:cave_vines", 0)]
    return plan


def _vines(cells, dim):
    """挂好的藤蔓设上长度：一节的 5，两节的上面 3、下面 4。"""
    states = compFactory.CreateBlockState(levelId)

    def setAge(pos, age):
        merged = states.GetBlockStates(pos, dim) or {}
        merged[RichSoilRules.VINE_AGE] = age
        states.SetBlockStates(pos, merged, dim)

    for name, ground in cells.items():
        if name.startswith("vine") or name.startswith("engine"):
            setAge(_below(ground), 3 if name.endswith("_two") else 5)
            if name.endswith("_two"):
                setAge(_below(ground, 2), 4)


def _look(pos, dim):
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dim) or {}
    return {"name": Scene.nameAt(pos, dim), "age": states.get(RichSoilRules.VINE_AGE), "growth": states.get(ColonyRules.GROWTH_STATE)}


def _hoe(playerId, ground, dim):
    _hold(playerId, {"newItemName": HOE, "newAuxValue": 0, "count": 1, "durability": HOE_DURABILITY})
    ResetPlayerUsedCD(playerId)
    args = {"itemDict": _held(playerId), "blockName": RICH, "x": ground[0], "y": ground[1], "z": ground[2], "face": UP, "dimensionId": dim,
            "entityId": playerId}
    Scene.inSurvival(playerId, RichSoil.OnHoeRichSoil, args)
    return {"ground": Scene.nameAt(ground, dim), "durability": _held(playerId).get("durability"), "via": "handler"}


def _mushroom(playerId, ground):
    _hold(playerId, {"newItemName": "minecraft:red_mushroom", "newAuxValue": 0, "count": 4})
    ResetPlayerUsedCD(playerId)
    used = compFactory.CreateBlockInfo(playerId).PlayerUseItemToPos(ground, _enum().ItemPosType.CARRIED, 0, UP)
    return used, _held(playerId).get("count")


def _covers(cells, dim):
    found = {}
    for cover, expected in COVERS:
        ground = cells["cover_" + cover.split(":")[1]]
        found[cover] = {"ground": Scene.nameAt(ground, dim), "expected": list(expected)}
    return found


def _box(pos, dim):
    box = BoardSupport.boxOf(compFactory.CreateBlockInfo(levelId).GetBlockCollision(pos, dim), pos)
    return [round(value, 4) for value in box] if box else box


def _verdict(result):
    hoe, covers, vines, mushroom = result["hoe"], result["cover"], result["vines"], result["mushroom"]
    checks = {"hoe_open": hoe["open"] == {"ground": FARMLAND, "durability": HOE_DURABILITY - 1, "via": "handler"},
              "hoe_covered": hoe["covered"]["ground"] == RICH and hoe["covered"]["durability"] == HOE_DURABILITY,
              "vine_one_head": vines["one"] == {"name": RichSoilRules.CAVE_VINES_HEAD_BERRIES, "age": 5, "growth": None},
              "vine_two_body": vines["two"] == {"name": RichSoilRules.CAVE_VINES_BODY_BERRIES, "age": 3, "growth": None},
              "mushroom_blocked": mushroom["blocked"]["above"] == GLASS and mushroom["blocked"]["count"] == 4,
              "mode_back": result["mode"][0] == result["mode"][1]}
    if "collect" in result:
        checks["covers"] = all(row["ground"] in row["expected"] for row in covers.values())
    else:
        checks["covers_wait_a_tick"] = all(row["ground"] in KEPT for row in covers.values())
    if mushroom["exercised"]:
        checks["mushroom_compost_single"] = mushroom["compost"]["seen"] == {"name": RED_COLONY, "age": None, "growth": 0}
        checks["mushroom_rich_age_zero"] = mushroom["rich"]["seen"]["growth"] == ColonyRules.GROWTH_OF_AGE[0]
    return {"ok": all(checks.values()), "checks": checks}


def _engineBoneMeal(cells, dim):
    """对照：引擎自己的骨粉催同样挂好的藤蔓（UseItemToPos 不发事件），读回换成的方块。"""
    game, found = compFactory.CreateGame(levelId), {}
    for name in ("engine_one", "engine_two"):
        ground = cells[name]
        top = (ground[0], ground[1] - 1, ground[2])
        used = game.UseItemToPos({"newItemName": "minecraft:bone_meal", "newAuxValue": 0, "count": 1}, dim, top, UP)
        found[name] = {"used": used is not None, "seen": _look(top, dim)}
    ours = {"engine_one": RichSoilRules.CAVE_VINES_HEAD_BERRIES, "engine_two": RichSoilRules.CAVE_VINES_BODY_BERRIES}
    found["agrees"] = all(found[name]["seen"]["name"] == ours[name] for name in ours)
    return found


def mcdk_test_rich_soil_start():
    """测试函数：摆场地、锄、压、催藤蔓、放蘑菇，当场读一遍；约 3 秒后调 collect。"""
    if "run" in _run:
        return {"case": "rich_soil_start", "ok": False, "error": "already running"}
    playerId, foot, dim = Scene.player()
    if playerId is None:
        return {"case": "rich_soil_start", "ok": False, "error": "no player"}
    cells = _layout(foot)
    saved, wrong = Scene.build(_plan(cells), dim)
    if wrong:
        return {"case": "rich_soil_start", "ok": False, "error": "not_placed", "wrong": wrong[:6], "not_restored": Scene.restore(saved, dim)}
    _vines(cells, dim)
    low = tuple(min(pos[axis] for pos in cells.values()) - 3 for axis in range(3))
    high = tuple(max(pos[axis] for pos in cells.values()) + 4 for axis in range(3))
    known = set(_items(low, high, dim))
    held, mode = _held(playerId) or None, Scene.gameMode(playerId)
    result = {"case": "rich_soil_start", "hoe": {"open": _hoe(playerId, cells["hoe_open"], dim)}}
    result["hoe"]["covered"] = _hoe(playerId, cells["hoe_covered"], dim)
    boxes = {}
    for cover, _expected in COVERS:
        above = _above(cells["cover_" + cover.split(":")[1]])
        Scene.put(above, cover, dim)
        boxes[cover] = _box(above, dim)
    result["cover"] = _covers(cells, dim)
    result["boxes"] = boxes
    world = FarmWorld(dim)
    for name in ("vine_one", "vine_two"):
        RichSoil._boostHanging(world, _below(cells[name]))
    result["vines"] = {"one": _look(_below(cells["vine_one"]), dim), "two": _look(_below(cells["vine_two"]), dim),
                       "two_lower": _look(_below(cells["vine_two"], 2), dim)}
    result["engine"] = _engineBoneMeal(cells, dim)
    mushroom = {}
    for name in ("compost", "rich", "blocked"):
        ground = cells["mushroom_" + name]
        used, count = _mushroom(playerId, ground)
        mushroom[name] = {"used": used, "count": count, "above": Scene.nameAt(_above(ground), dim), "seen": _look(_above(ground), dim)}
    mushroom["exercised"] = mushroom["compost"]["above"] == RED_COLONY or mushroom["rich"]["above"] == RED_COLONY
    result["mushroom"] = mushroom
    result["mode"] = [mode, Scene.gameMode(playerId)]
    _hold(playerId, held)
    _run["run"] = {"cells": cells, "dim": dim, "saved": saved, "started": time.time(), "box": (low, high), "known": known, "result": result}
    result["collect_after_seconds"] = 3
    result.update(_verdict(result))
    return result


def mcdk_test_rich_soil_collect():
    """测试函数：读压住的沃土耕地、有机肥上的蘑菇，换回原来的方块、删掉新掉的掉落物。"""
    run = _run.pop("run", None)
    if not run:
        return {"case": "rich_soil_collect", "ok": False, "error": "not started"}
    cells, dim, result = run["cells"], run["dim"], dict(run["result"])
    result.update({"case": "rich_soil_collect", "collect": True, "cover": _covers(cells, dim), "seconds": round(time.time() - run["started"], 1)})
    result["mushroom_later"] = _look(_above(cells["mushroom_compost"]), dim)
    verdict = _verdict(result)
    if result["mushroom"]["exercised"]:
        verdict["checks"]["mushroom_compost_still_single"] = result["mushroom_later"]["growth"] == 0
        verdict["ok"] = all(verdict["checks"].values())
    result.update(verdict)
    result["not_restored"] = Scene.restore(run["saved"], dim)            # 倒着放回：藤蔓、压上去的东西先换回，再换地面
    low, high = run["box"]
    swept = [entityId for entityId in _items(low, high, dim) if entityId not in run["known"]]
    for entityId in swept:
        DestroyEntity(entityId)
    result["swept"] = len(swept)
    return result


def _above(pos, height=1):
    return (pos[0], pos[1] + height, pos[2])


def _below(pos, depth=1):
    return (pos[0], pos[1] - depth, pos[2])


def _items(low, high, dim):
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, dim) or []
    return [entityId for entityId in found if GetEngineTypeStr(entityId) == "minecraft:item"]
