# -*- coding: utf-8 -*-
"""McdkMobFoodTest - 村民、猪灵、蜜蜂认农夫乐事的东西（运行时加组件，Server/AnimalFood.py）的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。对照表 C-109、C-111 / C-292、C-061 / C-293、C-291。分两步，中间等约 12 秒：
    from arrisFarmersDelightScripts.Server.Debug import McdkMobFoodTest as T
    return T.mcdk_test_mob_food_start()     # 在第一个玩家北边 6 格一排 /summon：两只村民、猪灵、成年蜜蜂、小蜜蜂
    return T.mcdk_test_mob_food_collect()   # 约 12 秒后、15 秒内：交回结果，删掉生成的生物（名字是 fdtest_mob_ 开头的都删）和扔出去的物品
别过 15 秒：原版 piglin.json 里猪灵在主世界 15 秒后会变成僵尸猪灵。
村民（2026-12-10 实机量的）：/summon minecraft:villager_v2 … 在 3.10 返回 False（带不带出生事件都一样）；
/summon minecraft:villager x y z 0 0 minecraft:entity_spawned <名字> 一两秒后是 minecraft:villager_v2、名字还在、职业随机（量到过渔夫、牧师），
再 TriggerCustomEvent minecraft:become_farmer / minecraft:become_librarian（返回 True，定义栈里出现 +farmer / +librarian）；
换职业 1.5 秒后给农民触发 minecraft:schedule_work_farmer、当场读：shareables 还只有原版的（小麦种子、面包）；再过 2 秒读：本包的补上了；
又过 6 秒再读：一样长（没有越发越长）。所以按类型 minecraft:villager_v2 + 名字找村民，两次读都放在农民上班的 3.5 秒以后：
    0.3 秒：找猪灵、蜜蜂；1 秒：读它们（before）；1.2 秒：猪灵脚下扔金刀 1 把，拿野生胡萝卜喂成年、小蜜蜂（PlayerUseItemToEntity）；4 秒：再读（after）；
    2.5 秒、3.5 秒：找变成 villager_v2 的两只、换职业（2.5 秒没找到的 3.5 秒再找，换过的不再触发）；5 秒：农民上班；
    8.5 秒：读两只村民（before），农民脚下扔卷心菜、卷心菜种子各 4 个，图书管理员脚下扔番茄 4 个；11 秒：再读（after）。
EntityPickupItemServerEvent / PlayerFeedEntityServerEvent 记谁捡了什么、喂上了什么。
算过的标准（problems 为空）：农民（behavior_peasant / work_schedule_farmer）的 shareables 里有卷心菜、卷心菜种子、稻米，图书管理员（behavior_non_peasant）
的有卷心菜、洋葱，没有卷心菜种子；猪灵的 shareables 有金刀；成年蜜蜂的 tempt、breedable，小蜜蜂的 tempt、ageable 有野生作物。
results 里每只还有 before / after 两次读数（stack 是定义栈），村民有 become（换职业的 TriggerCustomEvent 返回），农民有 work（上班的）。
捡没捡、喂没喂上（pickups / feeds）只记下、不算对错：村民、猪灵什么时候去捡看 AI，几秒里不一定捡；真去种、真去采要人看。
"""
import json
import time

from ...QuModLibs.Server import ListenForEvent
from ..Helpers.Engine import compFactory, levelId, serverApi, System, DestroyEntity, GetCarriedItem, SetCarriedItem

VILLAGER, VILLAGER_V2 = "minecraft:villager", "minecraft:villager_v2"
TAG = "fdtest_mob_"
# (名字, /summon 的类型, 找的时候认的类型, /summon 的出生事件, 找到以后触发的事件（换职业）, 要看的 {组件: [应在的物品]}, 不应在的 {组件: [物品]})
CASES = (
    ("farmer", VILLAGER, VILLAGER_V2, "minecraft:entity_spawned", "minecraft:become_farmer",
     {"minecraft:shareables": ["arris:cabbage", "arris:cabbage_seeds", "arris:rice"]}, {}),
    ("librarian", VILLAGER, VILLAGER_V2, "minecraft:entity_spawned", "minecraft:become_librarian",
     {"minecraft:shareables": ["arris:cabbage", "arris:onion"]}, {"minecraft:shareables": ["arris:cabbage_seeds"]}),
    ("piglin", "minecraft:piglin", "minecraft:piglin", "spawn_adult", None, {"minecraft:shareables": ["arris:golden_knife"]}, {}),
    ("bee_adult", "minecraft:bee", "minecraft:bee", "minecraft:spawn_adult", None,
     {"minecraft:behavior.tempt": ["arris:wild_carrots"], "minecraft:breedable": ["arris:wild_rice"]}, {}),
    ("bee_baby", "minecraft:bee", "minecraft:bee", "minecraft:entity_born", None,
     {"minecraft:behavior.tempt": ["arris:wild_onions"], "minecraft:ageable": ["arris:wild_carrots"]}, {}),
)
VILLAGERS = tuple(case[0] for case in CASES if case[4])
OTHERS = tuple(case[0] for case in CASES if not case[4])
DROPS = (("farmer", "arris:cabbage", 4), ("farmer", "arris:cabbage_seeds", 4), ("librarian", "arris:tomato", 4),
         ("piglin", "arris:golden_knife", 1))
