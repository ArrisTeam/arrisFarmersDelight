# -*- coding: utf-8 -*-
"""Devices - 门面上的设备接口 ext.devices：读厨锅 / 砧板 / 煎锅 / 炉灶的状态，替非玩家执行者（女仆……）放料、取东西、切菜（双端，不碰引擎）

    blocks()                                  设备代码认的全部方块 {种类: [方块名, ...]}，每次新字典
    view(blockPos, dimensionId)               这一格设备现在的状态（新字典）；不是设备、没加载、入参不对、方块实体数据读不到是 None；没有副作用
    isHeated(blockPos, dimensionId)           这一格下面热不热（和厨锅 / 煎锅判自己的同一条规则，这一格是什么方块都行）；没加载、入参不对是 False
    insert(actorId, blockPos, dimensionId, action, item=None, count=1, simulate=False, slot=None)
    extract(actorId, blockPos, dimensionId, action, count=None, simulate=False, slot=None)
    operate(actorId, blockPos, dimensionId, action, item=None, simulate=False)
    replaceStove(blockPos, dimensionId, newBlockName)
                                              把这一格的炉灶换成另一座农夫乐事认的炉灶，东西、进度、朝向带过去（不是执行者的动作，回答 {"ok", "error"}）
动作的回答是九个键的字典（DeviceCalls.KEYS），只看 ok 判成败，原因码见 DeviceCalls；对外文档 docs/EXTENSION-API.md §11。
这里只做三件事：查入参（第一道门 bad_args，DeviceCalls.request）、把进出的东西拷一份（调用方那件物品谁也不改，拿到的都是新的）、
接住异常（打一条带调用栈的日志，动作回 internal，view / blocks 回 None，isHeated 回 False，异常不抛给调用方）。
查入参、拷贝也在异常边界里面：调用方给的东西再怪（嵌套太深的 userData、拷不了的对象），也只是 bad_args / internal，不往外抛。
别的门（not_a_device、bad_action、denied、wrong_dimension、too_far）和动作本身在服务端：Server/DeviceApi.py 被 ModServer 导入时就经 provide 交进来
（不等 LoadServerAddonScriptsAfter：别的模组的那一刻和农夫乐事的谁先谁后没有保证）。还没交进来（离线、只导入了 Api 包）时 view / blocks 是 None、
isHeated 是 False、动作回 unavailable；客户端的门面也是这样，只是动作回 server_only，都不抛。
"""
import copy
import traceback

from . import DeviceCalls as Calls

_services = {}           # 服务端交进来的：blocks=函数()、view=函数(坐标, 维度)、heated=函数(坐标, 维度)、act=函数(请求)、replaceStove=函数(坐标, 维度, 方块名)


def provide(**services):
    """服务端（Server/DeviceApi.py）交进来引擎那边的实现。"""
    _services.update(services)


def withdraw():
    """测试用：当作还没交进来。"""
    _services.clear()


def _guarded(name, work, fallback):
    try:
        return work()
    except Exception:  # noqa: BLE001 - 契约：内部出错打日志、回 internal / None / False，异常不抛给调用方（女仆的每秒循环不能因为一口锅停下）
        shown = fallback.get("error") if isinstance(fallback, dict) else fallback
        print("[arrisFarmersDelight] ext.devices.%s 出错（回 %s）" % (name, shown))
        traceback.print_exc()
        return fallback


