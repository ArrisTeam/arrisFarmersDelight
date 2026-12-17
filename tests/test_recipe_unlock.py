# -*- coding: utf-8 -*-
# runner: py3
"""工作台配方的解锁条件（配方 JSON 的 unlock）照 JE 的配方进度（用户 2026-12-17 定）。

用户定的规则：
- JE 有这条配方的解锁进度（data/<模组>/advancements/recipes/**.json；FD 1.3.4 的是 datagen 生成的，在 src/generated 下），
  就把它 inventory_changed 条件里的物品写进 unlock，一样东西一项 {"item": 名字}；
- JE 没有解锁进度的（JE 的特殊配方：面团 farmersdelight:dough、原版的迷之炖菜；本包自己加的指南书）不写 unlock，一直显示。

引擎怎么读（Strata 引擎知识库 kb/engine/bp/08_recipes/types/unlock.md、LOADING.md §3.1，3.9 反编译 + 引擎自带单元测试的名字；
标了"实机"的是 2026-12-17 第十三轮在 3.10 上量的，探针是玉米乐事的 Server/Debug/McdkRecipeUnlockProbe）：
- 只有工作台的有序、无序配方读 unlock，熔炉、锻造台写了也不读（这边也不写，testOnlyCraftingRecipesCarryUnlock）；
- 数组：每一项和配方原料走同一个解析（item，可带 data / count；或者 tag），任一项无效（物品名写错……）整个解锁要求作废，
  这条配方就永远解锁不了、配方书里永远看不到——所以 testUnlockItemsExist 逐个核名字；
  对象：{"context": "AlwaysUnlocked" | "PlayerInWater" | "PlayerHasManyItems" | "None"}（区分大小写）；
- 不写 unlock：format_version 低于 1.20.10、又不是原版包的配方一直解锁（实机：玉米乐事 1.12 格式、没写 unlock 的板条箱配方，新玩家就是解锁的）；
  1.20.10 起不写，整份配方作废（引擎日志 "1.20+ Recipes require unlock data"），要一直显示得写 {"context": "AlwaysUnlocked"}（原版工作台的配方就是这么写的）；
- 背包里新来的东西命中任一项（不看数量），或者就是这条配方的成品，这条就解锁（实机：塞一个金合欢木活板门，一秒内金合欢木橱柜解锁、
  右上角弹"新配方已解锁！"）；解锁表存在玩家身上；锁着的配方在配方书里是藏起来的（实机），不是灰着；
- 只管配方书：合成只在游戏规则 recipesUnlock 和 doLimitedCrafting 都开着时才只认解锁了的，doLimitedCrafting 缺省关着
  （实机读游戏规则只有 recipes_unlock = True，没有 doLimitedCrafting 这一项），没解锁的照样做得出——和 JE 一样（JE 的配方书也只列解锁了的）。

这边一项只写 item、不写 data：没写 data 是通配（任何附加值；方块物品是任何方块状态），和 JE 的物品条件只看是哪样东西一样；
写了 data 的方块物品比的是那个附加值对应的方块状态。
JE 的条件：几个条件（criteria）之间是"任一个"；一个条件里列几个物品条件（items 数组里几项）是"同时都有"
（InventoryChangeTrigger 要背包里每一项都找得到）。基岩版的 unlock 只有"任一项"，同时都有的两条（ALL_OF：果蔬沙拉四样水果、
饭卷拼盘三样卷）只能写成任一样就解锁，比 JE 早（docs/ARCHITECTURE.md「和 JE 的出入」）。另一处不一样的是引擎拿到成品也解锁，JE 没有。

照这份给附属包做：换 JE（JE 源码里 advancements 和 recipes 的目录）、RENAMED、NOT_IN_JAVA、UNPORTED、ITEMS 几张表，测试本身不用改；
没有 .refs 的机器上对照 JE 的两条跳过，其余照跑（名字是不是都在、没解锁进度的是不是一直解锁、新加的配方有没有归类）。
"""
from __future__ import print_function

import io
import json
import os
import re

import fdtest
import recipekit

JE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "generated", "resources", "data", "farmersdelight")
NAMESPACE = "farmersdelight:"
CRAFTING = ("minecraft:recipe_shaped", "minecraft:recipe_shapeless")
JAVA_CRAFTING = ("minecraft:crafting_shaped", "minecraft:crafting_shapeless")
FIRST_FORMAT_THAT_NEEDS_UNLOCK = (1, 20, 10)
ALWAYS = {"context": "AlwaysUnlocked"}

