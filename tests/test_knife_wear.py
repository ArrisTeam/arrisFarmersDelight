# -*- coding: utf-8 -*-
# runner: both
"""刀的磨损（对照表 C-052、C-053）。JE：刀（DiggerItem）打一下掉 1 点（KnifeItem.hurtEnemy），挖掉硬度不是 0 的方块掉 1 点（DiggerItem.mineBlock），
硬度 0 的不掉；创造模式不掉；"耐久"魔咒按 1 / (级 + 1) 的概率才掉。

网易（2026-12-09 主会话实机量的，见 Shared/Rules/KnifeWear）：
- 打一下：组件式的刀引擎扣 2 点（旧格式的 1 点），经 ItemDurabilityChangedServerEvent 改回 1 点（Server/Tools.OnKnifeDurability，和煎锅同一条规则
  SkilletRules.wearAfter）；旧格式的刀（下游登记的）挖方块引擎扣 2 点，同一条退成 1 点。
- 挖方块：组件式的刀引擎不扣，由 Server/Tools.OnKnifeMinesBlock 在 DestroyBlockEvent 里扣（只认农夫乐事自己的五把，硬度看 GetBlockBasicInfo 的 destroyTime）。
- 剩余耐久降到 0 以下才坏（引擎的约定）。
另外：脚本扣的那一点都走 Server/Helpers/Player.SetCarriedDurability（经典砧板切一件、菌落收割、锄沃土，刀挖方块 / 雕南瓜经 Tools.WearHeldKnife），
照 KnifeWear.hurt：耐久魔咒按概率免掉，剩余耐久降到 0 以下才碎；"会不会坏"按最大耐久认，不按物品类型（组件式的刀物品类型是 ""，2026-12-09 实机）。
"""
from __future__ import print_function

import fakeengine
import fdtest

world = fakeengine.install()

Registry = fdtest.load("Server.EventRegistry")
Tools = fdtest.load("Server.Tools")
Items = fdtest.load("Server.Helpers.Items")
Player = fdtest.load("Server.Helpers.Player")
KnifeWear = fdtest.load("Shared.Rules.KnifeWear")

MAX = {"arris:flint_knife": 131, "arris:iron_knife": 250, "arris:golden_knife": 32, "arris:diamond_knife": 1561, "arris:netherite_knife": 2031,
       "minecraft:iron_sword": 250, "mymod:jade_knife": 300, "minecraft:iron_hoe": 250}
TYPES = {"minecraft:iron_sword": "sword", "mymod:jade_knife": "sword", "minecraft:iron_hoe": "hoe", "minecraft:stone": "block"}
HARDNESS = {"minecraft:white_wool": 0.8, "minecraft:poppy": 0.0, "minecraft:stone": 1.5, "arris:rice_bag": 0.8}
POS = (3, 64, 3)


def _install():
    """假引擎的物品信息一律是不会坏的食物、方块没有硬度：按名字补上（组件式的刀物品类型是 ""）。"""
    items, blocks = world._Item, world._BlockInfo

    def _Item(target):
        methods = dict(items(target))
        methods["GetItemBasicInfo"] = lambda name, aux=0: {"itemType": TYPES.get(name, ""), "maxDurability": MAX.get(name, 0), "maxStackSize": 1}
        return methods

    def _BlockInfo(target):
        methods = dict(blocks(target))
        methods["GetBlockBasicInfo"] = lambda name: {"destroyTime": HARDNESS[name]}
        return methods

    world._Item, world._BlockInfo = _Item, _BlockInfo


_install()


def _durability(name, before, after, canChange=True):
    Registry.clearAll()
    Registry.registerHandler("ItemDurabilityChangedServerEvent", match=Items.IsKnife)(Tools.OnKnifeDurability)
    args = {"entityId": "p1", "itemDict": {"newItemName": name, "newAuxValue": 0, "count": 1}, "durabilityBefore": before,
            "durability": after, "canChange": canChange}
    Registry.dispatch("ItemDurabilityChangedServerEvent", args, name)
    return args["durability"]


def _mine(hand, block="minecraft:white_wool", creative=False):
    world.players.clear()
    world.sounds[:] = []
    world.addPlayer("p1", hand=dict(hand) if hand else None, creative=creative, pos=(3.5, 65.0, 3.5))
    Tools.OnKnifeMinesBlock({"playerId": "p1", "fullName": block, "auxData": 0, "x": POS[0], "y": POS[1], "z": POS[2], "dimensionId": 0,
                             "face": 1, "dropEntityIds": []})
    return world.players["p1"]["hand"]


def _knife(name="arris:iron_knife", durability=100, **extra):
    return dict({"newItemName": name, "newAuxValue": 0, "count": 1, "durability": durability}, **extra)


# ---------------------------------------------------------------- 打一下 / 旧格式的刀挖方块：引擎扣多的退回 1 点

def testAHitWearsOneLikeJava():
    for knife in sorted(KnifeWear.OWN_KNIVES):
        assert _durability(knife, 250, 248) == 249, knife                 # 组件式的刀打一下：引擎 2 点 → 1 点
    assert _durability("arris:iron_knife", 250, 249) == 249                # 本来就是 1 点的不动
    assert _durability("arris:iron_knife", 100, 180) == 180                # 修复不动
    assert _durability("arris:iron_knife", 1, -1) == 0                     # 最后一下照样能坏（0 再磨就坏）


def testLeftAloneWhenTheEngineSaysItCannotChangeOrForOtherItems():
    assert _durability("arris:iron_knife", 250, 248, canChange=False) == 248
    assert _durability("minecraft:iron_sword", 250, 248) == 248


