# -*- coding: utf-8 -*-
"""McdkMobFoodTest - 村民、猪灵、蜜蜂认农夫乐事的东西（运行时加组件，Server/AnimalFood.py）的游戏内自检（服务端）：测试函数，仅供 MCDK-MCP 的 execute_code / 开发调试调用

不会自动运行，没有 RPC 端点。对照表 C-109、C-111 / C-292、C-061 / C-293、C-291。分两步，中间等约 6 秒：
    from arrisFarmersDelightScripts.Server.Debug import McdkMobFoodTest as T
    return T.mcdk_test_mob_food_start()     # 在第一个玩家北边 6 格一排 /summon：农民、图书管理员、猪灵、成年蜜蜂、小蜜蜂
    return T.mcdk_test_mob_food_collect()   # 约 6 秒后：交回结果，删掉生成的生物和扔出去的物品
0.6 秒：农民触发 minecraft:schedule_work_farmer（上班那一组的 shareables）；1 秒：读每只的定义栈、GetComponents 里那几个组件带没带本包的东西；
1.2 秒：农民脚下扔卷心菜、卷心菜种子各 4 个，图书管理员脚下扔番茄 4 个，猪灵脚下扔金刀 1 把（EntityPickupItemServerEvent 记谁捡了什么），
拿野生胡萝卜喂成年、小蜜蜂（PlayerUseItemToEntity，PlayerFeedEntityServerEvent 记下）；4 秒再读一遍组件。
算过的标准（problems 为空）：农民（behavior_peasant / work_schedule_farmer）的 shareables 里有卷心菜、卷心菜种子，图书管理员（behavior_non_peasant）
的有卷心菜、没有卷心菜种子；猪灵的 shareables 有金刀；成年蜜蜂的 tempt、breedable，小蜜蜂的 tempt、ageable 有野生胡萝卜。
捡没捡、喂没喂上（pickups / feeds）只记下、不算对错：村民、猪灵什么时候去捡看 AI，几秒里不一定捡；真去种、真去采要人看。
"""
import json
import time

from ...QuModLibs.Server import ListenForEvent
from ..Helpers.Engine import compFactory, levelId, serverApi, System, DestroyEntity, GetCarriedItem, SetCarriedItem

# (名字, 实体类型, /summon 的出生事件, 要看的 {组件: [应在的物品]}, 不应在的 {组件: [物品]})
CASES = (
    ("farmer", "minecraft:villager_v2", "minecraft:spawn_farmer",
     {"minecraft:shareables": ["arris:cabbage", "arris:cabbage_seeds", "arris:rice"]}, {}),
    ("librarian", "minecraft:villager_v2", "minecraft:spawn_librarian",
     {"minecraft:shareables": ["arris:cabbage", "arris:onion"]}, {"minecraft:shareables": ["arris:cabbage_seeds"]}),
    ("piglin", "minecraft:piglin", "spawn_adult", {"minecraft:shareables": ["arris:golden_knife"]}, {}),
    ("bee_adult", "minecraft:bee", "minecraft:spawn_adult",
     {"minecraft:behavior.tempt": ["arris:wild_carrots"], "minecraft:breedable": ["arris:wild_rice"]}, {}),
    ("bee_baby", "minecraft:bee", "minecraft:entity_born",
     {"minecraft:behavior.tempt": ["arris:wild_onions"], "minecraft:ageable": ["arris:wild_carrots"]}, {}),
)
DROPS = (("farmer", "arris:cabbage", 4), ("farmer", "arris:cabbage_seeds", 4), ("librarian", "arris:tomato", 4),
         ("piglin", "arris:golden_knife", 1))
FEED = "arris:wild_carrots"
_state = {"entities": {}, "results": {}, "pickups": [], "feeds": [], "dropped": [], "watching": False, "listened": False,
          "player": None, "hand": None, "started": 0.0}


