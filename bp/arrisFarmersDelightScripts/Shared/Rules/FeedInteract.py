# -*- coding: utf-8 -*-
"""FeedInteract - 狗粮 / 马饲料那一条交互并进生物现在的 minecraft:interact（双端，纯规则）

为什么要它（2026-12-10 实机，3.10，键鼠）：喂食原来接 PlayerInteractServerEvent，那个事件在"玩家可以与实体交互时"就来（官方文档：鼠标模式下准心对着实体时），
准星一对上驯服的马、不点，饲料就少一个；真点一下它也来、参数一样，分不出来。生物的 minecraft:interact 有一条对上了、玩家真点了，才来
PlayerDoInteractServerEvent（对准不来，每点一下正好一次），Server/Livestock 在那里喂。所以给狗粮 / 马饲料的使用者并进一条"玩家 + 手里是这种饲料"
（Shared/Data/Mobs.FEED_INTERACTIONS，use_item 为假：引擎自己不扣）。没驯服的也并：没有它时点没驯服的成年狼，玩家会开始吃狗粮（同一天实机）。

AddActorComponent 是整个换掉这个组件（同一天实机），驯服的马、驴、骡、羊驼、狼原版就有 interact（马铠、鞍、箱子、地毯、狼铠……），所以照定义栈折出现在由谁提供它：
- 定义里的顶层 / 某个组件组：那一处在定义里写的条目原样留着（不用 GetComponents 读回的规整写法），本包这一条排最前；
- 栈上的 +##netease::minecraft:interact（我们或别的模组 AddActorComponent 打的，Strata 引擎研究 ENTITY_ENGINE §8.2）：它就是现值，读回的是打下去的写法；
  本包这一条在、也没有旧版的另一条就不发，不然把旧的换成现在的、排最前，别的照留；
- 谁都不提供（野马、野狼、骷髅马）：只有本包这一条。
按栈认出处：栈说的是"现在由谁提供"，出处是定义里的一处时就用定义原样写的条目（不把引擎读回的规整写法打回去），只有出处是打过的那一份时
读回的才是打下去的写法、拿它并。2026-12-10 主会话实机（狼、马）量到的栈和这个折法对得上，三种出处都走对了：
- 加一个带 interact 的组件组（驯服时的 minecraft:wolf_armorable、minecraft:horse_tamed），栈上的 +##netease::minecraft:interact 随之没了，
  读回的就是那一组写的条目（驯服以后 0.137 秒读到的；更早的那一拍没量）——出处是那一组，发本包这一条 + 那一组的；
- 我们打上去以后，只带这一个组件的组（狼的 +minecraft:wolf_armorable）不在 GetEntityDefinitions() 的列表里了，带很多组件的组（马的 +minecraft:horse_tamed）
  照旧列着——两种出处都是打过的那一份，读回里本包这一条在，再 apply 一次什么都不发（条数不变）。
折法和 Shared/Rules/AnimalFood.current 一样（后加的盖掉同名组件；减一个带它的组连现在的一起拿掉），只多认栈上打过的那一份。
本包那一条怎么认：on_interact 的过滤器里有"手里是 X"（has_equipment）而 X 是狗粮 / 马饲料。
驴（2026-12-10 主会话实机，干净重启的一局）：野驴只有本包这一条；驯服（on_tame）以后栈上是 -donkey_wild、+donkey_tamed、+donkey_unchested，
读回 saddle / removesaddle / attachchest 三条；我们并过以后 feed 加在最前、+donkey_unchested 不在列表里了；装箱子（on_chest）以后栈上是 +donkey_chested
（没有 -donkey_unchested 那一项，打过的那一项也没了），读回 saddle / removesaddle；再并过以后 feed + 那两条。每一步和这里的折法一致。
旧存档、上一局留下的实体身上可能还挂着原来的喂食记号 minecraft:bribeable（AddActorComponent 加的组件随实体存盘：2026-12-10 主会话实机，
区块卸载再加载以后狼、马身上的 interact 条数、顺序、定义栈都没变；整局重启没量）：留着的话点一下引擎自己又扣一个（2026-12-10 实机），stale() 说要去掉。
只认本包那种：读回的 bribe_items 里有狗粮 / 马饲料（2026-12-10 实机读回 {u'bribe_items': [u'arris:horse_feed'], u'bribe_cooldown': 0}，去掉以后栈上多一项
-##netease::minecraft:bribeable）；别的模组给这些生物加的（bribe_items 是别的东西）、读回看不懂的不动——原来不分是谁的，苹果的那种也去掉了（同一天实机）。
"""
import json

from .AnimalFood import BASE, refreshEvents

