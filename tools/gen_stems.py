# -*- coding: utf-8 -*-
"""gen_stems - 沃土耕地上的南瓜茎、西瓜茎：方块 JSON、战利品表、网易方块模型、染好色的贴图和它们在 blocks.json / terrain_texture.json 的登记（开发工具，py -3 运行，要 Pillow）

JE 1.20.1 的茎（沃土耕地是 CROP 类，Forge 的 StemBlock.getPlantType 是 CROP，所以种得上）：
- 方块：StemBlock 8 个年龄（AGE_7），满龄以后结瓜，茎变成 AttachedStemBlock（FACING 朝着瓜）；两样都 noCollission、instabreak、PushReaction.DESTROY，
  茎的声音 HARD_CROP、连着瓜的 WOOD（Blocks.java:386-397）；形状 StemBlock.SHAPE_BY_AGE（(7, 0, 7)-(9, 2·年龄 + 2, 9)）、AttachedStemBlock.AABBS（按朝向）。
- 模型（client 包 assets/minecraft/models/block）：stem_growth0..7 是两片转 45° 的交叉面（rescale），高 2·年龄 + 2、从 y = −1 起、贴图取上面 2·年龄 + 2 行；
  stem_fruit 是高 8 的交叉面加一片竖着的 upperstem（x 0..9、z = 8），方块状态按 facing 转 y（west 0、north 90、east 180、south 270）。
- 颜色（BlockColors）：茎 = (年龄 × 32, 255 − 年龄 × 8, 年龄 × 4)，连着瓜的 = 0xE0C71C；两张图都乘这个颜色（tintindex 0）。
- 掉落（data/minecraft/loot_tables/blocks）：茎按年龄掉 binomial(3, (年龄 + 1) / 15) 颗种子，连着瓜的 binomial(3, 8 / 15)（explosion_decay 基岩版没有）。
这边：每个年龄一个方块（arris:rich_soil_<瓜>_stem0..7），连着瓜的四个朝向各一个方块（arris:rich_soil_attached_<瓜>_stem_<朝向>，朝向是瓜在哪边）；
网易方块不能按年龄染色，所以每个年龄一张染好色的图（原图是本机原版资源包的 <瓜>_stem_disconnected / connected，和旁边普通耕地上的原版茎同一张）；
模型照 JE 的元素转（tools/je_model_to_netease.py；rescale 先换成拉长 √2 倍的元素，blockstate 的 y 先转好），两种瓜共用模型、各用各的图。
基岩版的二进制项（物品图标、声音）：blocks.json 的 sound 照基岩版原版茎写 wood。名字在 rp/texts/zh_CN.lang（JE 的中文名，手写，测试核对）。

方块 JSON、战利品表、模型不靠原版包，--check 总是核对；贴图要本机的原版资源包（tools/vanilla_pack），没有时 --check 只看图在不在。
用法：py -3 tools/gen_stems.py [--check]
"""
from __future__ import print_function

import io
import json
import math
import os
import re
import sys
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import je_model_to_netease  # noqa: E402
import vanilla_pack  # noqa: E402

BP, RP = os.path.join(ROOT, "bp"), os.path.join(ROOT, "rp")
BLOCKS_JSON = os.path.join(RP, "blocks.json")
TERRAIN_JSON = os.path.join(RP, "textures", "terrain_texture.json")

