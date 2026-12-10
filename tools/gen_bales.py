# -*- coding: utf-8 -*-
"""gen_bales - 稻草捆（JE 的柱状方块：竖着、东西横着、南北横着）和稻米捆（JE 六个朝向）的样子：照 JE 的方块状态 + 模型算出每个状态
六个面各贴哪张图、转几个直角，写进两个方块 JSON 的 states / permutations，转好要用的贴图、登记进 terrain_texture.json
（开发工具，py -3 运行，要 Pillow）

换算和 tools/gen_tatami.py 是同一套（gen_tatami.turnedLook：JE 顶点的 UV、方块状态的 x / y 转动，换到基岩 full_block 每一面的贴图坐标；
榻榻米 2026-11-18 实机核过）。JE（FD 1.3.4 的 blockstates，模型是原版 1.20.1 的 block/cube_column、cube_column_horizontal、cube_bottom_top）：
- 稻草捆 straw_bale.json：axis=y 是 straw_bale（cube_column：上下两面 end、四面 side），axis=x 是 straw_bale_horizontal（cube_column_horizontal：
  贴图一样，只是 up 面 rotation 180）x 90 y 90，axis=z 是同一个模型 x 90；
- 稻米捆 rice_bale.json：六个 facing 都是 rice_bale（cube_bottom_top：上 top、下 bottom、四面 side），up 不转、down x 180、north x 90、
  south x 90 y 180、west x 90 y 270、east x 90 y 90。
方块态的名字、取值的意思在 Shared/Rules/BaleFacing.py（取值的头一个是缺省：稻草捆竖着、稻米捆朝上）；另有一个样子不看的
arris:legacy_direction（只为旧存档，见 BaleFacing 的说明）。方块 JSON 的 components 是手写的，这里只改 description.states、permutations
和 components 里的 minecraft:material_instances（= 缺省状态的样子：物品图标、没对上 permutation 时也是它）。
用法：py -3 tools/gen_bales.py [--check]
"""
from __future__ import print_function

import io
import json
import os
import re
import sys
from collections import OrderedDict

from PIL import Image

from gen_tatami import FACES, TURN_SUFFIX, turnedLook

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RP = os.path.join(ROOT, "rp")
BLOCKS = os.path.join(ROOT, "bp", "netease_blocks")
TERRAIN_JSON = os.path.join(RP, "textures", "terrain_texture.json")
LEGACY_STATE = "arris:legacy_direction"
LEGACY_VALUES = [0, 1, 2, 3]
_TRANSPOSE = (None, Image.Transpose.ROTATE_270, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_90)   # PIL 的角度是逆时针

_SIDES = ("north", "south", "west", "east")
# 原版 1.20.1 的三个模型：面 -> (贴图键, rotation)
JE_MODELS = {
    "cube_column": dict([("up", ("end", 0)), ("down", ("end", 0))] + [(side, ("side", 0)) for side in _SIDES]),
    "cube_column_horizontal": dict([("up", ("end", 180)), ("down", ("end", 0))] + [(side, ("side", 0)) for side in _SIDES]),
    "cube_bottom_top": dict([("up", ("top", 0)), ("down", ("bottom", 0))] + [(side, ("side", 0)) for side in _SIDES]),
}
# 方块 -> 方块 JSON、方块态、取值（头一个是缺省）、{取值: (模型, x, y)}、{贴图键: (terrain_texture 里的名字, 文件)}
SPECS = OrderedDict([
    ("arris:straw_bale", {
        "file": "arris_straw_bale.json", "state": "arris:axis", "values": ["y", "x", "z"],
        "variants": {"y": ("cube_column", 0, 0), "x": ("cube_column_horizontal", 90, 90), "z": ("cube_column_horizontal", 90, 0)},
        "sources": OrderedDict([("end", ("arris:straw_bale_end", "textures/blocks/straw_bale_end")),
                                ("side", ("arris:straw_bale_side", "textures/blocks/straw_bale_side"))]),
    }),
    ("arris:rice_bale", {
        "file": "arris_rice_bale.json", "state": "arris:facing", "values": ["up", "down", "north", "south", "west", "east"],
        "variants": {"up": ("cube_bottom_top", 0, 0), "down": ("cube_bottom_top", 180, 0), "north": ("cube_bottom_top", 90, 0),
                     "south": ("cube_bottom_top", 90, 180), "west": ("cube_bottom_top", 90, 270), "east": ("cube_bottom_top", 90, 90)},
        "sources": OrderedDict([("top", ("arris:rice_bale_top", "textures/blocks/rice_bale_top")),
                                ("bottom", ("arris:rice_bale_bottom", "textures/blocks/rice_bale_bottom")),
                                ("side", ("arris:rice_bale_side", "textures/blocks/rice_bale_side"))]),
    }),
])
_ROTATED = re.compile(r"^arris:(straw_bale_end|straw_bale_side|rice_bale_top|rice_bale_bottom|rice_bale_side)_cw(90|180|270)$")