INTERACT = "minecraft:interact"
FIELD = "interactions"
NETEASE = "##netease::" + INTERACT        # 定义栈上 AddActorComponent 打的那一份
MARKER = "minecraft:bribeable"            # 2026-12-10 以前挂在这几种生物身上的喂食记号
UNREADABLE = object()                     # provider()：定义栈读不懂
_LOGIC = ("all_of", "any_of", "none_of")

try:
    _TEXT = (str, unicode)  # noqa: F821 - py2
except NameError:
    _TEXT = (str,)


def entriesOf(value):
    """组件的值里的条目：interactions 写一条或一个数组都行（Strata 引擎研究 interact.md §1）；没有、看不懂是空列表。"""
    entries = value.get(FIELD) if isinstance(value, dict) else None
    if isinstance(entries, dict):
        return [entries]
    return list(entries) if isinstance(entries, list) else []


def _handItems(node, found):
    """过滤器（连 all_of / any_of / none_of 里套着的）里 has_equipment 测的物品名。"""
    if isinstance(node, list):
        for child in node:
            _handItems(child, found)
    elif isinstance(node, dict):
        if node.get("test") == "has_equipment" and isinstance(node.get("value"), _TEXT):
            found.add(node["value"])
        for key in _LOGIC:
            _handItems(node.get(key), found)
    return found


def feeds(entry, items):
    """这一条是不是本包的喂食交互：过滤器里测"手里是 X"、X 在 items（狗粮 / 马饲料）里。"""
    onInteract = entry.get("on_interact") if isinstance(entry, dict) else None
    filters = onInteract.get("filters") if isinstance(onInteract, dict) else None
    return any(name in items for name in _handItems(filters, set()))


class Plan(object):
    """一种生物的 interact 在定义里：places {出处（BASE 或组件组名）: 那一处写的条目}，events 会加减带它的组件组的事件（连 trigger 转过去的）。"""
    __slots__ = ("identifier", "places", "events")


def plan(definition):
    """实体定义 -> Plan；不是实体定义：None。定义里哪儿都没有 interact 的（骷髅马）照样给，places 是空的。"""
    entity = definition.get("minecraft:entity") if isinstance(definition, dict) else None
    if not isinstance(entity, dict):
        return None
    description = entity.get("description")
    result = Plan()
    result.identifier = description.get("identifier") if isinstance(description, dict) else None
    result.places = {}
    components, groups = entity.get("components"), entity.get("component_groups")
    if isinstance(components, dict) and INTERACT in components:
        result.places[BASE] = entriesOf(components[INTERACT])
    for name, body in sorted(groups.items()) if isinstance(groups, dict) else ():
        if isinstance(body, dict) and INTERACT in body:
            result.places[name] = entriesOf(body[INTERACT])
    result.events = refreshEvents(entity.get("events"), [name for name in result.places if name != BASE])
    return result


def provider(thePlan, stack):
    """GetEntityDefinitions 的定义栈 -> 现在 interact 由谁提供：BASE、组件组名、NETEASE；谁都不提供 None；栈读不懂 UNREADABLE。"""
    if not isinstance(stack, (list, tuple)):
        return UNREADABLE
    where = BASE if BASE in thePlan.places else None
    for entry in stack:
        if not isinstance(entry, _TEXT) or entry[:1] not in ("+", "-"):
            continue
        name = entry[1:]
        if name == thePlan.identifier:
            name = BASE
        if name == NETEASE or (name in thePlan.places):
            where = name if entry[0] == "+" else None
    return where


def send(thePlan, stack, current, ours, items):
    """要 AddActorComponent("minecraft:interact", …) 的 JSON 串；本包这一条已经在了、定义栈读不懂（不知道会盖掉谁）：None。
    current 是 GetComponents() 里这个组件的值，只在出处是打过的那一份时用；ours 是本包这一条，items 是认本包那一条用的饲料名。"""
    where = provider(thePlan, stack)
    if where is UNREADABLE:
        return None
    mine = json.loads(json.dumps(ours))
    if where == NETEASE:
        entries = entriesOf(current)
        if [entry for entry in entries if feeds(entry, items)] == [mine]:
            return None
    else:
        entries = thePlan.places.get(where, []) if where is not None else []
    others = [entry for entry in entries if not feeds(entry, items)]
    return json.dumps({FIELD: [mine] + others}, sort_keys=True, separators=(",", ":"))


def stale(components, items):
    """GetComponents() 读回的组件里要 RemoveActorComponent 的：本包还挂着的旧喂食记号（bribe_items 里有 items 里的饲料；条目是名字，
    {"item": 名字} 也认）。别人的、看不懂的不动。"""
    marker = components.get(MARKER) if isinstance(components, dict) else None
    entries = marker.get("bribe_items") if isinstance(marker, dict) else None
    names = [entry.get("item") if isinstance(entry, dict) else entry for entry in entries] if isinstance(entries, list) else []
    return [MARKER] if any(isinstance(name, _TEXT) and name in items for name in names) else []
