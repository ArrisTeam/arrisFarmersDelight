# -*- coding: utf-8 -*-
"""McdkPotClientTest - 经典玩法的厨锅在客户端这一侧的游戏内自检（客户端）：测试函数，仅供 MCDK-MCP 的 execute_code（is_client 为 true）/ 开发调试调用

不会自动运行，没有 RPC 端点。
- mcdk_test_pot_item_tips()：厨锅物品的悬停文字（客户端 GetItemFormattedHoverText，官方接口）。plain：一口普通的锅（不带 userData），照方块 JSON 的
  netease:custom_tips 该有灰色的"空"（对照表 C-270）；carried：主手拿着的东西（带 userData 读），主手拿一口带菜的锅（装着菜的锅拆下来就是）时该是
  "装有 N 份:" + 菜名、没有"空"（官方文档：物品字典的 customTips 盖过组件里的）——这一条没量过，接口给不给物品自己的 customTips 也没量过，
  真拿鼠标悬停看一眼最准。返回原样的字（§ 颜色码留着）和 has_empty / has_servings；ok 只看 plain 里有"空"。
- mcdk_test_pot_model_flags(pos)：读这一格厨锅的方块实体模型的变量 mod_heat / mod_meal / mod_open / mod_food（GetBlockEntityMolangValue）。
  烧着（mod_heat 1）时 mod_meal 1 放汤沸声、0 放水沸声（对照表 C-234，rp/entity/cooking_pot.json）；mod_open / mod_food 是前置包站点的场景推的，
  没装前置包时是 0。配 Server/Debug/McdkPotBoilTest 用（那边说先后）。
    from arrisFarmersDelightScripts.Client.Debug import McdkPotClientTest as C
    return C.mcdk_test_pot_item_tips()
    return C.mcdk_test_pot_model_flags((x, y, z))
"""
from ..Engine import compFactory, levelId, playerId

POT = "arris:cooking_pot"
EMPTY, SERVINGS = u"空", u"装有"
FLAGS = ("mod_heat", "mod_meal", "mod_open", "mod_food")


def _text(value):
    """py2 引擎给的字可能是 utf-8 字节串：换成 unicode 再比。"""
    return value.decode("utf-8") if isinstance(value, bytes) else (value or u"")


def mcdk_test_pot_item_tips():
    """测试函数：普通的锅、主手那件的悬停文字。"""
    itemComp = compFactory.CreateItem(levelId)
    plain = _text(itemComp.GetItemFormattedHoverText(POT, 0, False, None))
    held = compFactory.CreateItem(playerId).GetCarriedItem(True)
    carried = None
    if held:
        carried = _text(itemComp.GetItemFormattedHoverText(held.get("newItemName"), held.get("newAuxValue") or 0, False, held.get("userData")))
    return {"case": "pot_item_tips", "ok": EMPTY in plain, "plain": plain, "plain_has_empty": EMPTY in plain,
            "carried_item": held.get("newItemName") if held else None, "carried_extraId": held.get("extraId") if held else None,
            "carried": carried, "carried_has_empty": EMPTY in carried if carried else None,
            "carried_has_servings": SERVINGS in carried if carried else None}


def mcdk_test_pot_model_flags(pos):
    """测试函数：这一格方块实体模型的四个变量。"""
    pos = tuple(int(value) for value in pos)
    blockInfo = compFactory.CreateBlockInfo(levelId)
    block = blockInfo.GetBlock(pos)
    flags = dict((name, blockInfo.GetBlockEntityMolangValue(pos, "variable." + name)) for name in FLAGS)
    return {"case": "pot_model_flags", "ok": bool(block) and block[0] == POT, "pos": pos, "block": list(block) if block else None, "flags": flags}
