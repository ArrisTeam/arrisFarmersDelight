# -*- coding: utf-8 -*-
# runner: both
"""狗粮 / 马饲料那一条交互并进生物现在的 minecraft:interact（规则 Shared/Rules/FeedInteract.py，数据 Shared/Data/Mobs.FEED_INTERACTIONS，
服务端 Server/AnimalFood.py 的调度）。为什么要它：喂食原来接 PlayerInteractServerEvent，那个事件准星一对上就来、不用点（2026-12-10 实机），
真点才来的 PlayerDoInteractServerEvent 要生物的 minecraft:interact 有一条对上（同一天实机），见 tests/test_livestock.py。

- 规则：出处照定义栈折（后加的组盖掉、减组拿掉、栈上的 +##netease::minecraft:interact 是 AddActorComponent 打的那一份）；
  出处是定义里的一处：那一处写的条目原样留着、本包这一条排最前；出处是打过的那一份：读回的现值里本包这一条在就不发，不然换掉旧的、排最前；
  谁都不提供：只有本包这一条。认本包那一条：过滤器里"手里是狗粮 / 马饲料"。旧的 bribeable 记号要去掉。
- 本机原版行为包（找不到游戏目录时跳过）：七种生物带 interact 的组件组、跟着的换组事件、驯服以后发下去的 = 本包一条 + 原版那几条。
- 服务端：七种都在出现以后晚两拍并，换组事件以后再并，并过的不再发，旧记号去掉，狼的食物补丁照旧一起打。
"""
from __future__ import print_function

import io
import json
import os
import sys
import types

import fakeengine
import fdtest

world = fakeengine.install()
Rules = fdtest.load("Shared.Rules.FeedInteract")
Mobs = fdtest.load("Shared.Data.Mobs")
PackJson = fdtest.load("Server.Helpers.PackJson")
Registry = fdtest.load("Server.EventRegistry")
AnimalFood = fdtest.load("Server.AnimalFood")

FEEDS = Mobs.FEED_USERS
OURS = Mobs.FEED_INTERACTIONS["minecraft:horse"]
SADDLE = {"on_interact": {"filters": {"all_of": [{"test": "has_equipment", "subject": "other", "domain": "hand", "value": "saddle"}]}},
          "equip_item_slot": "0", "interact_text": "action.interact.saddle"}
CHEST = {"on_interact": {"filters": {"test": "has_equipment", "subject": "other", "domain": "hand", "value": "chest"},
                         "event": "minecraft:on_chest"}, "use_item": True, "interact_text": "action.interact.attachchest"}
HORSE = {"minecraft:entity": {
    "description": {"identifier": "minecraft:horse"},
    "components": {"minecraft:health": {"value": 15}},
    "component_groups": {
        "minecraft:horse_wild": {"minecraft:rideable": {}},
        "minecraft:horse_tamed": {"minecraft:interact": {"interactions": [SADDLE]}},
        "minecraft:horse_chested": {"minecraft:interact": {"interactions": CHEST}}},
    "events": {
        "minecraft:on_tame": {"remove": {"component_groups": ["minecraft:horse_wild"]}, "add": {"component_groups": ["minecraft:horse_tamed"]}},
        "minecraft:on_chest": {"add": {"component_groups": ["minecraft:horse_chested"]}},
        "minecraft:spawn_tame": {"trigger": "minecraft:on_tame"},
        "minecraft:ageable_grow_up": {"add": {"component_groups": ["minecraft:horse_wild"]}}}}}
WILD = ["+minecraft:horse", "+minecraft:horse_wild"]
TAMED = WILD + ["-minecraft:horse_wild", "+minecraft:horse_tamed"]
NETEASE = "+##netease::minecraft:interact"


def _plan(definition=HORSE):
    return Rules.plan(definition)


def _sent(stack, current=None, definition=HORSE, ours=OURS):
    text = Rules.send(_plan(definition), stack, current, ours, FEEDS)
    return None if text is None else json.loads(text)["interactions"]


def _plain(value):
    return json.loads(json.dumps(value))


# ---- 数据 ----

