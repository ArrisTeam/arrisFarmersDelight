# -*- coding: utf-8 -*-
"""McdkChestEventsTest - 箱子界面开 / 关的客户端事件对橱柜、篮子来不来的游戏内自检（客户端）：测试函数，仅供 MCDK-MCP 的 execute_code（is_client 为 true）/ 开发调试调用

不会自动运行，没有 RPC 端点。JE 的橱柜（CabinetBlockEntity 的 ContainerOpenersCounter）第一个人打开时响开门声、最后一个人离开时响关门声
（对照表 A-194、C-232）；这边的服务端没有容器开 / 关的事件，客户端有 ClientChestOpenEvent / ClientChestCloseEvent（官方文档：小箱子、大箱子、
末影箱；载荷 playerId、x、y、z、fullName、auxData、dimensionId、isLargeChest，关的时候"容器管理器已提前释放时参数可能为空"）。橱柜、篮子是
netease:block_chest（引擎用的是原版箱子的方块实体），这两个事件对它们来不来、带什么没量过。这里只记下来，什么都不改：
    from arrisFarmersDelightScripts.Client.Debug import McdkChestEventsTest as T
    return T.mcdk_test_chest_events_listen()     # 开始记（重复调只挂一次监听，记录清空）
    # ……投递右键打开一个橡木橱柜、Esc 关掉；再开 / 关一个篮子、一个原版箱子（对照）、一个原版木桶（对照）……
    return T.mcdk_test_chest_events_read()       # 读记下的，读完清空
read 返回 events：按先后每一条 {event, t（从 listen 起的秒数）, args（载荷原样，值换成能打印的）}；事件名除了那两个，还记 PushScreenEvent /
PopScreenEvent（screenName）当对照：界面确实开过、关过，那两个事件却没来，就是不来。counts 是每种事件的条数。
看什么算过（只是量，没有 ok）：开 / 关橡木橱柜各来一条 ClientChestOpenEvent / ClientChestCloseEvent，fullName 是 arris:oak_cabinet、坐标对得上
——来了才能照 JE 做"第一个人打开 / 最后一个人离开才响"（客户端报给服务端数人头）；不来就记成引擎限制。原版箱子是对照（文档说一定来）。
"""
import time

from ...QuModLibs.Client import ListenForEvent

EVENTS = ("ClientChestOpenEvent", "ClientChestCloseEvent", "PushScreenEvent", "PopScreenEvent")
_state = {"listening": False, "started": None, "events": []}
_PROBE = type("ChestEventsProbe", (object,), {})()     # 挂监听的对象：和别处挂在缺省对象上的同名函数分开


def _printable(value):
    if isinstance(value, dict):
        return dict((str(key), _printable(item)) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return [_printable(item) for item in value]
    return value if isinstance(value, (int, float, bool, type(None))) else str(value)


def _record(name, args):
    if _state["started"] is None:
        return
    _state["events"].append({"event": name, "t": round(time.time() - _state["started"], 2), "args": _printable(args or {})})


def _onOpen(args=None):
    _record("ClientChestOpenEvent", args)


def _onClose(args=None):
    _record("ClientChestCloseEvent", args)


def _onPush(args=None):
    _record("PushScreenEvent", args)


def _onPop(args=None):
    _record("PopScreenEvent", args)


def mcdk_test_chest_events_listen():
    """测试函数：挂上监听（只挂一次），清空记录，从现在起记。"""
    if not _state["listening"]:
        _state["listening"] = True
        for name, func in zip(EVENTS, (_onOpen, _onClose, _onPush, _onPop)):
            ListenForEvent(name, _PROBE, func)            # QuModLibs 按（挂靠的对象, 函数名）挂监听
    _state["started"] = time.time()
    del _state["events"][:]
    return {"case": "chest_events_listen", "ok": True, "events": list(EVENTS)}


def mcdk_test_chest_events_read():
    """测试函数：读记下的事件，读完清空。"""
    if _state["started"] is None:
        return {"case": "chest_events_read", "ok": False, "error": "not listening"}
    events = list(_state["events"])
    del _state["events"][:]
    counts = dict((name, sum(1 for entry in events if entry["event"] == name)) for name in EVENTS)
    return {"case": "chest_events_read", "ok": True, "events": events, "counts": counts,
            "seconds": round(time.time() - _state["started"], 1)}
