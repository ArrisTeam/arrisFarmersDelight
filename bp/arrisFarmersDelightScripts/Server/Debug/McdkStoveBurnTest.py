# -*- coding: utf-8 -*-
"""McdkStoveBurnTest - 站在点燃的炉灶上被烫：抗火药水挡不住、防火的生物不挨烫（对照表 B-032）的游戏内自检（服务端）

测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用，不会自动运行，没有 RPC 端点。接线在 Server/Stove.OnStandOnStove（伤害类型 campfire），
规则在 Shared/Rules/StoveBurn.py。两步，中间等约 5 秒：
    from arrisFarmersDelightScripts.Server.Debug import McdkStoveBurnTest as T
    return T.mcdk_test_stove_burn_start()     # 摆场地、核对摆上了没有；之后全由定时器做完、当场还原
    return T.mcdk_test_stove_burn_collect()   # 约 5 秒后：交回结果；太早调说 too early，什么都不动
start：第一个玩家头顶上方 30 格摆一排三个点燃的炉灶（arris:stove，原来的方块记着）：玩家站第一个，第二个上面一头猪、第三个上面一只炽足兽
（原版带 minecraft:fire_immune），两只用玻璃围住（四面两层、头顶一块）。没摆全（方块没放上、生物没生成）就还原、返回 ok False 和 not_placed。
摆好以后：自然回血关掉、难度改成简单（和平难度回血太快，量不准）、玩家改成生存、三个都回满血、玩家身上的抗火拿掉，然后：
    2 秒：记三个各掉了几点血（plain），玩家和猪加 10 秒抗火（不冒粒子），再回满血；
    4 秒：再记一次（fire_resistance），拿掉抗火、回满血，玩家改回原来的模式、放回原处，游戏规则和难度改回去，删掉两只生物、还原场地。
另外挂一个只记不改的 DamageEvent 探针（优先级 -100）：这几只挨的伤害的 cause 和数（JE 的 stove_burn 是 1.0）；
start 到 4 秒之间还给 Server/Stove 的 HurtPacer.step、_frostWalker 各套一层只数不改的壳：每段里每只来了几次站立事件、真调了几次 Hurt、
读了几次脚上那件（查冰霜行者）。collect 返回：lost {plain: {player, pig, strider}, fire_resistance: {...}}、causes、armor（玩家的盔甲）、
counts {plain / fire_resistance: {stand: 站立事件数, calls: 真调 Hurt 的次数, boots: 读脚上那件的次数, damage: campfire 伤害事件数}，各按 player / pig / strider}、
not_restored（没放回去的格子，SceneUndo，不影响 ok；start 没摆全、还原了的那次也有）。
算过的标准（ok）：两次玩家、猪都掉了 3 点以上（每 0.5 秒 1 点，2 秒里 4 下上下；带抗火的那 2 秒也一样——JE 的 stove_burn 不在 is_fire 里），
炽足兽两次都是 0；探针记到的烫伤 cause 都是 campfire；paced：玩家、猪每段 掉的点数 ≤ calls ≤ boots ≤ CALLS_MAX（只在真要扎的那一刻读脚上那件。
2026-12-17 第七轮、第八轮以前每个踩炉事件都调 GetEquItemEnchant 查冰霜行者，空脚时引擎每次往调试日志写一行 get_item_damaged_value_by_equ，4 秒 322 / 328 行）。
stand 照实记。2026-12-17 第八轮实机：站立事件一刻两次，stand 每段 80 ~ 84，calls、boots 每段 8 ~ 9（第 5 刻那次被引擎的无敌帧挡掉），都算对。
2026-12-10 主会话实机：ok。两段 2 秒玩家掉 4 / 4、猪 5 / 4、炽足兽 0，cause 全是 campfire、每次 1.0：抗火挡不住 campfire（Strata 研究说
"火焰伤害"只有 fire / fire_tick / lava / magma）、GetComponents 读得到炽足兽的 minecraft:fire_immune、Hurt 认 "campfire"；模式、难度、自然回血都改回去了。
没量的：盔甲减不减它（玩家没穿盔甲）、campfire 致死时给哪句死亡信息。炽足兽用 /summon 带 spawn_adult 生成（entity_spawned 有 10% 驮着别的），在那一格里找回它。
"""
import math

from . import SceneUndo
from .. import Stove
from ..EventRegistry import registerHandler
from ..Helpers.Engine import compFactory, levelId, serverApi, System, DestroyEntity, GetEngineTypeStr
from ...Shared.Rules import StoveBurn

