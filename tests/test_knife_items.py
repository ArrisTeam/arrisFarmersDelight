# -*- coding: utf-8 -*-
# runner: both
"""五把刀的物品定义：行为包 bp/items 里的组件式物品，对 JE 1.3.4 的刀（KnifeItem extends DiggerItem，材质档见下面的 JE_TIERS）。

为什么是组件式（主会话 2026-12-09 在游戏里量的，对照表 C-048 / C-050）：网易旧格式的 netease:weapon 修复材料由 level 定（0 金锭、2 铁锭、
3 钻石、4 下界合金锭），写不出燧石；旧格式里加 minecraft:repairable / minecraft:digger 不起作用，对任何方块挖起来都和原版铁剑一样。
组件式物品（bp/items，format_version 1.20.50 起；放进 netease_items_beh 注册不上）的 minecraft:repairable 指定燧石管用，
minecraft:digger 按方块名、按 netease_tags 的方块标签（q.any_tag）都生效。
锁的事：
  1. 五把刀在 bp/items、不在 netease_items_beh / netease_items_res（同名物品不能两处定义）；identifier 不变；
     四把是实机量过的 1.20.50，下界合金刀要防火（minecraft:fire_resistant 1.21.90 才有，低于它静默丢掉），写 1.21.90；
  2. 耐久 = JE 材质的 uses（基岩"损伤 > 最大耐久才坏"，能用 N+1 次，和原版基岩工具同一约定）；damage_chance 0..100（缺省 100..100 时耐久魔咒无效，
     0..100 是 100 / (级 + 1) %，和 JE 的耐久魔咒一样）；
  3. 伤害 + 玩家基础 1 = JE 的总伤害（1 + 刀的 0.5 + 材质加成）向上取整（只能写整数）；附魔能力 = 材质的 enchantmentValue，槽位 sword；
  4. 修复材料 = JE 材质的 repairIngredient（燧石、铁锭、金锭、钻石、下界合金锭），每个修 max / 4（JE AnvilMenu 的 getMaxDamage() / 4）；
     两把同种刀合并 = 另一把剩的 + 最大耐久的 12%（JE AnvilMenu 的 * 12 / 100）；context.other 是另一把（材料）；
  5. 挖掘：farmersdelight:mineable/knife 里的方块按材质速度（JE DiggerItem.getDestroySpeed），竹子、竹笋一下断（JE 的 SWORD_DIG：
     BambooStalkBlock / BambooSaplingBlock.getDestroyProgress 给 1.0；基岩两种硬度都是 1，速度 30 = 一刻）；别的方块空手速度
     （JE 的刀不是剑，没有剑对树叶、南瓜那些的 1.5 倍）；刀带不了效率，不写 use_efficiency；
  6. 手持如工具、一格一把、创造模式拿着拆不了方块（JE KnifeItem.canAttackBlock）；图标是资源包物品图集里的同名键；
     创造栏：组件式物品进不了网易的自定义页签（2026-12-09 实机：分类写自定义页名的几种写法 itemCategory 都读出 items），写装备页 + 刀的分组；
  7. 刀的挖掘标签对 JE 的 mineable/knife（有 .refs 时展开、换成基岩的名字逐个比）；刀的数值对 JE 的 ModItems / ModMaterials（有 .refs 时重新推）。
"""
from __future__ import print_function

import io
import json
import math
import os
import re

import fdtest

Tags = fdtest.load("Shared.Data.Tags")

ITEMS = os.path.join(fdtest.BP, "items")
LEGACY_BEH = os.path.join(fdtest.BP, "netease_items_beh")
LEGACY_RES = os.path.join(fdtest.ROOT, "rp", "netease_items_res")
JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight")
JE_JAVA = os.path.join(JE, "src", "main", "java", "vectorwing", "farmersdelight", "common")
JE_DATA = os.path.join(JE, "src", "generated", "resources", "data")

