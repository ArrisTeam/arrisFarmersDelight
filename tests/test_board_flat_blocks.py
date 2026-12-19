# -*- coding: utf-8 -*-
# runner: both
"""砧板上、手上花、野生作物、蘑菇和菌、整盘的大菜这些是平着的图标，不是立着的方块（Shared/Data/FlatBlockItems、BoardStation.Env.isBlock / isRaised、图标掩码）。

JE：HoD 的 ItemVoxels.icon / FD 的 CuttingBoardRenderer 都看物品模型立不立体（isGui3d）：这些的物品模型是 item/generated（一张贴图），像别的食物一样平躺；
基岩版的 itemType 对它们也是 block（3.10 实机问过），引擎画的也是一张平面的图，所以按名字认。
- 表里该有哪些照 JE 1.20.1 的物品模型（原版 assets/minecraft/models/item、农夫乐事 data 生成的 assets/farmersdelight/models/item）反推：四个站点的配方用到的、做出来的
  每一件（砧板切的、厨锅的料和容器、煎锅 / 炉灶烤的、砧板摆盘的料），是方块物品、模型又是一张图的，都得在表里，或者说得出为什么不在；
  2026-12-19 以前只从砧板配方推，厨锅的蘑菇、骨头汤里的发光地衣和垂根、下界沙拉的两种菌漏了，拿在手上直直立着；
- 六种整盘的大菜（FEASTS：五种砧板上摆出来的、厨锅的填馅南瓜）是本包的方块，网易方块模型写了 item_texture，引擎就画成一张平面图（第二十轮实机看过附属包同样写法的
  面包、蛋糕、派、头颅挂饰）。我们两端按食物算它们的类型，引擎那儿照样是方块物品，抬高照样要扣；
- 附属包的配方用到的 5 种原版东西也在表里（DOWNSTREAM）：它们自己也能登，表里有就不靠它们是哪一版；
- 两种蘑菇丛不在表里：引擎把它们画成立着的薄片（2026-12-19 以前是立体小蘑菇），不是一张图，另换一件平面物品来画（ShownAs）；
- 表里的引擎照方块物品的规矩抬高着画（Env.isRaised），摆的时候要扣掉（tests/test_item_pose_raised.py）；砧板能切的 21 件有图标掩码，刀口线照它的轮廓走。
"""
from __future__ import print_function

import io
import json
import os
import zipfile

import blockkit
import fdtest

Station = fdtest.load("Shared.Rules.BoardStation")
CuttingStation = fdtest.load("Shared.Rules.CuttingStation")
Cutting = fdtest.load("Shared.Rules.HandsOn.Cutting")
Flat = fdtest.load("Shared.Data.FlatBlockItems").FlatBlockItems
Table = fdtest.load("Shared.Data.Cutting")
Pot = fdtest.load("Shared.Data.CookingPotRecipes")
Cooking = fdtest.load("Shared.Data.Cooking")
Dishes = fdtest.load("Shared.Data.Dishes")
ItemTags = fdtest.load("Shared.Rules.ItemTags")
Masks = fdtest.load("Shared.Data.ItemMasks").ItemMasks
Icon = fdtest.load("Shared.Rules.HandsOn.BoardIcon")

FLOWERS = ("allium", "azure_bluet", "blue_orchid", "cornflower", "dandelion", "lily_of_the_valley", "orange_tulip", "oxeye_daisy", "pink_tulip",
           "poppy", "red_tulip", "torchflower", "white_tulip", "wither_rose")
CROPS = ("wild_beetroots", "wild_cabbages", "wild_carrots", "wild_onions", "wild_potatoes", "wild_rice", "wild_tomatoes")
STEW = ("brown_mushroom", "red_mushroom", "glow_lichen", "hanging_roots")            # 厨锅：蘑菇（好几道菜），骨头汤里的发光地衣、垂根
SALAD = ("crimson_fungus", "warped_fungus")                                          # 砧板摆盘：下界沙拉
YIELD = ("bamboo",)                                                                  # 斧子切竹篮切出来的
FEASTS = tuple("arris:%s_block_stage0" % name for name in ("gleaming_salad", "honey_glazed_ham", "rice_roll_medley", "roast_chicken", "shepherds_pie", "stuffed_pumpkin"))
DOWNSTREAM = ("crimson_roots", "sea_pickle", "seagrass", "twisting_vines", "warped_roots")      # 只有附属包的厨锅配方用到（下界乐事、蟹农乐事）
COLONIES = ("brown_mushroom_colony", "red_mushroom_colony")
MUSHROOMS = tuple("arris:" + name for name in COLONIES)
CUT = frozenset(["minecraft:" + name for name in FLOWERS] + ["arris:" + name for name in CROPS])
# 反推得出来而不收的：漏斗（拆漏斗矿车切出来的），引擎把它画成什么、说它是不是 block 都没看过
NOT_SEEN = frozenset(["minecraft:hopper"])
# 这边的名字和 JE 的不一样的方块（农夫乐事的整盘大菜去掉 _stage0）
JAVA = {"arris:basket": "bamboo_basket", "minecraft:brick_block": "bricks", "minecraft:nether_brick": "nether_bricks", "minecraft:fence_gate": "oak_fence_gate",
        "minecraft:melon_block": "melon", "minecraft:trapdoor": "oak_trapdoor", "minecraft:wooden_button": "oak_button",
        "minecraft:wooden_door": "oak_door", "minecraft:wooden_pressure_plate": "oak_pressure_plate"}
