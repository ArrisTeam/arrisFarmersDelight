# -*- coding: utf-8 -*-
"""DeviceCalls - 设备接口一次调用的两头：动作表、入参查成请求（第一道门 bad_args）、九个键的回答、原因码、提示的字（双端，不碰引擎）

门面（Devices.py）用它查入参、答 server_only / unavailable / bad_args / internal；服务端（Server/DeviceApi.py 和四个 Device*.py）用它答别的。
对外文档 docs/EXTENSION-API.md §11（原因码一张表，tests/test_extension_devices.py 核对文档和 ERRORS 一样）。
入参的规矩（契约 §0、§4）：坐标是三个整数（列表也收），维度是整数，执行者是实体 ID（字），action 是字；item 是物品字典
（validItem：newItemName 是字，newAuxValue 是整数、可以不写，count 是正整数、不写算 1，durability 是整数、可以不写，
enchantData / modEnchantData 是 [(附魔编号 / 名字, 等级), ...]、可以不写，整个字典嵌套不过 MAX_DEPTH 层、不过 MAX_NODES 个值），
拷一份交下去，调用方的那一份谁也不改；insert 的 count 是正整数，extract 的 count 是正整数或 None（全部）；
slot 只有 pot.ingredient 收（0–5），别的认得出的动作给了 slot 也是 bad_args。
bool 不算整数。action 是字、但认不出的不在这里拦：那是 bad_action，排在 not_a_device 后面（由服务端判）。
ext.recipes.toolFits 的物品字典也用 validItem 查（不合格的答 False），和这里同一个标准。
换炉灶（Devices.replaceStove）不是执行者的动作：入参是坐标、维度、方块名（blockName），回答只有 ok、error 两个键（outcome），原因码用这里的。
"""
import copy
import traceback

from ...Shared.Rules import ItemIds
from ...Shared.Rules.TableWire import isInt, toStr

try:
    _TEXT = (str, unicode)  # noqa: F821 - py2
except NameError:
    _TEXT = (str,)

# 原因码：字符串值永不改，以后可能新增；判断成败只看 ok
BAD_ARGS = "bad_args"                # 入参不对
NOT_A_DEVICE = "not_a_device"        # 这一格不是设备、区块没加载、方块实体数据读不到
BAD_ACTION = "bad_action"            # action 认不出、和这种设备对不上
DENIED = "denied"                    # 执行者不存在、死了
WRONG_DIMENSION = "wrong_dimension"  # 执行者不在 dimensionId
TOO_FAR = "too_far"                  # 执行者脚下到方块中心超过 REACH 格
INTERNAL = "internal"                # 内部出错（打了一条带调用栈的日志）
SERVER_ONLY = "server_only"          # 在客户端调了
UNAVAILABLE = "unavailable"          # 服务端的实现还没交进来（离线、只导入了 Api 包）
FULL = "full"                        # 放满了 / 那一格放不下 / 没有空格（没有空烤位）
EMPTY = "empty"                      # 没有可取、可切的东西
OCCUPIED = "occupied"                # 那一格是别的东西；砧板上插着工具、摆着菜
WRONG_ITEM = "wrong_item"            # 这里不收这件（煎锅、炉灶：煎烤不了；砧板：数据存不进方块）
NO_RECIPE = "no_recipe"              # 砧板：这件东西没有砧板配方
NEED_TOOL = "need_tool"              # 砧板：工具不对（或者没给工具）
COVERED = "covered"                  # 炉灶：上面那格盖住了烤架
WATERLOGGED = "waterlogged"          # 煎锅：含水（契约草案里没有这一条：放不进去，玩家那一下提示"被水泡着可没法烹饪啊……"）
NOT_A_STOVE = "not_a_stove"          # 换炉灶（replaceStove）：要换成的方块不是农夫乐事认的炉灶
ERRORS = (BAD_ARGS, NOT_A_DEVICE, BAD_ACTION, DENIED, WRONG_DIMENSION, TOO_FAR, INTERNAL, SERVER_ONLY, UNAVAILABLE,
          FULL, EMPTY, OCCUPIED, WRONG_ITEM, NO_RECIPE, NEED_TOOL, COVERED, WATERLOGGED, NOT_A_STOVE)