# JE 材质档：(挖掘等级, uses, 速度, 攻击加成, enchantmentValue, 修复材料的基岩名)。燧石是 FD 的 ModMaterials.FLINT，其余是原版 1.20.1 的 Tiers
# （IRON(2, 250, 6.0F, 2.0F, 14, 铁锭)、GOLD(0, 32, 12.0F, 0.0F, 22, 金锭)、DIAMOND(3, 1561, 8.0F, 3.0F, 10, 钻石)、NETHERITE(4, 2031, 9.0F, 4.0F, 15, 下界合金锭)）
JE_TIERS = {
    "flint": (1, 131, 4.0, 1.0, 5, "minecraft:flint"),
    "iron": (2, 250, 6.0, 2.0, 14, "minecraft:iron_ingot"),
    "golden": (0, 32, 12.0, 0.0, 22, "minecraft:gold_ingot"),
    "diamond": (3, 1561, 8.0, 3.0, 10, "minecraft:diamond"),
    "netherite": (4, 2031, 9.0, 4.0, 15, "minecraft:netherite_ingot"),
}
KNIFE_ATTACK = 0.5             # ModItems：new KnifeItem(材质, 0.5F, -2.0F, …)
FIRE_RESISTANT = ("netherite",)
SELF_REPAIR = "context.other->query.remaining_durability + 0.12 * context.other->query.max_durability"
MATERIAL_REPAIR = "query.max_durability * 0.25"
TAG_BLOCKS = "q.any_tag('%s')" % Tags.MINEABLE_KNIFE
BAMBOO = ("minecraft:bamboo", "minecraft:bamboo_sapling")
BAMBOO_HARDNESS = 1.0          # 基岩版竹子、竹笋的硬度（Strata 知识库的原版方块表，3.9 DLL）
GROUP = "minecraft:itemGroup.name.farmer_knife"


def _json(path):
    with io.open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def _file(tier):
    return os.path.join(ITEMS, "arris_%s_knife.json" % tier)


def _doc(tier):
    return _json(_file(tier))


def _components(tier):
    return _doc(tier)["minecraft:item"]["components"]


def _value(component):
    """bool / 数字两种写法：直接写，或 1.21.x 的 {"value": …}。"""
    return component["value"] if isinstance(component, dict) else component


def _version(text):
    return tuple(int(part) for part in text.split("."))


def testTheKnivesAreComponentItemsAndOnlyThere():
    for tier in JE_TIERS:
        name = "arris:%s_knife" % tier
        assert os.path.isfile(_file(tier)), "%s 要在 bp/items（组件式物品）" % name
        assert not os.path.exists(os.path.join(LEGACY_BEH, "arris_%s_knife.json" % tier)), "%s：旧格式的定义要删掉（同名物品只能一处定义）" % name
        assert not os.path.exists(os.path.join(LEGACY_RES, "arris_%s_knife.json" % tier)), "%s：资源包里旧格式的那份也删掉" % name
        doc = _doc(tier)
        assert doc["minecraft:item"]["description"]["identifier"] == name
        lowest = (1, 21, 90) if tier in FIRE_RESISTANT else (1, 20, 50)
        assert _version(doc["format_version"]) >= lowest, (tier, doc["format_version"])
    found = sorted(name for name in os.listdir(ITEMS) if name.endswith("_knife.json"))
    assert found == sorted("arris_%s_knife.json" % tier for tier in JE_TIERS), found


def testDurabilityIsTheTiersUsesAndUnbreakingWorks():
    for tier, (_level, uses, _speed, _bonus, _enchant, _material) in sorted(JE_TIERS.items()):
        durability = _components(tier)["minecraft:durability"]
        assert durability["max_durability"] == uses, tier
        assert durability["damage_chance"] == {"min": 0, "max": 100}, "%s：缺省 100..100 时耐久魔咒不起作用" % tier


def testDamagePlusTheBaseOneIsJavasTotalRoundedUp():
    written = {}
    for tier, (_level, _uses, _speed, bonus, _enchant, _material) in sorted(JE_TIERS.items()):
        written[tier] = _value(_components(tier)["minecraft:damage"])
        assert written[tier] + 1 == int(math.ceil(1 + KNIFE_ATTACK + bonus)), tier      # JE：燧石 2.5、铁 3.5、金 1.5、钻石 4.5、下界合金 5.5
    assert [written[tier] for tier in ("flint", "iron", "golden", "diamond", "netherite")] == [2, 3, 1, 4, 5]


def testEnchantabilityIsTheTiersWithTheSwordSlot():
    for tier, (_level, _uses, _speed, _bonus, enchant, _material) in sorted(JE_TIERS.items()):
        assert _components(tier)["minecraft:enchantable"] == {"slot": "sword", "value": enchant}, tier


def testRepairMaterialsAreTheTiersAndTwoKnivesMergeLikeTheAnvil():
    for tier, (_level, _uses, _speed, _bonus, _enchant, material) in sorted(JE_TIERS.items()):
        entries = _components(tier)["minecraft:repairable"]["repair_items"]
        assert entries == [{"items": [material], "repair_amount": MATERIAL_REPAIR},
                           {"items": ["arris:%s_knife" % tier], "repair_amount": SELF_REPAIR}], tier
    assert JE_TIERS["flint"][5] == "minecraft:flint" and JE_TIERS["netherite"][5] == "minecraft:netherite_ingot", "C-048 的两把"