CLIENT_JAR = os.path.expanduser(os.path.join("~", ".gradle", "caches", "fabric-loom", "1.20.1", "minecraft-client.jar"))
JE_ITEMS = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "generated", "resources", "assets", "farmersdelight", "models", "item")
# 图标上实心（alpha >= 128）的像素数，数自 JE 的贴图：原版 assets/minecraft/textures/block/<名>.png、农夫乐事 textures/block/<名>.png
# （野生稻是 wild_rice_top，蘑菇丛是 stage3：JE 的物品模型用的就是它们）
JE_SOLID = {"minecraft:allium": 38, "minecraft:azure_bluet": 43, "minecraft:blue_orchid": 44, "minecraft:cornflower": 35, "minecraft:dandelion": 32,
            "minecraft:lily_of_the_valley": 52, "minecraft:orange_tulip": 41, "minecraft:oxeye_daisy": 51, "minecraft:pink_tulip": 41, "minecraft:poppy": 35,
            "minecraft:red_tulip": 49, "minecraft:torchflower": 97, "minecraft:white_tulip": 45, "minecraft:wither_rose": 37,
            "arris:wild_beetroots": 122, "arris:wild_cabbages": 129, "arris:wild_carrots": 108, "arris:wild_onions": 147, "arris:wild_potatoes": 96,
            "arris:wild_rice": 97, "arris:wild_tomatoes": 127, "arris:brown_mushroom_colony": 115, "arris:red_mushroom_colony": 138}
BLOCKS = ("minecraft:oak_log", "minecraft:stone", "minecraft:oak_fence", "minecraft:wooden_button", "minecraft:trapdoor", "arris:oak_cabinet",
          "minecraft:pumpkin", "minecraft:melon_block", "minecraft:gravel")


def _type(item):
    """引擎的物品类型：花、野生作物、蘑菇丛、方块都说 block（3.10 实机），别的是食物。"""
    name = item["newItemName"]
    return "block" if name in Flat or name in BLOCKS or name in MUSHROOMS or name == "x:downstream_flower" else "food"


ENV = Station.Env(lambda name: False, _type)


def _item(name, count=1):
    return {"newItemName": name, "newAuxValue": 0, "count": count}


def testTheFlatListIsWhatTheFourStationsAndTheAddonsUse():
    expected = set(CUT) | set("minecraft:" + name for name in STEW + SALAD + YIELD + DOWNSTREAM) | set(FEASTS)
    assert set(Flat) == expected and len(Flat) == 39, sorted(set(Flat) ^ expected)
    for name in Flat:
        assert ((name, 0) in Table.CuttingBoardDict) == (name in CUT), name
    for name in CUT:
        assert CuttingStation.strokeOf(Table.CuttingBoardDict[(name, 0)]) == Cutting.TOOL_CUT, "都是刀切的：不响材质破坏声，所以切一刀效果里的 block 变了声音不变：%s" % name


def _used():
    """四个站点的配方用到的、做出来的：{物品名: 哪几处}（标签展开成词表里的成员）。"""
    found = {}

    def add(option, where):
        name = option[0] if isinstance(option, tuple) else option
        for member in ItemTags.itemsOf(name[1:]) if name.startswith("#") else (name,):
            found.setdefault(member, set()).add(where)
    for (name, _aux), entry in Table.CuttingBoardDict.items():
        add(name, "砧板")
        for out in entry["itemList"]:
            add(out["itemName"], "砧板切出来")
    for tag in Table.CuttingTagDict:
        add("#" + tag, "砧板")
    for row in Pot.CookingPotRecipeList:
        for option in [option for slot in row["Slots"] for option in slot] + [row.get("Vessel") or "minecraft:bowl"]:
            add(option, "厨锅")
        add(row["CookResult"], "厨锅做出来")
    for name, result in Cooking.CanCookedFoodDict.items():
        add(name, "煎锅、炉灶")
        add(result, "煎锅、炉灶烤出来")
    for row in Dishes.DishList:
        for part in row["ingredients"]:
            add(part, "摆盘")
        add(row["result"], "摆盘做出来")
    return found