ABOVE = 30
STOVE, GLASS = "arris:stove", "minecraft:glass"
PIG, STRIDER = "minecraft:pig", "minecraft:strider"
EACH = 2.0
RESISTANCE, RESISTANCE_SECONDS = "fire_resistance", 10
EASY = 1
CALLS_MAX = 12              # 每段 2 秒里一只最多真调几次 Hurt、读几次脚上那件（站立事件一刻两次时 8 ~ 9 次；每个踩炉事件都做是 80 次上下）
_run, _real = {}, {}


@registerHandler("DamageEvent", priority=-100)
def _noteStoveHurts(args):
    # 只记、不改：场地里这几只挨的伤害
    run = _run.get("burn")
    if run is None or run["done"] or args.get("entityId") not in run["who"].values():
        return
    run["causes"].append((args.get("cause"), args.get("damage")))
    if args.get("cause") == Stove.BURN_CAUSE:
        _note("damage", args.get("entityId"))


def _window():
    return {"stand": {}, "calls": {}, "boots": {}, "damage": {}}


def _note(kind, entityId):
    """还没收场时，给这一段里 entityId 那一只的 kind 记一次。"""
    run = _run.get("burn")
    who = dict((value, key) for key, value in run["who"].items()).get(entityId) if run is not None and not run["done"] else None
    if who:
        run["window"][kind][who] = run["window"][kind].get(who, 0) + 1


def _counted(step):
    """Stove._burns.step 外面套的壳：只数不改（每次站立事件、每次放行），4 秒那一步拿掉。"""
    def counting(entityId, now, burning, confirm=None):
        released = step(entityId, now, burning, confirm)
        _note("stand", entityId)
        if released:
            _note("calls", entityId)
        return released
    return counting


def _countedBoots(read):
    """Stove._frostWalker 外面套的壳：只数不改（每读一次脚上那件），4 秒那一步拿掉。"""
    def counting(entityId):
        _note("boots", entityId)
        return read(entityId)
    return counting


def _wrap():
    _unwrap()
    Stove._burns.step, _real["frostWalker"] = _counted(Stove._burns.step), Stove._frostWalker
    Stove._frostWalker = _countedBoots(Stove._frostWalker)


def _unwrap():
    Stove._burns.__dict__.pop("step", None)
    if "frostWalker" in _real:
        Stove._frostWalker = _real.pop("frostWalker")


def _attr():
    return serverApi.GetMinecraftEnum().AttrType


def _health(entityId):
    return compFactory.CreateAttr(entityId).GetAttrValue(_attr().HEALTH)


def _heal(entityId):
    attr = compFactory.CreateAttr(entityId)
    attr.SetAttrValue(_attr().HEALTH, attr.GetAttrMaxValue(_attr().HEALTH))


def _put(pos, name, dim):
    return compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": name, "aux": 0}, 0, dim)


def _name(pos, dim):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dim) or {}).get("name") or "minecraft:air"


def _layout(x, y, z):
    """(坐标, 方块) 的清单：三个炉灶，后两个外面围玻璃。"""
    cells = []
    for k in range(3):
        sx = x + 2 + 4 * k
        cells.append(((sx, y, z), STOVE))
        if k == 0:
            continue
        for dy in (1, 2):
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                cells.append(((sx + dx, y + dy, z + dz), GLASS))
        cells.append(((sx, y + 3, z), GLASS))
    return cells


def _record(key):
    run = _run["burn"]
    run["lost"][key] = dict((who, round(run["full"][who] - _health(entityId), 3)) for who, entityId in run["who"].items())
    run["counts"][key], run["window"] = run["window"], _window()


def _healAll():
    run = _run["burn"]
    for who, entityId in run["who"].items():
        _heal(entityId)
        run["full"][who] = _health(entityId)


def _middle():
    run = _run["burn"]
    _record("plain")
    for who in ("player", "pig"):
        compFactory.CreateEffect(run["who"][who]).AddEffectToEntity(RESISTANCE, RESISTANCE_SECONDS, 0, False)
    _healAll()
    compFactory.CreateGame(levelId).AddTimer(EACH, _finish)


def _finish():
    run = _run["burn"]
    _record("fire_resistance")
    _unwrap()
    for who in ("player", "pig"):
        compFactory.CreateEffect(run["who"][who]).RemoveEffectFromEntity(RESISTANCE)
    playerId = run["who"]["player"]
    _heal(playerId)
    compFactory.CreatePlayer(playerId).SetPlayerGameType(run["mode"])
    compFactory.CreatePos(playerId).SetFootPos(run["home"])
    game = compFactory.CreateGame(levelId)
    game.SetGameRulesInfoServer({"option_info": {"natural_regeneration": run["regen"]}})
    game.SetGameDifficulty(run["difficulty"])
    for who in ("pig", "strider"):
        DestroyEntity(run["who"][who])
    run["not_restored"] = SceneUndo.restore(run["original"], run["dim"], inOrder=True)
    run["done"] = True