FEED = "arris:wild_carrots"
COLLECT_AFTER = 12
_state = {"entities": {}, "results": {}, "pickups": [], "feeds": [], "dropped": [], "watching": False, "listened": False,
          "player": None, "hand": None, "started": 0.0}


def _onPickup(args):
    if _state["watching"] and args.get("entityId") in _state["entities"].values():
        _state["pickups"].append((args.get("entityId"), (args.get("itemDict") or {}).get("newItemName")))


def _onFeed(args):
    if _state["watching"] and args.get("entityId") in _state["entities"].values():
        _state["feeds"].append((args.get("entityId"), (args.get("itemDict") or {}).get("newItemName")))


def _tagged():
    """世界里名字是 fdtest_mob_ 开头的实体：{实体 id: (类型, 名字)}。"""
    found = {}
    for entityId, info in (serverApi.GetEngineActor() or {}).items():
        name = compFactory.CreateName(entityId).GetName()
        if name and name.startswith(TAG):
            found[entityId] = ((info or {}).get("identifier"), name)
    return found


def _find():
    """按 找的时候认的类型 + 名字 找还没找到的那几只（村民要等它变成 villager_v2）。"""
    tagged = _tagged()
    for name, _summon, entityType, _event, _then, _want, _not in CASES:
        if name not in _state["entities"]:
            for entityId, seen in tagged.items():
                if seen == (entityType, TAG + name):
                    _state["entities"][name] = entityId
                    break


def _read(phase, names):
    _find()
    for name, _summon, _type, _event, _then, want, notWanted in CASES:
        if name not in names:
            continue
        entityId = _state["entities"].get(name)
        if not entityId or not compFactory.CreateEngineType(entityId).GetEngineTypeStr():
            _state["results"].setdefault(name, {})[phase] = {"gone": True}
            continue
        components = compFactory.CreateEntityEvent(entityId).GetComponents() or {}
        seen = {}
        for component in set(want) | set(notWanted):
            text = json.dumps(components.get(component)) if component in components else None
            seen[component] = {"present": text is not None,
                               "has": [item for item in list(want.get(component, [])) + list(notWanted.get(component, [])) if text and item in text]}
        _state["results"].setdefault(name, {})[phase] = {
            "stack": compFactory.CreateEntityDefinitions(entityId).GetEntityDefinitions(), "components": seen}


def _become():
    """村民变成 villager_v2 以后换职业；这一次没找到的下一次再找，换过的不再触发。"""
    _find()
    for name, _summon, _type, _event, become, _want, _not in CASES:
        entityId = _state["entities"].get(name)
        if become and entityId and "become" not in _state["results"].get(name, {}):
            _state["results"].setdefault(name, {})["become"] = compFactory.CreateEntityEvent(entityId).TriggerCustomEvent(entityId, become)


def _work():
    entityId = _state["entities"].get("farmer")
    if entityId:
        _state["results"].setdefault("farmer", {})["work"] = compFactory.CreateEntityEvent(entityId).TriggerCustomEvent(
            entityId, "minecraft:schedule_work_farmer")


