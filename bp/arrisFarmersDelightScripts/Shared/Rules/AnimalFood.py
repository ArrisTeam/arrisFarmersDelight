# -*- coding: utf-8 -*-
"""AnimalFood - 原版生物认农夫乐事的东西：从生效的实体定义算出该给实体加哪几个组件（双端，纯规则）

服务端（Server/AnimalFood.py）读包栈里生效的实体定义，plan() 算一次"每个要补的组件在它的每个出处（顶层或某个组件组）的列表末尾追加了本包条目的 JSON 串"
（照着写的条目 {"like": 定义里的一项, "item": 本包的}：照那一项的写法换个名字，那一处没有它就不加），按实体类型记着；实体出现、换了组件组以后，拿定义栈折出
"现在每个组件由谁提供"，send() 只给实体现在真有的组件、用它现在那个出处的值（给成年的鸡加 ageable 会让它重新能长大）；merged() 再对着 GetComponents 读回的现值
过一遍：本包的都在了不发，要发的接上别的模组加的条目。组件写在哪、哪些事件会换这些组件组，一律从定义里读（别的包改过的定义就在那份上追加）。

定义栈的折法照引擎（Strata 引擎研究 11_entities/ENTITY_ENGINE.md §3、§10，3.9 / 3.10 实测）：从底往上，"+组"加上组里的组件、盖掉同名的；
"-组"拿掉组里有的组件，连顶层的同名组件一起拿掉；顶层一直在，除非被"-组"拿掉；认不得的条目（"##netease::组件名"、别的包的）不管。
实机读到的栈（2026-11-26）：["+minecraft:cat", "+minecraft:cat_adult", "-minecraft:cat_wild", "+##netease::minecraft:behavior.tempt", ...]。
"""
import json
import re

BASE = ""                       # 出处：顶层 components（组件组的名字不会是空串）
LIKE = "like"                   # 照着写的条目：{"like": 定义里已有的一项, "item": 本包的物品}
ENTITIES = "entities"
_NESTED = ("sequence", "randomize", "first_valid")
_TOKENS = re.compile(r'"(?:\\.|[^"\\])*"|,(\s*[}\]])')

try:
    _TEXT = (str, unicode)  # noqa: F821 - py2
except NameError:
    _TEXT = (str,)


def definitionPath(entityType):
    """原版的实体定义按短名放：minecraft:chicken -> entities/chicken.json。"""
    return "%s/%s.json" % (ENTITIES, entityType.split(":")[-1])


def _dropTrailingCommas(text):
    """对象 / 数组末尾多余的逗号去掉（引擎认这种写法，json 不认）；字符串里的不动。"""
    return _TOKENS.sub(lambda match: match.group(0) if match.group(1) is None else match.group(1), text)


def identifierOf(data):
    """定义里写的 identifier；形状不对是 None。"""
    entity = data.get("minecraft:entity") if isinstance(data, dict) else None
    description = entity.get("description") if isinstance(entity, dict) else None
    return description.get("identifier") if isinstance(description, dict) else None


def parse(text, identifier):
    """剥过注释的实体定义文本 -> 定义（dict）；不是 JSON、不是 identifier 这只实体的定义：None。"""
    if not isinstance(text, _TEXT) or not text.strip():
        return None
    try:
        data = json.loads(_dropTrailingCommas(text))
    except ValueError:
        return None
    return data if identifierOf(data) == identifier else None


def _itemName(entry):
    if isinstance(entry, _TEXT):
        return entry
    return entry.get("item") if isinstance(entry, dict) else None


def _copy(value):
    return json.loads(json.dumps(value))


def _made(entry, items):
    """要追加的那一项：普通条目原样拷一份；照着写的照列表里那一项的写法换个名字（村民每一处的数量不一样），列表里没有那一项就不加（None）。"""
    if not (isinstance(entry, dict) and LIKE in entry):
        return _copy(entry)
    template = next((one for one in items if _key(one) == _key(entry[LIKE])), None)
    if not isinstance(template, dict):
        return None if template is None else entry["item"]
    made = _copy(template)
    made["item"] = entry["item"]
    return made