# 这边的配方文件 -> JE 的配方名（不写的是文件名去掉 arris_ 和 .json）：一份 JE 配方拆成几份文件的（奶桶 / 奶瓶各一份、烤串熟肉 / 熟鱼各一份），
# 和这边换了名字的
RENAMED = {
    "arris_basket.json": "bamboo_basket", "arris_barbecue_stick_from_fish.json": "barbecue_stick",
    "arris_beetroot_item.json": "beetroot_from_crate", "arris_cabbage_item.json": "cabbage", "arris_carrot_item.json": "carrot_from_crate",
    "arris_horse_feed1.json": "horse_feed", "arris_horse_feed2.json": "horse_feed", "arris_onion_item.json": "onion",
    "arris_organic_compost1.json": "organic_compost_from_tree_bark", "arris_organic_compost2.json": "organic_compost_from_rotten_flesh",
    "arris_pie_crust1.json": "pie_crust", "arris_pie_crust2.json": "pie_crust", "arris_potato_item.json": "potato_from_crate",
    "arris_pumpkin.json": "pumpkin_from_slices", "arris_rice_bag_to_item.json": "rice_from_bag", "arris_rice_item.json": "rice_panicle",
    "arris_roast_chicken.json": "roast_chicken_block", "arris_straw_item.json": "straw", "arris_tatami_full_mat.json": "full_tatami_mat",
    "arris_tatami_full_mat_from_halves.json": "full_tatami_mat_from_halves", "arris_tatami_half_mat.json": "half_tatami_mat",
    "arris_tomato_item.json": "tomato", "arris_tomato_seeds2.json": "tomato_seeds",
}
RENAMED.update(("arris_cake_from_milk_bottle%d.json" % index, "cake_from_milk_bottle") for index in range(2, 6))
RENAMED.update(("arris_chocolate_pie%d.json" % index, "chocolate_pie") for index in range(1, 7))
RENAMED.update(("arris_sweet_berry_cheesecake%d.json" % index, "sweet_berry_cheesecake") for index in range(1, 4))
# JE 没有解锁进度的配方：(JE 的配方名，农夫乐事自己的才写；为什么没有)。不写 unlock，一直显示（用户 2026-12-17 定）
NOT_IN_JAVA = {
    "arris_wheat_dough.json": ("wheat_dough_from_water", "JE 的特殊配方 farmersdelight:dough（DoughRecipe），特殊配方没有解锁进度、不进 JE 的配方书"),
    "arris_farmer_delight_guide_book.json": (None, "本包自己加的指南书，JE 没有这样东西"),
}
NOT_IN_JAVA.update(("arris_suspicious_stew_from_wild_%s.json" % crop, (None, "原版的迷之炖菜在 JE 是特殊配方 crafting_special_suspiciousstew，没有解锁进度"))
                   for crop in ("onions", "potatoes", "tomatoes"))
# JE 有、这边没搬的工作台配方（docs/ARCHITECTURE.md「和 JE 的出入」：帆布告示牌整套没做）
UNPORTED = re.compile(r"^(\w+_)?canvas_sign$")
# JE 的物品名 -> 这边的（不写的是 farmersdelight: 换成 arris:、原版的照写）
ITEMS = {
    "farmersdelight:apple_pie": "arris:apple_pie_item", "farmersdelight:chocolate_pie": "arris:chocolate_pie_item",
    "farmersdelight:sweet_berry_cheesecake": "arris:sweet_berry_cheesecake_item", "farmersdelight:skillet": "arris:skillet_item",
    "farmersdelight:organic_compost": "arris:organic_compost_stage0", "farmersdelight:bamboo_basket": "arris:basket",
    "farmersdelight:full_tatami_mat": "arris:tatami_full_mat", "farmersdelight:half_tatami_mat": "arris:tatami_half_mat",
    "minecraft:oak_trapdoor": "minecraft:trapdoor", "minecraft:bricks": "minecraft:brick_block",
}
ITEMS.update(("farmersdelight:%s_block" % feast, "arris:%s_block_stage0" % feast)
             for feast in ("roast_chicken", "shepherds_pie", "gleaming_salad", "honey_glazed_ham", "rice_roll_medley", "stuffed_pumpkin"))
# JE 一个条件里要"同时都有"几样的配方（基岩版只能写成任一样）
ALL_OF = ("fruit_salad", "rice_roll_medley_block")


def _read(path):
    return json.loads(recipekit.readText(path))


def _recipes():
    """bp/recipes 下每个文件：{文件名: (format_version, 类型键, 配方体)}。"""
    found = {}
    for name in sorted(os.listdir(recipekit.RECIPES)):
        if name.endswith(".json"):
            doc = _read(os.path.join(recipekit.RECIPES, name))
            kind = [key for key in doc if key != "format_version"][0]
            found[name] = (doc.get("format_version"), kind, doc[kind])
    return found


def _crafting():
    return dict((name, entry) for name, entry in _recipes().items() if entry[1] in CRAFTING)


