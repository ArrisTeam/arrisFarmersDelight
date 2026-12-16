# -*- coding: utf-8 -*-
# runner: both
"""原版猫 / 鸡 / 猪 / 兔子 / 鹦鹉 / 狼认农夫乐事的食物，村民捡农夫乐事的作物和种子、猪灵喜欢金刀、蜜蜂把野生作物当花：
运行时读生效的实体定义、追加条目、按现在的组件组 AddActorComponent（规则 Shared/Rules/AnimalFood.py，数据 Shared/Data/Mobs.ANIMAL_FOOD，
服务端 Server/AnimalFood.py；对照表 C-101–C-107、C-109、C-111、C-061、C-291）。
- 照着写的条目（{"like": 原版的一项, "item": 本包的}）：照列表里那一项的写法换个名字，那一处没有它就不加；一项都没加的那一处不下发。

- 规则：定义里凡是带这个组件的地方都追加、重复的不加、看不懂的不下发；会换这些组件组的事件（连 trigger 转过去的）；
  定义栈怎么折成"现在每个组件由谁提供"（照引擎：后加的盖掉、减组拿掉组里有的，连顶层同名的一起）。
- 本机原版行为包（找不到游戏目录时跳过）：算出来的每一处 = 原版那一处 + 本包的条目接在后面，别的字段一个不动；
  2026-11-26 删掉六份整文件覆盖之前，拿那六份当参照逐处核过（18 处一样；兔子的吸引和原来 Mobs 里写死的 JSON 一样）。
- 别的包改过的定义：在改过的那份上追加，不换回原版。
- 服务端：只认这六种、晚两拍下发、换组事件按定义里的名字认、读不到定义记一次日志不再试、定义栈读不懂只给顶层的。
- 和别的模组共存（Rules.merged）：GetComponents 读回的现值里本包的条目都在了就不发；要发的接上别的模组加的条目（{"item": …} 接成名字，
  带别的键的原样接，minecraft: 前缀不算外来）；读回看不懂就照拼好的发。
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
Rules = fdtest.load("Shared.Rules.AnimalFood")
Mobs = fdtest.load("Shared.Data.Mobs")
PackJson = fdtest.load("Server.Helpers.PackJson")
Registry = fdtest.load("Server.EventRegistry")
AnimalFood = fdtest.load("Server.AnimalFood")

CHICKEN = {"minecraft:entity": {
    "description": {"identifier": "minecraft:chicken"},
    "components": {"minecraft:behavior.tempt": {"priority": 4, "items": ["wheat_seeds"]}},
    "component_groups": {
        "minecraft:chicken_baby": {"minecraft:is_baby": {}, "minecraft:ageable": {"duration": 1200, "feed_items": ["wheat_seeds"]}},
        "minecraft:chicken_adult": {"minecraft:breedable": {"require_tame": False, "breed_items": ["wheat_seeds"]}}},
    "events": {
        "minecraft:entity_born": {"add": {"component_groups": ["minecraft:chicken_baby"]}},
        "minecraft:ageable_grow_up": {"remove": {"component_groups": ["minecraft:chicken_baby"]},
                                      "add": {"component_groups": ["minecraft:chicken_adult"]}},
        "minecraft:entity_spawned": {"sequence": [{"randomize": [{"trigger": "minecraft:spawn_adult"}, {"trigger": "minecraft:entity_born"}]}]},
        "minecraft:spawn_adult": {"add": {"component_groups": ["minecraft:chicken_adult"]}},
        "minecraft:sounds": {"add": {"component_groups": ["minecraft:chicken_noise"]}},
        "minecraft:other": {"trigger": {"event": "minecraft:entity_born", "target": "baby"}}}}}
SEEDS = Mobs.CHICKEN_FOOD


def _plan(definition=CHICKEN, entityType="minecraft:chicken"):
    return Rules.plan(definition, Mobs.ANIMAL_FOOD[entityType])


def _sent(plan, stack):
    return dict((name, json.loads(text)) for name, text in Rules.send(plan, stack))


# ---- 规则 ----

def testParseAcceptsTheEnginesTrailingCommasAndChecksTheIdentifier():
    text = '{"minecraft:entity": {"description": {"identifier": "minecraft:chicken",}, "components": {"a": [1, 2,],},},}'
    assert Rules.parse(text, "minecraft:chicken")["minecraft:entity"]["components"] == {"a": [1, 2]}
    quoted = '{"minecraft:entity": {"description": {"identifier": "minecraft:chicken"}, "n": "a,}",},}'
    assert Rules.parse(quoted, "minecraft:chicken")["minecraft:entity"]["n"] == "a,}"     # 字符串里的 ",}" 不动
    assert Rules.parse(text, "minecraft:pig") is None
    assert Rules.parse("not json", "minecraft:chicken") is None and Rules.parse(None, "minecraft:chicken") is None
    assert Rules.definitionPath("minecraft:chicken") == "entities/chicken.json"


def testEveryPlaceThatHasTheComponentGetsOurItemsAtTheEndOnce():
    plan = _plan()
    assert sorted(plan.jsons) == [("minecraft:ageable", "minecraft:chicken_baby"), ("minecraft:behavior.tempt", Rules.BASE),
                                  ("minecraft:breedable", "minecraft:chicken_adult")]
    assert json.loads(plan.jsons[("minecraft:behavior.tempt", Rules.BASE)]) == {"priority": 4, "items": ["wheat_seeds"] + list(SEEDS)}
    assert json.loads(plan.jsons[("minecraft:ageable", "minecraft:chicken_baby")])["duration"] == 1200
    assert plan.base == frozenset(["minecraft:behavior.tempt"]) and plan.missing == [] and plan.unreadable == []
    assert plan.groups == {"minecraft:chicken_baby": frozenset(["minecraft:ageable"]), "minecraft:chicken_adult": frozenset(["minecraft:breedable"])}
    # 已经有的不重复加（别的包已经加过稻米），单个字符串当一项的列表，看不懂的那一处不下发
    assert json.loads(Rules.patched({"items": ["arris:rice"]}, "items", SEEDS))["items"] == ["arris:rice", "arris:cabbage_seeds", "arris:tomato_seeds"]
    assert json.loads(Rules.patched({"tame_items": "bone"}, "tame_items", ["arris:ham"]))["tame_items"] == ["bone", "arris:ham"]
    healing = Rules.patched({"items": [{"item": "fish", "heal_amount": 2}]}, "items", [{"item": "fish", "heal_amount": 9}, {"item": "x", "heal_amount": 1}])
    assert json.loads(healing)["items"] == [{"item": "fish", "heal_amount": 2}, {"item": "x", "heal_amount": 1}]
    assert Rules.patched({"priority": 4}, "items", SEEDS) is None and Rules.patched("x", "items", SEEDS) is None


def testShapesWeCannotReadAreSkippedAndNothingAtAllIsNone():
    odd = json.loads(json.dumps(CHICKEN))
    odd["minecraft:entity"]["components"]["minecraft:behavior.tempt"]["items"] = {"bad": 1}
    del odd["minecraft:entity"]["component_groups"]["minecraft:chicken_adult"]
    plan = _plan(odd)
    assert plan.unreadable == [("minecraft:behavior.tempt", Rules.BASE)] and plan.missing == ["minecraft:breedable"]
    assert list(plan.jsons) == [("minecraft:ageable", "minecraft:chicken_baby")]
    assert Rules.plan({"minecraft:entity": {"description": {"identifier": "minecraft:chicken"}}}, Mobs.ANIMAL_FOOD["minecraft:chicken"]) is None
    assert Rules.plan({"nope": 1}, Mobs.ANIMAL_FOOD["minecraft:chicken"]) is None


def testTheEventsThatSwapTheseGroupsIncludingTheOnesThatTriggerThem():
    # 直接加减的、在 sequence / randomize 里套着的、trigger 过去的（target 不是 self 的不算：那是对别的实体）；只碰别的组的不算
    assert _plan().events == frozenset(["minecraft:entity_born", "minecraft:ageable_grow_up", "minecraft:spawn_adult", "minecraft:entity_spawned"])


def testTheStackFoldsLikeTheEngine():
    plan = _plan()
    baby = ["+minecraft:chicken", "+minecraft:chicken_baby"]
    assert sorted(_sent(plan, baby)) == ["minecraft:ageable", "minecraft:behavior.tempt"]
    grown = baby + ["+##netease::minecraft:ageable", "+minecraft:chicken_adult", "-minecraft:chicken_baby"]
    assert sorted(_sent(plan, grown)) == ["minecraft:behavior.tempt", "minecraft:breedable"]     # 长大：ageable 跟着幼年组没了
    assert sorted(_sent(plan, ["+minecraft:chicken"])) == ["minecraft:behavior.tempt"]          # 刚出来、组还没加上
    assert sorted(_sent(plan, None)) == ["minecraft:behavior.tempt"]                            # 读不懂：只给顶层的
    assert Rules.current(plan, "garbage") is None
    # 减一个带同名组件的组，顶层那个也拿掉（ENT-01 / ENT-03）；后加的组盖掉顶层的
    swapped = json.loads(json.dumps(CHICKEN))
    swapped["minecraft:entity"]["component_groups"]["minecraft:chicken_baby"]["minecraft:behavior.tempt"] = {"items": ["melon_seeds"]}
    plan = _plan(swapped)
    assert _sent(plan, baby)["minecraft:behavior.tempt"]["items"] == ["melon_seeds"] + list(SEEDS)
    assert "minecraft:behavior.tempt" not in _sent(plan, baby + ["-minecraft:chicken_baby"])


# ---- 本机原版 ----

def _vanillaDefinition(entityType):
    rp = fdtest.vanilla()
    if rp is None:
        return None
    path = os.path.join(os.path.dirname(rp), "..", "behavior_packs", "vanilla", *Rules.definitionPath(entityType).split("/"))
    with io.open(path, encoding="utf-8-sig") as f:
        return Rules.parse(PackJson.stripComments(f.read()), entityType)


# 原版 3.10 里每种动物被补的地方（2026-11-26 和删掉的六份覆盖文件逐处比过）
PLACES = {
    "minecraft:cat": [("minecraft:ageable", "minecraft:cat_baby"), ("minecraft:behavior.tempt", "minecraft:cat_tame"),
                      ("minecraft:behavior.tempt", "minecraft:cat_wild"), ("minecraft:breedable", "minecraft:cat_adult"),
                      ("minecraft:healable", ""), ("minecraft:tameable", "minecraft:cat_wild")],
    "minecraft:chicken": [("minecraft:ageable", "minecraft:chicken_baby"), ("minecraft:behavior.tempt", ""),
                          ("minecraft:breedable", "minecraft:chicken_adult")],
    "minecraft:parrot": [("minecraft:tameable", "minecraft:parrot_wild")],
    "minecraft:pig": [("minecraft:ageable", "minecraft:pig_baby"), ("minecraft:behavior.tempt", ""), ("minecraft:breedable", "minecraft:pig_adult")],
    "minecraft:rabbit": [("minecraft:ageable", "baby"), ("minecraft:behavior.tempt", ""), ("minecraft:breedable", "adult")],
    "minecraft:wolf": [("minecraft:ageable", "minecraft:wolf_baby"), ("minecraft:breedable", "minecraft:wolf_adult"), ("minecraft:healable", "")],
    # 村民：务农的、不务农的、农民上班的三处 shareables；猪灵：顶层的 shareables；
    # 蜜蜂：顶层的 tempt、成年的 breedable、小蜜蜂的 ageable、找花的 move_to_block（找蜂巢那一组的 move_to_block 里没有虞美人，不补）
    "minecraft:villager_v2": [("minecraft:shareables", "behavior_non_peasant"), ("minecraft:shareables", "behavior_peasant"),
                              ("minecraft:shareables", "work_schedule_farmer")],
    "minecraft:piglin": [("minecraft:shareables", "")],
    "minecraft:bee": [("minecraft:ageable", "bee_baby"), ("minecraft:behavior.move_to_block", "look_for_food"), ("minecraft:behavior.tempt", ""),
                      ("minecraft:breedable", "bee_adult")],
}


def _short(name):
    return name[len("minecraft:"):] if name.startswith("minecraft:") else name


def _appended(vanilla, extra):
    """原版那一处的列表后面该接上的条目（照着写的：照原版那一项换个名字，原版没有那一项就不接）。"""
    found = []
    for entry in extra:
        if isinstance(entry, dict) and "like" in entry:
            templates = [one for one in vanilla if _short(one["item"] if isinstance(one, dict) else one) == _short(entry["like"])]
            if not templates:
                continue
            entry = dict(templates[0], item=entry["item"]) if isinstance(templates[0], dict) else entry["item"]
        found.append(json.loads(json.dumps(entry)))
    return found


def testAgainstTheLocalVanillaPackEachPlaceIsVanillaPlusOurItems():
    if fdtest.vanilla() is None:
        print("跳过：找不到本机原版行为包")
        return
    for entityType, patches in sorted(Mobs.ANIMAL_FOOD.items()):
        definition = _vanillaDefinition(entityType)
        plan = Rules.plan(definition, patches)
        assert sorted(plan.jsons) == PLACES[entityType], (entityType, sorted(plan.jsons))
        fields = dict((name, (field, extra)) for name, field, extra in patches)
        entity = definition["minecraft:entity"]
        for (name, provider), text in plan.jsons.items():
            vanilla = entity["components"][name] if provider == Rules.BASE else entity["component_groups"][provider][name]
            ours, (field, extra) = json.loads(text), fields[name]
            assert dict((k, v) for k, v in ours.items() if k != field) == dict((k, v) for k, v in vanilla.items() if k != field), (entityType, name)
            assert ours[field] == list(vanilla[field]) + _appended(vanilla[field], extra), (entityType, name, provider)
        assert not plan.missing and not plan.unreadable, entityType
    # 换组的事件从定义里读，不是写死成鸡的
    assert {"grow_up", "minecraft:entity_born"} <= _plan(_vanillaDefinition("minecraft:rabbit"), "minecraft:rabbit").events
    assert {"minecraft:on_tame", "minecraft:spawn_wild_baby"} <= _plan(_vanillaDefinition("minecraft:cat"), "minecraft:cat").events
    wolf = _plan(_vanillaDefinition("minecraft:wolf"), "minecraft:wolf").events
    assert "minecraft:ageable_set_baby" in wolf and "minecraft:on_tame" not in wolf      # 狼的驯服只换 wolf_wild（里面的 tameable 不补）


def testAgainstTheLocalVanillaPackVillagersPiglinsAndBees():
    if fdtest.vanilla() is None:
        print("跳过：找不到本机原版行为包")
        return
    villager = _plan(_vanillaDefinition("minecraft:villager_v2"), "minecraft:villager_v2")
    items = dict((provider, json.loads(text)["items"]) for (_name, provider), text in villager.jsons.items())
    cabbage = [one for one in items["behavior_peasant"] if one["item"] == "arris:cabbage"]
    assert cabbage == [{"item": "arris:cabbage", "want_amount": 60, "surplus_amount": 24, "stored_in_inventory": True}]   # 照务农的胡萝卜
    assert [one["want_amount"] for one in items["behavior_non_peasant"] if one["item"] == "arris:cabbage"] == [12]          # 照不务农的胡萝卜
    seeds = [one for one in items["work_schedule_farmer"] if one["item"] == "arris:cabbage_seeds"]
    assert seeds and seeds[0]["pickup_only"] is True                                                                      # 照小麦种子：只捡不分
    assert not any(one["item"] == "arris:cabbage_seeds" for one in items["behavior_non_peasant"])                          # 那一处没有种子
    assert {"minecraft:schedule_work_farmer", "minecraft:become_farmer", "minecraft:spawn_farmer"} <= villager.events
    piglin = _plan(_vanillaDefinition("minecraft:piglin"), "minecraft:piglin")
    knife = [one for one in json.loads(piglin.jsons[("minecraft:shareables", Rules.BASE)])["items"] if one["item"] == "arris:golden_knife"]
    assert knife == [{"item": "arris:golden_knife", "priority": 2, "admire": True, "pickup_limit": 1, "stored_in_inventory": True}]
    bee = _plan(_vanillaDefinition("minecraft:bee"), "minecraft:bee")
    assert "find_hive" in bee.groups and ("minecraft:behavior.move_to_block", "find_hive") not in bee.jsons
    flowers = ["+minecraft:bee", "+bee_adult", "+look_for_food"]
    assert sorted(_sent(bee, flowers)) == ["minecraft:behavior.move_to_block", "minecraft:behavior.tempt", "minecraft:breedable"]
    assert "arris:wild_rice" in _sent(bee, flowers)["minecraft:behavior.move_to_block"]["target_blocks"]
    assert "minecraft:behavior.move_to_block" not in _sent(bee, flowers + ["-look_for_food", "+find_hive"])               # 回巢时不动它


def testLikeEntriesFollowTheTemplateOrAreLeftOut():
    like = [{"like": "minecraft:carrot", "item": "arris:cabbage"}, {"like": "wheat_seeds", "item": "arris:cabbage_seeds"}]
    value = json.loads(Rules.patched({"items": [{"item": "carrot", "want_amount": 12}]}, "items", like))
    assert value["items"] == [{"item": "carrot", "want_amount": 12}, {"item": "arris:cabbage", "want_amount": 12}]
    flowers = [{"like": "minecraft:poppy", "item": "arris:wild_carrots"}]
    assert json.loads(Rules.patched({"target_blocks": ["minecraft:poppy"]}, "target_blocks", flowers))["target_blocks"] == \
        ["minecraft:poppy", "arris:wild_carrots"]
    assert json.loads(Rules.patched({"target_blocks": ["bee_nest"]}, "target_blocks", flowers))["target_blocks"] == ["bee_nest"]
    # 一项都没加的那一处不进 jsons；merged 只认这一处真加了的条目
    definition = {"minecraft:entity": {"description": {"identifier": "minecraft:villager_v2"}, "components": {}, "component_groups": {
        "worker": {"minecraft:shareables": {"items": [{"item": "minecraft:carrot"}, {"item": "minecraft:wheat_seeds"}]}},
        "clerk": {"minecraft:shareables": {"items": [{"item": "minecraft:carrot"}]}},
        "idle": {"minecraft:shareables": {"items": [{"item": "minecraft:bread"}]}}}, "events": {}}}
    plan = Rules.plan(definition, [("minecraft:shareables", "items", like)])
    assert sorted(plan.jsons) == [("minecraft:shareables", "clerk"), ("minecraft:shareables", "worker")]
    sends = Rules.send(plan, ["+minecraft:villager_v2", "+clerk"])
    now = {"minecraft:shareables": {"items": [{"item": "minecraft:carrot"}, {"item": "arris:cabbage"}]}}
    assert Rules.merged(plan, sends, now) == [], "这一处的本包条目都在了（种子这一处本来就不加）"
    assert Rules.merged(plan, Rules.send(plan, ["+minecraft:villager_v2", "+worker"]), now) != []


def testAgainstTheLocalVanillaPackTheRightGroupIsSentForEachState():
    if fdtest.vanilla() is None:
        print("跳过：找不到本机原版行为包")
        return
    cat = _plan(_vanillaDefinition("minecraft:cat"), "minecraft:cat")
    wild = ["+minecraft:cat", "+minecraft:cat_adult", "+minecraft:cat_wild"]
    tame = wild + ["-minecraft:cat_wild", "+minecraft:cat_tame"]
    assert sorted(_sent(cat, wild)) == ["minecraft:behavior.tempt", "minecraft:breedable", "minecraft:healable", "minecraft:tameable"]
    assert "can_get_scared" in _sent(cat, wild)["minecraft:behavior.tempt"]               # 野猫那一组的值
    assert sorted(_sent(cat, tame)) == ["minecraft:behavior.tempt", "minecraft:breedable", "minecraft:healable"]
    assert "can_get_scared" not in _sent(cat, tame)["minecraft:behavior.tempt"]           # 驯服猫那一组的值
    parrot = _plan(_vanillaDefinition("minecraft:parrot"), "minecraft:parrot")
    assert list(_sent(parrot, ["+minecraft:parrot", "+minecraft:parrot_wild"])) == ["minecraft:tameable"]
    assert _sent(parrot, ["+minecraft:parrot", "+minecraft:parrot_wild", "-minecraft:parrot_wild"]) == {}
    wolf = _plan(_vanillaDefinition("minecraft:wolf"), "minecraft:wolf")
    baby = ["+minecraft:wolf", "+minecraft:wolf_baby", "+minecraft:wolf_wild"]
    assert sorted(_sent(wolf, baby)) == ["minecraft:ageable", "minecraft:healable"]
    assert sorted(_sent(wolf, baby + ["+minecraft:wolf_adult", "-minecraft:wolf_baby"])) == ["minecraft:breedable", "minecraft:healable"]


def testAnotherPacksDefinitionIsTheOneWeAppendTo():
    if fdtest.vanilla() is None:
        print("跳过：找不到本机原版行为包")
        return
    theirs = _vanillaDefinition("minecraft:chicken")
    entity = theirs["minecraft:entity"]
    entity["components"]["minecraft:behavior.tempt"] = {"priority": 2, "speed_multiplier": 1.5, "items": ["mymod:corn", "arris:rice"]}
    groups = entity["component_groups"]
    groups["mymod:hen"] = groups.pop("minecraft:chicken_adult")
    groups["mymod:hen"]["minecraft:breedable"]["breed_items"] = ["mymod:corn"]
    entity["events"]["mymod:become_hen"] = {"add": {"component_groups": ["mymod:hen"]}}
    plan = _plan(theirs)
    sent = _sent(plan, ["+minecraft:chicken", "+mymod:hen"])
    assert sent["minecraft:behavior.tempt"] == {"priority": 2, "speed_multiplier": 1.5,
                                                "items": ["mymod:corn", "arris:rice", "arris:cabbage_seeds", "arris:tomato_seeds"]}
    assert sent["minecraft:breedable"]["breed_items"] == ["mymod:corn"] + list(SEEDS)
    assert "mymod:become_hen" in plan.events


# ---- 服务端 ----

class _Resource(object):
    """假的 server_resource：路径 -> 文本；列目录给这一层的条目。"""

    def __init__(self, files):
        self.files, self.loads = files, []

    def load_server_file(self, path):
        self.loads.append(path)
        return self.files.get(path, "").encode("utf-8")

    def list_server_directory(self, path):
        prefix = path + "/"
        return sorted(set(prefix + rest.split("/")[0] for rest in (name[len(prefix):] for name in self.files if name.startswith(prefix))))


SENT = []          # 每一次 AddActorComponent：(实体, 组件)


def _server(files, stacks, before=None):
    """假的 server_resource 放这些文件；GetEntityDefinitions 给 stacks 里的栈；GetComponents 给 before 里预先有的组件（别的模组打过的）
    加上我们发下去的（照发下去的写法读回，2026-11-26 实机就是这样）。"""
    resource = _Resource(files)
    module = types.ModuleType("server_resource")
    module.load_server_file, module.list_server_directory = resource.load_server_file, resource.list_server_directory
    sys.modules["server_resource"] = module
    for table in (AnimalFood._plans, AnimalFood._events, AnimalFood._unread, AnimalFood._rows):
        table.clear()
    world.entities.clear()
    world.components.clear()
    world.timers = []
    del SENT[:]
    world._EntityDefinitions = lambda target: {"GetEntityDefinitions": lambda: stacks.get(target)}

    def entityEvent(target):
        def add(name, value):
            SENT.append((target, name))
            world.components.setdefault(target, {})[name] = value
            return True

        def read():
            now = dict((before or {}).get(target, {}))
            now.update((name, json.loads(value)) for name, value in world.components.get(target, {}).items())
            return now
        return {"AddActorComponent": add, "GetComponents": read}

    world._EntityEvent = entityEvent
    return resource


def _add(entityId, entityType):
    world.addEntity(entityId, entityType)
    Registry.dispatch("AddEntityServerEvent", {"id": entityId, "engineTypeStr": entityType}, entityType)


def testAVillagerFoodRegisteredLaterReachesTheNextVillagerLikeACarrot():
    """ext.registerVillagerFood（能力 villager_food）：照胡萝卜那一项的写法进村民的 shareables（数量照这一处的胡萝卜）；先算过的村民补丁作废，
    下一只按新的那一行算（重读一次定义）；再登记不重复加；写法不对、客户端什么也不改。"""
    Facade = fdtest.load("Api.ExtensionApi.Facade")
    server, client = Facade.getExtensionApi("server"), Facade.getExtensionApi("client")
    definition = {"minecraft:entity": {"description": {"identifier": "minecraft:villager_v2"}, "components": {}, "component_groups": {
        "worker": {"minecraft:shareables": {"items": [{"item": "minecraft:carrot", "want_amount": 60, "surplus_amount": 24},
                                                      {"item": "minecraft:wheat_seeds", "want_amount": 64}]}}}, "events": {}}}
    stack = ["+minecraft:villager_v2", "+worker"]
    resource = _server({"entities/villager_v2.json": json.dumps(definition)}, {"v1": stack, "v2": stack})
    saved = Mobs.ANIMAL_FOOD[Mobs.VILLAGER]
    try:
        _add("v1", Mobs.VILLAGER)
        world.runTimers()
        names = [entry["item"] for entry in json.loads(world.components["v1"]["minecraft:shareables"])["items"]]
        assert "arris:cabbage" in names and "corn_delight:corn" not in names
        assert server.registerVillagerFood("corn_delight:corn") == {"ok": True, "error": None, "id": "corn_delight:corn"}
        assert server.registerVillagerFood("corn_delight:corn")["ok"] and Mobs.ANIMAL_FOOD[Mobs.VILLAGER][0][2].count(
            {"like": "minecraft:carrot", "item": "corn_delight:corn"}) == 1, "再登记不重复加"
        _add("v2", Mobs.VILLAGER)
        world.runTimers()
        items = json.loads(world.components["v2"]["minecraft:shareables"])["items"]
        assert [entry for entry in items if entry["item"] == "corn_delight:corn"] == [
            {"item": "corn_delight:corn", "want_amount": 60, "surplus_amount": 24}], "照这一处胡萝卜的写法"
        assert resource.loads.count("entities/villager_v2.json") == 2, "那一行换了：重读定义、重算一次"
        before = Mobs.ANIMAL_FOOD[Mobs.VILLAGER]
        for bad in ("corn", None, 3, "#common:corn", "a b:c"):
            assert server.registerVillagerFood(bad)["error"] == "invalid_name", bad
        assert client.registerVillagerFood("corn_delight:corn_kernels") == {"ok": False, "error": "server_only", "id": "corn_delight:corn_kernels"}
        assert Mobs.ANIMAL_FOOD[Mobs.VILLAGER] is before
    finally:
        Mobs.ANIMAL_FOOD[Mobs.VILLAGER] = saved


def testABeeFlowerRegisteredLaterReachesTheNextBeeLikeAPoppy():
    """ext.registerBeeFlower（能力 bee_flowers）：方块照虞美人进找花的 move_to_block，物品（不给就和方块同名）照虞美人进吸引、繁殖（喂小蜜蜂同理）；
    找蜂巢的那一处没有虞美人、不加；先算过的蜜蜂补丁作废，下一只按新的那一行算（重读一次定义）；再登记不重复加；写法不对、客户端什么也不改。"""
    Facade = fdtest.load("Api.ExtensionApi.Facade")
    server, client = Facade.getExtensionApi("server"), Facade.getExtensionApi("client")
    definition = {"minecraft:entity": {"description": {"identifier": "minecraft:bee"}, "components": {
        "minecraft:behavior.tempt": {"priority": 5, "items": ["minecraft:poppy", "minecraft:dandelion"]}}, "component_groups": {
        "bee_adult": {"minecraft:breedable": {"require_tame": False, "breed_items": ["minecraft:poppy"]}},
        "look_for_food": {"minecraft:behavior.move_to_block": {"priority": 10, "target_blocks": ["minecraft:poppy"]}},
        "find_hive": {"minecraft:behavior.move_to_block": {"priority": 10, "target_blocks": ["minecraft:bee_nest", "minecraft:beehive"]}}},
        "events": {}}}
    stack = ["+minecraft:bee", "+bee_adult", "+look_for_food"]
    resource = _server({"entities/bee.json": json.dumps(definition)}, {"b1": stack, "b2": stack})
    saved = Mobs.ANIMAL_FOOD[Mobs.BEE]
    try:
        _add("b1", Mobs.BEE)
        world.runTimers()
        assert "arris:wild_rice" in world.components["b1"]["minecraft:behavior.move_to_block"]
        assert "corn_delight:wild_corn" not in world.components["b1"]["minecraft:behavior.move_to_block"]
        assert server.registerBeeFlower("corn_delight:wild_corn") == {"ok": True, "error": None, "id": "corn_delight:wild_corn"}
        assert server.registerBeeFlower(u"x:pink_bell", "x:pink_bell_item") == {"ok": True, "error": None, "id": "x:pink_bell"}
        assert server.registerBeeFlower("corn_delight:wild_corn")["ok"]
        rows = dict(((component, field), entries) for component, field, entries in Mobs.ANIMAL_FOOD[Mobs.BEE])
        assert rows[("minecraft:behavior.move_to_block", "target_blocks")].count(
            {"like": "minecraft:poppy", "item": "corn_delight:wild_corn"}) == 1, "再登记不重复加"
        assert {"like": "minecraft:poppy", "item": "x:pink_bell_item"} in rows[("minecraft:ageable", "feed_items")]
        _add("b2", Mobs.BEE)
        world.runTimers()
        got = dict((name, json.loads(value)) for name, value in world.components["b2"].items())
        assert got["minecraft:behavior.move_to_block"]["target_blocks"][-2:] == ["corn_delight:wild_corn", "x:pink_bell"], "找花的是方块"
        assert got["minecraft:behavior.tempt"]["items"][-2:] == ["corn_delight:wild_corn", "x:pink_bell_item"], "吸引的是物品"
        assert got["minecraft:breedable"]["breed_items"][-2:] == ["corn_delight:wild_corn", "x:pink_bell_item"]
        assert sorted(got) == ["minecraft:behavior.move_to_block", "minecraft:behavior.tempt", "minecraft:breedable"]
        assert resource.loads.count("entities/bee.json") == 2, "那一行换了：重读定义、重算一次"
        plan = Rules.plan(definition, Mobs.ANIMAL_FOOD[Mobs.BEE])
        assert ("minecraft:behavior.move_to_block", "find_hive") not in plan.jsons, "找蜂巢的那一处没有虞美人，不加"
        before = Mobs.ANIMAL_FOOD[Mobs.BEE]
        for bad in ("flower", None, 3, "#minecraft:small_flowers", "a b:c"):
            assert server.registerBeeFlower(bad)["error"] == "invalid_name", bad
        assert server.registerBeeFlower("x:ok", "not an id") == {"ok": False, "error": "invalid_name", "id": "x:ok"}
        assert client.registerBeeFlower("x:ok") == {"ok": False, "error": "server_only", "id": "x:ok"}
        assert Mobs.ANIMAL_FOOD[Mobs.BEE] is before
    finally:
        Mobs.ANIMAL_FOOD[Mobs.BEE] = saved


def testABeeFlowerCanBeRegisteredAsABlockOnly():
    """registerBeeFlower(方块名, False)：只登记方块——只进找花的 move_to_block，不进吸引、繁殖、喂小蜜蜂（JE 玉米乐事 1.2.11 的野生玉米只在
    方块标签 minecraft:small_flowers 里，物品不在任何花的物品标签里：蜜蜂去采，拿着它不吸引、不能繁殖）。不给物品名的照旧和方块同名；
    False 以外不是名字的（0、True、空串）照旧是 invalid_name。"""
    Facade = fdtest.load("Api.ExtensionApi.Facade")
    server = Facade.getExtensionApi("server")
    definition = {"minecraft:entity": {"description": {"identifier": "minecraft:bee"}, "components": {
        "minecraft:behavior.tempt": {"priority": 5, "items": ["minecraft:poppy"]}}, "component_groups": {
        "bee_adult": {"minecraft:breedable": {"breed_items": ["minecraft:poppy"]}},
        "bee_baby": {"minecraft:ageable": {"feed_items": ["minecraft:poppy"]}},
        "look_for_food": {"minecraft:behavior.move_to_block": {"priority": 10, "target_blocks": ["minecraft:poppy"]}}}, "events": {}}}
    stack = ["+minecraft:bee", "+bee_adult", "+look_for_food"]
    _server({"entities/bee.json": json.dumps(definition)}, {"b1": stack})
    saved = Mobs.ANIMAL_FOOD[Mobs.BEE]
    try:
        assert server.registerBeeFlower("corn_delight:wild_corn", False) == {"ok": True, "error": None, "id": "corn_delight:wild_corn"}
        assert server.registerBeeFlower("corn_delight:wild_corn", False)["ok"], "再登记照样 ok"
        rows = dict(((component, field), entries) for component, field, entries in Mobs.ANIMAL_FOOD[Mobs.BEE])
        entry = {"like": "minecraft:poppy", "item": "corn_delight:wild_corn"}
        assert rows[("minecraft:behavior.move_to_block", "target_blocks")].count(entry) == 1, "找花的那一处有它、只有一条"
        for row in Mobs.BEE_ITEM_ROWS:
            assert entry not in rows[row], row
        assert not any(isinstance(one, dict) and one.get("item") is False for entries in rows.values() for one in entries), "False 不当名字写进去"
        _add("b1", Mobs.BEE)
        world.runTimers()
        got = dict((name, json.loads(value)) for name, value in world.components["b1"].items())
        assert got["minecraft:behavior.move_to_block"]["target_blocks"][-1] == "corn_delight:wild_corn", "蜜蜂去采"
        assert "corn_delight:wild_corn" not in got["minecraft:behavior.tempt"]["items"], "拿着它不吸引蜜蜂"
        assert "corn_delight:wild_corn" not in got["minecraft:breedable"]["breed_items"], "也不能拿来繁殖"
        assert server.registerBeeFlower("mymod:daisy")["ok"]
        rows = dict(((component, field), entries) for component, field, entries in Mobs.ANIMAL_FOOD[Mobs.BEE])
        assert all({"like": "minecraft:poppy", "item": "mymod:daisy"} in rows[row] for row in Mobs.BEE_ITEM_ROWS + Mobs.BEE_BLOCK_ROWS), \
            "不给物品名的照旧：方块、物品同名，四处都进"
        before = Mobs.ANIMAL_FOOD[Mobs.BEE]
        for odd in (0, True, ""):
            assert server.registerBeeFlower("mymod:aster", odd) == {"ok": False, "error": "invalid_name", "id": "mymod:aster"}, odd
        assert Mobs.ANIMAL_FOOD[Mobs.BEE] is before
    finally:
        Mobs.ANIMAL_FOOD[Mobs.BEE] = saved


def testOnlyTheSixAnimalsAreTouchedAndOnlyTwoTicksLater():
    resource = _server({"entities/chicken.json": json.dumps(CHICKEN)}, {"c1": ["+minecraft:chicken", "+minecraft:chicken_baby"]})
    _add("z1", "minecraft:zombie")
    assert world.timers == [] and resource.loads == []
    _add("c1", "minecraft:chicken")
    assert world.components == {} and [seconds for seconds, _func, _args in world.timers] == [0.1]     # 晚两拍：排在森罗物语后面
    world.runTimers()
    assert sorted(world.components["c1"]) == ["minecraft:ageable", "minecraft:behavior.tempt"]
    assert json.loads(world.components["c1"]["minecraft:ageable"])["feed_items"][-3:] == list(SEEDS)
    _add("c2", "minecraft:chicken")
    assert resource.loads == ["entities/chicken.json"]                       # 定义只读一次


def testGroupSwapsFromTheDefinitionTriggerAnotherRoundOthersAreFree():
    _server({"entities/chicken.json": json.dumps(CHICKEN)},
            {"c1": ["+minecraft:chicken", "+minecraft:chicken_baby", "+minecraft:chicken_adult", "-minecraft:chicken_baby"]})
    _add("c1", "minecraft:chicken")
    world.runTimers()
    world.components.clear()
    for event in ("minecraft:sounds", "minecraft:on_tame"):                  # 不换这几个组 / 鸡没有的事件：不算
        Registry.dispatch("EntityDefinitionsEventServerEvent", {"entityId": "c1", "eventName": event}, event)
    world.addEntity("p1", "minecraft:pig")
    Registry.dispatch("EntityDefinitionsEventServerEvent", {"entityId": "p1", "eventName": "minecraft:ageable_grow_up"}, "minecraft:ageable_grow_up")
    assert world.timers == []
    Registry.dispatch("EntityDefinitionsEventServerEvent", {"entityId": "c1", "eventName": "minecraft:ageable_grow_up"}, "minecraft:ageable_grow_up")
    assert world.components == {} and len(world.timers) == 1
    world.runTimers()
    assert sorted(world.components["c1"]) == ["minecraft:behavior.tempt", "minecraft:breedable"]


def testNoDefinitionMeansNothingOnceAndAStrangeFileFallsBackToTheScan():
    resource = _server({"entities/chicken.json": json.dumps({"minecraft:entity": {"description": {"identifier": "mymod:chicken"}}}),
                        "entities/birds/hen.json": json.dumps(CHICKEN)}, {"c1": ["+minecraft:chicken"]})
    _add("c1", "minecraft:chicken")
    world.runTimers()
    assert sorted(world.components["c1"]) == ["minecraft:behavior.tempt"] and "entities/birds/hen.json" in resource.loads
    resource = _server({}, {"r1": ["+minecraft:rabbit"]})
    _add("r1", "minecraft:rabbit")
    _add("r2", "minecraft:rabbit")
    assert world.timers == [] and AnimalFood._plans == {"minecraft:rabbit": None}
    assert resource.loads.count("entities/rabbit.json") == 1                 # 读不到也只试一次


def testAnUnreadableStackSendsOnlyTheTopLevelComponents():
    _server({"entities/chicken.json": json.dumps(CHICKEN)}, {"c1": None})
    _add("c1", "minecraft:chicken")
    world.runTimers()
    assert sorted(world.components["c1"]) == ["minecraft:behavior.tempt"] and AnimalFood._unread == {"minecraft:chicken"}


def testTheEntityCanBeGoneBeforeTheTick():
    _server({"entities/chicken.json": json.dumps(CHICKEN)}, {})
    _add("c1", "minecraft:chicken")
    del world.entities["c1"]
    world.runTimers()
    assert world.components == {}


# ---- 和别的模组共存：读现值、合并、本包的都在了就不发 ----

ADULT = ["+minecraft:chicken", "+minecraft:chicken_adult"]


def testWhatIsAlreadyThereIsNotSentAgain():
    # 读档、区块加载每次都来 AddEntityServerEvent：本包的条目还在（存档里的 ##netease:: 组件、别的模组合并过的），就不再打（不重建 AI 目标）
    _server({"entities/chicken.json": json.dumps(CHICKEN)}, {"c1": ADULT})
    _add("c1", "minecraft:chicken")
    world.runTimers()
    assert sorted(name for _entity, name in SENT) == ["minecraft:behavior.tempt", "minecraft:breedable"]
    del SENT[:]
    Registry.dispatch("AddEntityServerEvent", {"id": "c1", "engineTypeStr": "minecraft:chicken"}, "minecraft:chicken")
    world.runTimers()
    assert SENT == []


def testAnotherModsItemsAreKeptWhenWeSend():
    # 森罗物语厨房在下一帧照定义整份打鸡的 tempt（带它的种子），我们晚两拍读回、合并：两家的种子都在；规整过的 {"item": …} 也认
    kitchen = {"priority": 4, "items": ["wheat_seeds", "kaleidoscope_cookery:tomato_seed"]}
    breedable = {"require_tame": False, "breed_items": [{"item": "minecraft:wheat_seeds"}, {"item": "mymod:corn", "growth": 0.5}]}
    _server({"entities/chicken.json": json.dumps(CHICKEN)}, {"c1": ADULT},
            before={"c1": {"minecraft:behavior.tempt": kitchen, "minecraft:breedable": breedable}})
    _add("c1", "minecraft:chicken")
    world.runTimers()
    tempt = json.loads(world.components["c1"]["minecraft:behavior.tempt"])
    assert tempt["items"] == ["wheat_seeds"] + list(SEEDS) + ["kaleidoscope_cookery:tomato_seed"] and tempt["priority"] == 4
    breed = json.loads(world.components["c1"]["minecraft:breedable"])["breed_items"]
    assert breed == ["wheat_seeds"] + list(SEEDS) + [{"item": "mymod:corn", "growth": 0.5}]     # minecraft: 前缀不算外来


def testMergedComparesWithTheCurrentValueAndSendsAsIsWhenItCannotReadIt():
    plan = _plan()
    sends = Rules.send(plan, ADULT)
    ours = dict(sends)
    assert Rules.merged(plan, sends, None) == sends and Rules.merged(plan, sends, {}) == sends
    for odd in ({"minecraft:behavior.tempt": 5}, {"minecraft:behavior.tempt": {"items": {"bad": 1}}}):
        assert dict(Rules.merged(plan, sends, odd))["minecraft:behavior.tempt"] == ours["minecraft:behavior.tempt"]
    done = {"minecraft:behavior.tempt": {"items": [{"item": "wheat_seeds"}] + [{"item": name} for name in SEEDS]}}
    assert [name for name, _text in Rules.merged(plan, sends, done)] == ["minecraft:breedable"]      # 规整过的写法也认得本包的都在
    single = {"minecraft:breedable": {"breed_items": "mymod:corn"}}                                    # 单个字符串（原版牛就是 "wheat"）
    assert json.loads(dict(Rules.merged(plan, sends, single))["minecraft:breedable"])["breed_items"][-1] == "mymod:corn"


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