def testEveryFeedUserGetsOneInteractionForItsOwnItemWithoutATamedFilter():
    # 没驯服的也要有这一条（不然点没驯服的狼玩家会开始吃狗粮，2026-12-10 实机），所以过滤器里只有"玩家"和"手里是这种饲料"
    assert sorted(Mobs.FEED_INTERACTIONS) == sorted(entity for entities in FEEDS.values() for entity in entities)
    for item, entities in FEEDS.items():
        for entity in entities:
            entry = Mobs.FEED_INTERACTIONS[entity]
            assert entry["use_item"] is False and entry["interact_text"] == "action.interact.feed", entity
            assert entry["on_interact"]["filters"] == {"all_of": [
                {"test": "is_family", "subject": "other", "value": "player"},
                {"test": "has_equipment", "domain": "hand", "subject": "other", "value": item}]}, entity
            assert set(entry) == {"on_interact", "use_item", "interact_text"}, entity


def testTheButtonTextIsAVanillaLangKey():
    rp = fdtest.vanilla("texts")
    if rp is None:
        print("跳过：找不到本机原版资源包")
        return
    for lang in ("zh_CN.lang", "en_US.lang"):
        with io.open(os.path.join(rp, lang), encoding="utf-8-sig") as f:
            keys = set(line.split("=", 1)[0] for line in f if "=" in line)
        assert "action.interact.feed" in keys, lang


def testTheOldMarkerIsNoLongerAddedToAnyone():
    for entity, table in Mobs.livestockComponents.items():
        assert "minecraft:bribeable" not in table, entity
    assert not hasattr(Mobs, "_feedMarker")


# ---- 规则 ----

def testThePlanKeepsEachPlacesEntriesAsWrittenAndTheEventsThatSwapThem():
    plan = _plan()
    assert plan.identifier == "minecraft:horse"
    assert plan.places == {"minecraft:horse_tamed": [SADDLE], "minecraft:horse_chested": [CHEST]}      # 单个对象当一条
    assert plan.events == frozenset(["minecraft:on_tame", "minecraft:on_chest", "minecraft:spawn_tame"])
    assert Rules.plan({"nope": 1}) is None and Rules.plan(None) is None
    bare = _plan({"minecraft:entity": {"description": {"identifier": "minecraft:skeleton_horse"}, "components": {}}})
    assert bare.places == {} and bare.events == frozenset()


def testTheProviderFoldsLikeTheEngineIncludingTheComponentWeAdded():
    plan = _plan()
    assert Rules.provider(plan, WILD) is None
    assert Rules.provider(plan, TAMED) == "minecraft:horse_tamed"
    assert Rules.provider(plan, TAMED + [NETEASE]) == Rules.NETEASE                       # 我们打的盖着驯服那一组
    assert Rules.provider(plan, WILD + [NETEASE, "-minecraft:horse_wild", "+minecraft:horse_tamed"]) == "minecraft:horse_tamed"   # 打过以后驯服：组盖掉打的
    assert Rules.provider(plan, TAMED + [NETEASE, "-minecraft:horse_tamed"]) is None      # 减一个带 interact 的组：连打的一起拿掉
    assert Rules.provider(plan, TAMED + [NETEASE, "-##netease::minecraft:interact"]) is None
    assert Rules.provider(plan, TAMED + ["+##netease::minecraft:behavior.tempt", "-minecraft:horse_wild"]) == "minecraft:horse_tamed"
    assert Rules.provider(plan, None) is Rules.UNREADABLE and Rules.provider(plan, "garbage") is Rules.UNREADABLE


def testWhatIsSentIsOursFirstThenThePlacesOwnEntriesAsWritten():
    assert _sent(WILD) == [_plain(OURS)]                                                      # 野马：只有本包这一条
    assert _sent(TAMED) == [_plain(OURS), _plain(SADDLE)]                                     # 驯服：原版那一条照定义的写法留着
    assert _sent(TAMED + ["+minecraft:horse_chested"]) == [_plain(OURS), _plain(CHEST)]
    assert _sent(None) is None                                                                # 栈读不懂：不发（不知道会盖掉谁）
    # 出处是驯服那一组时读回的现值不算数：组下一帧才生效，读回的可能还是换组前的（只有我们那一条），照栈认出处
    assert _sent(TAMED, current={"interactions": [_plain(OURS)]}) == [_plain(OURS), _plain(SADDLE)]


