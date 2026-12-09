# -*- coding: utf-8 -*-
"""KnifeWear - 刀挖方块、雕南瓜掉的耐久（双端，纯规则）

JE：刀是 DiggerItem，mineBlock 对硬度不是 0 的方块 hurtAndBreak(1)（硬度 0 的花、草不掉）；拿刀雕南瓜（PumpkinBlock.use）也是 hurtAndBreak(1)。
hurtAndBreak → ItemStack.hurt：创造模式（instabuild）不扣，不会坏的不扣，"耐久"魔咒每级让这一点有 random.nextInt(level + 1) > 0 的概率免掉。
网易：农夫乐事的五把刀是组件式物品（bp/items），引擎挖方块时一点不扣（2026-12-09 实机：挖一块羊毛不掉；Strata 知识库 durability.md §1.2：
组件式物品挖完方块只发事件、不调 hurtAndBreak），所以由脚本扣（Server/Tools.OnKnifeMinesBlock）。下游登记的刀多半是旧格式的剑，
挖方块引擎自己扣（2 点，Server/Tools.OnKnifeDurability 退成 1），不归这里管：这里只认 OWN_KNIVES。
什么时候算坏：照引擎的约定，剩余耐久降到 0 以下才坏（和引擎自己扣的打一下一样，能用最大耐久 + 1 次；对照表 C-044）。
随机数由调用方给：pick(0, level) 取 0..level 的整数（random.randint 那样两头都含），测试里换成定的。
"""
from .CuttingStation import unbreakingOf  # noqa: F401 - 服务端从这里取（物品字典里"耐久"的等级）

OWN_KNIVES = frozenset(("arris:flint_knife", "arris:iron_knife", "arris:golden_knife", "arris:diamond_knife", "arris:netherite_knife"))

KEEP, WEAR, BREAK = "keep", "wear", "break"


def wearsWhenMining(hardness):
    """挖掉这块方块（引擎给的硬度 destroyTime）刀掉不掉耐久：JE DiggerItem.mineBlock 只看 getDestroySpeed != 0。"""
    return hardness != 0


def hurt(durability, maxDurability, unbreaking, creative, pick):
    """一次 hurtAndBreak(1)。durability 是现在剩的耐久，maxDurability 是最大耐久（引擎的物品字典里不会坏的东西 durability 也读作 0，
    所以要看最大耐久）。返回 (KEEP, None) 不扣，(WEAR, 剩下的) 扣了一点，(BREAK, None) 坏了。"""
    if creative or durability is None or (maxDurability or 0) <= 0:
        return KEEP, None
    if unbreaking > 0 and pick(0, unbreaking) > 0:
        return KEEP, None
    left = int(durability) - 1
    return (BREAK, None) if left < 0 else (WEAR, left)