# ---------------------------------------------------------------- 挖方块：农夫乐事的刀由脚本扣 1 点

def testMiningAHardBlockWearsOne():
    for knife in sorted(KnifeWear.OWN_KNIVES):
        hand = _mine(_knife(knife, 30))
        assert hand["newItemName"] == knife and hand["durability"] == 29, (knife, hand)
    assert _mine(_knife(), block="arris:rice_bag")["durability"] == 99
    assert _mine(_knife(), block="minecraft:stone")["durability"] == 99, "不在刀的标签里的方块也掉（JE 的 mineBlock 只看硬度）"


def testHardnessZeroCreativeAndOtherItemsDoNotWear():
    assert _mine(_knife(), block="minecraft:poppy")["durability"] == 100, "硬度 0 不掉"
    assert _mine(_knife(), creative=True)["durability"] == 100, "创造模式不掉"
    for other in ("minecraft:iron_sword", "mymod:jade_knife", "minecraft:iron_hoe"):
        assert _mine(_knife(other))["durability"] == 100, "%s：不是农夫乐事的组件式刀，引擎自己扣" % other
    assert _mine(None) is None


def testTheKnifeBreaksOnlyBelowZero():
    hand = _mine(_knife(durability=1))
    assert hand["durability"] == 0 and world.sounds == [], "剩 0 还在（能用最大耐久 + 1 次）"
    assert _mine(_knife(durability=0)) is None
    assert [name for name, _pos in world.sounds] == ["random.break"]


def testTheWearKeepsTheRestOfTheItem():
    hand = _mine(_knife(enchantData=[(9, 3)], modEnchantData=[("arris:backstabbing", 2)], customTips="x", userData={"a": 1}))
    assert hand["enchantData"] == [(9, 3)] and hand["modEnchantData"] == [("arris:backstabbing", 2)] and hand["userData"] == {"a": 1}


def testUnbreakingSkipsByJavasChance():
    """hurt：耐久 III 时 pick(0, 3) 掷到 0 才扣（1 / 4），别的都免。"""
    assert KnifeWear.hurt(10, 250, 3, False, lambda low, high: 0) == (KnifeWear.WEAR, 9)
    for roll in (1, 2, 3):
        assert KnifeWear.hurt(10, 250, 3, False, lambda low, high, roll=roll: roll) == (KnifeWear.KEEP, None)
    rolls = []
    assert KnifeWear.hurt(10, 250, 0, False, lambda low, high: rolls.append(1)) == (KnifeWear.WEAR, 9) and rolls == [], "没有魔咒不掷"
    assert KnifeWear.hurt(0, 250, 0, False, None) == (KnifeWear.BREAK, None)
    assert KnifeWear.hurt(10, 0, 0, False, None) == (KnifeWear.KEEP, None), "不会坏的东西不扣"
    assert KnifeWear.hurt(10, 250, 0, True, None) == (KnifeWear.KEEP, None), "创造模式不扣"
    assert KnifeWear.unbreakingOf({"enchantData": [(9, 2), (17, 3)]}) == 3 and KnifeWear.unbreakingOf({}) == 0
    assert KnifeWear.wearsWhenMining(0.8) and KnifeWear.wearsWhenMining(-1.0) and not KnifeWear.wearsWhenMining(0.0)


# ---------------------------------------------------------------- 经典砧板 / 菌落 / 锄沃土扣的那一点

def _carriedWear(hand, creative=False):
    world.players.clear()
    world.sounds[:] = []
    world.addPlayer("p1", hand=dict(hand), creative=creative)
    Player.SetCarriedDurability("p1", dict(hand), 0, POS)
    return world.players["p1"]["hand"]


def testScriptedWearCountsComponentToolsByMaxDurability():
    assert _carriedWear(_knife())["durability"] == 99, "组件式的刀物品类型是 \"\"，照样扣"
    assert _carriedWear(_knife("minecraft:iron_hoe"))["durability"] == 99
    assert _carriedWear(_knife("minecraft:stone", 0))["durability"] == 0, "不会坏的（最大耐久 0）不扣"
    assert _carriedWear(_knife(), creative=True)["durability"] == 100


class _Rolls(object):
    """random 模块的替身：randint 依次给 values，记下掷了几次。"""

    def __init__(self, *values):
        self.values, self.calls = list(values), 0

    def randint(self, low, high):
        self.calls += 1
        return self.values.pop(0)


def testScriptedWearBreaksOnlyBelowZeroLikeTheKnife():
    """JE 的 hurtAndBreak 到处都是 ItemStack.hurt：和刀挖方块（KnifeWear.hurt）一个约定，剩余耐久降到 0 以下才碎。"""
    hand = _carriedWear(_knife(durability=1))
    assert hand["durability"] == 0 and world.sounds == [], "剩 0 还在手里"
    assert _carriedWear(_knife(durability=0)) is None and [name for name, _pos in world.sounds] == ["random.break"]


def testScriptedWearHonoursUnbreaking():
    """"耐久"魔咒每级让这一点有 nextInt(级 + 1) > 0 的概率免掉（菌落收割、锄沃土、经典砧板切一件都是 JE 的 hurtAndBreak）。"""
    rolls, original = _Rolls(1, 0), getattr(Player, "random", None)
    Player.random = rolls
    try:
        assert _carriedWear(_knife(enchantData=[(17, 3)]))["durability"] == 100, "耐久 III 掷到 1：免掉"
        assert _carriedWear(_knife(enchantData=[(17, 3)]))["durability"] == 99, "掷到 0：照扣"
        assert _carriedWear(_knife())["durability"] == 99 and rolls.calls == 2, "没有耐久魔咒不掷"
    finally:
        Player.random = original


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