def testWhatWeAddedIsNotSentAgainButAStaleOrForeignOneIsMergedInto():
    mine = _plain(OURS)
    assert _sent(TAMED + [NETEASE], current={"interactions": [mine, _plain(SADDLE)]}) is None   # 读档、区块加载：在了就不发
    assert _sent(WILD + [NETEASE], current={"interactions": mine}) is None                    # 单个对象也认
    # 别的模组后打的那一份（带着它自己的一条）：本包这一条排进最前，它的照留
    theirs = {"on_interact": {"filters": {"test": "has_equipment", "subject": "other", "domain": "hand", "value": "mymod:brush"}}}
    assert _sent(TAMED + [NETEASE], current={"interactions": [theirs, _plain(SADDLE)]}) == [mine, theirs, _plain(SADDLE)]
    # 旧版的本包那一条（按钮字不一样）换成现在的，只留一条
    old = dict(mine, interact_text="action.interact.bribe")
    assert _sent(TAMED + [NETEASE], current={"interactions": [old, _plain(SADDLE)]}) == [mine, _plain(SADDLE)]
    assert _sent(TAMED + [NETEASE], current={"interactions": [mine, mine]}) == [mine]
    assert _sent(TAMED + [NETEASE], current=None) == [mine]                                   # 现值里没有：只有本包这一条


def testOursIsRecognisedByTheFeedItemInTheHandTest():
    assert Rules.feeds(_plain(OURS), FEEDS) and Rules.feeds(Mobs.FEED_INTERACTIONS["minecraft:wolf"], FEEDS)
    nested = {"on_interact": {"filters": {"any_of": [{"all_of": [{"test": "has_equipment", "domain": "hand", "value": "arris:dog_food"}]}]}}}
    assert Rules.feeds(nested, FEEDS)
    for entry in (SADDLE, CHEST, {}, None, "x", {"on_interact": None}, {"on_interact": {"filters": "x"}}):
        assert not Rules.feeds(entry, FEEDS), entry


def testOnlyOurOwnOldMarkerIsRemoved():
    # 旧存档、上一局留下的实体：AddActorComponent 加的组件随实体存着（2026-12-11 实机：区块卸载再加载以后还在）；留着的话点一下引擎自己又扣一个。
    # 只认本包那种：bribe_items 里有狗粮 / 马饲料。2026-12-11 实机读回的样子：{u'bribe_items': [u'arris:horse_feed'], u'bribe_cooldown': 0}
    for item in ("arris:horse_feed", "arris:dog_food", u"arris:horse_feed"):
        ours = {"minecraft:bribeable": {"bribe_items": [item], "bribe_cooldown": 0}, "minecraft:health": {}}
        assert Rules.stale(ours, FEEDS) == ["minecraft:bribeable"], item
    assert Rules.stale({"minecraft:bribeable": {"bribe_items": ["minecraft:apple", {"item": "arris:dog_food"}]}}, FEEDS) == ["minecraft:bribeable"]
    # 别的模组给马 / 狼加的（实机：bribe_items 是苹果的那种原来也被去掉了）、看不懂的：不动
    for theirs in ({"bribe_items": ["minecraft:apple"], "bribe_cooldown": 0}, {"bribe_items": [{"item": "minecraft:apple"}]}, {"bribe_items": "arris:horse_feed"},
                   {"bribe_items": None}, {}, "arris:horse_feed", None, [1, 2]):
        assert Rules.stale({"minecraft:bribeable": theirs}, FEEDS) == [], theirs
    assert Rules.stale({"minecraft:health": {}}, FEEDS) == [] and Rules.stale(None, FEEDS) == []


# ---- 本机原版 ----

def _vanillaDefinition(entityType):
    rp = fdtest.vanilla()
    if rp is None:
        return None
    path = os.path.join(os.path.dirname(rp), "..", "behavior_packs", "vanilla", "entities", entityType.split(":")[1] + ".json")
    with io.open(path, encoding="utf-8-sig") as f:
        return fdtest.load("Shared.Rules.AnimalFood").parse(PackJson.stripComments(f.read()), entityType)


# 原版 3.10 里带 interact 的组件组、会换它们的事件（2026-12-10 读本机原版）
PLACES = {
    "minecraft:horse": ["minecraft:horse_tamed"],
    "minecraft:donkey": ["minecraft:donkey_chested", "minecraft:donkey_tamed", "minecraft:donkey_unchested"],
    "minecraft:mule": ["minecraft:mule_chested", "minecraft:mule_unchested"],
    "minecraft:skeleton_horse": [],
    "minecraft:zombie_horse": ["minecraft:horse_tamed"],
    "minecraft:llama": ["minecraft:llama_chested", "minecraft:llama_unchested"],
    "minecraft:wolf": ["minecraft:wolf_armorable"],
}