# 瓜 -> (瓜的方块, 种子, 原版贴图：茎、连着瓜的那一片)
FRUITS = OrderedDict([
    ("pumpkin", ("minecraft:pumpkin", "minecraft:pumpkin_seeds", "pumpkin_stem_disconnected", "pumpkin_stem_connected")),
    ("melon", ("minecraft:melon_block", "minecraft:melon_seeds", "melon_stem_disconnected", "melon_stem_connected")),
])
AGES = 8
FACINGS = ("north", "east", "south", "west")
# JE blockstates/attached_*_stem.json：facing -> y
FACING_Y = {"west": 0, "north": 90, "east": 180, "south": 270}
# JE AttachedStemBlock.AABBS（像素）
ATTACHED_BOXES = {"south": (6, 0, 6, 10, 10, 16), "west": (0, 0, 6, 10, 10, 10), "north": (6, 0, 0, 10, 10, 10), "east": (6, 0, 6, 16, 10, 10)}
ATTACHED_TINT = (0xE0, 0xC7, 0x1C)                    # 14731036
STEM_SEED_CHANCE = 8.0 / 15.0                          # 连着瓜的茎：binomial(3, 0.53333336)
SEED_ROLLS = 3
SOUND = "wood"                                         # 基岩版原版 pumpkin_stem / melon_stem 的 blocks.json
BLOCK_ANCHOR = "arris:rich_soil_wheat7"                # blocks.json 里登记在它后面
TERRAIN_ANCHOR = "arris:rich_soil_farmland_moist"      # terrain_texture.json 里登记在它后面
_OURS = re.compile(r"^arris:rich_soil_(attached_)?(pumpkin|melon)_stem")


def ageTint(age):
    """BlockColors：(年龄 × 32, 255 − 年龄 × 8, 年龄 × 4)。"""
    return (age * 32, 255 - age * 8, age * 4)


def seedChance(age):
    """茎的战利品表：binomial(3, (年龄 + 1) / 15)。"""
    return (age + 1) / 15.0


def stemName(fruit, age):
    return "arris:rich_soil_%s_stem%d" % (fruit, age)


def attachedName(fruit, facing):
    return "arris:rich_soil_attached_%s_stem_%s" % (fruit, facing)


def stemTexture(fruit, age):
    return "arris:rich_soil_%s_stem_age%d" % (fruit, age)


def attachedTextures(fruit):
    return "arris:rich_soil_attached_%s_stem" % fruit, "arris:rich_soil_attached_%s_stem_upper" % fruit


def texturePath(name):
    return "textures/blocks/" + name.split(":")[1]


def growthModelName(age):
    return "arris:rich_soil_stem_growth%d" % age


def attachedModelName(facing):
    return "arris:rich_soil_attached_stem_%s" % facing


# ---------------- JE 的模型 ----------------

_ROTATION = {"origin": [8, 8, 8], "axis": "y", "angle": 45, "rescale": True}


def jeGrowth(age):
    """JE models/block/stem_growth<年龄>.json 的元素（stem_growth0..7 只差高度和 uv 的下边）。"""
    top, rows = 2 * age + 1, 2 * age + 2
    return [{"from": [0, -1, 8], "to": [16, top, 8], "rotation": dict(_ROTATION),
             "faces": {"north": {"uv": [0, 0, 16, rows], "texture": "#stem"}, "south": {"uv": [16, 0, 0, rows], "texture": "#stem"}}},
            {"from": [8, -1, 0], "to": [8, top, 16], "rotation": dict(_ROTATION),
             "faces": {"west": {"uv": [0, 0, 16, rows], "texture": "#stem"}, "east": {"uv": [16, 0, 0, rows], "texture": "#stem"}}}]


def jeFruit():
    """JE models/block/stem_fruit.json 的元素。"""
    return [{"from": [0, -1, 8], "to": [16, 7, 8], "rotation": dict(_ROTATION),
             "faces": {"north": {"uv": [0, 0, 16, 8], "texture": "#stem"}, "south": {"uv": [16, 0, 0, 8], "texture": "#stem"}}},
            {"from": [8, -1, 0], "to": [8, 7, 16], "rotation": dict(_ROTATION),
             "faces": {"west": {"uv": [0, 0, 16, 8], "texture": "#stem"}, "east": {"uv": [16, 0, 0, 8], "texture": "#stem"}}},
            {"from": [0, 0, 8], "to": [9, 16, 8],
             "faces": {"north": {"uv": [9, 0, 0, 16], "texture": "#upperstem"}, "south": {"uv": [0, 0, 9, 16], "texture": "#upperstem"}}}]


