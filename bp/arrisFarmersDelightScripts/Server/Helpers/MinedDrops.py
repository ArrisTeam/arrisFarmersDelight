# -*- coding: utf-8 -*-
"""MinedDrops - 玩家挖掉一块时，把引擎替这一格掉的换成该掉的（服务端；怎么认、怎么换见 Shared/Rules/MinedDrops）

DestroyBlockEvent 的处理函数用：精准采集挖掉的基岩版掉方块自己、不查战利品表，JE 的战利品表多半不看精准采集；拿刀拆的南瓜、稻穗换成切片、稻米。
战利品表是空的、东西由脚本掉的（厨锅、煎锅）见 Helpers/ScriptDrops。
"""
from .Engine import compFactory, levelId, System, DestroyEntity, GetCarriedItem
from ...Shared.Rules import MinedDrops as Rules
from ...Shared.Rules.MobLoot import SILK_TOUCH, enchantLevel


def SilkTouch(playerId, dimensionId):  # noqa: ARG001 - 参数和附属包的同名模块一样
    """这个玩家主手的东西带不带精准采集。"""
    return bool(playerId) and enchantLevel(GetCarriedItem(playerId, True), SILK_TOUCH) > 0


def _pile(entityId):
    """地上的这一叠 (物品, aux, 个数)；不是掉落物、已经没了是 None。"""
    item = compFactory.CreateItem(levelId).GetDroppedItem(entityId)
    return (item["newItemName"], int(item.get("newAuxValue") or 0), int(item.get("count") or 0)) if item else None


def DroppedNames(args):
    """这一下（DestroyBlockEvent）掉出来的都叫什么。"""
    return [pile[0] for pile in [_pile(entityId) for entityId in args.get("dropEntityIds") or ()] if pile]


def _take(entityId, count):
    """从地上的这一叠里拿走 count 个：基岩版改不了掉落物的数量（Server/Basket 也是这样），整叠拿掉，剩下的连数据放回原处。"""
    item = compFactory.CreateItem(levelId).GetDroppedItem(entityId, True)
    rest = int((item or {}).get("count") or 0) - count
    if rest <= 0:
        DestroyEntity(entityId)
        return
    foot, dimensionId = compFactory.CreatePos(entityId).GetFootPos(), compFactory.CreateDimension(entityId).GetEntityDimensionId()
    if foot is not None:                                # 剩下的没处放就整叠留着，宁可多掉
        DestroyEntity(entityId)
        System.CreateEngineItemEntity(dict(item, count=rest), dimensionId, tuple(foot))


def TakeBack(entityIds, dropped):
    """把刚掉出来的收回去，dropped = [(物品, aux, 个数)] 是这一下一共掉的：并进了地上原有的一叠的，只拿走这么多个。"""
    total = {}
    for item, aux, count in dropped:
        total[(item, aux)] = total.get((item, aux), 0) + count
    for entityId in set(entityIds):
        pile = _pile(entityId)
        count = min(pile[2], total.get(pile[:2], 0)) if pile else 0
        if count:
            total[pile[:2]] -= count
            _take(entityId, count)


def ReplaceDrops(args, wanted, what, given=None):
    """把引擎替这一格掉的换成 wanted = [(物品, 个数)]。given 是引擎照战利品表替这一格掉的 [(物品, 个数)]，不写就是精准采集、掉的是方块自己。
    先造该补的，全造出来了才拿走不该掉的；造不全就把造了的收回去、留着引擎掉的（宁可照旧，不让东西凭空没了）。"""
    pos, dimensionId = (args["x"], args["y"], args["z"]), args["dimensionId"]
    piles = dict((entityId, _pile(entityId)) for entityId in args.get("dropEntityIds") or ())
    piles = dict((entityId, pile) for entityId, pile in piles.items() if pile)
    if given is None:
        given = Rules.own(piles, args["fullName"], int(args.get("auxData") or 0))
    elif given:
        given = Rules.rolled(piles, given) if piles else None
    if given is None:
        return                                          # 引擎没替这一格掉东西（创造模式、关了方块掉落）：有也是邻格的
    planned = Rules.plan(piles, given, wanted)
    if planned is None:
        print("[arrisFarmersDelight] %s：地上没找到引擎替这一格掉的，照旧（维度 %s 坐标 %r）" % (what, dimensionId, pos))
        return
    take, more = planned
    center = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
    made = [System.CreateEngineItemEntity({"newItemName": item, "newAuxValue": 0, "count": count}, dimensionId, center) for item, count in more]
    if not all(made):
        TakeBack([entityId for entityId in made if entityId], [(item, 0, count) for item, count in more])
        print("[arrisFarmersDelight] %s：生成该掉的东西没成，留着引擎掉的（维度 %s 坐标 %r）" % (what, dimensionId, pos))
        return
    for entityId, count in take:
        _take(entityId, count)
