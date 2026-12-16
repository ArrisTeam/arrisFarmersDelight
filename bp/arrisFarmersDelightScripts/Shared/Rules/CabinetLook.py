# -*- coding: utf-8 -*-
"""CabinetLook - 橱柜的朝向、开没开着：方块态的名字和取值、放下时朝哪、柜门在哪一面、要改哪几个方块态（双端，纯规则）

JE（FD 1.3.4 CabinetBlock / CabinetBlockEntity；对照表 A-193）：FACING（水平四向，放下时是放的人水平朝向的反面，柜门朝着他）和 OPEN
（ContainerOpenersCounter：第一个人打开时置真，最后一个人离开时置假）；模型是原版 orientable，开着时柜门换成 <木头>_cabinet_front_open。
这边的 11 种橱柜（CABINETS）是新格式（1.21.90）的 netease:block_chest，方块态 FACING = arris:facing（north / south / west / east，头一个是缺省）、
OPEN = arris:open（0 / 1）；样子由方块态选 permutation（tools/gen_cabinets.py 生成，tests/test_cabinet_states.py 和方块 JSON 对账）。
引擎给箱子式方块的 facing_direction（原版箱子那一套，0 下 1 上 2 北 3 南 4 西 5 东）在新格式里照样有：玩家面朝南 / 北 / 东 / 西放下是 2 / 3 / 4 / 5，
和旧格式一样，柜门（正面）朝着玩家；可引擎不按它转新格式的模型，permutation 的条件里也读不到它（2026-12-10 实机：引擎日志
query.block_state is making use of non-registered block state），所以放下以后照它写 arris:facing（placedStates，Server/CabinetStates）。
命令、结构、脚本 SetBlockNew 摆的不来放下的事件，是缺省状态：arris:facing north、arris:open 0（2026-12-10 主会话实机：/setblock、SetBlockNew 摆的
读回就是这样，facing_direction 0）。
下游往联动表 cabinetList 里加的旧格式橱柜没有这两个方块态：样子归引擎（旧格式按 facing_direction 转），这边不动它们的方块态（toChange），
柜门照旧按 aux 读（doorFront：旧格式的 aux 就是 facing_direction）。
认橱柜一律问 isCabinet：联动表 cabinetList ∪ 方块标签 farmersdelight:cabinets（JE 的 cabinets 只用 # 引 cabinets/wooden，下游在自己的 netease_tags 里
把柜子登记进 cabinets/wooden 就算；2026-12-16 起，新联动接口的能力 cabinets）。下游的柜子带 arris:facing / arris:open 两个方块态（取值同上）的，
和本包的一样换开门样子、放下写朝向、随机刻关门；没有的只有开关门声。右键占交互冷却、活塞推不动、拿着榻榻米点它不放榻榻米（不潜行时柜子先接这一下），三样都认。
改方块态一律走 Server/CabinetStates.apply（新格式的 block_chest 直接 SetBlockStates 会把柜里的东西倒出来，见那里的说明）。
"""
from . import ItemTags
from .Placement import chestFrontOfAux
from ..Data import Tags
from ..Data.Blocks import cabinetList

FACING = "arris:facing"
FACINGS = ("north", "south", "west", "east")
OPEN = "arris:open"
CLOSED, OPENED = 0, 1
OPENS = (CLOSED, OPENED)
WOODS = ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "bamboo", "crimson", "warped")
CABINETS = tuple("arris:%s_cabinet" % wood for wood in WOODS)          # 本包自己的 11 种（生成方块 JSON、测试用；认橱柜问 isCabinet）
SLOTS = 27                                                             # netease:block_chest 的 chest_capacity 3 行 × 9 格
CHEST_FACING = "facing_direction"                                      # 引擎给箱子式方块的朝向（原版箱子那一套）
_FACING_OF_CHEST = {2: "north", 3: "south", 4: "west", 5: "east"}      # facing_direction -> arris:facing（柜门那一面）
_FRONT = {"north": 2, "south": 0, "west": 1, "east": 3}                # arris:facing -> Placement.FACING_VECTORS 的下标（0 南 1 西 2 北 3 东）


def isCabinet(blockName):
    """橱柜：联动表 cabinetList（活的，兼容入口的下游可以追加）∪ 方块标签 farmersdelight:cabinets（含 # 引的 cabinets/wooden）。两端都能问。"""
    return ItemTags.blockListed(blockName, cabinetList, Tags.CABINETS)


def placedStates(states):
    """玩家刚放下的橱柜：照引擎给的 facing_direction（2 / 3 / 4 / 5）要写的 {FACING: 柜门那一面}；读不到、不是这四个值（朝上 / 朝下）什么都不写。"""
    facing = _FACING_OF_CHEST.get((states or {}).get(CHEST_FACING))
    return {FACING: facing} if facing else {}


def doorFront(states, aux):
    """柜门朝哪（Placement.FACING_VECTORS 的下标：0 南 1 西 2 北 3 东；None 是四个侧面都没有柜门，声音在方块中心）：有 arris:facing 的
    （本包的新格式橱柜）按它读；没有的（下游加进 cabinetList 的旧格式橱柜）照旧按 aux 读——旧格式的 aux 就是 facing_direction
    （Placement.chestFrontOfAux）。新格式的 aux 是几个方块态按位拼起来的（2026-12-10 主会话实机：open + 2 × facing 的序号 + 8 × facing_direction），
    不再等于 facing_direction，chestFrontOfAux 对本包的橱柜读错。"""
    if states and FACING in states:
        return _FRONT.get(states[FACING])
    return chestFrontOfAux(aux)


def toChange(states, wanted):
    """方块现在的方块态 states、想要的 wanted（{方块态: 值}）：真要改的那几个 {方块态: 值}；读不到方块态、这个方块缺 wanted 里的某个方块态
    （下游的旧格式橱柜没有 arris:open）、或者值都一样，是 {}——什么都不改。"""
    if not states or not wanted or any(name not in states for name in wanted):
        return {}
    return dict((name, value) for name, value in wanted.items() if states[name] != value)
