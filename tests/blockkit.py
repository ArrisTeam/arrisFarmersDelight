# -*- coding: utf-8 -*-
"""blockkit - 方块定义、网易方块模型、贴图登记、名字的读取工具（不是测试本身，跑器只收 test_*.py）

给 test_tatami_mats_content.py、test_rope_fence_content.py 共用：把一个方块的行为包定义、blocks.json 登记、
模型文件、贴图文件、语言文件名字这几处按标识符对起来读。
方块属性对照 JE 的几个测试（test_block_push / water / shapes / tools / drops）共用后半截：JE 的方块名 → 这边的方块、
带方块态的方块、方块用的战利品表。
"""
from __future__ import print_function

import collections
import io
import json
import os

import fdtest

RP = os.path.join(fdtest.ROOT, "rp")
BLOCKS_DIR = os.path.join(fdtest.BP, "netease_blocks")
MODELS_DIR = os.path.join(RP, "models", "netease_block")
JE_SOURCE = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "main", "java", "vectorwing", "farmersdelight", "common")
JE_DATA = os.path.join(fdtest.ROOT, ".refs", "FarmersDelight", "src", "generated", "resources", "data")


def readJson(path):
    with io.open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def blockDefinitions():
    """{标识符: (components, description)}：bp/netease_blocks 下（含子目录）的全部方块定义。"""
    found = {}
    for root, _dirs, files in os.walk(BLOCKS_DIR):
        for name in files:
            if name.endswith(".json"):
                block = readJson(os.path.join(root, name))["minecraft:block"]
                found[block["description"]["identifier"]] = (block["components"], block["description"])
    return found


def components(identifier):
    return blockDefinitions()[identifier][0]


def description(identifier):
    return blockDefinitions()[identifier][1]


def resourceBlocks():
    """rp/blocks.json：{标识符: 登记项}。"""
    return readJson(os.path.join(RP, "blocks.json"))


def terrainTextures():
    """rp/textures/terrain_texture.json：{贴图名: 文件路径（不带扩展名）}。"""
    data = readJson(os.path.join(RP, "textures", "terrain_texture.json"))["texture_data"]
    return dict((key, value["textures"]) for key, value in data.items())


def textureFileExists(path):
    return os.path.isfile(os.path.join(RP, path + ".png"))


def model(identifier):
    """网易方块模型（models/netease_block 下 netease:block_geometry.description.identifier 对得上的那份）。"""
    for name in os.listdir(MODELS_DIR):
        if name.endswith(".json"):
            geometry = readJson(os.path.join(MODELS_DIR, name)).get("netease:block_geometry")
            if geometry and geometry["description"]["identifier"] == identifier:
                return geometry
    raise KeyError(identifier)


def langNames():
    """texts/zh_CN.lang：{键: 名字}。"""
    names = {}
    with io.open(os.path.join(RP, "texts", "zh_CN.lang"), encoding="utf-8-sig") as f:
        for line in f.read().splitlines():
            if "=" in line and not line.startswith("#"):
                key, value = line.split("=", 1)
                names[key.strip()] = value.strip()
    return names


def modelFaces(geometry):
    """模型里每根骨骼的每个立方体的面：[(骨骼名, enable 表达式或 None, 立方体, {面名: 面})]。"""
    found = []
    for bone in geometry["bones"]:
        for cube in bone["cubes"]:
            found.append((bone["name"], bone.get("enable"), cube, cube["uv"]))
    return found


def cubeBounds(cube):
    """立方体在方块像素坐标（x 向东、z 向南，和 JE 模型的 from / to 同一套，不转的立方体）里的包围盒 ((x0, y0, z0), (x1, y1, z1))。

    网易模型文件里的 x 是取了反的：整格的 origin.x 是 -16，所以 x0 = -(origin.x + size.x)、x1 = -origin.x。
    """
    ox, oy, oz = cube["origin"]
    sx, sy, sz = cube["size"]
    return (-(ox + sx), oy, oz), (-ox, oy + sy, oz + sz)


# ---- JE 的方块名 → 这边的方块（方块属性对照 JE 的测试共用）----