def patched(component, field, extra):
    """组件的值（dict）在 field 列表末尾追加 extra 里还没有的条目（按物品名比）的 JSON 串；单个字符串当一项的列表；看不懂（不是 dict、没有 field）是 None。"""
    if not isinstance(component, dict):
        return None
    value = _copy(component)
    items = value.get(field)
    if isinstance(items, _TEXT):
        items = [items]
    if not isinstance(items, list):
        return None
    have = set(name for name in (_itemName(entry) for entry in items) if name is not None)
    for entry in extra:
        name = _itemName(entry)
        made = _made(entry, items) if name not in have else None
        if made is not None:
            items.append(made)
            have.add(name)
    value[field] = items
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


class Plan(object):
    """一种实体的补丁。base / groups：顶层、各组件组带着的要补的组件；jsons：{(组件, 出处): 拼好的 JSON 串}（看不懂、一项没加的那一处没有）；
    events：会加减这些组件组的事件名（含 trigger 转过去的）；fields：{组件: (列表字段, 追加的条目)}；missing / unreadable：没有的、看不懂的。"""
    __slots__ = ("identifier", "base", "groups", "jsons", "events", "fields", "missing", "unreadable")


def _places(entity):
    components = entity.get("components")
    groups = entity.get("component_groups")
    places = [(BASE, components if isinstance(components, dict) else {})]
    if isinstance(groups, dict):
        places.extend(sorted((name, body) for name, body in groups.items() if isinstance(body, dict)))
    return places


def plan(definition, patches):
    """定义 + 这种动物的补丁 ((组件, 列表字段, 追加的条目), ...) -> Plan；一个能下发的都没有（定义里没有这些组件、都看不懂）是 None。"""
    entity = definition.get("minecraft:entity") if isinstance(definition, dict) else None
    if not isinstance(entity, dict):
        return None
    fields = dict((name, (field, extra)) for name, field, extra in patches)
    result = Plan()
    result.identifier, result.base, result.groups, result.jsons, result.unreadable = identifierOf(definition), frozenset(), {}, {}, []
    result.fields = fields
    seen = set()
    for provider, components in _places(entity):
        found = frozenset(name for name in fields if name in components)
        for name in sorted(found):
            text = patched(components[name], fields[name][0], fields[name][1])
            if text is None:
                result.unreadable.append((name, provider))
            elif len(json.loads(text)[fields[name][0]]) > len(_listOf(components[name], fields[name][0])):
                result.jsons[(name, provider)] = text       # 一项都没加的那一处（蜜蜂找蜂巢的 move_to_block）不下发
        seen.update(found)
        if provider == BASE:
            result.base = found
        elif found:
            result.groups[provider] = found
    result.missing = sorted(name for name in fields if name not in seen)
    result.events = refreshEvents(entity.get("events"), result.groups)
    return result if result.jsons else None


def _walk(node, touched, triggered):
    """一个事件（或它的一段）里加 / 减的组件组、trigger 到的本实体事件，连 sequence / randomize / first_valid 里套着的。"""
    if not isinstance(node, dict):
        return
    for key in ("add", "remove"):
        change = node.get(key)
        names = change.get("component_groups") if isinstance(change, dict) else None
        touched.update(name for name in (names if isinstance(names, list) else ()) if isinstance(name, _TEXT))
    trigger = node.get("trigger")
    if isinstance(trigger, dict) and trigger.get("target", "self") == "self":
        trigger = trigger.get("event")
    if isinstance(trigger, _TEXT):
        triggered.add(trigger)
    for key in _NESTED:
        for child in node.get(key) if isinstance(node.get(key), list) else ():
            _walk(child, touched, triggered)