class Devices(object):
    """一端的 ext.devices。"""

    def __init__(self, side):
        self._side = side

    def _service(self, name):
        return _services.get(name) if self._side == "server" else None

    def blocks(self):
        """设备代码认的全部方块：{"cooking_pot": [...], "cutting_board": [...], "skillet": [...], "stove": [...]}（每次新字典）。"""
        found = self._service("blocks")
        return None if found is None else _guarded("blocks", lambda: copy.deepcopy(found()), None)

    def view(self, blockPos, dimensionId):
        """这一格设备现在的状态（docs/EXTENSION-API.md §11.3）；不是设备、没加载、入参不对、方块实体数据读不到是 None。"""
        found = self._service("view")
        if found is None:
            return None
        return _guarded("view", lambda: _at(found, blockPos, dimensionId, copy.deepcopy, None), None)

    def isHeated(self, blockPos, dimensionId):
        """这一格下面热不热（docs/EXTENSION-API.md §11.4，能力 heat_query）：正下方是热源，或者正下方是导热方块（漏斗……）、再往下是热源；
        这一格本身是什么方块都行。区块没加载、入参不对、客户端、还没交进来都是 False。"""
        found = self._service("heated")
        if found is None:
            return False
        return _guarded("isHeated", lambda: _at(found, blockPos, dimensionId, bool, False), False)

    def insert(self, actorId, blockPos, dimensionId, action, item=None, count=1, simulate=False, slot=None):
        """把 item 最多 count 个放进去（pot.ingredient / pot.container / board.item / skillet.item / stove.item）。"""
        return self._act(Calls.INSERT, (actorId, blockPos, dimensionId, action, item, count, simulate, slot))

    def extract(self, actorId, blockPos, dimensionId, action, count=None, simulate=False, slot=None):
        """取出最多 count 个（None：全部）进回答的 items（pot.output / pot.ingredient / pot.container / board.item / skillet.item）。"""
        return self._act(Calls.EXTRACT, (actorId, blockPos, dimensionId, action, None, count, simulate, slot))

    def operate(self, actorId, blockPos, dimensionId, action, item=None, simulate=False):
        """做一下（board.cut：拿 item 当工具切一件）。"""
        return self._act(Calls.OPERATE, (actorId, blockPos, dimensionId, action, item, None, simulate, None))

    def replaceStove(self, blockPos, dimensionId, newBlockName):
        """把这一格农夫乐事认的炉灶换成另一座认的炉灶（点着的、熄着的都算；能力 stove_replace，docs/EXTENSION-API.md §11.9）：
        六个烤位上的东西、烤到哪、手放的进度、朝向原样带过去，世界里的展示照常重发；不响声、不扣东西。回答 {"ok", "error"}，只看 ok。
        坐标、维度、方块名写法不对 bad_args（不交给服务端）；客户端 server_only，还没交进来 unavailable，出错 internal，都不抛。"""
        if self._side != "server":
            return Calls.outcome(False, Calls.SERVER_ONLY)
        replace = _services.get("replaceStove")
        if replace is None:
            return Calls.outcome(False, Calls.UNAVAILABLE)
        return _guarded("replaceStove", lambda: _replace(replace, blockPos, dimensionId, newBlockName), Calls.outcome(False, Calls.INTERNAL))

    def _act(self, verb, args):
        if self._side != "server":
            return Calls.refused(Calls.SERVER_ONLY)
        act = _services.get("act")
        if act is None:
            return Calls.refused(Calls.UNAVAILABLE)
        return _guarded(verb, lambda: _run(act, verb, args), Calls.refused(Calls.INTERNAL))


def _at(found, blockPos, dimensionId, shape, fallback):
    """查过坐标、维度再问服务端（view / isHeated），答案经 shape 拷一份 / 变成 bool；入参不对是 fallback。"""
    pos, dim = Calls.position(blockPos), Calls.dimension(dimensionId)
    return fallback if pos is None or dim is None else shape(found(pos, dim))


def _run(act, verb, args):
    """查入参（第一道门 bad_args）、交给服务端、回答拷一份。"""
    found = Calls.request(verb, *args)
    if found is None:
        return Calls.refused(Calls.BAD_ARGS)
    return copy.deepcopy(act(found))


def _replace(replace, blockPos, dimensionId, newBlockName):
    """换炉灶：坐标、维度、方块名查过（bad_args）、规整好（坐标元组、名字是 str）再交给服务端，回答拷一份。"""
    pos, dim, name = Calls.position(blockPos), Calls.dimension(dimensionId), Calls.blockName(newBlockName)
    if pos is None or dim is None or name is None:
        return Calls.outcome(False, Calls.BAD_ARGS)
    return copy.deepcopy(replace(pos, dim, name))