def appearance(block, value):
    """方块 block 的状态值 value 在世界里六个面的样子：{世界面: (贴图键, 顺时针转几个直角)}。"""
    model, xDegrees, yDegrees = SPECS[block]["variants"][value]
    return turnedLook(JE_MODELS[model], xDegrees, yDegrees)


def textureName(block, key, turns):
    return SPECS[block]["sources"][key][0] + TURN_SUFFIX[turns]


def texturePath(block, key, turns):
    return SPECS[block]["sources"][key][1] + TURN_SUFFIX[turns]


def instances(block, value):
    look = appearance(block, value)
    found = OrderedDict([("*", {"texture": textureName(block, "side", 0)})])
    for face in FACES:
        found[face] = {"texture": textureName(block, *look[face])}
    return found


def states(block):
    spec = SPECS[block]
    return OrderedDict([(spec["state"], list(spec["values"])), (LEGACY_STATE, list(LEGACY_VALUES))])


def permutations(block):
    spec = SPECS[block]
    return [OrderedDict([("components", {"minecraft:material_instances": instances(block, value)}),
                         ("condition", "q.block_state('%s') == '%s'" % (spec["state"], value))]) for value in spec["values"]]


def usedTextures():
    """[(方块, 贴图键, 转角)]，按方块、SPECS 里贴图键的先后、转角排好。"""
    used = []
    for block, spec in SPECS.items():
        found = set()
        for value in spec["values"]:
            found.update(appearance(block, value).values())
        found.add(("side", 0))
        keys = list(spec["sources"])
        used += [(block, key, turns) for key, turns in sorted(found, key=lambda item: (keys.index(item[0]), item[1]))]
    return used


def _readText(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def _readJson(path):
    return json.loads(_readText(path), object_pairs_hook=OrderedDict)


def _render(document, sortKeys):
    """缩进 4、中文不转义、末尾不换行；方块 JSON 的键排好序，terrain_texture.json 保持原来的顺序（和 gen_tatami 同一个写法）。"""
    return json.dumps(document, indent=4, sort_keys=sortKeys, ensure_ascii=False)


def _writeText(path, text):
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def blockDocument(block):
    spec = SPECS[block]
    document = _readJson(os.path.join(BLOCKS, spec["file"]))
    body = document["minecraft:block"]
    body["description"]["states"] = states(block)
    body["components"]["minecraft:material_instances"] = instances(block, spec["values"][0])
    body["permutations"] = permutations(block)
    return document


def terrainDocument():
    """terrain_texture.json：转好的图登记在原图后面；不再用到的转角图删掉。"""
    document = _readJson(TERRAIN_JSON)
    wanted = OrderedDict((textureName(*item), texturePath(*item)) for item in usedTextures() if item[2])
    data = OrderedDict()
    for name, entry in document["texture_data"].items():
        if _ROTATED.match(name):
            continue
        data[name] = entry
        for rotated in [name + suffix for suffix in TURN_SUFFIX[1:]]:
            if rotated in wanted:
                data[rotated] = {"textures": wanted[rotated]}
    document["texture_data"] = data
    return document


def images():
    """{文件（相对 rp，带 .png）: 转好的图}，只含转过的。"""
    out = OrderedDict()
    for block, key, turns in usedTextures():
        if turns:
            source = Image.open(os.path.join(RP, SPECS[block]["sources"][key][1] + ".png")).convert("RGBA")
            out[texturePath(block, key, turns) + ".png"] = source.transpose(_TRANSPOSE[turns])
    return out


def _staleImages(wanted):
    folder = os.path.join(RP, "textures", "blocks")
    return sorted("textures/blocks/" + name for name in os.listdir(folder)
                  if _ROTATED.match("arris:" + name[:-4]) and "textures/blocks/" + name not in wanted)


def check():
    problems = []
    for block, spec in SPECS.items():
        if _readText(os.path.join(BLOCKS, spec["file"])) != _render(blockDocument(block), sortKeys=True):
            problems.append("%s 的 states / permutations 不是最新的" % spec["file"])
    if _readText(TERRAIN_JSON) != _render(terrainDocument(), sortKeys=False):
        problems.append("terrain_texture.json 里两种捆转角图的登记不是最新的")
    wanted = images()
    for path, image in wanted.items():
        full = os.path.join(RP, path)
        if not os.path.isfile(full):
            problems.append("缺图 " + path)
        elif Image.open(full).convert("RGBA").tobytes() != image.tobytes():
            problems.append("图不对 " + path)
    problems += ["多余的图 " + path for path in _staleImages(wanted)]
    return problems


def write():
    for block, spec in SPECS.items():
        _writeText(os.path.join(BLOCKS, spec["file"]), _render(blockDocument(block), sortKeys=True))
    _writeText(TERRAIN_JSON, _render(terrainDocument(), sortKeys=False))
    wanted = images()
    for path, image in wanted.items():
        image.save(os.path.join(RP, path))
    for path in _staleImages(wanted):
        os.remove(os.path.join(RP, path))
    print("permutations %d 条，转角图 %d 张" % (sum(len(permutations(block)) for block in SPECS), len(wanted)))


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