def refreshEvents(events, groups):
    """会加 / 减 groups 里哪个组件组的事件名，加上 trigger 过去（转几手都算）的事件：这些事件之后组件回到定义里的值，要重新下发。"""
    if not isinstance(events, dict):
        return frozenset()
    result, links = set(), {}
    for name, body in events.items():
        touched, triggered = set(), set()
        _walk(body, touched, triggered)
        if touched.intersection(groups):
            result.add(name)
        links[name] = triggered
    grown = True
    while grown:
        grown = False
        for name, targets in links.items():
            if name not in result and targets & result:
                result.add(name)
                grown = True
    return frozenset(result)


def current(thePlan, stack):
    """GetEntityDefinitions 给的定义栈（["+minecraft:chicken", "+minecraft:chicken_adult", ...]）-> {组件: 出处}：现在每个要补的组件由谁提供；读不懂是 None。"""
    if not isinstance(stack, (list, tuple)):
        return None
    where = dict((name, BASE) for name in thePlan.base)
    for entry in stack:
        if not isinstance(entry, _TEXT) or entry[:1] not in ("+", "-"):
            continue
        name = entry[1:]
        if name == thePlan.identifier:
            provider, components = BASE, thePlan.base
        elif name in thePlan.groups:
            provider, components = name, thePlan.groups[name]
        else:
            continue
        for component in components:
            if entry[0] == "+":
                where[component] = provider
            else:
                where.pop(component, None)
    return where


def send(thePlan, stack):
    """要 AddActorComponent 的 [(组件, JSON 串)]，按组件名排。栈读不懂时只给顶层的（组件组现在是哪个说不准，宁可不下发）。"""
    where = current(thePlan, stack)
    if where is None:
        where = dict((name, BASE) for name in thePlan.base)
    return [(name, thePlan.jsons[(name, provider)]) for name, provider in sorted(where.items()) if (name, provider) in thePlan.jsons]


def _key(entry):
    """比条目时用的物品名：{"item": 名字} 取名字，minecraft: 前缀不算（定义里多半不写，读回来可能写）；不是名字是 None。"""
    name = _itemName(entry)
    return name[len("minecraft:"):] if isinstance(name, _TEXT) and name.startswith("minecraft:") else name


def _listOf(value, field):
    """组件的值里 field 那个列表；单个字符串当一项的列表；读不懂是 None。"""
    items = value.get(field) if isinstance(value, dict) else None
    return [items] if isinstance(items, _TEXT) else (items if isinstance(items, list) else None)


def _plain(entry):
    """读回来的条目：引擎规整过的 {"item": 名字}（只有这一个键）还原成名字；带别的键的原样。"""
    return entry["item"] if isinstance(entry, dict) and list(entry) == ["item"] and isinstance(entry["item"], _TEXT) else entry


def merged(thePlan, sends, current):
    """send() 给的 [(组件, JSON 串)] 对着 GetComponents 读回的现值过一遍：本包的都在了不发（不重建 AI 目标）；要发的在末尾接上现值里有、拼好的里没有的条目
    （{"item": 名字} 接成名字，带别的键的原样）；现值读不懂照发。实机读回（2026-11-26）：补过的是发下去的写法，没补过的原版组件是规整过的 [{"item": 名字}]。"""
    result = []
    for name, text in sends:
        field, extra = thePlan.fields[name]
        now = _listOf(current.get(name), field) if isinstance(current, dict) else None
        if now is None:
            result.append((name, text))
            continue
        value = json.loads(text)
        items = value[field]
        ours = set(_key(entry) for entry in items)
        if ours.intersection(_key(entry) for entry in extra) <= set(_key(item) for item in now):
            continue                                        # 拼好的里本包的那几项（照着写的只算这一处真加了的）现在都在
        for entry in now:
            if _key(entry) is not None and _key(entry) not in ours:
                items.append(_plain(entry))
                ours.add(_key(entry))
        result.append((name, json.dumps(value, sort_keys=True, separators=(",", ":"))))
    return result