KEYS = ("ok", "moved", "items", "result", "error", "said", "swing", "toolDamage", "experience")     # 动作的回答：九个键总是都在
CUT = "cut"                          # operate 做成时 result 的词（只有 board.cut）

POT, BOARD, SKILLET, STOVE = "cooking_pot", "cutting_board", "skillet", "stove"
KINDS = (POT, BOARD, SKILLET, STOVE)
INSERT, EXTRACT, OPERATE = "insert", "extract", "operate"
# 动词 -> {action: 设备的种类}
ACTIONS = {
    INSERT: {"pot.ingredient": POT, "pot.container": POT, "board.item": BOARD, "skillet.item": SKILLET, "stove.item": STOVE},
    EXTRACT: {"pot.output": POT, "pot.ingredient": POT, "pot.container": POT, "board.item": BOARD, "skillet.item": SKILLET},
    OPERATE: {"board.cut": BOARD},
}
KNOWN = frozenset(name for table in ACTIONS.values() for name in table)
SLOTS = {"pot.ingredient": 6}        # 收 slot 的动作：有几格
REACH = 7.0                          # 执行者脚下到方块中心最远几格
MAX_DEPTH = 32                       # 物品字典最多嵌套几层（userData……）：再深的不收（bad_args），拷贝时不会把调用栈撑爆
MAX_NODES = 4096                     # 物品字典里最多这么多个值


class Request(object):
    """查过的一次动作。pos 是三个 int 的元组；item 是调用方那件的拷贝（或 None）；extract 的 count 可以是 None（全部）。"""

    def __init__(self, verb, actor, pos, dimensionId, action, item, count, simulate, slot):
        self.verb = verb
        self.actor = actor
        self.pos = pos
        self.dimensionId = dimensionId
        self.action = action
        self.item = item
        self.count = count
        self.simulate = simulate
        self.slot = slot

    def wanted(self):
        """insert 想放几个：count 和手上那件的数量取小的（东西用完了停下不算错）。"""
        return min(self.count, self.item["count"])


def text(value):
    """字（py2 的 unicode 换成 str）；不是字、空的是 None。"""
    value = toStr(value)
    return value if isinstance(value, str) and value else None


def position(value):
    """(x, y, z) 三个整数（列表也收）-> 元组；不对是 None。"""
    if not isinstance(value, (list, tuple)) or len(value) != 3 or not all(isInt(part) for part in value):
        return None
    return (int(value[0]), int(value[1]), int(value[2]))


def dimension(value):
    return int(value) if isInt(value) else None


def blockName(value):
    """"命名空间:名字" 的方块名（py2 的 unicode 换成 str；末尾的空格原样留着，Shared/Rules/ItemIds）；写法不对、"#标签" 是 None。"""
    name = text(value)
    return name if name is not None and ItemIds.wellFormed(name) and not name.startswith("#") else None


def _shallow(value):
    """value 里字典 / 列表 / 元组嵌套不过 MAX_DEPTH 层、总共不过 MAX_NODES 个值（不递归地数：太深的结构递归会撑爆调用栈，自己套自己的也数得完）。"""
    stack, nodes = [(value, 0)], 0
    while stack:
        current, depth = stack.pop()
        nodes += 1
        if nodes > MAX_NODES or depth > MAX_DEPTH:
            return False
        if isinstance(current, dict):
            stack.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, (list, tuple)):
            stack.extend((item, depth + 1) for item in current)
    return True


def _pairs(entries, keyFits):
    """附魔的写法：None（没有），或者 [(键, 等级), ...]（元组、列表都收），等级是整数。"""
    if entries is None:
        return True
    if not isinstance(entries, (list, tuple)):
        return False
    return all(isinstance(entry, (list, tuple)) and len(entry) == 2 and keyFits(entry[0]) and isInt(entry[1]) for entry in entries)