def _javaName(name):
    return JAVA.get(name) or name.split(":", 1)[1].replace("_stage0", "")


def _isPicture(namespace, name, jar):
    """JE 里这件物品的模型是不是一张图：父模型一路找上去是 item/generated。没有这个模型是 None。"""
    rel = "item/" + name
    for _step in range(8):
        if rel == "item/generated":
            return True
        path = os.path.join(JE_ITEMS, rel.split("/", 1)[1] + ".json")
        if namespace == "farmersdelight" and rel.startswith("item/") and os.path.isfile(path):
            with io.open(path, encoding="utf-8") as handle:
                body = json.load(handle)
        elif namespace == "minecraft" and "assets/minecraft/models/%s.json" % rel in jar.namelist():
            body = json.loads(jar.read("assets/minecraft/models/%s.json" % rel).decode("utf-8"))
        else:
            return None if _step == 0 else False                      # 农夫乐事自己的方块模型（block/…）：立体的
        if "parent" not in body:
            return False
        parent = body["parent"]
        namespace, rel = parent.split(":", 1) if ":" in parent else ("minecraft", parent)
    raise AssertionError(name)


def testEveryFlatPictureTheStationsUseIsInTheListOrAccountedFor():
    if not os.path.isfile(CLIENT_JAR) or not os.path.isdir(JE_ITEMS):
        print("跳过：没有 JE 的客户端 jar（%s）或者 .refs/FarmersDelight" % CLIENT_JAR)
        return
    own, used, pictures = blockkit.blocks(), _used(), set()
    with zipfile.ZipFile(CLIENT_JAR) as jar:
        states = set(name.rsplit("/", 1)[1][:-5] for name in jar.namelist() if name.startswith("assets/minecraft/blockstates/"))

        def isBlock(name):
            """引擎说它是 block 吗：本包的看有没有这个方块；原版的 JE 也有同名的方块，除了物品另是一件的（门、告示牌、蛋糕、海带实机问过答空串，小麦也是）。"""
            java = _javaName(name)
            if not name.startswith("minecraft:"):
                return name in own
            return java in states and not java.endswith(("_door", "_sign")) and java not in ("cake", "kelp", "wheat")
        for name in used:
            if isBlock(name):
                picture = _isPicture({"arris": "farmersdelight"}.get(name.split(":")[0], "minecraft"), _javaName(name), jar)
                assert picture is not None, "JE 里叫什么名字要写进 JAVA：%s" % name
                if picture:
                    pictures.add(name)
        for name in DOWNSTREAM:
            assert "minecraft:" + name not in used and isBlock("minecraft:" + name) and _isPicture("minecraft", name, jar), name
    assert pictures == (set(Flat) - set("minecraft:" + name for name in DOWNSTREAM)) | set(MUSHROOMS) | NOT_SEEN, \
        sorted((name, sorted(used.get(name, ()))) for name in pictures ^ set(Flat))


def testOurOwnBlocksInTheListHaveAModelTheEngineDrawsAsAPicture():
    """网易方块模型写了 item_texture 的，引擎把物品画成那一张图；没写的画成立体模型，列进来反而躺不平。名单里本包自己的方块（野生作物、整盘的大菜）都写了，那张图也在。"""
    looks, textures, own = blockkit.resourceBlocks(), blockkit.terrainTextures(), [name for name in Flat if name.startswith("arris:")]
    assert len(own) == len(CROPS) + len(FEASTS)
    for name in own:
        picture = blockkit.model(looks[name]["netease_model"])["description"].get("item_texture")
        assert picture and blockkit.textureFileExists(textures[picture]), name


