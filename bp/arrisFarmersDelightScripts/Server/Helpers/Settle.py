# -*- coding: utf-8 -*-
"""Settle - 设备上东西的结算：方块实体数据几个键的快照和撤回、扣手 / 给手没成就撤回、表现层出错不打断结算（服务端）

砧板、煎锅、炉灶的放上去 / 取下来 / 切一件（玩家右键和设备接口 ext.devices 共用的那一步）都照一个顺序：
1. 结算：先改设备的数据（方块实体数据），keep 记下改之前的值；玩家右键接着扣他手里的、或者把东西给他（settle）——
   没成（引擎的 SetEntityItem 返回 False、抛了异常）就 undo 把设备改回去：不能设备收了东西、手里的却还在，也不能设备空了、手里没拿到；
2. 表现：声音、碎屑、广播、提示最后做，每一样用 show 包着：出错只打一次调用栈（同一处只打一次）、不往外抛，
   东西已经结算好了，不能因为一声没放出来就让它回不去，或者让调用的一方以为没做成又做一遍。
撤回只写回 keep 记下的那几个键（整个赋值才落盘）：记下之后到撤回之前，别就地改这几个键读出来的字典 / 列表（都是新建一份再赋值）。
"""
import traceback

_reported = set()       # show 出过错、打过调用栈的地方（同一处只打一次）


def keep(blockEntityData, keys):
    """这几个键现在的值 {键: 值}（undo 用）。"""
    return dict((key, blockEntityData[key]) for key in keys)


def undo(blockEntityData, kept):
    """把 keep 记下的值写回去。"""
    for key, value in kept.items():
        blockEntityData[key] = value


def settle(blockEntityData, kept, work, *args):
    """设备已经改好了（kept 是改之前的值），再做 work(*args)（扣玩家手里的、把东西给玩家）：它返回假、或者抛了异常，就把设备改回去
    （异常照样往外抛，交给事件分发的边界打日志）。返回做成了没有。"""
    done = False
    try:
        done = bool(work(*args))
    finally:
        if not done:
            undo(blockEntityData, kept)
    return done


def show(where, work, *args):
    """表现层的一步（声音、碎屑、广播、提示）：出错接住，同一处只打一次调用栈，不往外抛。返回 work 的结果（出错是 None）。"""
    try:
        return work(*args)
    except Exception:  # noqa: BLE001 - 表现层的边界：东西已经结算好了，声音、广播出错不能让设备和手里的对不上
        if where not in _reported:
            _reported.add(where)
            print("[arrisFarmersDelight] %s出错（东西已经结算好了，不受影响；之后这里再出错不再打印）" % where)
            traceback.print_exc()
        return None