def testAgainstTheLocalVanillaPack():
    if fdtest.vanilla() is None:
        print("跳过：找不到本机原版行为包")
        return
    for entityType in sorted(Mobs.FEED_INTERACTIONS):
        definition = _vanillaDefinition(entityType)
        plan = Rules.plan(definition)
        assert sorted(plan.places) == PLACES[entityType], (entityType, sorted(plan.places))
        groups = definition["minecraft:entity"]["component_groups"]
        for place, entries in plan.places.items():
            written = groups[place]["minecraft:interact"]["interactions"]
            assert entries == (written if isinstance(written, list) else [written]), (entityType, place)
            assert not any(Rules.feeds(entry, FEEDS) for entry in entries), (entityType, place)
    horse = Rules.plan(_vanillaDefinition("minecraft:horse"))
    assert "minecraft:on_tame" in horse.events
    sent = json.loads(Rules.send(horse, ["+minecraft:horse", "+minecraft:horse_adult", "-minecraft:horse_wild", "+minecraft:horse_tamed"],
                                 None, OURS, FEEDS))["interactions"]
    assert sent[0] == _plain(OURS) and [entry.get("interact_text") for entry in sent[1:]] == [
        "action.interact.equiphorsearmor", "action.interact.removehorsearmor", "action.interact.saddle", "action.interact.removesaddle"]
    wolf = Rules.plan(_vanillaDefinition("minecraft:wolf"))
    assert "minecraft:become_armorable" in wolf.events                       # 驯服的狼过一会儿才加 wolf_armorable（环境感应器）
    wild = ["+minecraft:wolf", "+minecraft:wolf_adult", "+minecraft:wolf_wild"]
    assert json.loads(Rules.send(wolf, wild, None, Mobs.FEED_INTERACTIONS["minecraft:wolf"], FEEDS))["interactions"] == \
        [_plain(Mobs.FEED_INTERACTIONS["minecraft:wolf"])]


# ---- 服务端（Server/AnimalFood.py 的调度）----

class _Resource(object):
    def __init__(self, files):
        self.files = files

    def load_server_file(self, path):
        return self.files.get(path, "").encode("utf-8")

    def list_server_directory(self, path):
        prefix = path + "/"
        return sorted(set(prefix + rest.split("/")[0] for rest in (name[len(prefix):] for name in self.files if name.startswith(prefix))))


SENT, REMOVED = [], []


def _server(files, stacks, before=None):
    """假的 server_resource 放这些文件；GetEntityDefinitions 给 stacks 里的栈；GetComponents 给 before 里的现值加上我们打下去的（照打下去的写法读回）。"""
    resource = _Resource(files)
    module = types.ModuleType("server_resource")
    module.load_server_file, module.list_server_directory = resource.load_server_file, resource.list_server_directory
    sys.modules["server_resource"] = module
    for table in (AnimalFood._plans, AnimalFood._feeds, AnimalFood._events, AnimalFood._unread):
        table.clear()
    world.entities.clear()
    world.components.clear()
    world.timers = []
    del SENT[:], REMOVED[:]
    world._EntityDefinitions = lambda target: {"GetEntityDefinitions": lambda: stacks.get(target)}
    state = dict((target, dict(values)) for target, values in (before or {}).items())

    def entityEvent(target):
        def add(name, value):
            SENT.append((target, name))
            state.setdefault(target, {})[name] = json.loads(value)
            return True

        def remove(name):
            REMOVED.append((target, name))
            state.get(target, {}).pop(name, None)
            return True
        return {"AddActorComponent": add, "RemoveActorComponent": remove, "GetComponents": lambda: dict(state.get(target, {}))}

    world._EntityEvent = entityEvent
    return state


def _add(entityId, entityType):
    world.addEntity(entityId, entityType)
    Registry.dispatch("AddEntityServerEvent", {"id": entityId, "engineTypeStr": entityType}, entityType)


def testEveryFeedUserGetsTheInteractionTwoTicksAfterItAppears():
    stacks = {"h1": WILD, "s1": ["+minecraft:skeleton_horse"]}
    files = {"entities/horse.json": json.dumps(HORSE),
             "entities/skeleton_horse.json": json.dumps({"minecraft:entity": {"description": {"identifier": "minecraft:skeleton_horse"}}})}
    state = _server(files, stacks)
    _add("h1", "minecraft:horse")
    _add("s1", "minecraft:skeleton_horse")                                   # 原版骷髅马哪一组都没有 interact：照样并
    assert SENT == [] and [seconds for seconds, _func, _args in world.timers] == [0.1, 0.1]
    world.runTimers()
    assert sorted(SENT) == [("h1", "minecraft:interact"), ("s1", "minecraft:interact")]
    assert state["h1"]["minecraft:interact"] == {"interactions": [_plain(OURS)]}
    _add("z1", "minecraft:zombie")
    assert world.timers == []


