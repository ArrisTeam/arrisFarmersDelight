# -*- coding: utf-8 -*-
"""MinedBlocks - 精准采集挖掉的方块照它的战利品表掉，不掉方块自己（服务端）

JE 农夫乐事的方块战利品表没有一张看精准采集；基岩版的精准采集不查战利品表、掉方块自己（连着方块态的 aux）：没熟的卷心菜、吃剩的大菜、湿的沃土耕地
都能挖成物品。哪些方块、照哪张表在 Shared/Data/MinedDrops（tools/gen_mined_drops.py 从方块 JSON 生成），表让引擎当场再掷一次。
时运多掉的（FortuneDrops）、刀多掉的稻草（Straw）只往上加，和这里互不影响。整个换掉的几样由自己的模块管、不在表里：厨锅、煎锅（Helpers/ScriptDrops）、
派（KnifeSlicing）、爬绳番茄藤（Crops）、蘑菇菌落（MushroomColony）、熟的稻穗（Straw）。
"""
from .EventRegistry import registerHandler
from .Helpers.Engine import compFactory, GetCarriedItem
from .Helpers.Items import GetItemType
from .Helpers.MinedDrops import DroppedNames, ReplaceDrops
from ..Shared.Data.MinedDrops import SHEARED, TABLES
from ..Shared.Rules.FortuneBonus import isShears


def _cutAsItself(name, playerId):
    """剪刀剪的野生作物、沙地灌木就是它自己（JE 一样）。手上空了是工具这一下正好用坏了，看不出是不是剪刀：照旧。"""
    held = GetCarriedItem(playerId)
    return name in SHEARED and (not held or isShears(held["newItemName"], GetItemType(held)))


@registerHandler("DestroyBlockEvent", match=TABLES)
def OnBlockMined(args):
    name, playerId = args["fullName"], args["playerId"]
    if name not in DroppedNames(args) or _cutAsItself(name, playerId):
        return                                          # 它自己没掉出来：本来就是照战利品表掉的
    # 组件拿玩家 ID 建（拿 levelId 建的总是回空，2026-12-18 实机）；引擎掷的时候手里当作没有工具，剪刀那一支不走
    rolled = compFactory.CreateLoot(playerId).GetLootItems(TABLES[name], playerId, None, 0.0, False)
    if rolled is None:
        return                                          # 表没读到：留着引擎掉的
    wanted = {}
    for item in rolled:
        wanted[item["newItemName"]] = wanted.get(item["newItemName"], 0) + item["count"]
    ReplaceDrops(args, sorted(wanted.items()), "精准采集")
