# -*- coding: utf-8 -*-
"""MinedDrops - 玩家挖掉一块时，引擎掉的怎么换成该掉的：从哪一叠里拿走几个、再补什么（双端，纯规则；接引擎的是 Server/Helpers/MinedDrops）

引擎造掉落物的时候会当场并进身边半格以内同名、同 aux 的那一叠（加起来不超过一叠），返回的就是那一叠的实体 ID（2026-12-19 实机：先后造两块木板是同一个 ID、
数量 2）。所以 DestroyBlockEvent 的 dropEntityIds 里不只有这一格自己掉的：
- 这一格自己掉的：精准采集是方块自己（带着它的 aux），不查战利品表；别的照战利品表；
- 这一下里脚本掉的、邻格跟着碎掉的；
- 哪一叠都可能是地上原有的、刚并进去的：个数比这一下掉的多，里面有玩家先前的东西。
所以不能把 dropEntityIds 整单删掉：拿刀拆南瓜时，旁边先前掉的那一叠南瓜会一起没。
规矩：和该掉的一样的留下，差几个补几个；不一样的、多掉的，从那一叠里拿走正好这么多个，那一叠里原有的一个不少；地上找不到的照旧（宁可不换，不让东西凭空没了）。
地上的一叠写成 (物品, aux, 个数)，piles 是 {实体 ID: 一叠}；该掉的写成 [(物品, 个数)]（和战利品表一样，aux 都是 0）。
"""


def own(piles, name, aux):
    """精准采集时引擎替这一格掉的：方块自己一个，[(方块名, aux, 1)]。piles 里没有它（创造模式、只有邻格掉的）是 None。
    物品的 aux 就是方块的；没有正好这个 aux 的就认最大的那个（照战利品表掉的都是 0）。"""
    found = [pile[1] for pile in piles.values() if pile[0] == name]
    return [(name, aux if aux in found else max(found), 1)] if found else None


def rolled(piles, table):
    """引擎照战利品表掉的 table = [(物品, 个数)]，写成 [(物品, aux, 个数)]：aux 是 0；地上只有别的 aux 的（原版有的方块掉出来带着）照地上的。"""
    rows = []
    for item, count in table:
        found = [pile[1] for pile in piles.values() if pile[0] == item]
        rows.append((item, 0 if not found or 0 in found else max(found), count))
    return rows


def plan(piles, given, wanted):
    """given = [(物品, aux, 个数)] 是引擎替这一格掉的。返回 ([(从哪一叠, 拿走几个)], 再补的 [(物品, 个数)])；地上找不到引擎掉的是 None。
    和该掉的一样的不看那一叠现在一共几个：多出来的是地上原有的。几叠都认得上时拿个数最少的那叠（没并过的正好是它；一样的东西，拿哪一叠都一样）。"""
    left, take = dict(wanted), []
    for item, aux, count in given:
        keep = min(left.get(item, 0), count) if aux == 0 else 0
        if keep:
            left[item] -= keep
        if keep == count:
            continue
        found = [(pile[2], entityId) for entityId, pile in piles.items() if pile[:2] == (item, aux) and pile[2] >= count]
        if not found:
            return None
        take.append((min(found)[1], count - keep))
    return take, [(item, left[item]) for item, _count in wanted if left[item]]