def validItem(value):
    """调用方给的物品字典写得对不对（见模块说明）：砧板切菜要拿耐久、附魔算这一刀的磨损和时运，写错的在这里挡掉（bad_args），
    不能等改了砧板才算出错。ext.recipes.toolFits 的物品字典也用它。"""
    if not isinstance(value, dict) or not _shallow(value):
        return False
    aux, count, durability = value.get("newAuxValue", 0), value.get("count", 1), value.get("durability")
    if text(value.get("newItemName")) is None or not (aux is None or isInt(aux)) or not isInt(count) or count < 1:
        return False
    if durability is not None and not isInt(durability):
        return False
    return _pairs(value.get("enchantData"), isInt) and _pairs(value.get("modEnchantData"), lambda key: text(key) is not None)


def itemOf(value):
    """调用方给的物品字典 -> 一份拷贝（名字换成 str、aux 和数量是 int）；写得不对（validItem）是 None。"""
    if not validItem(value):
        return None
    item = copy.deepcopy(value)
    item.update({"newItemName": text(value["newItemName"]), "newAuxValue": int(value.get("newAuxValue") or 0),
                 "count": int(value.get("count", 1))})
    return item


def _count(verb, value):
    if verb == EXTRACT and value is None:
        return True
    return verb == OPERATE or (isInt(value) and value >= 1)


def _slot(action, value):
    """slot：None，或认得出的收 slot 的动作的格号；认不出的 action 不在这里管（让它答 bad_action）。"""
    if value is None:
        return True
    if not isInt(value):
        return False
    return action not in KNOWN or 0 <= value < SLOTS.get(action, 0)


def request(verb, actorId, blockPos, dimensionId, action, item=None, count=None, simulate=False, slot=None):
    """一次动作的入参查成 Request；不对是 None（bad_args）。"""
    actor, pos, dim, name = text(actorId), position(blockPos), dimension(dimensionId), text(action)
    if actor is None or pos is None or dim is None or name is None or not _count(verb, count) or not _slot(name, slot):
        return None
    found = itemOf(item) if item is not None else None
    if (item is not None and found is None) or (verb == INSERT and found is None):
        return None
    return Request(verb, actor, pos, dim, name, found, int(count) if isInt(count) else None, bool(simulate),
                   int(slot) if slot is not None else None)


def _unicode(line):
    return line.decode("utf-8") if isinstance(line, bytes) else line


def saying(tip, *values):
    """Shared/Data/Tips 里的一句 (键, 中文) 填上值，换成 unicode：玩家做这一下时会弹的那句（带不带 § 照原文）。"""
    line = tip[1] % values if values else tip[1]
    return _unicode(line)


def reply(ok, error=None, moved=0, items=(), said=(), toolDamage=0, experience=0.0, result=None):
    """一次动作的回答：九个键总是都在；swing 跟着 ok（做成了才要执行者挥手，只弹提示的不挥）。"""
    return {"ok": bool(ok), "moved": int(moved), "items": [dict(item) for item in items], "result": result, "error": error,
            "said": [_unicode(line) for line in said], "swing": bool(ok), "toolDamage": int(toolDamage),
            "experience": float(experience)}


def refused(error, said=()):
    """什么都没改的回答。"""
    return reply(False, error, said=said)


def outcome(ok, error=None):
    """不是执行者动作的那几个方法（换炉灶 replaceStove）的回答：只有 ok、error 两个键。"""
    return {"ok": bool(ok), "error": error}


def complain(what, raised=False):
    """引擎没照做（写进去的读回来对不上）、或者做到一半出错：打一条带调用栈的日志（raised：正在处理的异常的；否则是这里的调用栈）。"""
    print("[arrisFarmersDelight] ext.devices：%s" % what)
    if raised:
        traceback.print_exc()
    else:
        traceback.print_stack()


def broken(what):
    """什么都没做成的 internal（complain 打日志）。"""
    complain(what)
    return refused(INTERNAL)


def partial(moved, wanted):
    """做成了一部分时 ok 为真、error 写为什么停下：要的没放完就是满了（FULL）；放完了是 None。"""
    return FULL if moved < wanted else None