def unrescaled(element):
    """rescale 的元素换成等价的不 rescale 的：JE 的 FaceBakery 转完以后在 x、z 上乘 √2（绕 y 转 45°），等于转之前沿元素自己的长边拉长 √2 倍。"""
    element = json.loads(json.dumps(element))
    rotation = element.get("rotation")
    if not rotation or not rotation.pop("rescale", False):
        return element
    assert rotation["axis"] == "y" and abs(rotation["angle"]) == 45, rotation
    scale = math.sqrt(2.0)
    origin = rotation["origin"]
    for axis in (0, 2):
        for key in ("from", "to"):
            element[key][axis] = round(origin[axis] + (element[key][axis] - origin[axis]) * scale, 6)
    return element


_CLOCKWISE = {"north": "east", "east": "south", "south": "west", "west": "north", "up": "up", "down": "down"}


def turned(element, degrees):
    """JE 方块状态的 y（俯视顺时针，北 → 东）：元素绕方块中心转，面跟着换名（uvlock 没开，uv 不变）。"""
    element = json.loads(json.dumps(element))
    for _turn in range(degrees // 90):
        corners = [(element["from"][0], element["from"][2]), (element["to"][0], element["to"][2])]
        moved = [(8 - (z - 8), 8 + (x - 8)) for x, z in corners]
        element["from"][0], element["to"][0] = min(p[0] for p in moved), max(p[0] for p in moved)
        element["from"][2], element["to"][2] = min(p[1] for p in moved), max(p[1] for p in moved)
        element["faces"] = dict((_CLOCKWISE[face], value) for face, value in element["faces"].items())
    return element


def netease(elements, identifier):
    """JE 元素 -> 网易方块模型：贴图由 blocks.json 的 model_textures 给（下标照 je_model_to_netease 的顺序：stem 0、upperstem 1），不写在模型里；
    JE 的模型 ambientocclusion false。"""
    model = je_model_to_netease.convert({"elements": [unrescaled(element) for element in elements]}, identifier, "",
                                        {"stem": "stem", "upperstem": "upperstem"})
    description = model["netease:block_geometry"]["description"]
    assert description.pop("textures") == ["stem", "upperstem"][:len(description["textures_descriptions"])]
    description["use_ao"] = False
    return _rounded(model)


def _rounded(value):
    """拉长 √2 倍算出来的小数留 6 位（减法带出来的尾巴去掉），整数照写整数。"""
    if isinstance(value, float):
        value = round(value, 6)
        return int(value) if value == int(value) else value
    if isinstance(value, list):
        return [_rounded(item) for item in value]
    if isinstance(value, dict):
        return type(value)((key, _rounded(item)) for key, item in value.items())
    return value


def models():
    """{文件（相对 rp）: 模型}。"""
    found = OrderedDict()
    for age in range(AGES):
        found["models/netease_block/rich_soil_stem_growth%d.json" % age] = netease(jeGrowth(age), growthModelName(age))
    for facing in FACINGS:
        elements = [turned(element, FACING_Y[facing]) for element in jeFruit()]
        found["models/netease_block/rich_soil_attached_stem_%s.json" % facing] = netease(elements, attachedModelName(facing))
    return found


# ---------------- 方块、战利品表 ----------------

def _aabb(box):
    clip = OrderedDict([("max", [box[3] / 16.0, box[4] / 16.0, box[5] / 16.0]), ("min", [box[0] / 16.0, box[1] / 16.0, box[2] / 16.0])])
    zero = OrderedDict([("max", [0.0, 0.0, 0.0]), ("min", [0.0, 0.0, 0.0])])
    return OrderedDict([("clip", clip), ("collision", zero)])


def _block(identifier, loot, box, randomTick):
    components = OrderedDict([
        ("minecraft:block_light_absorption", {"value": 0}),
        ("minecraft:block_light_emission", {"emission": 0}),
        ("minecraft:loot", {"table": loot}),
        ("netease:aabb", _aabb(box)),
        ("netease:connection", {"blocks": []}),
        ("netease:neighborchanged_sendto_script", {"value": True}),
    ])
    if randomTick:
        components["netease:random_tick"] = OrderedDict([("enable", True), ("tick_to_script", True)])
    components.update([("netease:redstone_property", {"value": "break_on_push"}), ("netease:render_layer", {"value": "alpha"}),
                       ("netease:solid", {"value": False}), ("netease:water_destory", {"value": True})])
    return {"format_version": "1.10.0", "minecraft:block": {
        "components": components,
        "description": OrderedDict([("base_block", "custom_crop_block"), ("category", "none"), ("identifier", identifier)])}}


def stemLoot(fruit, age):
    return "loot_tables/crops/%s_stem%d.json" % (fruit, age)


def attachedLoot(fruit):
    return "loot_tables/crops/attached_%s_stem.json" % fruit


def _seedTable(seed, chance):
    """binomial(3, chance) 颗种子：基岩版的战利品表没有二项分布，拆成三个池，各按 chance 掉 1 颗（和沃土上的小麦种子一样的写法）。"""
    pool = OrderedDict([("rolls", 1), ("conditions", [OrderedDict([("condition", "random_chance"), ("chance", round(chance, 7))])]),
                        ("entries", [OrderedDict([("type", "item"), ("name", seed), ("weight", 1),
                                                  ("functions", [OrderedDict([("function", "set_count"), ("count", 1)])])])])])
    return {"pools": [pool] * SEED_ROLLS}


def behaviorFiles():
    """{文件（相对 bp）: 文档}：方块 JSON、战利品表。"""
    found = OrderedDict()
    for fruit, (_fruitBlock, seed, _stem, _upper) in FRUITS.items():
        for age in range(AGES):
            identifier = stemName(fruit, age)
            found["netease_blocks/vanilla/%s.json" % identifier.split(":")[1]] = _block(identifier, stemLoot(fruit, age),
                                                                                        (7, 0, 7, 9, 2 * age + 2, 9), True)
            found[stemLoot(fruit, age)] = _seedTable(seed, seedChance(age))
        for facing in FACINGS:
            identifier = attachedName(fruit, facing)
            found["netease_blocks/vanilla/%s.json" % identifier.split(":")[1]] = _block(identifier, attachedLoot(fruit), ATTACHED_BOXES[facing],
                                                                                        False)
        found[attachedLoot(fruit)] = _seedTable(seed, STEM_SEED_CHANCE)
    return found


# ---------------- 登记 ----------------

def blockEntries():
    found = OrderedDict()
    for fruit in FRUITS:
        for age in range(AGES):
            texture = stemTexture(fruit, age)
            found[stemName(fruit, age)] = OrderedDict([("model_item_texture", texture), ("model_textures", [texture]),
                                                       ("netease_model", growthModelName(age)), ("sound", SOUND)])
        stem, upper = attachedTextures(fruit)
        for facing in FACINGS:
            found[attachedName(fruit, facing)] = OrderedDict([("model_item_texture", stem), ("model_textures", [stem, upper]),
                                                             ("netease_model", attachedModelName(facing)), ("sound", SOUND)])
    return found


def textureNames():
    names = []
    for fruit in FRUITS:
        names += [stemTexture(fruit, age) for age in range(AGES)] + list(attachedTextures(fruit))
    return names


def _withOurs(entries, ours, anchor):
    """entries（OrderedDict）里我们的键先拿掉，再把 ours 整段放在 anchor 后面。"""
    kept = OrderedDict((key, value) for key, value in entries.items() if not _OURS.match(key))
    out = OrderedDict()
    for key, value in kept.items():
        out[key] = value
        if key == anchor:
            out.update(ours)
    assert anchor in kept, anchor
    return out


def _readText(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def _readJson(path):
    return json.loads(_readText(path), object_pairs_hook=OrderedDict)


def _render(document, sortKeys):
    return json.dumps(document, indent=4, sort_keys=sortKeys, ensure_ascii=False)


def blocksDocument():
    return _withOurs(_readJson(BLOCKS_JSON), blockEntries(), BLOCK_ANCHOR)


def terrainDocument():
    document = _readJson(TERRAIN_JSON)
    ours = OrderedDict((name, {"textures": texturePath(name)}) for name in textureNames())
    document["texture_data"] = _withOurs(document["texture_data"], ours, TERRAIN_ANCHOR)
    return document


# ---------------- 贴图 ----------------

def _tinted(image, tint):
    from PIL import Image
    image = image.convert("RGBA")
    out = Image.new("RGBA", image.size)
    out.putdata([(int(r * tint[0] / 255.0 + 0.5), int(g * tint[1] / 255.0 + 0.5), int(b * tint[2] / 255.0 + 0.5), a)
                 for r, g, b, a in image.getdata()])
    return out


def images(pack=None):
    """{文件（相对 rp，带 .png）: 染好色的图}；本机没有原版资源包返回 None。"""
    from PIL import Image
    pack = pack or vanilla_pack.newest()
    if pack is None:
        return None
    found = OrderedDict()
    for fruit, (_fruitBlock, _seed, stem, upper) in FRUITS.items():
        stemImage = Image.open(os.path.join(pack, "textures", "blocks", stem + ".png"))
        upperImage = Image.open(os.path.join(pack, "textures", "blocks", upper + ".png"))
        for age in range(AGES):
            found[texturePath(stemTexture(fruit, age)) + ".png"] = _tinted(stemImage, ageTint(age))
        attached, upperName = attachedTextures(fruit)
        found[texturePath(attached) + ".png"] = _tinted(stemImage, ATTACHED_TINT)
        found[texturePath(upperName) + ".png"] = _tinted(upperImage, ATTACHED_TINT)
    return found


# ---------------- 写 / 核对 ----------------

def _files():
    """{绝对路径: 文本}：方块 JSON、战利品表、模型、两份登记。"""
    found = OrderedDict()
    for path, document in behaviorFiles().items():
        found[os.path.join(BP, path)] = _render(document, sortKeys=True)
    for path, document in models().items():
        found[os.path.join(RP, path)] = _render(document, sortKeys=True)
    found[BLOCKS_JSON] = _render(blocksDocument(), sortKeys=False)
    found[TERRAIN_JSON] = _render(terrainDocument(), sortKeys=False)
    return found


def check():
    problems = []
    for path, text in _files().items():
        if not os.path.isfile(path) or _readText(path) != text:
            problems.append("不是最新的 " + os.path.relpath(path, ROOT))
    wanted = images()
    for name in textureNames():
        full = os.path.join(RP, texturePath(name) + ".png")
        if not os.path.isfile(full):
            problems.append("缺图 " + texturePath(name))
        elif wanted is not None:
            from PIL import Image
            if Image.open(full).convert("RGBA").tobytes() != wanted[texturePath(name) + ".png"].tobytes():
                problems.append("图不对 " + texturePath(name))
    return problems


def write():
    for path, text in _files().items():
        with io.open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    wanted = images()
    if wanted is None:
        print("本机没有原版资源包：贴图没写")
    else:
        for path, image in wanted.items():
            image.save(os.path.join(RP, path))
    print("方块 %d 个、战利品表 %d 份、模型 %d 个、贴图 %d 张" % (
        len([p for p in behaviorFiles() if p.startswith("netease_blocks")]), len([p for p in behaviorFiles() if p.startswith("loot")]),
        len(models()), len(textureNames())))


def main(argv):
    if "--check" in argv:
        problems = check()
        for problem in problems:
            print(problem)
        return 1 if problems else 0
    write()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