def testTheKnifeDigsItsTagAtTheTierSpeedAndBambooAtOnce():
    for tier, (_level, _uses, speed, _bonus, _enchant, _material) in sorted(JE_TIERS.items()):
        digger = _components(tier)["minecraft:digger"]
        assert "use_efficiency" not in digger, "%s：刀带不了效率，写不写都一样，不写" % tier
        speeds = digger["destroy_speeds"]
        assert speeds[0] == {"block": {"tags": TAG_BLOCKS}, "speed": int(speed)} and float(int(speed)) == speed, tier
        rest = dict((entry["block"], entry["speed"]) for entry in speeds[1:])
        assert sorted(rest) == sorted(BAMBOO), "%s：除了标签只有 SWORD_DIG 的竹子、竹笋（JE 的刀没有剑那份 1.5 倍）" % tier
        for block, value in rest.items():
            assert BAMBOO_HARDNESS * 30 / value <= 1, "%s 的 %s：一刻挖断（每刻进度 = 速度 / 硬度 / 30）" % (tier, block)


def testHeldLikeAToolOneAStackNotBreakingBlocksInCreative():
    for tier in JE_TIERS:
        components = _components(tier)
        assert _value(components["minecraft:hand_equipped"]) is True, tier
        assert components["minecraft:max_stack_size"] == 1, tier
        assert _value(components["minecraft:can_destroy_in_creative"]) is False, "%s：JE KnifeItem.canAttackBlock 对创造模式是 false" % tier


def testOnlyTheNetheriteKnifeIsFireResistant():
    for tier in JE_TIERS:
        resistant = _value(_components(tier).get("minecraft:fire_resistant", False))
        assert resistant is (tier in FIRE_RESISTANT), tier


def testIconsAreTheItemAtlasKeys():
    atlas = _json(os.path.join(fdtest.ROOT, "rp", "textures", "item_texture.json"))["texture_data"]
    for tier in JE_TIERS:
        icon = _components(tier)["minecraft:icon"]
        key = icon["textures"]["default"] if "textures" in icon else icon["texture"]
        if _version(_doc(tier)["format_version"]) >= (1, 20, 60):
            assert "textures" in icon, "%s：1.20.60 起只认 textures.default" % tier
        else:
            assert "texture" in icon, "%s：1.20.50 只认 texture" % tier
        assert key == "arris:%s_knife" % tier and key in atlas, tier


def _lang(name):
    """rp/texts 里的语言文件：{键: 那一句}（# 开头的是注释）。"""
    found = {}
    with io.open(os.path.join(fdtest.ROOT, "rp", "texts", name), encoding="utf-8-sig") as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, text = line.partition("=")
                found[key] = text
    return found


def testEveryComponentItemShowsItsOldLangName():
    """组件式物品缺省的名字键是 item.<identifier>（不带 .name），语言文件里没有，物品名、铁砧名字栏、悬浮提示都显示这个键本身
    （2026-12-09 实机：GetItemBasicInfo 的 itemName 两端都读出 item.arris:diamond_knife）。minecraft:display_name 指回旧格式用的
    item.<identifier>.name 就是中文名（同一天探针实测）。en_US.lang 只有界面用字、物品名都没翻（和旧格式时一样），这里照实断言没有。"""
    chinese, english = _lang("zh_CN.lang"), _lang("en_US.lang")
    names = sorted(name for name in os.listdir(ITEMS) if name.endswith(".json"))
    assert names, "bp/items 里一件物品都没有"
    for name in names:
        item = _json(os.path.join(ITEMS, name))["minecraft:item"]
        identifier = item["description"]["identifier"]
        shown = item["components"].get("minecraft:display_name")
        assert shown is not None, "%s：没写 minecraft:display_name，游戏里显示 item.%s" % (name, identifier)
        key = "item.%s.name" % identifier
        assert shown == {"value": key}, (name, shown)
        assert chinese.get(key), "%s：zh_CN.lang 里没有 %s" % (name, key)
        assert key not in english, "%s：en_US.lang 有了物品名，这条跟着改（现在只有界面用字）" % name
    assert not [key for key in english if key.startswith("item.arris:")], "en_US.lang 里的物品名"


def testTheCreativeMenuIsTheEquipmentPageInTheKnifeGroup():
    groups = _json(os.path.join(fdtest.BP, "netease_group", "arris_farmers_delight_group.json"))["groups"]
    knives = [group for group in groups if group["group_name"] == GROUP.split(":", 1)[1]]
    assert len(knives) == 1 and sorted(knives[0]["list"]) == sorted("arris:%s_knife" % tier for tier in JE_TIERS)
    for tier in JE_TIERS:
        menu = _doc(tier)["minecraft:item"]["description"]["menu_category"]
        assert menu == {"category": "equipment", "group": GROUP}, tier
    with io.open(os.path.join(fdtest.ROOT, "rp", "texts", "zh_CN.lang"), encoding="utf-8") as handle:
        assert GROUP.split(":", 1)[1] + "=" in handle.read(), "分组名的语言键"