def testOnlyBlocksTheEngineCallsBlocksAndJavaDrawsAsBlocksStandUp():
    for name in Flat:
        assert not ENV.isBlock(_item(name)), "平躺：%s" % name
    for name in BLOCKS:
        assert ENV.isBlock(_item(name)), "立着：%s" % name
    assert ENV.isBlock(_item("x:downstream_flower")), "下游往配方里追加的方块类东西不在表里：照旧立着"
    for name in MUSHROOMS:
        assert not ENV.isBlock(_item(name)) and (name, 0) in Table.CuttingBoardDict, "蘑菇丛在 JE 里也是一张贴图：不当方块（%s）" % name
        assert not ENV.isRaised(_item(name)), "它画的是另一件平面物品（不是 block），不用扣抬高：%s" % name
        assert Station.shownItem(_item(name, 4)) == {"newItemName": name + "_look", "newAuxValue": 0, "count": 4}, name
        assert name not in Flat and fdtest.load("Shared.Data.FlatBlockItems").ShownAs[name] == name + "_look", "不在引擎画成平面图的那张表里：它的掉落物是立体的小模型，所以换一件物品来画"
    assert not ENV.isBlock(_item("arris:cabbage")) and not ENV.isBlock(_item("minecraft:beef")), "食物本来就平躺"
    assert not ENV.isBlock(None) and not ENV.isBlock({}) and not ENV.isBlock({"newItemName": "", "count": 1}), "没有东西不是方块"
    assert ENV.isBlock(dict(_item("minecraft:oak_log", 5), newAuxValue=2)) and not ENV.isBlock(dict(_item("minecraft:poppy", 5), newAuxValue=2)), "数量和 aux 不影响"


def testOnlyTheFlatOnesTheEngineCallsBlocksAreDrawnRaised():
    """表里的（花、野生作物、蘑菇、整盘的大菜……）：物品类型是 block、掉落物却是一张贴图，引擎照方块物品的规矩抬高着画（Env.isRaised），摆的时候要扣掉。
    真的方块（立方体，另有它的算法）、蘑菇丛、食物都不是；引擎不说它是 block 的也不是（没有那段抬高）。
    整盘的大菜是盘装的，两端的 typeOf 都替它报成食物（BoardInv.typeOf、服务端的 GetItemType），引擎那儿照样是方块物品：报成食物也照样要扣。"""
    for name in Flat:
        assert ENV.isRaised(_item(name)) and ENV.isRaised(dict(_item(name, 7), newAuxValue=3)), name
    for name in BLOCKS + MUSHROOMS + ("x:downstream_flower", "arris:cabbage", "minecraft:beef"):
        assert not ENV.isRaised(_item(name)), name
    assert not ENV.isRaised(None) and not ENV.isRaised({}) and not ENV.isRaised({"newItemName": "", "count": 1})
    food = Station.Env(lambda name: False, lambda item: "food")
    assert set(name for name in Flat if food.isRaised(_item(name))) == set(FEASTS), "引擎不把它当方块画，就没有那段抬高；大菜的 food 是我们自己报的"
    assert not food.isRaised(_item("arris:roast_chicken_block_stage1")), "吃过几口的不在表里（拿不到手上）"


def testTheTypeTheEngineGivesIsStillWhatDecidesWhetherSomethingCanBeABlockAtAll():
    """按名字认的只是"JE 里画成平面的"：物品类型不是 block 的（引擎不把它当方块画）不会因为名字在表里就变样。"""
    env = Station.Env(lambda name: False, lambda item: "food")
    for name in Flat:
        assert not env.isBlock(_item(name))
    assert not Station.Env(lambda name: False, lambda item: "").isBlock(_item("minecraft:oak_log"))


def testEveryFlatThingHasItsOwnIconMaskLikeFoodSoTheKnifeLinesFollowItsOutline():
    """平躺的东西刀口线按图标的轮廓走（BoardMarks / BoardIcon.iconOf 读 ItemMasks）；没有掩码就按整格实心算，不是 JE 的样子。掩码的实心像素就是 JE 贴图的。
    砧板不切的（厨锅、摆盘用的）没有刀口线，也就没有掩码。"""
    assert not [name for name in Flat if name in Masks and name not in CUT]
    for name in CUT:
        assert name in Masks, "没有掩码：%s" % name
        width, height, rows = Masks[name]
        assert (width, height) == (16, 16) and len(rows) == 16
        assert sum(bin(row).count("1") for row in rows) == JE_SOLID[name], "实心像素数和 JE 的贴图一致：%s" % name
        assert not all(row == (1 << width) - 1 for row in rows), "不是整格实心：%s" % name
        assert Icon.iconOf(name).axis(Icon.ITEM_SIZE) is not None


def testARealBlockHasNoMaskAndIsCutAsASquare():
    for name in BLOCKS:
        assert name not in Masks, "立着的方块不按图标切：%s" % name


if __name__ == "__main__":
    raise SystemExit(fdtest.run(globals()))