def _version(text):
    """"1.20.10" -> (1, 20, 10)；没写或写成数字的引擎按 1.0.0 读。"""
    if not isinstance(text, str):
        return (1, 0, 0)
    return tuple(int(part) for part in text.split("."))


def _javaName(fileName):
    return RENAMED.get(fileName, fileName[len("arris_"):-len(".json")])


def _item(javaName):
    return ITEMS.get(javaName, javaName.replace(NAMESPACE, "arris:"))


def _javaRecipes():
    """JE 的配方：{配方名: 配方}（forge:conditional 包着的拆出来，原版板条箱那三条就是）。"""
    found = {}
    folder = os.path.join(JE, "recipes")
    for name in os.listdir(folder):
        if name.endswith(".json"):
            doc = _read(os.path.join(folder, name))
            if doc["type"] == "forge:conditional":
                doc = doc["recipes"][0]["recipe"]
            found[name[:-len(".json")]] = doc
    return found


def _advancements():
    """JE 的配方进度：{配方名: [(条件名, [一个物品条件能认的物品, …])]}，条件按文件里的先后；配方自己解锁了（recipe_unlocked）那一条不算。"""
    found = {}
    for folder, _dirs, files in os.walk(os.path.join(JE, "advancements", "recipes")):
        for name in files:
            doc = _read(os.path.join(folder, name))
            if "advancements" in doc:                       # forge:conditional 包着的（原版板条箱）
                assert len(doc["advancements"]) == 1, name
                doc = doc["advancements"][0]["advancement"]
            assert len(doc["requirements"]) == 1 and len(doc["requirements"][0]) == len(doc["criteria"]), "%s 的条件不全是任一个" % name
            recipes = doc["rewards"]["recipes"]
            assert len(recipes) == 1 and recipes[0].startswith(NAMESPACE), name
            criteria = []
            for key, criterion in doc["criteria"].items():
                if criterion["trigger"] == "minecraft:recipe_unlocked":
                    continue
                assert criterion["trigger"] == "minecraft:inventory_changed", (name, key)
                predicates = criterion["conditions"]["items"]
                assert all(set(predicate) == {"items"} for predicate in predicates), "%s：条件里不只是物品（标签要展开成成员）" % name
                criteria.append((key, [predicate["items"] for predicate in predicates]))
            found[recipes[0][len(NAMESPACE):]] = criteria
    return found


def _wanted(criteria):
    """JE 的条件 -> 这边 unlock 该有的物品名（按先后、不重复）。"""
    found = []
    for _key, predicates in criteria:
        for items in predicates:
            for name in items:
                if _item(name) not in found:
                    found.append(_item(name))
    return found


def _unlockItems(body):
    unlock = body.get("unlock")
    return [entry["item"] for entry in unlock] if isinstance(unlock, list) else []


def testEveryCraftingRecipeIsSortedOut():
    """每份工作台配方要么照 JE 写了物品的 unlock，要么在 NOT_IN_JAVA 里一直显示（新加的配方先去 JE 里找它的解锁进度）；
    两张表里没有已经不在的文件。"""
    crafting = _crafting()
    assert len(crafting) >= 120, len(crafting)
    for name, (_format, _kind, body) in crafting.items():
        if name in NOT_IN_JAVA:
            assert body.get("unlock", ALWAYS) == ALWAYS, "%s：JE 没有解锁进度的一直显示（不写，或者写 %s）" % (name, ALWAYS)
        else:
            assert isinstance(body.get("unlock"), list), "%s：照 JE 的解锁进度写 unlock，JE 没有的列进 NOT_IN_JAVA" % name
    for table in (RENAMED, NOT_IN_JAVA):
        assert set(table) <= set(crafting), sorted(set(table) - set(crafting))
    assert not set(RENAMED) & set(NOT_IN_JAVA)


def testUnlockIsAListOfPlainItems():
    """unlock 一项只写 item（不写 data：通配；不写 tag：JE 的配方进度只写物品；不写 count：引擎不看数量），不重复。"""
    for name, (_format, _kind, body) in _crafting().items():
        unlock = body.get("unlock")
        if not isinstance(unlock, list):
            continue
        assert unlock, "%s：unlock 是空数组，引擎当成永远解锁不了" % name
        assert all(isinstance(entry, dict) and set(entry) == {"item"} for entry in unlock), "%s：%s" % (name, unlock)
        items = _unlockItems(body)
        assert len(items) == len(set(items)), "%s 有重复：%s" % (name, items)