def _jeTag(name, seen=()):
    """JE 的方块标签展开成基岩版的名字：.refs 里的农夫乐事 / forge 标签文件，原版的三个照抄（Tags 的颜色表）。"""
    vanilla = {"minecraft:wool": ["minecraft:%s_wool" % color for color in Tags._COLORS],
               "minecraft:wool_carpets": ["minecraft:%s_carpet" % color for color in Tags._COLORS],
               "minecraft:candle_cakes": ["minecraft:candle_cake"] + ["minecraft:%s_candle_cake" % color for color in Tags._COLORS]}
    if name in vanilla:
        return vanilla[name]
    renames = {"minecraft:melon": ["minecraft:melon_block"], "minecraft:jack_o_lantern": ["minecraft:lit_pumpkin"], "minecraft:cobweb": ["minecraft:web"],
               "farmersdelight:full_tatami_mat": ["arris:tatami_full_mat", "arris:tatami_full_mat_head"],
               "farmersdelight:half_tatami_mat": ["arris:tatami_half_mat"]}
    space, path = name.split(":", 1)
    found = []
    for value in _json(os.path.join(JE_DATA, space, "tags", "blocks", *path.split("/")) + ".json")["values"]:
        members = _jeTag(value[1:], seen + (name,)) if value.startswith("#") else \
            renames.get(value) or [value.replace("farmersdelight:", "arris:")]
        found += [member for member in members if member not in found]
    return found


def testTheKnifeTagIsJavasMineableKnife():
    members = Tags.BLOCK_TAGS[Tags.MINEABLE_KNIFE]
    blocks = set()
    for name in os.listdir(os.path.join(fdtest.BP, "netease_blocks")):
        if name.endswith(".json"):
            blocks.add(_json(os.path.join(fdtest.BP, "netease_blocks", name))["minecraft:block"]["description"]["identifier"])
    assert [member for member in members if member.startswith("arris:") and member not in blocks] == []
    assert {"minecraft:web", "minecraft:white_wool", "arris:rice_bag", "arris:tatami_full_mat_head"} <= set(members)
    assert "arris:straw_bale" not in members and "arris:rice_bale" not in members, "两种捆在 JE 里是锄挖得快，不是刀"
    if not os.path.isdir(JE_DATA):
        print("跳过对 JE：没有 .refs/FarmersDelight")
        return
    expected = _jeTag(Tags.MINEABLE_KNIFE)
    assert sorted(expected) == sorted(members), (sorted(set(expected) ^ set(members)))


def testTheTiersAreJavasKnives():
    """有 .refs 时从 JE 源码重新推：ModItems 里每把刀用哪个材质、刀自己的攻击加成 0.5、只有下界合金刀防火；燧石材质的数（ModMaterials.FLINT）。
    原版 Tiers 的数不在 .refs 里，照抄在 JE_TIERS 的注释。"""
    items = os.path.join(JE_JAVA, "registry", "ModItems.java")
    if not os.path.isfile(items):
        print("跳过对 JE：没有 .refs/FarmersDelight")
        return
    source = io.open(items, encoding="utf-8").read()
    found = dict((tier, (material, float(attack), bool(fire))) for tier, material, attack, fire in re.findall(
        r'"(\w+)_knife",\s*\(\) -> new KnifeItem\((ModMaterials\.FLINT|Tiers\.\w+), ([\d.]+)F, [-\d.]+F, basicItem\(\)(\.fireResistant\(\))?\)\)', source))
    assert sorted(found) == sorted(JE_TIERS), found
    tiers = {"ModMaterials.FLINT": "flint", "Tiers.IRON": "iron", "Tiers.GOLD": "golden", "Tiers.DIAMOND": "diamond", "Tiers.NETHERITE": "netherite"}
    for tier, (material, attack, fire) in found.items():
        assert tiers[material] == tier and attack == KNIFE_ATTACK and fire is (tier in FIRE_RESISTANT), tier
    flint = io.open(os.path.join(JE_JAVA, "registry", "ModMaterials.java"), encoding="utf-8").read()
    numbers = [float(value) for value in re.findall(r"return ([\d.]+)F?;", flint)]
    level, uses, speed, bonus, enchant, material = JE_TIERS["flint"]
    assert numbers == [uses, speed, bonus, level, enchant] and "Ingredient.of(Items.FLINT)" in flint, numbers


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