def _onPickup(args):
    if _state["watching"] and args.get("entityId") in _state["entities"].values():
        _state["pickups"].append((args.get("entityId"), (args.get("itemDict") or {}).get("newItemName")))


def _onFeed(args):
    if _state["watching"] and args.get("entityId") in _state["entities"].values():
        _state["feeds"].append((args.get("entityId"), (args.get("itemDict") or {}).get("newItemName")))


def _find():
    for name, entityType, _event, _want, _not in CASES:
        tag = "fdtest_mob_" + name
        for entityId, info in (serverApi.GetEngineActor() or {}).items() if name not in _state["entities"] else ():
            if (info or {}).get("identifier") == entityType and compFactory.CreateName(entityId).GetName() == tag:
                _state["entities"][name] = entityId
                break


def _read(phase):
    _find()
    for name, _type, _event, want, notWanted in CASES:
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


def _work():
    entityId = _state["entities"].get("farmer")
    if entityId:
        _state["results"].setdefault("farmer", {})["work"] = compFactory.CreateEntityEvent(entityId).TriggerCustomEvent(
            entityId, "minecraft:schedule_work_farmer")


def _act():
    playerId = _state["player"]
    for name, item, count in DROPS:
        entityId = _state["entities"].get(name)
        if entityId:
            x, y, z = compFactory.CreatePos(entityId).GetFootPos()
            dim = compFactory.CreateDimension(entityId).GetEntityDimensionId()
            _state["dropped"].append(System.CreateEngineItemEntity({"itemName": item, "count": count, "auxValue": 0}, dim, (x, y + 0.5, z)))
    for name in ("bee_adult", "bee_baby"):
        entityId = _state["entities"].get(name)
        if entityId:
            SetCarriedItem(playerId, {"newItemName": FEED, "newAuxValue": 0, "count": 4})
            _state["results"].setdefault(name, {})["fed"] = compFactory.CreateBlockInfo(playerId).PlayerUseItemToEntity(entityId)


def mcdk_test_mob_food_start():
    """生成、排好之后读 / 扔东西 / 喂 / 再读；约 6 秒后调 mcdk_test_mob_food_collect()。"""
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
    for step, (name, entityType, event, _want, _not) in enumerate(CASES):
        summoned[name] = command.SetCommand("/summon %s %d %d %d 0 0 %s fdtest_mob_%s" % (
            entityType, int(x) - 4 + 3 * step, int(y), int(z) - 6, event, name), playerId)
    _find()
    game = compFactory.CreateGame(levelId)
    for seconds, func, args in ((0.3, _find, ()), (0.6, _work, ()), (1.0, _read, ("before",)), (1.2, _act, ()), (4.0, _read, ("after",))):
        game.AddTimer(seconds, func, *args)
    return {"case": "mob_food", "started": True, "summoned": summoned, "found": sorted(_state["entities"])}


def _checks():
    problems = []
    for name, _type, _event, want, notWanted in CASES:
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
    """交回结果（每只两次的读数、捡了什么、喂食事件），删掉生成的生物和没被捡走的物品。"""
    _state["watching"] = False
    names = dict((entityId, name) for name, entityId in _state["entities"].items())
    pickups, feeds = {}, {}
    for entityId, item in _state["pickups"]:
        pickups.setdefault(names.get(entityId, entityId), []).append(item)
    for entityId, item in _state["feeds"]:
        feeds.setdefault(names.get(entityId, entityId), []).append(item)
    problems = _checks()
    for entityId in list(_state["entities"].values()) + _state["dropped"]:
        DestroyEntity(entityId)
    if _state["player"]:
        SetCarriedItem(_state["player"], _state["hand"] or {"newItemName": "minecraft:air", "count": 0})
    return {"case": "mob_food", "ok": not problems, "problems": problems, "results": _state["results"], "pickups": pickups,
            "feeds": feeds, "seconds": round(time.time() - _state["started"], 2)}