def _vanillaItems():
    """本机最新游戏的原版物品名（创造目录）；没装游戏返回 None（和 test_netease_tags 同一个出处）。"""
    pack = fdtest.vanilla()
    if pack is None:
        return None
    catalog = os.path.join(os.path.dirname(os.path.dirname(pack)), "behavior_packs", "vanilla", "item_catalog", "crafting_item_catalog.json")
    with io.open(catalog, encoding="utf-8") as handle:
        return set(re.findall(r'"(minecraft:[a-z0-9_]+)"', handle.read()))     # 带 // 注释，不按 JSON 读


def testUnlockItemsExist():
    """unlock 里写错一个名字，引擎就把整条解锁要求作废、这份配方永远进不了配方书：本包的要在包里有定义，原版的要在创造目录里（没装游戏跳过这一半）。"""
    known, vanilla = recipekit.packIdentifiers(), _vanillaItems()
    if vanilla is None:
        print("跳过原版名字那一半：本机没有游戏目录")
    else:
        assert len(vanilla) > 1000 and "minecraft:trapdoor" in vanilla, len(vanilla)
    for name, (_format, _kind, body) in _crafting().items():
        for item in _unlockItems(body):
            space = item.split(":")[0]
            assert space in ("arris", "minecraft"), "%s 写了别的模组的 %s" % (name, item)
            assert space != "arris" or item in known, "%s 的 %s 本包里没有定义" % (name, item)
            assert space != "minecraft" or vanilla is None or item in vanilla, "%s 的 %s 不是原版物品名" % (name, item)


def testRecipesWithoutUnlockAreOldFormat():
    """不写 unlock 只在 format_version 低于 1.20.10 时算一直解锁，1.20.10 起整份作废：那样的得写 {"context": "AlwaysUnlocked"}。"""
    for name, (version, _kind, body) in _crafting().items():
        if "unlock" not in body:
            assert _version(version) < FIRST_FORMAT_THAT_NEEDS_UNLOCK, "%s 是 %s 格式、没写 unlock，引擎整份不收" % (name, version)


def testOnlyCraftingRecipesCarryUnlock():
    """熔炉、锻造台的 unlock 引擎不读（JE 的熔炼、锻造配方也有解锁进度，这边不抄）。"""
    for name, (_format, kind, body) in _recipes().items():
        if kind not in CRAFTING:
            assert "unlock" not in body, "%s 是 %s，unlock 不起作用" % (name, kind)


def testUnlockFollowsJava():
    if not os.path.isdir(JE):
        print("跳过：没有 JE 源码（.refs/FarmersDelight）")
        return
    javas, progress = _javaRecipes(), _advancements()
    for name, (_format, kind, body) in sorted(_crafting().items()):
        if name in NOT_IN_JAVA:
            continue
        javaName = _javaName(name)
        assert javaName in javas and javas[javaName]["type"] in JAVA_CRAFTING, "%s 对的 JE 配方 %s 不是工作台配方" % (name, javaName)
        java = javas[javaName]
        result = recipekit.resultsOf(body)[0]
        assert result == (_item(java["result"]["item"]), java["result"].get("count", 1)), "%s 和 JE 的 %s 做的不是同一样东西" % (name, javaName)
        assert kind.endswith(java["type"].split("_")[-1]), "%s 和 JE 的 %s 一个有序一个无序" % (name, javaName)
        assert javaName in progress, "%s：JE 的 %s 没有解锁进度，该进 NOT_IN_JAVA" % (name, javaName)
        wanted = _wanted(progress[javaName])
        assert sorted(_unlockItems(body)) == sorted(wanted), "%s 的 unlock 是 %s，JE 的 %s 是 %s" % (name, _unlockItems(body), javaName, wanted)


def testJavaRecipesAreAllAccountedFor():
    """JE 有解锁进度的工作台配方都有对应的文件（帆布告示牌没搬）；NOT_IN_JAVA 里写了 JE 配方名的，JE 确实没给它解锁进度；
    JE 里"同时都有"的条件就是 ALL_OF 那几条。"""
    if not os.path.isdir(JE):
        print("跳过：没有 JE 源码（.refs/FarmersDelight）")
        return
    javas, progress = _javaRecipes(), _advancements()
    crafting = _crafting()
    covered = set(_javaName(name) for name in crafting if name not in NOT_IN_JAVA)
    wanted = set(name for name, doc in javas.items() if doc["type"] in JAVA_CRAFTING and name in progress and not UNPORTED.match(name))
    assert covered == wanted, "这边多出 %s，没搬 %s" % (sorted(covered - wanted), sorted(wanted - covered))
    assert len([name for name in progress if UNPORTED.match(name)]) == 34
    for name, (javaName, _why) in NOT_IN_JAVA.items():
        assert javaName is None or (javaName in javas and javaName not in progress), (name, javaName)
    allOf = sorted(name for name, criteria in progress.items() if any(len(predicates) > 1 for _key, predicates in criteria))
    assert allOf == sorted(ALL_OF), allOf


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
