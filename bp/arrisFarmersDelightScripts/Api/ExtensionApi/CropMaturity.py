# -*- coding: utf-8 -*-
"""CropMaturity - ext.crops 的 matureState 答案怎么规整、harvest 之前按它核对那一格熟没熟（双端，不碰引擎）

处理者的 matureState 答下面三种写法之一（Api/ExtensionApi/Crops.py 的分发用它规整、核对）：
    {"state": None, "value": None}                 熟不熟看方块名：认了就是熟（农夫乐事自己的作物都是：每一阶是一个方块）
    {"state": 状态名, "value": 最小值}               那一格的这个方块状态 ≥ 最小值才算熟
    {"state": 状态名, "value": 最小值, "anyOf": [{"state": 状态名, "value": 最小值}, ...]}
                                                   一种方块有几个成熟状态（农夫暇事的双果咖啡茎：第二个果位 arris:age1），任一条够了就算熟；
                                                   "state" / "value" 照旧写其中一条（只看这两个键的老读者照它判），anyOf 里得有这一条
规整后给新字典（anyOf 是新列表、每一条新字典）；写法不对（{}、缺键、状态名不是非空字符串、最小值不是有限的数、anyOf 空的 / 不是列表 /
里面有写错的 / 没有 "state" 那一条、熟不熟看方块名却带了 anyOf）是 None：调用方打一次日志、当它不认识。
"""
import math

from ...Shared.Rules.RecipeJson import text
from ...Shared.Rules.TableWire import INT_TYPES

ANY_OF = "anyOf"


def number(value):
    """有限的数（整数、小数）；bool、NaN、正负无穷不算。"""
    if not isinstance(value, INT_TYPES + (float,)) or isinstance(value, bool):
        return False
    return not (isinstance(value, float) and (math.isnan(value) or math.isinf(value)))


def _condition(entry):
    """{"state": 状态名, "value": 最小值} -> (状态名, 最小值)（py2 的 unicode 状态名换成 str）；写法不对是 None。"""
    if not isinstance(entry, dict) or "state" not in entry or "value" not in entry:
        return None
    state, value = text(entry["state"]), entry["value"]
    return (state, value) if isinstance(state, str) and state and number(value) else None


def normalized(answer):
    """matureState 的答案（不是 None）-> 新字典 {"state", "value"}（报了几个成熟状态的另带 "anyOf"）；写法不对是 None。"""
    if not isinstance(answer, dict) or "state" not in answer or "value" not in answer:
        return None
    if answer["state"] is None and answer["value"] is None and ANY_OF not in answer:
        return {"state": None, "value": None}
    first = _condition(answer)
    if first is None:
        return None
    if ANY_OF not in answer:
        return {"state": first[0], "value": first[1]}
    entries = answer[ANY_OF]
    conditions = [_condition(entry) for entry in entries] if isinstance(entries, (list, tuple)) else []
    if not conditions or None in conditions or first not in conditions:
        return None
    return {"state": first[0], "value": first[1], ANY_OF: [{"state": state, "value": value} for state, value in conditions]}


def _reached(states, state, value):
    current = states.get(state) if isinstance(states, dict) else None
    return (isinstance(current, bool) or number(current)) and current >= value


def reached(mature, states):
    """规整过的答案 mature、那一格现读的方块状态 states（字典；读不到是 None）：熟了没有。熟不熟看方块名的（state 是 None）一律熟；
    写了状态名的，状态值 ≥ 最小值才熟，带 anyOf 的任一条够了就熟；没有这个状态、状态值不是数都不算（布尔按 0 / 1 比）。"""
    if mature["state"] is None:
        return True
    return any(_reached(states, entry["state"], entry["value"]) for entry in mature.get(ANY_OF) or [mature])