def testAGroupSwapAddsUsAgainOnTopOfTheVanillaEntries():
    stacks = {"h1": list(WILD)}
    state = _server({"entities/horse.json": json.dumps(HORSE)}, stacks)
    _add("h1", "minecraft:horse")
    world.runTimers()
    stacks["h1"] = WILD + [NETEASE, "-minecraft:horse_wild", "+minecraft:horse_tamed"]          # 驯服：驯服那一组盖掉了我们打的
    del SENT[:]
    for event in ("minecraft:ageable_grow_up", "minecraft:nothing"):                              # 不换带 interact 的组：不算
        Registry.dispatch("EntityDefinitionsEventServerEvent", {"entityId": "h1", "eventName": event}, event)
    assert world.timers == []
    Registry.dispatch("EntityDefinitionsEventServerEvent", {"entityId": "h1", "eventName": "minecraft:on_tame"}, "minecraft:on_tame")
    world.runTimers()
    assert SENT == [("h1", "minecraft:interact")]
    assert state["h1"]["minecraft:interact"]["interactions"] == [_plain(OURS), _plain(SADDLE)]


def testWhatIsAlreadyThereIsNotSentAgainAndTheOldMarkerGoes():
    mine = {"interactions": [_plain(OURS), _plain(SADDLE)]}
    state = _server({"entities/horse.json": json.dumps(HORSE)}, {"h1": TAMED + [NETEASE]},
                    before={"h1": {"minecraft:interact": mine, "minecraft:bribeable": {"bribe_items": ["arris:horse_feed"]}}})
    _add("h1", "minecraft:horse")
    world.runTimers()
    assert SENT == [] and REMOVED == [("h1", "minecraft:bribeable")] and "minecraft:bribeable" not in state["h1"]
    _add("h1", "minecraft:horse")
    world.runTimers()
    assert SENT == [] and REMOVED == [("h1", "minecraft:bribeable")]           # 去过了不再去（RemoveActorComponent 每次都往栈上压一项）


def testAnotherModsBribeableIsLeftAlone():
    theirs = {"bribe_items": ["minecraft:apple"], "bribe_cooldown": 0}
    state = _server({"entities/horse.json": json.dumps(HORSE)}, {"h1": TAMED + [NETEASE]},
                    before={"h1": {"minecraft:interact": {"interactions": [_plain(OURS), _plain(SADDLE)]}, "minecraft:bribeable": theirs}})
    _add("h1", "minecraft:horse")
    world.runTimers()
    assert REMOVED == [] and state["h1"]["minecraft:bribeable"] == theirs


def testTheWolfGetsItsFoodAndTheInteractionInTheSameRound():
    definition = _vanillaDefinition("minecraft:wolf")
    if definition is None:
        print("跳过：找不到本机原版行为包")
        return
    state = _server({"entities/wolf.json": json.dumps(definition)}, {"w1": ["+minecraft:wolf", "+minecraft:wolf_adult", "+minecraft:wolf_wild"]})
    _add("w1", "minecraft:wolf")
    world.runTimers()
    assert sorted(name for _target, name in SENT) == ["minecraft:breedable", "minecraft:healable", "minecraft:interact"]
    assert state["w1"]["minecraft:interact"] == {"interactions": [_plain(Mobs.FEED_INTERACTIONS["minecraft:wolf"])]}
    assert "minecraft:become_armorable" in AnimalFood._events


def testNoDefinitionMeansNoInteractionLoggedOnce():
    _server({}, {"h1": WILD})
    _add("h1", "minecraft:horse")
    _add("h2", "minecraft:horse")
    assert world.timers == [] and AnimalFood._feeds == {"minecraft:horse": None}


def testTheEntityCanBeGoneBeforeTheTick():
    _server({"entities/horse.json": json.dumps(HORSE)}, {})
    _add("h1", "minecraft:horse")
    del world.entities["h1"]
    world.runTimers()
    assert SENT == [] and REMOVED == []


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
