# -*- coding: utf-8 -*-
"""Moves - 机械动力（arrisCreate）把本包的方块整格搬走：移除事件里认出来，落地后接着用（服务端，不碰引擎）

轴承、活塞、滑轮、矿车、列车车厢收走一格时，机械动力把方块实体数据里本包写的那一段原样带走、落地写回（它的 docs/EXTENSION-API.md §15.65）；
物理体模组 VBE 组船时把整份方块实体带上船。两边把世界里的方块换成空气时引擎照样报移除：照拆掉处理就在原地多掉一份。
门面由 Compat/Create 交进来（attach）：
- moved(维度, 位置)：移除事件里问这一格是不是正被搬走（isBeingMoved）。只问没搬的（活塞推不动）之后照常拆；
- 落地以后要补画面、重算的登记一个 landed(维度, 位置)，方块实体数据写回之后调（registerNativeBlockData，§15.67）。东西都在方块实体与方块态里，
  登记时写明 bodies=True，装着 VBE 的玩家照样能带着它组船（船落地不调 landed，和没登记一样）。
没装机械动力、或者它没有 CAPABILITY 这项能力（旧版认不出 bodies，登记了就组不了船；组完船几秒内在原处挖掉方块它还说在搬）：
什么都不登记，moved 一律是假，和以前一样。
"""

CAPABILITY = "contraption_native_block_hooks_bodies"
_isBeingMoved = [None]   # 接上时门面的 contraptions.isBeingMoved；没接上为 None


def _place(dimensionId, pos):
    return dimensionId, tuple(int(value) for value in pos)


def attach(facade, landings):
    """机械动力的服务端门面到手：登记 landings（[(方块名的列表, landed)]）。再登记一次是换掉原来的。
    返回没登记上的（[(方块名的列表, 错误)]）；没有这项能力返回 None。"""
    hasCapability = getattr(facade, "hasCapability", None)
    if hasCapability is None or not hasCapability(CAPABILITY):
        return None
    _isBeingMoved[0] = facade.contraptions.isBeingMoved
    refused = []
    for names, landed in landings:
        result = facade.contraptions.registerNativeBlockData(list(names), None, _restorer(landed), bodies=True) or {}
        if not result.get("ok"):
            refused.append((list(names), result.get("error")))
    return refused


def _restorer(landed):
    def restore(pos, dimensionId, data):
        landed(*_place(dimensionId, pos))
    return restore


def moved(dimensionId, pos):
    """移除事件里问：这一格是不是正被搬走（方块和里面的东西都跟着走，不要掉）。"""
    if _isBeingMoved[0] is None:
        return False
    place = _place(dimensionId, pos)
    return bool(_isBeingMoved[0](place[1], dimensionId))