def _act(names):
    playerId = _state["player"]
    for name, item, count in DROPS:
        entityId = _state["entities"].get(name) if name in names else None
        if entityId:
            x, y, z = compFactory.CreatePos(entityId).GetFootPos()
            dim = compFactory.CreateDimension(entityId).GetEntityDimensionId()
            _state["dropped"].append(System.CreateEngineItemEntity({"itemName": item, "count": count, "auxValue": 0}, dim, (x, y + 0.5, z)))
    for name in ("bee_adult", "bee_baby"):
        entityId = _state["entities"].get(name) if name in names else None
        if entityId:
            SetCarriedItem(playerId, {"newItemName": FEED, "newAuxValue": 0, "count": 4})
            _state["results"].setdefault(name, {})["fed"] = compFactory.CreateBlockInfo(playerId).PlayerUseItemToEntity(entityId)


def mcdk_test_mob_food_start():
    """生成以后按文件头的时间表找、换职业、读、扔东西、喂、再读；约 12 秒后（15 秒内）调 mcdk_test_mob_food_collect()。"""
    players = serverApi.GetPlayerList()
    if not players:
        return {"case": "mob_food", "ok": False, "error": "no player"}
    playerId = players[0]
    x, y, z = compFactory.CreatePos(playerId).GetFootPos()
    _state.update(entities={}, results={}, pickups=[], feeds=[], dropped=[], watching=True, player=playerId,
                  hand=GetCarriedItem(playerId, True), started=time.time())
    if not _state["listened"]:
        _state["listened"] = True
        ListenForEvent("EntityPickupItemServerEvent", None, _onPickup)
        ListenForEvent("PlayerFeedEntityServerEvent", None, _onFeed)
    command, summoned = compFactory.CreateCommand(levelId), {}
    for step, (name, entityType, _type, event, _then, _want, _not) in enumerate(CASES):
        summoned[name] = command.SetCommand("/summon %s %d %d %d 0 0 %s %s%s" % (
            entityType, int(x) - 4 + 3 * step, int(y), int(z) - 6, event, TAG, name), playerId)
    _find()
    game = compFactory.CreateGame(levelId)
    steps = ((0.3, _find, ()), (1.0, _read, ("before", OTHERS)), (1.2, _act, (OTHERS,)), (4.0, _read, ("after", OTHERS)),
             (2.5, _become, ()), (3.5, _become, ()), (5.0, _work, ()),
             (8.5, _read, ("before", VILLAGERS)), (8.6, _act, (VILLAGERS,)), (11.0, _read, ("after", VILLAGERS)))
    for seconds, func, args in steps:
        game.AddTimer(seconds, func, *args)
    return {"case": "mob_food", "started": True, "summoned": summoned, "found": sorted(_state["entities"]),
            "collect_after_seconds": COLLECT_AFTER}


def _checks():
    problems = []
    for name, _summon, _type, _event, _then, want, notWanted in CASES:
        result = _state["results"].get(name)
        if not result:
            problems.append("%s 没生成出来" % name)
            continue
        for phase in ("before", "after"):
            reading = result.get(phase) or {}
            if reading.get("gone") or not reading:
                problems.append("%s %s：读不到了" % (name, phase))
                continue
            for component, items in want.items():
                missing = [item for item in items if item not in reading["components"].get(component, {}).get("has", ())]
                if missing:
                    problems.append("%s %s：%s 里没有 %s" % (name, phase, component, missing))
            for component, items in notWanted.items():
                extra = [item for item in items if item in reading["components"].get(component, {}).get("has", ())]
                if extra:
                    problems.append("%s %s：%s 里不该有 %s" % (name, phase, component, extra))
    return problems


def mcdk_test_mob_food_collect():
    """交回结果（每只两次的读数、捡了什么、喂食事件），删掉名字是 fdtest_mob_ 开头的实体（没变过来的老村民、晚变过来的也删）和没被捡走的物品。"""
    _state["watching"] = False
    names = dict((entityId, name) for name, entityId in _state["entities"].items())
    pickups, feeds = {}, {}
    for entityId, item in _state["pickups"]:
        pickups.setdefault(names.get(entityId, entityId), []).append(item)
    for entityId, item in _state["feeds"]:
        feeds.setdefault(names.get(entityId, entityId), []).append(item)
    problems = _checks()
    for entityId in set(_state["entities"].values()) | set(_tagged()) | set(_state["dropped"]):
        DestroyEntity(entityId)
    if _state["player"]:
        SetCarriedItem(_state["player"], _state["hand"] or {"newItemName": "minecraft:air", "count": 0})
    return {"case": "mob_food", "ok": not problems, "problems": problems, "results": _state["results"], "pickups": pickups,
            "feeds": feeds, "seconds": round(time.time() - _state["started"], 2)}
