# -*- coding: utf-8 -*-
"""ItemIds - "命名空间:名字" 这样的物品 / 方块 ID 写对了没有（双端，纯规则）

一个冒号、两边不空、没有空格；**末尾的空格例外、原样留着**：引擎照 JSON 里写的原样注册 identifier，农夫暇事旧包里写成 "arris:tea_seeds " 的茶籽、
"arris:green_tea_cookie " 的绿茶饼干，引擎就是带着末尾空格认的（附属包会话 2026-12-16 实测：GetItemBasicInfo 带空格的有、不带的没有；老存档里也是它），
去掉空格就对不上。开头、中间有空格的照旧不认。新接口的登记口（Api/ExtensionApi/Registries._name）、配方 JSON 的物品名（Shared/Rules/RecipeJson._name）
用这里；ext.crops 的门面（Api/ExtensionApi/Crops._name，9e71af0）是同一条规则。
"""


def bare(value):
    """value 去掉末尾空格的样子：只用来判断写法，存的、交出去的照旧是原样。"""
    return value.rstrip(" ")


def spaced(value):
    """value（str）里有没有不该有的空格：末尾的不算。"""
    return " " in bare(value)


def wellFormed(value):
    """value 是不是 "命名空间:名字"（str）：去掉末尾的空格以后正好一个冒号、两边不空、没有空格。"""
    if not isinstance(value, str):
        return False
    core = bare(value)
    return core.count(":") == 1 and " " not in core and all(core.split(":"))