CABINET_WOODS = ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "bamboo", "crimson", "warped")
CRATE_CROPS = ("carrot", "potato", "beetroot", "cabbage", "tomato", "onion")
WILD_CROPS = ("wild_cabbages", "wild_onions", "wild_tomatoes", "wild_carrots", "wild_potatoes", "wild_beetroots")
PIES = ("apple_pie", "sweet_berry_cheesecake", "chocolate_pie", "pumpkin_pie")
FEASTS = ("roast_chicken_block", "stuffed_pumpkin_block", "honey_glazed_ham_block", "shepherds_pie_block", "gleaming_salad_block",
          "rice_roll_medley_block")
# 本包移植了的 JE 方块（FD 1.3.4 ModBlocks 里 BLOCKS.register 的第一个参数；帆布告示牌整套没做）
JAVA_BLOCKS = (("stove", "cooking_pot", "skillet", "wooden_basket", "bamboo_basket", "cutting_board")
               + tuple("%s_crate" % crop for crop in CRATE_CROPS)
               + ("rice_bale", "rice_bag", "straw_bale", "rope", "safety_net", "rope_fence", "rope_fence_gate")
               + tuple("%s_cabinet" % wood for wood in CABINET_WOODS)
               + ("canvas_rug", "tatami", "full_tatami_mat", "half_tatami_mat", "brown_mushroom_colony", "red_mushroom_colony",
                  "organic_compost", "rich_soil", "rich_soil_farmland") + PIES + ("sandy_shrub",) + WILD_CROPS
               + ("wild_rice", "cabbages", "onions", "budding_tomatoes", "tomatoes", "tomatoes_on_rope", "rice", "rice_panicles") + FEASTS)


def stages(prefix, count, *extra):
    """["arris:<prefix>0", …, "arris:<prefix><count - 1>"] 再接上 extra 里的 "arris:<名>"。"""
    return ["arris:%s%d" % (prefix, stage) for stage in range(count)] + ["arris:" + name for name in extra]


# JE 的注册名 -> 这边对应的方块：名字不一样的、拆成几级（几个方块）的列在这里，没列的就是 arris:<同名>
OURS = {
    "stove": ["arris:stove", "arris:stove_extinguish"], "bamboo_basket": ["arris:basket"],
    "rope_fence_gate": ["arris:rope_fence_gate", "arris:rope_fence_gate_open"],
    "full_tatami_mat": ["arris:tatami_full_mat", "arris:tatami_full_mat_head"], "half_tatami_mat": ["arris:tatami_half_mat"],
    "organic_compost": stages("organic_compost_stage", 4), "rich_soil_farmland": ["arris:rich_soil_farmland", "arris:rich_soil_farmland_moist"],
    "cabbages": stages("cabbages_stage", 8), "onions": stages("onions_stage", 4), "budding_tomatoes": stages("budding_tomatoes_stage", 3, "budding_tomatoes_age3"),
    "tomatoes": stages("budding_tomatoes_stage", 7)[3:], "tomatoes_on_rope": stages("tomatoes_vine_stage", 4),
    "rice": stages("rice_stage", 4, "rice_supporting"), "rice_panicles": stages("rice_upper_crop_stage", 4),
    "roast_chicken_block": stages("roast_chicken_block_stage", 4, "roast_chicken_block_leftover"),
    "stuffed_pumpkin_block": stages("stuffed_pumpkin_block_stage", 4),
    "honey_glazed_ham_block": stages("honey_glazed_ham_block_stage", 4, "honey_glazed_ham_block_leftover"),
    "shepherds_pie_block": stages("shepherds_pie_block_stage", 4, "shepherds_pie_block_leftover"),
    "gleaming_salad_block": stages("gleaming_salad_block_stage", 4, "gleaming_salad_block_leftover"),
    "rice_roll_medley_block": stages("rice_roll_medley_block_stage", 8, "rice_roll_medley_block_leftover"),
}
# 沃土耕地上的原版作物（bp/netease_blocks/vanilla/）：JE 里那一格就是原版方块本身（MC 1.20.1 Blocks 里的常量名）。
# 火把花苗长到头是开花的火把花（TorchflowerCropBlock 2 龄后换成 Blocks.TORCHFLOWER）
VANILLA_CROPS = {"WHEAT": stages("rich_soil_wheat", 8), "CARROTS": stages("rich_soil_carrots", 4), "POTATOES": stages("rich_soil_potatoes", 4),
                 "BEETROOTS": stages("rich_soil_beetroot", 4), "TORCHFLOWER_CROP": stages("rich_soil_torchflower", 2),
                 "TORCHFLOWER": ["arris:rich_soil_torchflower2"],
                 # 南瓜茎、西瓜茎（StemBlock，8 个年龄）和结了瓜的茎（AttachedStemBlock，这边四个朝向各一个方块，tools/gen_stems.py）
                 "PUMPKIN_STEM": stages("rich_soil_pumpkin_stem", 8), "MELON_STEM": stages("rich_soil_melon_stem", 8),
                 "ATTACHED_PUMPKIN_STEM": ["arris:rich_soil_attached_pumpkin_stem_" + facing for facing in ("north", "east", "south", "west")],
                 "ATTACHED_MELON_STEM": ["arris:rich_soil_attached_melon_stem_" + facing for facing in ("north", "east", "south", "west")]}