def _strider(playerId, cell, dim):
    """在 cell 这一格生成一只成年炽足兽：/summon 带出生事件 spawn_adult（原版 entity_spawned 有 10% 驮着别的东西、50% 是幼年），
    再在这一格里找它；找不到返回 None。"""
    x, y, z = cell
    compFactory.CreateCommand(levelId).SetCommand("/summon %s %.2f %.2f %.2f 0 0 spawn_adult" % (STRIDER, x + 0.5, y, z + 0.5), playerId)
    found = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, (x, y, z), (x + 1, y + 2, z + 1), dim) or []
    return next((entityId for entityId in found if GetEngineTypeStr(entityId) == STRIDER), None)


def _undo(original, dim, spawned):
    """删掉生成了的生物，放回原来的方块；返回没放回去的格子。"""
    for entityId in spawned:
        if entityId:
            DestroyEntity(entityId)
    return SceneUndo.restore(original, dim, inOrder=True)


def mcdk_test_stove_burn_start():
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "stove_burn_start", "ok": False, "error": "no player"}
    playerId = players[0]
    dim = compFactory.CreateDimension(playerId).GetEntityDimensionId()
    home = tuple(compFactory.CreatePos(playerId).GetFootPos())
    x, y, z = int(math.floor(home[0])), int(math.floor(home[1])) + ABOVE, int(math.floor(home[2]))
    layout = _layout(x, y, z)
    original = [(pos, SceneUndo.snapshot(pos, dim)) for pos, _block in layout]
    notPlaced = []
    for pos, name in layout:
        _put(pos, name, dim)
        if _name(pos, dim) != name:
            notPlaced.append((pos, name))
    spawned = []
    if not notPlaced:
        spawned = [System.CreateEngineEntityByTypeStr(PIG, (x + 6.5, y + 1.0, z + 0.5), (0.0, 0.0), dim), _strider(playerId, (x + 10, y + 1, z), dim)]
        notPlaced.extend(kind for kind, entityId in zip((PIG, STRIDER), spawned) if not entityId)
    if notPlaced:
        return {"case": "stove_burn_start", "ok": False, "not_placed": notPlaced[:5], "not_restored": _undo(original, dim, spawned)}
    game = compFactory.CreateGame(levelId)
    rules = (game.GetGameRulesInfoServer() or {}).get("option_info") or {}
    run = {"dim": dim, "home": home, "original": original, "mode": game.GetPlayerGameType(playerId),
           "regen": rules.get("natural_regeneration", True) is not False, "difficulty": game.GetGameDiffculty(),
           "who": {"player": playerId, "pig": spawned[0], "strider": spawned[1]}, "full": {}, "lost": {}, "causes": [], "done": False,
           "counts": {}, "window": _window()}
    armor = compFactory.CreateItem(playerId).GetPlayerAllItems(serverApi.GetMinecraftEnum().ItemPosType.ARMOR, True) or []
    run["armor"] = [(item or {}).get("newItemName") for item in armor]
    game.SetGameRulesInfoServer({"option_info": {"natural_regeneration": False}})
    game.SetGameDifficulty(EASY)
    compFactory.CreatePlayer(playerId).SetPlayerGameType(0)
    compFactory.CreateEffect(playerId).RemoveEffectFromEntity(RESISTANCE)
    compFactory.CreatePos(playerId).SetFootPos((x + 2.5, y + 1.0, z + 0.5))
    _run["burn"] = run
    _wrap()
    _healAll()
    game.AddTimer(EACH, _middle)
    return {"case": "stove_burn_start", "ok": True, "stoves": [pos for pos, name in layout if name == STOVE], "collect_after": EACH * 2 + 1}


def mcdk_test_stove_burn_collect():
    run = _run.get("burn")
    if run is None:
        return {"case": "stove_burn", "ok": False, "error": "先调 mcdk_test_stove_burn_start"}
    if not run["done"]:
        return {"case": "stove_burn", "ok": False, "error": "too early", "lost": run["lost"]}
    _run.pop("burn")
    lost = run["lost"]
    burnCauses = set(cause for cause, damage in run["causes"] if damage == StoveBurn.DAMAGE)
    counts = run["counts"]
    paced = all(lost[key][who] <= counts[key]["calls"].get(who, 0) <= counts[key]["boots"].get(who, 0) <= CALLS_MAX
                for key in ("plain", "fire_resistance") for who in ("player", "pig"))
    ok = (all(lost[key]["player"] >= 3 and lost[key]["pig"] >= 3 and lost[key]["strider"] == 0 for key in ("plain", "fire_resistance"))
          and burnCauses == set(["campfire"]) and paced)
    return {"case": "stove_burn", "ok": ok, "lost": lost, "counts": counts, "paced": paced, "causes": run["causes"], "armor": run["armor"],
            "not_restored": run["not_restored"]}
