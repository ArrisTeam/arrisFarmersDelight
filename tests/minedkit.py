# -*- coding: utf-8 -*-
"""minedkit - "玩家挖掉一块以后地上有什么"的测试共用（不是测试本身，跑器只收 test_*.py）：真的处理函数、真的注册表在假引擎上走，掉落物照 dropkit 合堆

test_mined_drops（厨锅、煎锅、派、菌落、藤、刀拆的）、test_mined_blocks（精准采集照战利品表掉的那一百多种）用：
    scene(方块, aux, 方块实体数据, 手里的, creative=, breaks=这一下把工具挖坏, lying=[(地上先躺着的, aux, 个数)], contents=[格子里装着的])
    mine()                  # 玩家挖掉它，返回地上一共有什么：[(物品, aux, 个数)]
DestroyBlockEvent 的处理函数除了刀的磨损（Server/Tools）都登记上了：一次挖掘几个模块一起动，换两遍、少换了都看得出来。
"""
from __future__ import print_function

import sys
import types

import dropkit
import fakeengine
import fdtest
import skilletkit

world = skilletkit.extend(fakeengine.install())
_qu = fdtest.SCRIPTS + ".QuModLibs"
_package, _server = types.ModuleType(str(_qu)), types.ModuleType(str(_qu + ".Server"))
_package.__path__ = []
_server.AllowCall = _server.InjectHttpPlayerId = lambda func: func             # Server/CookingPot 的端点装饰器
_server.MultiClientsCall = lambda *args, **kwargs: None
sys.modules[_qu], sys.modules[_qu + ".Server"] = _package, _server
sys.modules[fakeengine.ENGINE_MODULE].IsLiving = lambda entityId: False        # Server/FarmlandKeep（Crops 导入它）要的；这里没有生物
Registry = fdtest.load("Server.EventRegistry")
CookingPotItem = fdtest.load("Server.CookingPotItem")
Skillet = fdtest.load("Server.Skillet")
for _module in ("KnifeSlicing", "Straw", "Crops", "MushroomColony", "FortuneDrops", "MinedBlocks"):
    fdtest.load("Server." + _module)
_ColonyRules = fdtest.load("Shared.Rules.ColonyRules")
dropkit.extend(world, Registry.dispatch)

POS = (3, 64, 5)
BARE = None
PICKAXE = {"newItemName": "minecraft:iron_pickaxe", "newAuxValue": 0, "count": 1}
SILK = dict(PICKAXE, enchantData=[(16, 1)])
KNIFE = {"newItemName": "arris:iron_knife", "newAuxValue": 0, "count": 1}
SHEARS = {"newItemName": "minecraft:shears", "newAuxValue": 0, "count": 1}
TOOLS = (BARE, PICKAXE, SILK)


class _Raising(object):
    """处理函数出错：分发器打印堆栈的地方直接抛出去。"""
    @staticmethod
    def print_exc():
        raise sys.exc_info()[1]


Registry.traceback = _Raising
for _colony in _ColonyRules.COLONY_BLOCKS:
    world.auxStates[_colony] = lambda aux: {_ColonyRules.GROWTH_STATE: aux}                    # 只有这一个方块态：aux 就是它


def scene(block, aux, data, hand, creative=False, breaks=False, lying=(), contents=()):
    """摆好一块方块、地上先躺着 lying = [(物品, aux, 个数)]，玩家拿着 hand。"""
    world.reset()
    CookingPotItem._creativeBreaks._marks.clear()
    Skillet.SkilletItem._creativeBreaks._marks.clear()
    world.addPlayer("p1", hand=dict(hand) if hand else None, creative=creative)
    world.setBlock(POS[0], POS[1], POS[2], block, data=data, aux=aux)
    world.contents = {(0,) + POS: list(contents)}
    for item, itemAux, count in lying:
        world.drop({"newItemName": item, "newAuxValue": itemAux, "count": count}, 0, dropkit.center(POS))
    world.toolBreaks = breaks


def mine():
    assert world.mine("p1", POS) is True and world.blockName(*POS) == "minecraft:air"
    return dropkit.ground(world)


def lying(name):
    """地上叫 name 的每一叠。"""
    return [item for item in world.itemEntities.values() if item["newItemName"] == name]