def oursOf(javaName):
    """JE 的注册名（或 VANILLA_CROPS 里原版的常量名）-> 这边的方块标识列表。"""
    if javaName in VANILLA_CROPS:
        return list(VANILLA_CROPS[javaName])
    return list(OURS.get(javaName, ["arris:" + javaName]))


def javaOf():
    """{这边的方块标识: JE 的注册名或原版常量名}：两张表合起来，每个方块一条。"""
    found = {}
    for javaName in JAVA_BLOCKS + tuple(sorted(VANILLA_CROPS)):
        for identifier in oursOf(javaName):
            assert identifier not in found, "%s 对上了两个 JE 方块" % identifier
            found[identifier] = javaName
    return found


def blocks():
    """{标识: minecraft:block}：bp/netease_blocks 下（含子目录）的全部方块，连 description、permutations。"""
    found = {}
    for root, _dirs, files in os.walk(BLOCKS_DIR):
        for name in files:
            if name.endswith(".json"):
                block = readJson(os.path.join(root, name))["minecraft:block"]
                found[block["description"]["identifier"]] = block
    return found


def hasStates(block):
    """方块有没有方块态（会被打包进 aux）：netease:face_directional 加 direction；netease:block_chest 注册时引擎自己加朝向
    （Strata 知识库 netease_components §1.2，核实；2026-12-07 实机：橱柜拆下来物品的 aux 就是朝向）；description 里写的自定义状态。"""
    components, description = block["components"], block["description"]
    return ("netease:face_directional" in components or "netease:block_chest" in components
            or bool(description.get("properties") or description.get("states")))


def lootPaths(block):
    """方块用的战利品表路径（相对行为包根）：顶层的 minecraft:loot 和每个 permutation 里的；网易 1.10 格式写 {"table": 路径}，
    1.19.10 起的格式直接写路径。"""
    found = []
    for part in [block] + block.get("permutations", []):
        loot = part["components"].get("minecraft:loot")
        if loot:
            found.append(loot["table"] if isinstance(loot, dict) else loot)
    return found


def readLoot(path):
    return readJson(os.path.join(fdtest.BP, path.replace("/", os.sep)))


def lootEntries(table):
    """战利品表里每个池的每个条目（不管条件、权重）。"""
    return [entry for pool in table.get("pools", []) for entry in pool.get("entries", [])]


def readJava(*parts):
    with io.open(os.path.join(JE_SOURCE, *parts), encoding="utf-8") as handle:
        return handle.read()


def javaRegistrations():
    """{JE 注册名: ModBlocks 里这一条注册的源码（到下一个 public static 为止）}，按源码里的先后；帆布告示牌（没移植）不算。"""
    found = collections.OrderedDict()
    for chunk in readJava("registry", "ModBlocks.java").split("BLOCKS.register(")[1:]:
        chunk = chunk.split("public static")[0]
        name = chunk.split('"')[1]
        if not name.endswith("_sign"):
            found[name] = chunk
    return found

